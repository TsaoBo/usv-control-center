"""讓 missions.status 跟著船端狀態走（architecture.md 第 5 節）。船端是真實來源。"""

import asyncio
import logging
from datetime import datetime, timezone

from app.db.repositories.uow import UnitOfWork, UowFactory
from app.schemas.enums import MissionStatus, VesselState
from app.schemas.ws import StatusMessage

logger = logging.getLogger(__name__)

# 與 usv_simulator.state_machine.REASON_MISSION_COMPLETED 一致
_REASON_COMPLETED = "mission_completed"

_OPEN_STATUSES = (MissionStatus.DRAFT, MissionStatus.RUNNING, MissionStatus.PAUSED)


class MissionTracker:
    def __init__(self, uow_factory: UowFactory) -> None:
        self._uow = uow_factory
        self._lock = asyncio.Lock()
        self._synced: tuple[VesselState, int | None, str] | None = None
        # 執行中（RUNNING／PAUSED）的任務，遙測、指令與告警都掛在它底下
        self.active_mission_id: int | None = None

    async def on_status(self, previous: StatusMessage | None, status: StatusMessage) -> None:
        key = (status.state, status.mission_id, status.reason)
        async with self._lock:
            # 每秒重發的相同狀態不必再查 DB；寫入失敗時 _synced 不更新，下一次會重試
            if key == self._synced:
                return
            await self._sync(status)
            self._synced = key

    async def abort_active(self) -> None:
        """E-Stop 被接受後立即中止任務，不必等船端狀態送達（FR-33）。"""
        async with self._lock:
            async with self._uow() as uow:
                await self._abort_all(uow, datetime.now(timezone.utc))
                await uow.commit()
            self.active_mission_id = None
            self._synced = None

    async def _abort_all(self, uow: UnitOfWork, now: datetime, keep: int | None = None) -> None:
        for mission in await uow.missions.list_active():
            if mission.id != keep:
                await uow.missions.set_status(mission, MissionStatus.ABORTED, ended_at=now)

    async def _sync(self, status: StatusMessage) -> None:
        now = datetime.now(timezone.utc)
        active: int | None = None
        async with self._uow() as uow:
            if status.state in (VesselState.RUNNING, VesselState.PAUSED):
                if status.mission_id is not None:
                    await self._abort_all(uow, now, keep=status.mission_id)
                    mission = await uow.missions.get(status.mission_id)
                    # 已結束的任務不可以被船端的舊狀態重新打開
                    if mission is not None and mission.status in _OPEN_STATUSES:
                        await uow.missions.set_status(
                            mission, MissionStatus(status.state.value), started_at=now
                        )
                        active = mission.id
            elif status.state == VesselState.ESTOP_LOCKED:
                await self._abort_all(uow, now)
            else:
                await self._finish_on_idle(uow, status, now)
            await uow.commit()
        self.active_mission_id = active

    async def _finish_on_idle(self, uow: UnitOfWork, status: StatusMessage, now: datetime) -> None:
        for mission in await uow.missions.list_active():
            # 只有船端明確回報「走完最後一點」才算完成。其他回到待命的情況
            # （漏收 E-Stop 後解除鎖定、模擬節點重啟、換了任務）都視為中止。
            completed = status.reason == _REASON_COMPLETED and status.mission_id == mission.id
            result = MissionStatus.COMPLETED if completed else MissionStatus.ABORTED
            await uow.missions.set_status(mission, result, ended_at=now)
            logger.info("任務 %s 結束：%s", mission.id, result.value)
