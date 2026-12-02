"""指令執行：狀態預檢、呼叫 bridge、寫入 commands 表（FR-30–36、NFR-02、NFR-04）。

E-Stop 走獨立路徑：不預檢、不排隊、不等資料庫，失敗時重送最多 2 秒（CLAUDE.md 規則 6）。
"""

import asyncio
import logging
import time
from collections.abc import Coroutine
from datetime import datetime, timezone
from typing import Any

from app.config import Settings
from app.db.repositories.uow import UowFactory
from app.ros.protocol import Bridge, BridgeCommandResult
from app.schemas.commands import CommandResult
from app.schemas.enums import CommandType, MissionStatus, VesselState
from app.schemas.ws import StatusMessage
from app.services.errors import InvalidStateError, VesselTimeoutError
from app.services.mission_tracker import MissionTracker
from app.services.vessel_state import VesselStateService

logger = logging.getLogger(__name__)

# architecture.md 第 5 節的表。ESTOP 不在這裡：任何狀態都接受，完全不做預檢
ALLOWED_STATES: dict[CommandType, VesselState] = {
    CommandType.START: VesselState.IDLE,
    CommandType.STOP: VesselState.RUNNING,
    CommandType.RESUME: VesselState.PAUSED,
    CommandType.RESET_ESTOP: VesselState.ESTOP_LOCKED,
}
_STATE_TEXT = {
    VesselState.IDLE: "待命中",
    VesselState.RUNNING: "航行中",
    VesselState.PAUSED: "暫停中",
    VesselState.ESTOP_LOCKED: "鎖定中",
}
_COMMAND_TEXT = {
    CommandType.START: "啟動",
    CommandType.STOP: "停止",
    CommandType.RESUME: "續航",
}
# 逾時由 bridge 負責；這個餘裕只是避免 bridge 沒遵守約定時請求永遠卡住
_TIMEOUT_GRACE_SEC = 0.2


def _elapsed_ms(started: float) -> int:
    return round((time.monotonic() - started) * 1000)


