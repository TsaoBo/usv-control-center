"""GET /api/vessel/state（FR-11、14）。"""

from pydantic import BaseModel

from app.schemas.ws import StatusMessage, TelemetryMessage


class VesselStateResponse(BaseModel):
    telemetry: TelemetryMessage | None
    status: StatusMessage | None
    vessel_connected: bool
