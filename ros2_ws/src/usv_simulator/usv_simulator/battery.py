"""電池模型：依速度線性耗電，最高速約 60 分鐘耗盡；提供參數可直接設定電量以便測試。

純 Python，不可以 import rclpy。
"""

from usv_simulator.kinematics import MAX_SPEED_MPS

FULL_DRAIN_SEC_AT_MAX_SPEED = 3600.0


class Battery:
    def __init__(self, pct: float = 100.0) -> None:
        self._pct = 100.0
        self.set(pct)

    @property
    def pct(self) -> float:
        return self._pct

    def set(self, pct: float) -> None:
        if not 0.0 <= pct <= 100.0:
            raise ValueError("battery_pct 必須介於 0 到 100")
        self._pct = float(pct)

    def drain(self, speed_mps: float, dt: float) -> None:
        used = 100.0 * (speed_mps / MAX_SPEED_MPS) * (dt / FULL_DRAIN_SEC_AT_MAX_SPEED)
        self._pct = max(0.0, self._pct - used)
