"""/ws?token=<JWT>（FR-02、12）。只做伺服器推送，指令一律走 REST。"""

import asyncio
from datetime import datetime, timezone

from fastapi import WebSocket, status

from app.services.errors import UnauthorizedError


async def websocket_endpoint(ws: WebSocket) -> None:
    state = ws.app.state
    try:
        claims = state.auth_service.verify_token(ws.query_params.get("token", ""))
    except UnauthorizedError:
        # 先 accept 再關閉，瀏覽器才拿得到 1008，用來判斷要導回登入頁
        await ws.accept()
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await state.hub.connect(ws, state.vessel.snapshot_messages)
    try:
        # token 到期時主動斷線，不讓已過期的登入繼續收資料
        remaining = (claims.expires_at - datetime.now(timezone.utc)).total_seconds()
        await asyncio.wait_for(_consume(ws), max(remaining, 0))
    except asyncio.TimeoutError:
        state.hub.disconnect(ws)
        await ws.close(code=status.WS_1008_POLICY_VIOLATION)
    finally:
        state.hub.disconnect(ws)


async def _consume(ws: WebSocket) -> None:
    # 用戶端只會送 {"type":"ping"} 保活，不需要回覆；持續讀取是為了偵測斷線
    while True:
        if (await ws.receive())["type"] == "websocket.disconnect":
            return
