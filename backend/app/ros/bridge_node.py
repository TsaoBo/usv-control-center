"""ROS 2 Bridge 實作（architecture.md 第 4、6 節）。

★ 整個後端只有 app/ros/ 可以 import rclpy（CLAUDE.md 規則 2）。
rclpy 在模組內延遲 import，讓沒有 ROS 的環境也能 import app.main（BRIDGE_MODE=fake）。

執行緒分工：
- rclpy executor 在背景執行緒 spin；訂閱 callback 只做格式轉換，再用 call_soon_threadsafe
  放進 asyncio 佇列（CLAUDE.md 規則 3）。
- listener 由事件迴圈上的消費工作依序 await，狀態改變的先後順序因此不會亂掉。
- service 呼叫彼此獨立、不排隊，E-Stop 不會被其他指令卡住（NFR-04）。
"""

import asyncio
import concurrent.futures
import logging
import threading
from collections.abc import Awaitable, Callable, Coroutine
from datetime import datetime, timezone
from functools import partial
from typing import Any, TypeVar

from app.config import get_settings
from app.ros.protocol import (
    BridgeCommandResult,
    BridgeMissionResult,
    StatusListener,
    TelemetryListener,
    WaypointData,
)
from app.schemas.enums import CommandType, VesselState
from app.schemas.ws import StatusMessage, TelemetryMessage

logger = logging.getLogger(__name__)

# 遙測只在乎最新資料；listener 太慢時丟掉舊的，不讓延遲累積（NFR-01）
TELEMETRY_BACKLOG = 5
SERVICE_POLL_SEC = 0.02

# 順序與 Status.msg 的常數值（0–3）一致
_STATES = (VesselState.IDLE, VesselState.RUNNING, VesselState.PAUSED, VesselState.ESTOP_LOCKED)

T = TypeVar("T")


def _state_from_ros(value: int) -> VesselState | None:
    return _STATES[value] if 0 <= value < len(_STATES) else None


def _copy_result(target: concurrent.futures.Future, source: Any) -> None:
    # 呼叫端逾時後 target 已被取消，這時晚到的回覆直接忽略
    if not target.set_running_or_notify_cancel():
        return
    if source.exception() is not None:
        target.set_exception(source.exception())
    else:
        target.set_result(source.result())


def _put_latest(queue: asyncio.Queue, item: object) -> None:
    if queue.full():
        queue.get_nowait()
    queue.put_nowait(item)