class CommandService:
    def __init__(
        self,
        settings: Settings,
        bridge: Bridge,
        uow_factory: UowFactory,
        vessel: VesselStateService,
        tracker: MissionTracker,
    ) -> None:
        self._settings = settings
        self._bridge = bridge
        self._uow = uow_factory
        self._vessel = vessel
        self._tracker = tracker
        self._background: set[asyncio.Task[None]] = set()

    async def execute(self, command: CommandType, user_id: int) -> CommandResult:
        if command == CommandType.ESTOP:
            return await self._execute_estop(user_id)
        return await self._execute_normal(command, user_id)

    async def drain(self) -> None:
        """等背景紀錄寫完（關閉服務與測試用）。"""
        while self._background:
            await asyncio.gather(*self._background, return_exceptions=True)

    async def _execute_normal(self, command: CommandType, user_id: int) -> CommandResult:
        ts, started = datetime.now(timezone.utc), time.monotonic()
        status = self._vessel.status
        mission_id = self._tracker.active_mission_id

        async def record(accepted: bool, message: str) -> None:
            await self._record(
                ts, user_id, mission_id, command, accepted, message, _elapsed_ms(started)
            )

        reason = await self._precheck(command, status)
        if reason is not None:
            await record(False, reason)
            raise InvalidStateError(reason)

        timeout = self._settings.command_timeout_sec
        try:
            result = await asyncio.wait_for(
                self._bridge.send_command(command, timeout), timeout + _TIMEOUT_GRACE_SEC
            )
        # Python 3.10 的 asyncio.TimeoutError 不是內建的 TimeoutError
        except (TimeoutError, asyncio.TimeoutError) as exc:
            message = "船端沒有回應（逾時）"
            await record(False, message)
            raise VesselTimeoutError(message) from exc
        except Exception as exc:
            logger.exception("指令 %s 送出失敗", command.value)
            message = "無法與船端通訊"
            await record(False, message)
            raise VesselTimeoutError(message) from exc

        latency_ms = _elapsed_ms(started)
        # 啟動成功的指令要算在剛啟動的任務上
        if command == CommandType.START and result.accepted and status is not None:
            mission_id = status.mission_id
        await self._record(
            ts, user_id, mission_id, command, result.accepted, result.message, latency_ms
        )
        return CommandResult(
            accepted=result.accepted,
            message=result.message,
            state=result.state,
            latency_ms=latency_ms,
        )

    async def _precheck(self, command: CommandType, status: StatusMessage | None) -> str | None:
        """回傳拒絕原因。還沒收到船端狀態時不擋，交給船端判斷。"""
        if status is None:
            return None
        if status.state != ALLOWED_STATES[command]:
            if command == CommandType.RESET_ESTOP:
                return "目前未鎖定，無法解除鎖定"
            return f"{_STATE_TEXT[status.state]}，無法{_COMMAND_TEXT[command]}"
        if command == CommandType.START:
            if status.mission_id is None:
                return "尚未上傳航線，無法啟動"
            async with self._uow() as uow:
                mission = await uow.missions.get(status.mission_id)
            if mission is None:
                return "船上的任務已不存在，請重新上傳航線"
            # 每次執行都要是獨立的紀錄（FR-24）
            if mission.status != MissionStatus.DRAFT:
                return "此任務已執行過，請複製成新草稿後重新上傳"
        return None

    async def _execute_estop(self, user_id: int) -> CommandResult:
        ts, started = datetime.now(timezone.utc), time.monotonic()
        mission_id = self._tracker.active_mission_id
        result = await self._send_estop()
        latency_ms = _elapsed_ms(started)

        accepted = result is not None and result.accepted
        message = result.message if result is not None else "E-Stop 未確認：船端沒有回應"
        # 紀錄與任務狀態在背景處理：資料庫慢或故障時，E-Stop 的回應不能跟著卡住
        self._spawn(self._after_estop(ts, user_id, mission_id, accepted, message, latency_ms))
        if result is None:
            raise VesselTimeoutError(message)
        return CommandResult(
            accepted=accepted, message=message, state=result.state, latency_ms=latency_ms
        )

    async def _send_estop(self) -> BridgeCommandResult | None:
        """每隔 estop_retry_interval_sec 重送一次，直到船端接受或總時限用完（NFR-04）。

        重送時不取消先前的請求，回應較慢的船端仍然能被確認。
        回傳 None 代表完全沒有回應；有回應但不接受時回傳最後一次的結果。
        """
        interval = self._settings.estop_retry_interval_sec
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self._settings.estop_retry_total_sec
        pending: set[asyncio.Task[BridgeCommandResult]] = set()
        rejected: BridgeCommandResult | None = None
        try:
            # 扣掉一點誤差，避免在期限前一瞬間又送出一次
            while loop.time() < deadline - interval / 10:
                remaining = deadline - loop.time()
                pending.add(
                    asyncio.create_task(self._bridge.send_command(CommandType.ESTOP, remaining))
                )
                next_send = min(loop.time() + interval, deadline)
                while (wait_sec := next_send - loop.time()) > 0:
                    if not pending:
                        await asyncio.sleep(wait_sec)
                        break
                    done, pending = await asyncio.wait(
                        pending, timeout=wait_sec, return_when=asyncio.FIRST_COMPLETED
                    )
                    for task in done:
                        error = task.exception()
                        if error is not None:
                            logger.warning("E-Stop 送出失敗，將重送：%r", error)
                        elif task.result().accepted:
                            return task.result()
                        else:
                            rejected = task.result()
            logger.error("E-Stop 在時限內沒有被船端接受")
            return rejected
        finally:
            for task in pending:
                task.cancel()
            # 不等取消完成：bridge 若收尾很慢，不能拖住 E-Stop 的回應
            for task in pending:
                task.add_done_callback(lambda t: t.cancelled() or t.exception())

    async def _after_estop(
        self,
        ts: datetime,
        user_id: int,
        mission_id: int | None,
        accepted: bool,
        message: str,
        latency_ms: int,
    ) -> None:
        await self._record(
            ts, user_id, mission_id, CommandType.ESTOP, accepted, message, latency_ms
        )
        if accepted:
            try:
                await self._tracker.abort_active()
            except Exception:
                logger.exception("E-Stop 後更新任務狀態失敗")

    def _spawn(self, coroutine: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(coroutine)
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _record(
        self,
        ts: datetime,
        user_id: int,
        mission_id: int | None,
        command: CommandType,
        accepted: bool,
        message: str,
        latency_ms: int,
    ) -> None:
        # 指令已經送到船上，紀錄失敗不能讓操作員以為指令沒有生效
        try:
            async with self._uow() as uow:
                await uow.commands.add(
                    ts=ts,
                    user_id=user_id,
                    mission_id=mission_id,
                    command=command,
                    accepted=accepted,
                    message=message,
                    latency_ms=latency_ms,
                )
                await uow.commit()
        except Exception:
            logger.exception("指令紀錄寫入失敗：%s", command.value)
