"""ROS 2 Bridge 實作（architecture.md 第 4、6 節）。

★ 整個後端只有 app/ros/ 可以 import rclpy（CLAUDE.md 規則 2）。
rclpy 在模組內延遲 import，讓沒有 ROS 的環境也能 import app.main（BRIDGE_MODE=fake）。

TODO（ros-bridge 負責人）：
- start()：rclpy.init、建立 node、MultiThreadedExecutor 在背景執行緒 spin
- 訂閱 /usv/telemetry、/usv/status，QoS 從 usv_simulator.qos 匯入（規則 9）
- callback 中用 loop.call_soon_threadsafe／run_coroutine_threadsafe 把資料交回 asyncio（規則 3）
- 以 heartbeat_hz 發布 /usv/heartbeat
- send_command／set_mission：呼叫 service，用 asyncio.wrap_future 等待結果，逾時丟 TimeoutError
- stop()：停止 executor、destroy node、rclpy.shutdown
"""

import logging

from app.ros.protocol import (
    BridgeCommandResult,
    BridgeMissionResult,
    StatusListener,
    TelemetryListener,
    WaypointData,
)
from app.schemas.enums import CommandType

logger = logging.getLogger(__name__)


class RosBridge:
    def __init__(self) -> None:
        self._on_telemetry: TelemetryListener | None = None
        self._on_status: StatusListener | None = None

    async def start(self) -> None:
        # 骨架階段先不中斷啟動，讓 docker compose up 可以跑起來
        logger.warning("RosBridge 尚未實作，目前不會與船端通訊")

    async def stop(self) -> None:
        return None

    def set_listeners(self, on_telemetry: TelemetryListener, on_status: StatusListener) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    async def send_command(self, command: CommandType, timeout_sec: float) -> BridgeCommandResult:
        raise NotImplementedError

    async def set_mission(
        self, mission_id: int, is_loop: bool, waypoints: list[WaypointData], timeout_sec: float
    ) -> BridgeMissionResult:
        raise NotImplementedError
