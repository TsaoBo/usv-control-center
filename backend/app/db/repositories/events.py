from datetime import datetime

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Event
from app.db.repositories.timeutil import to_db
from app.schemas.enums import EventLevel, EventType


class EventRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        ts: datetime,
        type: EventType,
        level: EventLevel,
        message: str,
        mission_id: int | None,
    ) -> None:
        self._session.add(
            Event(
                ts=to_db(ts),
                type=type,
                level=level,
                message=message[:255],
                mission_id=mission_id,
            )
        )
        await self._session.flush()

    async def list_latest(
        self,
        mission_id: int | None,
        start: datetime | None,
        end: datetime | None,
        limit: int,
    ) -> list[Event]:
        """取最新的 limit 筆，回傳時依時間由舊到新排列。"""
        conditions: list[ColumnElement[bool]] = []
        if mission_id is not None:
            conditions.append(Event.mission_id == mission_id)
        if start is not None:
            conditions.append(Event.ts >= to_db(start))
        if end is not None:
            conditions.append(Event.ts <= to_db(end))
        rows = await self._session.scalars(
            select(Event).where(*conditions).order_by(Event.ts.desc(), Event.id.desc()).limit(limit)
        )
        return list(rows)[::-1]
