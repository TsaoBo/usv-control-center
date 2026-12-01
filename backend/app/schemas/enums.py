"""跨層共用的列舉。

★ 共用契約：數值必須與以下位置一致，改動時要一起改（CLAUDE.md 規則 8）
- ros2_ws/src/usv_interfaces/msg/Status.msg、srv/Command.srv
- frontend/src/types/index.ts
- docs/architecture.md 第 5–7 節
"""

from enum import Enum


class VesselState(str, Enum):
    IDLE = "IDLE"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    ESTOP_LOCKED = "ESTOP_LOCKED"


class CommandType(str, Enum):
    START = "START"
    STOP = "STOP"
    RESUME = "RESUME"
    ESTOP = "ESTOP"
    RESET_ESTOP = "RESET_ESTOP"


class MissionStatus(str, Enum):
    DRAFT = "DRAFT"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    ABORTED = "ABORTED"


class EventType(str, Enum):
    LOW_BATTERY = "LOW_BATTERY"
    BATTERY_CRITICAL = "BATTERY_CRITICAL"
    LINK_LOST = "LINK_LOST"
    LINK_RESTORED = "LINK_RESTORED"
    AUTO_STOP = "AUTO_STOP"


class EventLevel(str, Enum):
    INFO = "INFO"
    WARN = "WARN"
    CRITICAL = "CRITICAL"
