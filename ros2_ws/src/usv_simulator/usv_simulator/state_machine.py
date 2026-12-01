"""船的狀態機：★ 全系統的真實來源（architecture.md 第 5 節、CLAUDE.md 規則 5）。

純 Python，不可以 import rclpy，才能直接用 pytest 測試。

TODO：實作狀態轉換表與 handle(command) -> (accepted, message, new_state)
"""
