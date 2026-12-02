"""GET /api/vessel/state（FR-11、14）。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import current_user, get_vessel
from app.schemas.vessel import VesselStateResponse
from app.services.vessel_state import VesselStateService

router = APIRouter(prefix="/api/vessel", tags=["vessel"], dependencies=[Depends(current_user)])


@router.get("/state")
async def vessel_state(
    vessel: Annotated[VesselStateService, Depends(get_vessel)],
) -> VesselStateResponse:
    return VesselStateResponse(
        telemetry=vessel.telemetry,
        status=vessel.status,
        vessel_connected=vessel.vessel_connected,
    )
