"""指令 API 的請求與回應（POST /api/commands）。★ 共用契約。"""

from pydantic import BaseModel

from app.schemas.enums import CommandType, VesselState


class CommandRequest(BaseModel):
    type: CommandType


class CommandResult(BaseModel):
    accepted: bool
    message: str
    state: VesselState | None
    latency_ms: int
