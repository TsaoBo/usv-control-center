"""船的運動學：朝航點轉向與加減速、抵達判定（5 m）、停留時間。

純 Python，不可以 import rclpy。參數預設值見 requirements.md 第 7 節。
"""

import math
from dataclasses import dataclass

MAX_SPEED_MPS = 3.0
ACCEL_MPS2 = 0.5
MAX_TURN_RATE_DPS = 20.0
ARRIVAL_RADIUS_M = 5.0
# 煞車曲線的下限：沒有下限的話，速度會趨近 0 而永遠到不了抵達半徑
APPROACH_SPEED_MPS = 0.5

_EARTH_RADIUS_M = 6_371_000.0


@dataclass
class Pose:
    lat: float
    lon: float
    heading_deg: float = 0.0  # 0 = 正北，順時針
    speed_mps: float = 0.0


def distance_bearing(lat1: float, lon1: float, lat2: float, lon2: float) -> tuple[float, float]:
    """回傳距離（公尺）與方位角（度）。任務範圍只有幾公里，用平面近似就夠準。"""
    dlon = (lon2 - lon1 + 180.0) % 360.0 - 180.0
    east = math.radians(dlon) * math.cos(math.radians((lat1 + lat2) / 2)) * _EARTH_RADIUS_M
    north = math.radians(lat2 - lat1) * _EARTH_RADIUS_M
    return math.hypot(east, north), math.degrees(math.atan2(east, north)) % 360.0


def heading_error(heading_deg: float, bearing_deg: float) -> float:
    """要轉到目標方位的最短角度，範圍 [-180, 180)。"""
    return (bearing_deg - heading_deg + 180.0) % 360.0 - 180.0


def guidance_speed(
    cruise_mps: float, distance_m: float, error_deg: float, stop_at_target: bool
) -> float:
    """前往航點時的目標速度。"""
    speed = min(cruise_mps, MAX_SPEED_MPS)

    # 轉彎半徑是 v/ω。航點落在轉彎圓內時，不減速會一直繞著它轉而到不了。
    error = min(abs(error_deg), 90.0)
    if error > 1.0:
        turn_limit = (
            math.radians(MAX_TURN_RATE_DPS) * distance_m / (2 * math.sin(math.radians(error)))
        )
        speed = min(speed, turn_limit)

    if stop_at_target:
        braking = math.sqrt(2 * ACCEL_MPS2 * max(0.0, distance_m - ARRIVAL_RADIUS_M))
        speed = min(speed, max(braking, APPROACH_SPEED_MPS))
    return speed


def step(pose: Pose, target_speed_mps: float, target_heading_deg: float | None, dt: float) -> None:
    """依加速度與轉向速度的限制更新位置。target_heading_deg 為 None 表示保持航向。"""
    if target_heading_deg is not None:
        max_turn = MAX_TURN_RATE_DPS * dt
        turn = max(-max_turn, min(max_turn, heading_error(pose.heading_deg, target_heading_deg)))
        pose.heading_deg = (pose.heading_deg + turn) % 360.0

    max_change = ACCEL_MPS2 * dt
    change = max(-max_change, min(max_change, target_speed_mps - pose.speed_mps))
    pose.speed_mps = max(0.0, min(MAX_SPEED_MPS, pose.speed_mps + change))

    travelled = pose.speed_mps * dt
    north = travelled * math.cos(math.radians(pose.heading_deg))
    east = travelled * math.sin(math.radians(pose.heading_deg))
    pose.lon += math.degrees(east / (_EARTH_RADIUS_M * math.cos(math.radians(pose.lat))))
    pose.lat += math.degrees(north / _EARTH_RADIUS_M)


class HoldTimer:
    """航點停留。抵達後船停穩才開始計時；暫停期間不呼叫 update，剩餘時間因此保留。"""

    def __init__(self) -> None:
        self.arrived = False
        self._elapsed = 0.0

    def reset(self) -> None:
        self.arrived = False
        self._elapsed = 0.0

    def update(self, hold_sec: float, speed_mps: float, dt: float) -> bool:
        """抵達航點後呼叫，回傳停留是否完成。"""
        self.arrived = True
        if hold_sec <= 0:
            return True
        if speed_mps <= 0:
            self._elapsed += dt
        # 容許浮點累加誤差，避免多等一個 tick
        return self._elapsed >= hold_sec - 1e-6
