"""任務 API 的請求與回應（FR-20–25、54）。欄位名稱沿用 architecture.md 第 7 節。"""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.schemas.common import UtcDatetime
from app.schemas.enums import CommandType, MissionStatus

MissionName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class WaypointInput(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    speed_mps: float = Field(default=2.0, ge=0.1, le=3.0)
    hold_sec: float = Field(default=0, ge=0, le=600)


class MissionInput(BaseModel):
    name: MissionName
    is_loop: bool = False
    # 航點順序就是陣列順序，seq 由後端編號
    waypoints: list[WaypointInput] = Field(min_length=1)


class WaypointOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    lat: float
    lon: float
    speed_mps: float
    hold_sec: float


class MissionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    is_loop: bool
    status: MissionStatus
    created_by: int
    cloned_from: int | None
    created_at: UtcDatetime
    started_at: UtcDatetime | None
    ended_at: UtcDatetime | None


class MissionDetail(MissionSummary):
    waypoints: list[WaypointOut]


class MissionPage(BaseModel):
    items: list[MissionSummary]
    total: int
    limit: int
    offset: int


class UploadResult(BaseModel):
    accepted: bool
    message: str


class CommandRecord(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    ts: UtcDatetime
    user_id: int
    mission_id: int | None
    command: CommandType
    accepted: bool
    message: str
    latency_ms: int
