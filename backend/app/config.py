"""應用程式設定。只有這個模組可以讀取環境變數（見 CLAUDE.md）。"""

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "mysql+aiomysql://usv:change-me@localhost:3306/usv"
    test_database_url: str = "mysql+aiomysql://usv:change-me@localhost:3306/usv_test"

    jwt_secret: str = "dev-only-secret"
    jwt_expire_hours: int = 8
    admin_username: str = "admin"
    admin_password: str = "admin"

    # ros：連 ROS 2 模擬節點；fake：不需要 ROS，用於測試與無 Docker 的本機開發
    bridge_mode: Literal["ros", "fake"] = "ros"

    # 頻率與門檻（requirements.md 第 7 節的預設值）
    ws_push_hz: float = 5.0
    record_hz: float = 1.0
    heartbeat_hz: float = 2.0
    vessel_link_timeout_sec: float = 3.0
    command_timeout_sec: float = 1.0
    estop_retry_interval_sec: float = 0.2
    estop_retry_total_sec: float = 2.0
    low_battery_warn_pct: float = 20.0
    low_battery_stop_pct: float = 10.0
    history_max_points: int = 2000


@lru_cache
def get_settings() -> Settings:
    return Settings()
