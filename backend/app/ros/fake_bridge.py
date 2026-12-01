"""不需要 ROS 的 Bridge 實作，給 pytest 與 BRIDGE_MODE=fake 使用。

測試可以設定 next_command_result／raise_timeout，並用 emit_* 模擬船端推送資料。
"""

from app.ros.protocol import (
    BridgeCommandResult,
    BridgeMissionResult,
    StatusListener,
    TelemetryListener,
    WaypointData,
)
from app.schemas.enums import CommandType, VesselState
from app.schemas.ws import StatusMessage, TelemetryMessage


class FakeBridge:
    def __init__(self) -> None:
        self.started = False
        self.sent_commands: list[CommandType] = []
        self.sent_missions: list[tuple[int, bool, list[WaypointData]]] = []
        self.next_command_result = BridgeCommandResult(True, "ok", VesselState.IDLE)
        self.next_mission_result = BridgeMissionResult(True, "ok")
        self.raise_timeout = False
        self._on_telemetry: TelemetryListener | None = None
        self._on_status: StatusListener | None = None

    async def start(self) -> None:
        self.started = True

    async def stop(self) -> None:
        self.started = False

    def set_listeners(self, on_telemetry: TelemetryListener, on_status: StatusListener) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    async def send_command(self, command: CommandType, timeout_sec: float) -> BridgeCommandResult:
        self.sent_commands.append(command)
        if self.raise_timeout:
            raise TimeoutError(f"fake timeout after {timeout_sec}s")
        return self.next_command_result

    async def set_mission(
        self, mission_id: int, is_loop: bool, waypoints: list[WaypointData], timeout_sec: float
    ) -> BridgeMissionResult:
        self.sent_missions.append((mission_id, is_loop, waypoints))
        if self.raise_timeout:
            raise TimeoutError(f"fake timeout after {timeout_sec}s")
        return self.next_mission_result

    async def emit_telemetry(self, msg: TelemetryMessage) -> None:
        if self._on_telemetry is not None:
            await self._on_telemetry(msg)

    async def emit_status(self, msg: StatusMessage) -> None:
        if self._on_status is not None:
            await self._on_status(msg)
