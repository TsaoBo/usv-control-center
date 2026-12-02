"""船的狀態機：★ 全系統的真實來源（architecture.md 第 5 節、CLAUDE.md 規則 5）。

純 Python，不可以 import rclpy，才能直接用 pytest 測試。

數值與 usv_interfaces 的 Status.msg、Command.srv 相同。
"""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import IntEnum


class State(IntEnum):
    IDLE = 0
    RUNNING = 1
    PAUSED = 2
    ESTOP_LOCKED = 3


class Command(IntEnum):
    START = 1
    STOP = 2
    RESUME = 3
    ESTOP = 4
    RESET_ESTOP = 5


# architecture.md 第 5 節「可接受的指令」
ALLOWED_COMMANDS: dict[State, frozenset[Command]] = {
    State.IDLE: frozenset({Command.START, Command.ESTOP}),
    State.RUNNING: frozenset({Command.STOP, Command.ESTOP}),
    State.PAUSED: frozenset({Command.RESUME, Command.ESTOP}),
    State.ESTOP_LOCKED: frozenset({Command.RESET_ESTOP, Command.ESTOP}),
}

_NEXT_STATE: dict[Command, State] = {
    Command.START: State.RUNNING,
    Command.STOP: State.PAUSED,
    Command.RESUME: State.RUNNING,
    Command.ESTOP: State.ESTOP_LOCKED,
    Command.RESET_ESTOP: State.IDLE,
}

_STATE_LABELS: dict[State, str] = {
    State.IDLE: "待命中",
    State.RUNNING: "航行中",
    State.PAUSED: "暫停中",
    State.ESTOP_LOCKED: "鎖定中",
}

_COMMAND_LABELS: dict[Command, str] = {
    Command.START: "啟動",
    Command.STOP: "停止",
    Command.RESUME: "續航",
    Command.ESTOP: "緊急停止",
    Command.RESET_ESTOP: "解除鎖定",
}

REASON_MISSION_UPLOADED = "mission_uploaded"
REASON_MISSION_COMPLETED = "mission_completed"
REASON_LOW_BATTERY = "low_battery"
REASON_HEARTBEAT_TIMEOUT = "heartbeat_timeout"

# FR-21
MIN_WAYPOINT_SPEED_MPS = 0.1
MAX_WAYPOINT_SPEED_MPS = 3.0
MAX_HOLD_SEC = 600.0
# 訊息欄位是 float32，邊界值轉換後會有極小誤差
_FLOAT32_TOLERANCE = 1e-6


@dataclass(frozen=True)
class Waypoint:
    lat: float
    lon: float
    speed_mps: float
    hold_sec: float


def _within(value: float, low: float, high: float) -> bool:
    # NaN 的任何比較都是 False，所以也會被擋下
    return low - _FLOAT32_TOLERANCE <= value <= high + _FLOAT32_TOLERANCE


def _waypoint_error(waypoint: Waypoint) -> str | None:
    if not (_within(waypoint.lat, -90.0, 90.0) and _within(waypoint.lon, -180.0, 180.0)):
        return "經緯度超出範圍"
    if not _within(waypoint.speed_mps, MIN_WAYPOINT_SPEED_MPS, MAX_WAYPOINT_SPEED_MPS):
        return "速度必須介於 0.1 到 3.0 m/s"
    if not _within(waypoint.hold_sec, 0.0, MAX_HOLD_SEC):
        return "停留時間必須介於 0 到 600 秒"
    return None


class StateMachine:
    """保存狀態、航線與航行進度。

    任務完成或中止後 mission_id 仍然保留，讓岸上知道是哪個任務結束；
    但航線會清除，必須重新上傳才能再啟動（每次執行是獨立的任務紀錄，FR-24）。
    """

    def __init__(self) -> None:
        self._state = State.IDLE
        self._reason = ""
        self._mission_id = -1
        self._is_loop = False
        self._waypoints: tuple[Waypoint, ...] = ()
        self._index = -1

    @property
    def state(self) -> State:
        return self._state

    @property
    def reason(self) -> str:
        return self._reason

    @property
    def mission_id(self) -> int:
        return self._mission_id

    @property
    def is_loop(self) -> bool:
        return self._is_loop

    @property
    def current_waypoint(self) -> int:
        return self._index

    @property
    def has_mission(self) -> bool:
        return bool(self._waypoints)

    @property
    def target(self) -> Waypoint | None:
        if 0 <= self._index < len(self._waypoints):
            return self._waypoints[self._index]
        return None

    def load_mission(
        self, mission_id: int, is_loop: bool, waypoints: Sequence[Waypoint]
    ) -> tuple[bool, str]:
        if self._state is not State.IDLE:
            return False, f"{_STATE_LABELS[self._state]}，無法上傳航線"
        if mission_id < 0:
            return False, "任務編號不合法"
        if not waypoints:
            return False, "航線沒有任何航點"
        for seq, waypoint in enumerate(waypoints):
            error = _waypoint_error(waypoint)
            if error is not None:
                return False, f"第 {seq + 1} 個航點{error}"

        self._mission_id = mission_id
        self._is_loop = is_loop
        self._waypoints = tuple(waypoints)
        self._index = -1
        self._reason = REASON_MISSION_UPLOADED
        return True, "航線已上傳"

    def handle(self, command: int) -> tuple[bool, str, State]:
        try:
            command = Command(command)
        except ValueError:
            return False, "未知的指令", self._state

        label = _COMMAND_LABELS[command]
        if command not in ALLOWED_COMMANDS[self._state]:
            return False, f"{_STATE_LABELS[self._state]}，無法{label}", self._state
        if command is Command.START and not self.has_mission:
            return False, "尚未上傳航線，無法啟動", self._state

        if command is Command.START:
            self._index = 0
        elif command is Command.ESTOP:
            self._clear_mission()
        self._state = _NEXT_STATE[command]
        self._reason = command.name.lower()
        return True, f"已執行{label}", self._state

    def auto_stop(self, reason: str) -> bool:
        """低電量、失聯時的自動 STOP。不是 RUNNING 就不做事。"""
        if self._state is not State.RUNNING:
            return False
        self._state = State.PAUSED
        self._reason = reason
        return True

    def advance_waypoint(self) -> None:
        """目前航點完成後呼叫：前往下一點、循環回第一點，或結束任務（FR-22）。"""
        if self._state is not State.RUNNING:
            return
        if self._index + 1 < len(self._waypoints):
            self._index += 1
        elif self._is_loop:
            self._index = 0
        else:
            self._clear_mission()
            self._state = State.IDLE
            self._reason = REASON_MISSION_COMPLETED

    def _clear_mission(self) -> None:
        self._waypoints = ()
        self._index = -1
