"""WebSocket：驗證、推送、連線管理（FR-02、12、14）。

直接以 ASGI 介面驅動，讓 app 與測試資料庫留在同一個事件迴圈。
"""

import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import FastAPI

from app.config import Settings
from app.ros.fake_bridge import FakeBridge
from app.schemas.enums import VesselState
from app.ws import hub as hub_module
from app.ws.hub import Hub
from app.ws.log_filter import RedactTokenFilter
from tests.helpers import status, telemetry


class WsClient:
    def __init__(self, app: FastAPI, token: str) -> None:
        self._incoming: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._outgoing: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        scope = {
            "type": "websocket",
            "path": "/ws",
            "raw_path": b"/ws",
            "root_path": "",
            "scheme": "ws",
            "query_string": f"token={token}".encode(),
            "headers": [],
            "subprotocols": [],
        }
        self._incoming.put_nowait({"type": "websocket.connect"})
        self._task = asyncio.create_task(app(scope, self._incoming.get, self._outgoing.put))

    async def event(self, timeout: float = 2.0) -> dict[str, Any]:
        return await asyncio.wait_for(self._outgoing.get(), timeout)

    async def message(self) -> dict[str, Any]:
        event = await self.event()
        assert event["type"] == "websocket.send", event
        return json.loads(event["text"])

    def send_text(self, text: str) -> None:
        self._incoming.put_nowait({"type": "websocket.receive", "text": text})

    async def close(self) -> None:
        self._incoming.put_nowait({"type": "websocket.disconnect", "code": 1000})
        await asyncio.wait_for(self._task, 2)


def valid_token(app: FastAPI) -> str:
    return app.state.auth_service.issue_token(1, "admin")[0]


async def test_ws_without_valid_token_is_closed_with_1008(app: FastAPI) -> None:
    for token in ("", "garbage"):
        ws = WsClient(app, token)

        assert (await ws.event())["type"] == "websocket.accept"
        closed = await ws.event()

        assert closed["type"] == "websocket.close"
        assert closed["code"] == 1008
        assert app.state.hub.client_count == 0


async def test_ws_pushes_snapshot_then_updates(app: FastAPI, fake_bridge: FakeBridge) -> None:
    await fake_bridge.emit_telemetry(telemetry())
    await fake_bridge.emit_status(status())

    ws = WsClient(app, valid_token(app))
    assert (await ws.event())["type"] == "websocket.accept"
    assert (await ws.message())["type"] == "status"
    first = await ws.message()
    assert first["type"] == "telemetry"
    assert first["ts"].endswith("Z")

    ws.send_text('{"type":"ping"}')
    await fake_bridge.emit_telemetry(telemetry(battery=80))
    assert (await ws.message())["battery_pct"] == 80

    # 狀態沒有改變就不重送，改變時才推送
    await fake_bridge.emit_status(status())
    await fake_bridge.emit_status(status(VesselState.ESTOP_LOCKED))
    assert (await ws.message())["state"] == "ESTOP_LOCKED"

    await ws.close()
    assert app.state.hub.client_count == 0


async def test_ws_reports_link_changes_and_alerts(app: FastAPI, fake_bridge: FakeBridge) -> None:
    ws = WsClient(app, valid_token(app))
    await ws.event()

    await fake_bridge.emit_telemetry(telemetry())
    assert await ws.message() == {"type": "link", "vessel_connected": True}
    assert (await ws.message())["type"] == "telemetry"

    await fake_bridge.emit_telemetry(telemetry(battery=15))
    assert (await ws.message())["type"] == "telemetry"
    assert await ws.message() == {
        "type": "alert",
        "event": "LOW_BATTERY",
        "level": "WARN",
        "message": "電量低於 20%",
    }
    await ws.close()


async def test_ws_is_closed_when_token_expires(app: FastAPI, settings: Settings) -> None:
    token = jwt.encode(
        {"sub": "1", "exp": datetime.now(timezone.utc) + timedelta(seconds=2)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    ws = WsClient(app, token)
    await ws.event()

    closed = await ws.event(timeout=4)

    assert closed["type"] == "websocket.close"
    assert closed["code"] == 1008


class StubSocket:
    def __init__(self, stuck: bool = False) -> None:
        self.stuck = stuck
        self.sent: list[str] = []
        self.close_code: int | None = None

    async def accept(self) -> None:
        pass

    async def send_text(self, text: str) -> None:
        if self.stuck:
            await asyncio.Event().wait()
        self.sent.append(text)

    async def close(self, code: int = 1000) -> None:
        self.close_code = code


async def test_slow_client_does_not_block_others_and_is_dropped() -> None:
    hub = Hub()
    slow, fast = StubSocket(stuck=True), StubSocket()
    await hub.connect(slow)  # type: ignore[arg-type]
    await hub.connect(fast)  # type: ignore[arg-type]

    total = hub_module.QUEUE_SIZE + 5
    for _ in range(total):
        await asyncio.wait_for(hub.broadcast(telemetry()), 0.5)
        await asyncio.sleep(0)
    await asyncio.sleep(0.01)

    assert len(fast.sent) == total
    assert hub.client_count == 1
    assert slow.close_code == 1013
    await hub.close_all()


def test_token_is_redacted_from_uvicorn_logs() -> None:
    record = logging.LogRecord(
        "uvicorn.error",
        logging.INFO,
        "",
        0,
        '%s - "WebSocket %s" [accepted]',
        ("127.0.0.1", "/ws?token=abc.def.ghi"),
        None,
    )

    RedactTokenFilter().filter(record)

    assert "abc.def.ghi" not in record.getMessage()
    assert "token=***" in record.getMessage()
