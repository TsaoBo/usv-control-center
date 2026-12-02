"""固定頻率的背景工作。"""

import asyncio
import logging
from collections.abc import Awaitable, Callable

logger = logging.getLogger(__name__)


async def run_periodic(interval_sec: float, tick: Callable[[], Awaitable[None]]) -> None:
    """單次失敗只記錄，不讓背景工作整個停掉（例如 DB 短暫斷線）。"""
    loop = asyncio.get_running_loop()
    next_at = loop.time() + interval_sec
    while True:
        await asyncio.sleep(max(0.0, next_at - loop.time()))
        try:
            await tick()
        except Exception:
            logger.exception("背景工作執行失敗")
        # 以排定時間累加，避免 tick 耗時造成頻率漂移；落後太多時不補跑
        next_at = max(next_at + interval_sec, loop.time())
