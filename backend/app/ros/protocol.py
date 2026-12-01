"""★ 共用契約。Bridge 抽象介面。services 只依賴這裡，不直接依賴 rclpy（CLAUDE.md 規則 2）。

這個檔案不可以 import rclpy，才能在沒有 ROS 的環境跑測試。
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Protocol

from app.schemas.enums import CommandType, VesselState
from app.schemas.ws import StatusMessage, TelemetryMessage


@dataclass(frozen=True)
class WaypointData:
    lat: float
    lon: float
    speed_mps: float
    hold_sec: float


@dataclass(frozen=True)
class BridgeCommandResult:
    accepted: bool
    message: str
    state: VesselState | None


@dataclass(frozen=True)
class BridgeMissionResult:
    accepted: bool
    message: str


# Bridge 保證在 asyncio 事件迴圈的執行緒上呼叫這些 callback
TelemetryListener = Callable[[TelemetryMessage], Awaitable[None]]
StatusListener = Callable[[StatusMessage], Awaitable[None]]


class Bridge(Protocol):
    async def start(self) -> None:
        """啟動（ROS 實作：建立 node、背景執行緒 spin、開始送心跳）。"""
        ...

    async def stop(self) -> None: ...

    def set_listeners(self, on_telemetry: TelemetryListener, on_status: StatusListener) -> None: ...

    async def send_command(self, command: CommandType, timeout_sec: float) -> BridgeCommandResult:
        """呼叫 /usv/command。逾時要丟出 TimeoutError。"""
        ...

    async def set_mission(
        self, mission_id: int, is_loop: bool, waypoints: list[WaypointData], timeout_sec: float
    ) -> BridgeMissionResult:
        """呼叫 /usv/set_mission。逾時要丟出 TimeoutError。"""
        ...
