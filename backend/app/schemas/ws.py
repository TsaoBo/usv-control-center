"""WebSocket 伺服器推送訊息（architecture.md 8.2）。

★ 共用契約，對應 frontend/src/types/index.ts。
"""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.enums import EventLevel, EventType, VesselState


class TelemetryMessage(BaseModel):
    type: Literal["telemetry"] = "telemetry"
    ts: datetime
    lat: float
    lon: float
    heading_deg: float
    speed_mps: float
    battery_pct: float


class StatusMessage(BaseModel):
    type: Literal["status"] = "status"
    state: VesselState
    mission_id: int | None
    current_waypoint: int | None
    is_loop: bool
    reason: str = ""


class AlertMessage(BaseModel):
    type: Literal["alert"] = "alert"
    event: EventType
    level: EventLevel
    message: str


class LinkMessage(BaseModel):
    type: Literal["link"] = "link"
    vessel_connected: bool


ServerMessage = TelemetryMessage | StatusMessage | AlertMessage | LinkMessage
