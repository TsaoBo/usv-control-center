"""把狀態機、運動學、電池組合成一艘船，包含船端的自動停船（FR-40、FR-42）。

純 Python，不可以 import rclpy。時間由呼叫端傳入（單調時鐘，秒），測試才能快轉。
"""

from collections.abc import Sequence

from usv_simulator import kinematics
from usv_simulator.battery import Battery
from usv_simulator.state_machine import (
    REASON_HEARTBEAT_TIMEOUT,
    REASON_LOW_BATTERY,
    Command,
    State,
    StateMachine,
    Waypoint,
)

# requirements.md 第 7 節
START_LAT = 25.16
START_LON = 121.78
LOW_BATTERY_STOP_PCT = 10.0
HEARTBEAT_TIMEOUT_SEC = 5.0


class Simulation:
    def __init__(
        self,
        now: float,
        lat: float = START_LAT,
        lon: float = START_LON,
        battery_pct: float = 100.0,
    ) -> None:
        self.machine = StateMachine()
        self.pose = kinematics.Pose(lat, lon)
        self.battery = Battery(battery_pct)
        self._hold = kinematics.HoldTimer()
        # 啟動後一直收不到心跳也要視為失聯，所以從啟動時間起算
        self._last_heartbeat = now

    def heartbeat(self, now: float) -> None:
        self._last_heartbeat = now

    def command(self, command: int) -> tuple[bool, str, State]:
        accepted, message, state = self.machine.handle(command)
        if accepted:
            if command == Command.ESTOP:
                # 推力立即歸零，不走減速曲線（FR-33）
                self.pose.speed_mps = 0.0
            elif command == Command.START:
                self._hold.reset()
        return accepted, message, state

    def set_mission(
        self, mission_id: int, is_loop: bool, waypoints: Sequence[Waypoint]
    ) -> tuple[bool, str]:
        return self.machine.load_mission(mission_id, is_loop, waypoints)

    def tick(self, now: float, dt: float) -> None:
        self._check_safety(now)
        target_speed, target_heading = self._guidance(dt)
        kinematics.step(self.pose, target_speed, target_heading, dt)
        self.battery.drain(self.pose.speed_mps, dt)

    def _check_safety(self, now: float) -> None:
        # 只會停船，不會自動續航：恢復後要由操作員按 RESUME
        if self.battery.pct < LOW_BATTERY_STOP_PCT:
            self.machine.auto_stop(REASON_LOW_BATTERY)
        if now - self._last_heartbeat > HEARTBEAT_TIMEOUT_SEC:
            self.machine.auto_stop(REASON_HEARTBEAT_TIMEOUT)

    def _guidance(self, dt: float) -> tuple[float, float | None]:
        """回傳（目標速度, 目標航向）。非航行狀態一律減速到 0。"""
        target = self.machine.target
        if self.machine.state is not State.RUNNING or target is None:
            return 0.0, None

        distance, bearing = self._range_to(target)
        if self._hold.arrived or distance <= kinematics.ARRIVAL_RADIUS_M:
            if not self._hold.update(target.hold_sec, self.pose.speed_mps, dt):
                return 0.0, None
            self._hold.reset()
            self.machine.advance_waypoint()
            target = self.machine.target
            if target is None:
                return 0.0, None
            distance, bearing = self._range_to(target)

        speed = kinematics.guidance_speed(
            target.speed_mps,
            distance,
            kinematics.heading_error(self.pose.heading_deg, bearing),
            stop_at_target=target.hold_sec > 0,
        )
        return speed, bearing

    def _range_to(self, target: Waypoint) -> tuple[float, float]:
        return kinematics.distance_bearing(self.pose.lat, self.pose.lon, target.lat, target.lon)
