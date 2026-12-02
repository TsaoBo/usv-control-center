"""低電量、失聯與自動停船告警：推送 alert 訊息並寫入 events 表（FR-40–43）。"""

import logging
from datetime import datetime, timezone

from app.db.repositories.uow import UowFactory
from app.schemas.enums import EventLevel, EventType, VesselState
from app.schemas.ws import AlertMessage, StatusMessage, TelemetryMessage
from app.services.mission_tracker import MissionTracker
from app.ws.hub import Hub

logger = logging.getLogger(__name__)

# 電量要回升超過門檻這麼多才重新啟用告警，避免在門檻附近抖動時洗版
_REARM_MARGIN_PCT = 1.0


class AlertService:
    def __init__(
        self,
        hub: Hub,
        uow_factory: UowFactory,
        tracker: MissionTracker,
        warn_pct: float,
        stop_pct: float,
    ) -> None:
        self._hub = hub
        self._uow = uow_factory
        self._tracker = tracker
        self._warn_pct = warn_pct
        self._stop_pct = stop_pct
        self._warned = False
        self._critical = False
        self._link_lost = False

    async def on_telemetry(self, telemetry: TelemetryMessage) -> None:
        battery = telemetry.battery_pct
        if battery >= self._warn_pct + _REARM_MARGIN_PCT:
            self._warned = False
        if battery >= self._stop_pct + _REARM_MARGIN_PCT:
            self._critical = False

        # 旗標要在任何 await 之前設定，下一筆遙測才不會重複告警
        if battery < self._stop_pct and not self._critical:
            self._critical = self._warned = True
            await self._emit(
                EventType.BATTERY_CRITICAL, EventLevel.CRITICAL, f"電量低於 {self._stop_pct:g}%"
            )
        elif battery < self._warn_pct and not self._warned:
            self._warned = True
            await self._emit(
                EventType.LOW_BATTERY, EventLevel.WARN, f"電量低於 {self._warn_pct:g}%"
            )

    async def on_status(self, previous: StatusMessage | None, status: StatusMessage) -> None:
        if status.state != VesselState.PAUSED:
            return
        if previous is not None and (previous.state, previous.reason) == (
            status.state,
            status.reason,
        ):
            return
        if status.reason == "low_battery":
            await self._emit(EventType.AUTO_STOP, EventLevel.CRITICAL, "電量過低，船已自動停止")
        elif status.reason == "heartbeat_timeout":
            await self._emit(EventType.AUTO_STOP, EventLevel.WARN, "心跳逾時，船已自動停止")

    async def on_link(self, connected: bool) -> None:
        if not connected:
            self._link_lost = True
            await self._emit(EventType.LINK_LOST, EventLevel.CRITICAL, "與船失聯")
        elif self._link_lost:
            # 啟動後第一次收到資料不算「恢復」
            self._link_lost = False
            await self._emit(EventType.LINK_RESTORED, EventLevel.INFO, "與船恢復連線")

    async def _emit(self, event: EventType, level: EventLevel, message: str) -> None:
        mission_id = self._tracker.active_mission_id
        ts = datetime.now(timezone.utc)
        # 先通知操作員，寫 DB 失敗也不影響畫面上的告警
        await self._hub.broadcast(AlertMessage(event=event, level=level, message=message))
        async with self._uow() as uow:
            await uow.events.add(
                ts=ts, type=event, level=level, message=message, mission_id=mission_id
            )
            await uow.commit()
        logger.info("告警 %s：%s", event.value, message)
