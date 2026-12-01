"""★ 全專案唯一的 QoS 定義（architecture.md 6.1、CLAUDE.md 規則 9）。

模擬節點與後端 bridge 都從這裡匯入。發布端和訂閱端的 QoS 不相容時，訂閱端會「完全收不到、也不報錯」。
"""

from rclpy.qos import DurabilityPolicy, HistoryPolicy, QoSProfile, ReliabilityPolicy

TOPIC_TELEMETRY = "/usv/telemetry"
TOPIC_STATUS = "/usv/status"
TOPIC_HEARTBEAT = "/usv/heartbeat"
SERVICE_SET_MISSION = "/usv/set_mission"
SERVICE_COMMAND = "/usv/command"

# 高頻感測資料：掉了就算了，要的是最新的
TELEMETRY_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=5,
)

# 狀態：不能漏，晚加入的訂閱者也要拿到最新一筆
STATUS_QOS = QoSProfile(
    reliability=ReliabilityPolicy.RELIABLE,
    durability=DurabilityPolicy.TRANSIENT_LOCAL,
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
)

# 心跳：只在乎最近有沒有收到
HEARTBEAT_QOS = QoSProfile(
    reliability=ReliabilityPolicy.BEST_EFFORT,
    durability=DurabilityPolicy.VOLATILE,
    history=HistoryPolicy.KEEP_LAST,
    depth=1,
)
