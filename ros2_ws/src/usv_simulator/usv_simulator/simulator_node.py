"""ROS 2 模擬節點：只負責把純 Python 邏輯接上 ROS。

參數：
- start_lat、start_lon：起始位置（啟動時讀取）
- battery_pct：電量，執行中也可以設定，方便測試低電量行為
  （ros2 param set /usv_simulator battery_pct 9）

使用預設的單執行緒 executor，callback 不會並行，所以 Simulation 不需要鎖。
"""

import time

import rclpy
from rcl_interfaces.msg import ParameterDescriptor, SetParametersResult
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.parameter import Parameter
from std_msgs.msg import Header
from usv_interfaces.msg import Status, Telemetry
from usv_interfaces.srv import Command, SetMission

from usv_simulator import qos
from usv_simulator.simulation import START_LAT, START_LON, Simulation
from usv_simulator.state_machine import Waypoint

TELEMETRY_PERIOD_SEC = 0.2
STATUS_PERIOD_SEC = 1.0
# 行程被暫停後恢復時，避免船一次瞬移一大段
MAX_STEP_SEC = 1.0


class SimulatorNode(Node):
    def __init__(self, **kwargs: object) -> None:
        super().__init__("usv_simulator", **kwargs)

        # dynamic_typing：讓 `ros2 param set ... battery_pct 9`（整數）也能通過
        any_number = ParameterDescriptor(dynamic_typing=True)
        self.declare_parameter("start_lat", START_LAT, any_number)
        self.declare_parameter("start_lon", START_LON, any_number)
        self.declare_parameter("battery_pct", 100.0, any_number)

        self._last_tick = time.monotonic()
        self._sim = Simulation(
            now=self._last_tick,
            lat=float(self.get_parameter("start_lat").value),
            lon=float(self.get_parameter("start_lon").value),
            battery_pct=float(self.get_parameter("battery_pct").value),
        )
        self.add_on_set_parameters_callback(self._on_set_parameters)

        self._telemetry_pub = self.create_publisher(
            Telemetry, qos.TOPIC_TELEMETRY, qos.TELEMETRY_QOS
        )
        self._status_pub = self.create_publisher(Status, qos.TOPIC_STATUS, qos.STATUS_QOS)
        self.create_subscription(Header, qos.TOPIC_HEARTBEAT, self._on_heartbeat, qos.HEARTBEAT_QOS)
        self.create_service(Command, qos.SERVICE_COMMAND, self._on_command)
        self.create_service(SetMission, qos.SERVICE_SET_MISSION, self._on_set_mission)

        self._published_status: tuple[int, int, int, bool, str] | None = None
        self.create_timer(TELEMETRY_PERIOD_SEC, self._tick)
        self.create_timer(STATUS_PERIOD_SEC, self._publish_status)
        self._publish_status()

    def _tick(self) -> None:
        now = time.monotonic()
        dt = min(now - self._last_tick, MAX_STEP_SEC)
        self._last_tick = now
        self._sim.tick(now, dt)
        self._publish_status_if_changed()
        self._publish_telemetry()

    def _publish_telemetry(self) -> None:
        pose = self._sim.pose
        self._telemetry_pub.publish(
            Telemetry(
                stamp=self.get_clock().now().to_msg(),
                latitude=pose.lat,
                longitude=pose.lon,
                heading_deg=pose.heading_deg,
                speed_mps=pose.speed_mps,
                battery_pct=self._sim.battery.pct,
            )
        )

    def _status_snapshot(self) -> tuple[int, int, int, bool, str]:
        machine = self._sim.machine
        return (
            int(machine.state),
            machine.mission_id,
            machine.current_waypoint,
            machine.is_loop,
            machine.reason,
        )

    def _publish_status(self) -> None:
        state, mission_id, current_waypoint, is_loop, reason = snapshot = self._status_snapshot()
        self._status_pub.publish(
            Status(
                stamp=self.get_clock().now().to_msg(),
                state=state,
                mission_id=mission_id,
                current_waypoint=current_waypoint,
                is_loop=is_loop,
                reason=reason,
            )
        )
        self._published_status = snapshot

    def _publish_status_if_changed(self) -> None:
        if self._status_snapshot() != self._published_status:
            self.get_logger().info(
                f"狀態 {self._sim.machine.state.name}，航點 {self._sim.machine.current_waypoint}，"
                f"原因 {self._sim.machine.reason}"
            )
            self._publish_status()

    def _on_heartbeat(self, _msg: Header) -> None:
        self._sim.heartbeat(time.monotonic())

    def _on_command(self, request: Command.Request, response: Command.Response) -> Command.Response:
        accepted, message, state = self._sim.command(request.command)
        response.accepted = accepted
        response.message = message
        response.state = int(state)
        self._publish_status_if_changed()
        return response

    def _on_set_mission(
        self, request: SetMission.Request, response: SetMission.Response
    ) -> SetMission.Response:
        waypoints = [
            Waypoint(w.latitude, w.longitude, w.speed_mps, w.hold_sec) for w in request.waypoints
        ]
        response.accepted, response.message = self._sim.set_mission(
            request.mission_id, request.is_loop, waypoints
        )
        self._publish_status_if_changed()
        return response

    def _on_set_parameters(self, parameters: list[Parameter]) -> SetParametersResult:
        for parameter in parameters:
            if parameter.name != "battery_pct":
                continue
            if parameter.type_ not in (Parameter.Type.DOUBLE, Parameter.Type.INTEGER):
                return SetParametersResult(successful=False, reason="battery_pct 必須是數字")
            try:
                self._sim.battery.set(parameter.value)
            except ValueError as error:
                return SetParametersResult(successful=False, reason=str(error))
        return SetParametersResult(successful=True)


def main() -> None:
    rclpy.init()
    node = SimulatorNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
