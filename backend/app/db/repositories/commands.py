from datetime import datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Command
from app.db.repositories.timeutil import to_db
from app.schemas.enums import CommandType


class CommandRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        ts: datetime,
        user_id: int,
        mission_id: int | None,
        command: CommandType,
        accepted: bool,
        message: str,
        latency_ms: int,
    ) -> None:
        self._session.add(
            Command(
                ts=to_db(ts),
                user_id=user_id,
                mission_id=mission_id,
                command=command,
                accepted=accepted,
                message=message[:255],
                latency_ms=latency_ms,
            )
        )
        await self._session.flush()

    async def list_for_mission(self, mission_id: int) -> list[Command]:
        rows = await self._session.scalars(
            select(Command).where(Command.mission_id == mission_id).order_by(Command.ts, Command.id)
        )
        return list(rows)
