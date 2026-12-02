"""WebSocket 連線管理與廣播（architecture.md 4.1、8.2、FR-12）。

每個連線各有佇列與傳送工作，broadcast() 只負責放進佇列，慢的連線不會拖累其他人。
"""

import asyncio
import logging
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from fastapi import WebSocket

from app.schemas.ws import ServerMessage

logger = logging.getLogger(__name__)

# 5Hz 遙測約可緩衝 20 秒；塞滿代表對方已經跟不上，斷線讓它重連拿最新狀態
QUEUE_SIZE = 100
SEND_TIMEOUT_SEC = 5.0


@dataclass
class _Client:
    queue: asyncio.Queue[str]
    sender: asyncio.Task[None] | None = None


class Hub:
    def __init__(self) -> None:
        self._clients: dict[WebSocket, _Client] = {}
        self._closing: set[asyncio.Task[None]] = set()

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(
        self,
        ws: WebSocket,
        snapshot: Callable[[], Iterable[ServerMessage]] = lambda: (),
    ) -> None:
        await ws.accept()
        client = _Client(asyncio.Queue(maxsize=QUEUE_SIZE))
        # 取快照與註冊之間沒有 await，初始訊息一定排在之後的廣播前面
        for message in snapshot():
            client.queue.put_nowait(message.model_dump_json())
        self._clients[ws] = client
        client.sender = asyncio.create_task(self._send_loop(ws, client.queue))

    def disconnect(self, ws: WebSocket) -> None:
        client = self._clients.pop(ws, None)
        if client is not None and client.sender is not None:
            if client.sender is not asyncio.current_task():
                client.sender.cancel()

    async def broadcast(self, message: ServerMessage) -> None:
        text = message.model_dump_json()
        for ws, client in list(self._clients.items()):
            try:
                client.queue.put_nowait(text)
            except asyncio.QueueFull:
                logger.warning("WebSocket 用戶端跟不上，中斷連線")
                self._drop(ws)

    async def close_all(self) -> None:
        for ws in list(self._clients):
            self._drop(ws, code=1001)
        await asyncio.gather(*self._closing, return_exceptions=True)

    def _drop(self, ws: WebSocket, code: int = 1013) -> None:
        self.disconnect(ws)
        task = asyncio.create_task(self._close(ws, code))
        self._closing.add(task)
        task.add_done_callback(self._closing.discard)

    async def _close(self, ws: WebSocket, code: int) -> None:
        try:
            await asyncio.wait_for(ws.close(code=code), SEND_TIMEOUT_SEC)
        except Exception as exc:
            logger.debug("關閉 WebSocket 失敗：%r", exc)

    async def _send_loop(self, ws: WebSocket, queue: asyncio.Queue[str]) -> None:
        try:
            while True:
                text = await queue.get()
                await asyncio.wait_for(ws.send_text(text), SEND_TIMEOUT_SEC)
        except Exception as exc:
            logger.info("WebSocket 傳送失敗，移除連線：%r", exc)
            self._drop(ws)
