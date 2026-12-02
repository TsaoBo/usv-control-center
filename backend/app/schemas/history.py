"""歷史軌跡與告警事件查詢（FR-43、50–55）。"""

from pydantic import BaseModel, ConfigDict

from app.schemas.common import UtcDatetime
from app.schemas.enums import EventLevel, EventType, VesselState


class TelemetryPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    ts: UtcDatetime
    mission_id: int | None
    lat: float
    lon: float
    heading_deg: float
    speed_mps: float
    battery_pct: float
    state: VesselState


class TelemetryHistory(BaseModel):
    points: list[TelemetryPoint]
    # 降採樣前的筆數
    total: int
    downsampled: bool


class EventRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ts: UtcDatetime
    type: EventType
    level: EventLevel
    message: str
    mission_id: int | None
