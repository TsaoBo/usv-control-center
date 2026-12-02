from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Telemetry
from app.db.repositories.timeutil import to_db
from app.schemas.enums import VesselState


class TelemetryRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        ts: datetime,
        mission_id: int | None,
        lat: float,
        lon: float,
        heading_deg: float,
        speed_mps: float,
        battery_pct: float,
        state: VesselState,
    ) -> None:
        self._session.add(
            Telemetry(
                ts=to_db(ts),
                mission_id=mission_id,
                lat=Decimal(f"{lat:.7f}"),
                lon=Decimal(f"{lon:.7f}"),
                heading_deg=heading_deg,
                speed_mps=speed_mps,
                battery_pct=battery_pct,
                state=state,
            )
        )
        await self._session.flush()

    async def list_ids(
        self, mission_id: int | None, start: datetime | None, end: datetime | None
    ) -> list[int]:
        """依時間排序的主鍵。只讀索引欄位，降採樣時不必把整段資料列搬出來。"""
        conditions: list[ColumnElement[bool]] = []
        if mission_id is not None:
            conditions.append(Telemetry.mission_id == mission_id)
        if start is not None:
            conditions.append(Telemetry.ts >= to_db(start))
        if end is not None:
            conditions.append(Telemetry.ts <= to_db(end))
        rows = await self._session.scalars(
            select(Telemetry.id).where(*conditions).order_by(Telemetry.ts, Telemetry.id)
        )
        return list(rows)

    async def list_by_ids(self, ids: Sequence[int]) -> list[Telemetry]:
        if not ids:
            return []
        rows = await self._session.scalars(
            select(Telemetry).where(Telemetry.id.in_(ids)).order_by(Telemetry.ts, Telemetry.id)
        )
        return list(rows)
