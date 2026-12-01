"""GET /api/health：公開端點。"""

from fastapi import APIRouter, Request
from pydantic import BaseModel

router = APIRouter(prefix="/api", tags=["health"])


class HealthResponse(BaseModel):
    status: str
    bridge_mode: str
    # TODO：加入 db、vessel_connected（architecture.md 8.1）


@router.get("/health")
async def health(request: Request) -> HealthResponse:
    return HealthResponse(status="ok", bridge_mode=request.app.state.settings.bridge_mode)
