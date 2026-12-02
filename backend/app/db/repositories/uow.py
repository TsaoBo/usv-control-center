"""Unit of Work：讓 services 控制交易範圍，但不直接接觸 AsyncSession。"""

from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from types import TracebackType

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.repositories.commands import CommandRepository
from app.db.repositories.events import EventRepository
from app.db.repositories.missions import MissionRepository
from app.db.repositories.telemetry import TelemetryRepository
from app.db.repositories.users import UserRepository

__all__ = ["IntegrityError", "SessionFactory", "UnitOfWork", "UowFactory"]

SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]


class UnitOfWork:
    """沒有呼叫 commit() 就離開時，變更會被丟棄。"""

    def __init__(self, session_factory: SessionFactory) -> None:
        self._context = session_factory()

    async def __aenter__(self) -> "UnitOfWork":
        self._session = await self._context.__aenter__()
        self.users = UserRepository(self._session)
        self.missions = MissionRepository(self._session)
        self.telemetry = TelemetryRepository(self._session)
        self.commands = CommandRepository(self._session)
        self.events = EventRepository(self._session)
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        await self._context.__aexit__(exc_type, exc, traceback)

    async def commit(self) -> None:
        await self._session.commit()

    async def ping(self) -> None:
        await self._session.execute(text("SELECT 1"))


UowFactory = Callable[[], UnitOfWork]