class RosBridge:
    def __init__(self, heartbeat_hz: float | None = None) -> None:
        self._heartbeat_hz = heartbeat_hz or get_settings().heartbeat_hz
        self._on_telemetry: TelemetryListener | None = None
        self._on_status: StatusListener | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._context: Any = None
        self._node: Any = None
        self._executor: Any = None
        self._thread: threading.Thread | None = None
        self._tasks: list[asyncio.Task] = []
        self._telemetry_queue: asyncio.Queue[TelemetryMessage]
        self._status_queue: asyncio.Queue[StatusMessage]
        self._command_client: Any = None
        self._mission_client: Any = None

    async def start(self) -> None:
        import rclpy
        from rclpy.callback_groups import ReentrantCallbackGroup
        from rclpy.context import Context
        from rclpy.executors import MultiThreadedExecutor
        from rclpy.signals import SignalHandlerOptions
        from std_msgs.msg import Header
        from usv_interfaces.msg import Status, Telemetry
        from usv_interfaces.srv import Command, SetMission
        from usv_simulator import qos

        self._loop = asyncio.get_running_loop()
        self._telemetry_queue = asyncio.Queue(maxsize=TELEMETRY_BACKLOG)
        self._status_queue = asyncio.Queue()

        self._context = Context()
        # SIGINT／SIGTERM 要留給 uvicorn 處理
        rclpy.init(context=self._context, signal_handler_options=SignalHandlerOptions.NO)
        self._node = rclpy.create_node("usv_bridge", context=self._context)

        self._node.create_subscription(
            Telemetry, qos.TOPIC_TELEMETRY, self._handle_telemetry, qos.TELEMETRY_QOS
        )
        self._node.create_subscription(
            Status, qos.TOPIC_STATUS, self._handle_status, qos.STATUS_QOS
        )
        heartbeat_pub = self._node.create_publisher(Header, qos.TOPIC_HEARTBEAT, qos.HEARTBEAT_QOS)
        client_group = ReentrantCallbackGroup()
        self._command_client = self._node.create_client(
            Command, qos.SERVICE_COMMAND, callback_group=client_group
        )
        self._mission_client = self._node.create_client(
            SetMission, qos.SERVICE_SET_MISSION, callback_group=client_group
        )

        self._executor = MultiThreadedExecutor(num_threads=2, context=self._context)
        self._executor.add_node(self._node)
        self._thread = threading.Thread(target=self._executor.spin, name="ros-spin", daemon=True)
        self._thread.start()

        def beat() -> None:
            heartbeat_pub.publish(
                Header(stamp=self._node.get_clock().now().to_msg(), frame_id="usv_backend")
            )

        # 心跳刻意由事件迴圈發送：後端卡死、無法下指令時，船端也要能判定失聯（FR-42）
        self._tasks = [
            self._spawn(self._heartbeat_loop(beat)),
            self._spawn(self._consume(self._telemetry_queue, lambda: self._on_telemetry)),
            self._spawn(self._consume(self._status_queue, lambda: self._on_status)),
        ]
        logger.info("RosBridge 已啟動")

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks = []
        if self._node is None:
            return
        await asyncio.to_thread(self._shutdown_ros)
        logger.info("RosBridge 已停止")

    def set_listeners(self, on_telemetry: TelemetryListener, on_status: StatusListener) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    async def send_command(self, command: CommandType, timeout_sec: float) -> BridgeCommandResult:
        self._ensure_started()
        from usv_interfaces.srv import Command

        request = Command.Request(command=getattr(Command.Request, command.name))
        response = await self._call(self._command_client, request, timeout_sec)
        return BridgeCommandResult(
            response.accepted, response.message, _state_from_ros(response.state)
        )

    async def set_mission(
        self, mission_id: int, is_loop: bool, waypoints: list[WaypointData], timeout_sec: float
    ) -> BridgeMissionResult:
        self._ensure_started()
        from usv_interfaces.msg import Waypoint
        from usv_interfaces.srv import SetMission

        request = SetMission.Request(
            mission_id=mission_id,
            is_loop=is_loop,
            waypoints=[
                Waypoint(
                    latitude=float(w.lat),
                    longitude=float(w.lon),
                    speed_mps=float(w.speed_mps),
                    hold_sec=float(w.hold_sec),
                )
                for w in waypoints
            ],
        )
        response = await self._call(self._mission_client, request, timeout_sec)
        return BridgeMissionResult(response.accepted, response.message)

    def _ensure_started(self) -> None:
        if self._node is None:
            raise RuntimeError("RosBridge 尚未啟動")

    async def _call(self, client: Any, request: Any, timeout_sec: float) -> Any:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_sec
        timeout_message = f"{client.srv_name} 在 {timeout_sec} 秒內沒有回應"

        # 還沒找到服務就送出的請求會直接遺失，所以先等 discovery
        while True:
            if client.service_is_ready():
                break
            if loop.time() >= deadline:
                raise TimeoutError(timeout_message)
            await asyncio.sleep(SERVICE_POLL_SEC)

        ros_future = client.call_async(request)
        # rclpy 的 Future 不能直接給 asyncio 用，轉接成 concurrent.futures.Future
        result: concurrent.futures.Future = concurrent.futures.Future()
        ros_future.add_done_callback(partial(_copy_result, result))
        try:
            return await asyncio.wait_for(
                asyncio.wrap_future(result), max(0.0, deadline - loop.time())
            )
        except asyncio.TimeoutError as error:
            # Python 3.10 的 asyncio.TimeoutError 不是內建 TimeoutError，介面要求後者
            raise TimeoutError(timeout_message) from error
        finally:
            if not ros_future.done():
                client.remove_pending_request(ros_future)

    def _handle_telemetry(self, msg: Any) -> None:
        message = TelemetryMessage(
            ts=datetime.fromtimestamp(msg.stamp.sec + msg.stamp.nanosec / 1e9, tz=timezone.utc),
            lat=msg.latitude,
            lon=msg.longitude,
            heading_deg=msg.heading_deg,
            speed_mps=msg.speed_mps,
            battery_pct=msg.battery_pct,
        )
        self._post(_put_latest, self._telemetry_queue, message)

    def _handle_status(self, msg: Any) -> None:
        state = _state_from_ros(msg.state)
        if state is None:
            logger.error("收到未知的船端狀態值：%s", msg.state)
            return
        message = StatusMessage(
            state=state,
            mission_id=msg.mission_id if msg.mission_id >= 0 else None,
            current_waypoint=msg.current_waypoint if msg.current_waypoint >= 0 else None,
            is_loop=msg.is_loop,
            reason=msg.reason,
        )
        self._post(self._status_queue.put_nowait, message)

    def _post(self, callback: Callable[..., None], *args: object) -> None:
        """從 ROS 執行緒交回事件迴圈。"""
        if self._loop is None or self._loop.is_closed():
            return
        self._loop.call_soon_threadsafe(callback, *args)

    def _spawn(self, coroutine: Coroutine[Any, Any, None]) -> asyncio.Task:
        assert self._loop is not None
        return self._loop.create_task(coroutine)

    async def _heartbeat_loop(self, beat: Callable[[], None]) -> None:
        interval = 1.0 / self._heartbeat_hz
        while True:
            try:
                beat()
            except Exception:
                logger.exception("心跳發送失敗")
            await asyncio.sleep(interval)

    async def _consume(
        self,
        queue: "asyncio.Queue[T]",
        listener: Callable[[], Callable[[T], Awaitable[None]] | None],
    ) -> None:
        while True:
            message = await queue.get()
            callback = listener()
            if callback is None:
                continue
            try:
                await callback(message)
            except Exception:
                # 單一訊息處理失敗不能讓後續資料停止推送
                logger.exception("bridge listener 處理訊息失敗")

    def _shutdown_ros(self) -> None:
        import rclpy

        self._executor.shutdown()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
        self._node.destroy_node()
        rclpy.shutdown(context=self._context)
        self._node = None
        self._executor = None
        self._thread = None
