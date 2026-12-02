"""背景工作：每 1 秒把最新船況寫入 telemetry 表（NFR-03）。"""

from datetime import datetime

from app.db.repositories.uow import UowFactory
from app.services.mission_tracker import MissionTracker
from app.services.vessel_state import VesselStateService


class TelemetryRecorder:
    def __init__(
        self, uow_factory: UowFactory, vessel: VesselStateService, tracker: MissionTracker
    ) -> None:
        self._uow = uow_factory
        self._vessel = vessel
        self._tracker = tracker
        self._last_ts: datetime | None = None

    async def record_once(self) -> None:
        telemetry, status = self._vessel.telemetry, self._vessel.status
        if telemetry is None or status is None or not self._vessel.vessel_connected:
            return
        # 沒有新資料就不重複寫同一筆
        if telemetry.ts == self._last_ts:
            return
        async with self._uow() as uow:
            await uow.telemetry.add(
                ts=telemetry.ts,
                mission_id=self._tracker.active_mission_id,
                lat=telemetry.lat,
                lon=telemetry.lon,
                heading_deg=telemetry.heading_deg,
                speed_mps=telemetry.speed_mps,
                battery_pct=telemetry.battery_pct,
                state=status.state,
            )
            await uow.commit()
        self._last_ts = telemetry.ts
