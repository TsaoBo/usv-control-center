"""保存最新船況（遙測＋狀態＋連線），並通知 Hub 與其他服務（architecture.md 4.1、4.3）。"""

import logging
import time
from collections.abc import Awaitable, Callable

from app.schemas.common import as_utc
from app.schemas.ws import LinkMessage, ServerMessage, StatusMessage, TelemetryMessage
from app.ws.hub import Hub

logger = logging.getLogger(__name__)

TelemetrySubscriber = Callable[[TelemetryMessage], Awaitable[None]]
StatusSubscriber = Callable[[StatusMessage | None, StatusMessage], Awaitable[None]]
LinkSubscriber = Callable[[bool], Awaitable[None]]


class VesselStateService:
    def __init__(
        self, hub: Hub, link_timeout_sec: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._hub = hub
        self._link_timeout_sec = link_timeout_sec
        self._clock = clock
        self._last_received = 0.0
        self.telemetry: TelemetryMessage | None = None
        self.status: StatusMessage | None = None
        self.vessel_connected = False
        self.telemetry_subscribers: list[TelemetrySubscriber] = []
        self.status_subscribers: list[StatusSubscriber] = []
        self.link_subscribers: list[LinkSubscriber] = []

    async def update_telemetry(self, message: TelemetryMessage) -> None:
        message = message.model_copy(update={"ts": as_utc(message.ts)})
        self.telemetry = message
        self._last_received = self._clock()
        if not self.vessel_connected:
            await self._set_connected(True)
        await self._hub.broadcast(message)
        for subscriber in self.telemetry_subscribers:
            await self._notify(subscriber(message))

    async def update_status(self, message: StatusMessage) -> None:
        previous, self.status = self.status, message
        # 船端每秒重發一次狀態，瀏覽器只需要收到「改變」
        if previous != message:
            await self._hub.broadcast(message)
        for subscriber in self.status_subscribers:
            await self._notify(subscriber(previous, message))

    async def check_link(self) -> None:
        """超過門檻沒收到遙測就判定失聯（FR-41）。由背景工作定期呼叫。"""
        if self.vessel_connected and self._clock() - self._last_received > self._link_timeout_sec:
            await self._set_connected(False)

    def snapshot_messages(self) -> list[ServerMessage]:
        """新連上的瀏覽器要立刻拿到的訊息。失聯時不送舊遙測，以免被當成即時資料。"""
        messages: list[ServerMessage] = []
        if self.status is not None:
            messages.append(self.status)
        if self.telemetry is not None and self.vessel_connected:
            messages.append(self.telemetry)
        return messages

    async def _set_connected(self, connected: bool) -> None:
        self.vessel_connected = connected
        await self._hub.broadcast(LinkMessage(vessel_connected=connected))
        for subscriber in self.link_subscribers:
            await self._notify(subscriber(connected))

    async def _notify(self, awaitable: Awaitable[None]) -> None:
        # 一個訂閱者失敗（例如 DB 斷線）不能影響推播與其他訂閱者
        try:
            await awaitable
        except Exception:
            logger.exception("船況訂閱者處理失敗")
