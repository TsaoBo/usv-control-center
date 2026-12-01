"""ROS 2 模擬節點：只負責把純 Python 邏輯接上 ROS。

TODO（ros 負責人）：
- 5Hz timer：更新 kinematics、battery，發布 /usv/telemetry
- 狀態改變時與每 1 秒發布 /usv/status
- 提供 /usv/command、/usv/set_mission 兩個 service
- 訂閱 /usv/heartbeat，超過 5 秒沒收到就自動 STOP（FR-42）
- 電量低於 10% 自動 STOP（FR-40）
- QoS 與名稱一律從 usv_simulator.qos 匯入
"""

import rclpy
from rclpy.node import Node


class SimulatorNode(Node):
    def __init__(self) -> None:
        super().__init__("usv_simulator")
        self.get_logger().info("usv_simulator 骨架已啟動（尚未實作模擬邏輯）")


def main() -> None:
    rclpy.init()
    node = SimulatorNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
