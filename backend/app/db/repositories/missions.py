from collections.abc import Sequence
from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.models import Mission, MissionWaypoint
from app.db.repositories.timeutil import to_db
from app.ros.protocol import WaypointData
from app.schemas.enums import MissionStatus

ACTIVE_STATUSES = (MissionStatus.RUNNING, MissionStatus.PAUSED)


def _waypoint_rows(waypoints: Sequence[WaypointData]) -> list[MissionWaypoint]:
    return [
        MissionWaypoint(
            seq=seq,
            lat=Decimal(f"{w.lat:.7f}"),
            lon=Decimal(f"{w.lon:.7f}"),
            speed_mps=w.speed_mps,
            hold_sec=w.hold_sec,
        )
        for seq, w in enumerate(waypoints)
    ]


class MissionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, mission_id: int) -> Mission | None:
        return await self._session.scalar(
            select(Mission)
            .where(Mission.id == mission_id)
            .options(selectinload(Mission.waypoints))
            .execution_options(populate_existing=True)
        )

    async def list_page(
        self, statuses: Sequence[MissionStatus] | None, limit: int, offset: int
    ) -> tuple[list[Mission], int]:
        conditions = [Mission.status.in_(statuses)] if statuses else []
        total = await self._session.scalar(
            select(func.count()).select_from(Mission).where(*conditions)
        )
        query = select(Mission).where(*conditions).order_by(Mission.id.desc())
        rows = await self._session.scalars(query.limit(limit).offset(offset))
        return list(rows), total or 0

    async def list_active(self) -> list[Mission]:
        rows = await self._session.scalars(
            select(Mission).where(Mission.status.in_(ACTIVE_STATUSES))
        )
        return list(rows)

    async def add(
        self,
        name: str,
        is_loop: bool,
        waypoints: Sequence[WaypointData],
        created_by: int,
        cloned_from: int | None = None,
    ) -> int:
        mission = Mission(
            name=name,
            is_loop=is_loop,
            status=MissionStatus.DRAFT,
            created_by=created_by,
            cloned_from=cloned_from,
            waypoints=_waypoint_rows(waypoints),
        )
        self._session.add(mission)
        await self._session.flush()
        return mission.id

    async def replace(
        self, mission: Mission, name: str, is_loop: bool, waypoints: Sequence[WaypointData]
    ) -> None:
        mission.name = name
        mission.is_loop = is_loop
        mission.waypoints.clear()
        # 先刪掉舊航點，否則新資料會撞到 UNIQUE(mission_id, seq)
        await self._session.flush()
        mission.waypoints.extend(_waypoint_rows(waypoints))
        await self._session.flush()

    async def delete(self, mission: Mission) -> None:
        # 複製出來的任務保留下來，只解除對來源的參照
        await self._session.execute(
            update(Mission).where(Mission.cloned_from == mission.id).values(cloned_from=None)
        )
        await self._session.delete(mission)
        await self._session.flush()

    async def set_status(
        self,
        mission: Mission,
        status: MissionStatus,
        *,
        started_at: datetime | None = None,
        ended_at: datetime | None = None,
    ) -> None:
        mission.status = status
        # 開始時間只記第一次，暫停後續航不覆蓋
        if started_at is not None and mission.started_at is None:
            mission.started_at = to_db(started_at)
        if ended_at is not None:
            mission.ended_at = to_db(ended_at)
        await self._session.flush()
