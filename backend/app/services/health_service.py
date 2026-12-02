"""健康檢查：資料庫是否可用。"""

import asyncio
import logging

from app.db.repositories.uow import UowFactory

logger = logging.getLogger(__name__)

_DB_TIMEOUT_SEC = 1.0


class HealthService:
    def __init__(self, uow_factory: UowFactory) -> None:
        self._uow = uow_factory

    async def database_ok(self) -> bool:
        try:
            await asyncio.wait_for(self._ping(), _DB_TIMEOUT_SEC)
        except Exception as exc:
            logger.warning("資料庫健康檢查失敗：%r", exc)
            return False
        return True

    async def _ping(self) -> None:
        async with self._uow() as uow:
            await uow.ping()
