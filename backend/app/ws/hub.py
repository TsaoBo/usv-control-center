"""WebSocket 連線管理與廣播（architecture.md 4.1、8.2）。

TODO（backend 負責人）：
- /ws?token= 驗證 JWT，失敗以 1008 關閉
- 新連線時先送一次最新 status 與 telemetry
- broadcast()：送給所有連線，送失敗的連線要移除，不可以讓單一慢連線卡住其他人
- 處理用戶端 {"type":"ping"}
"""

from fastapi import WebSocket

from app.schemas.ws import ServerMessage


class Hub:
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        raise NotImplementedError

    def disconnect(self, ws: WebSocket) -> None:
        self._clients.discard(ws)

    async def broadcast(self, message: ServerMessage) -> None:
        raise NotImplementedError
