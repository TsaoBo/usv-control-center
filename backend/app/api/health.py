"""GET /api/health：公開端點。"""

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["health"])


class HealthResponse(BaseModel):
    status: str
    bridge_mode: str
    db: bool
    vessel_connected: bool


@router.get("/health")
async def health(request: Request) -> HealthResponse:
    state = request.app.state
    return HealthResponse(
        status="ok",
        bridge_mode=state.settings.bridge_mode,
        db=await state.health_service.database_ok(),
        vessel_connected=state.vessel.vessel_connected,
    )
