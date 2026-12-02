"""GET /api/history/telemetry、GET /api/events（FR-43、50–55）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.api.deps import History, current_user
from app.schemas.common import UtcDatetime
from app.schemas.history import EventRecord, TelemetryHistory, TelemetryPoint

router = APIRouter(prefix="/api", tags=["history"], dependencies=[Depends(current_user)])

FromQuery = Annotated[UtcDatetime | None, Query(alias="from")]
ToQuery = Annotated[UtcDatetime | None, Query(alias="to")]


@router.get("/history/telemetry")
async def telemetry_history(
    service: History,
    start: FromQuery = None,
    end: ToQuery = None,
    mission_id: int | None = None,
    max_points: Annotated[int | None, Query(ge=2)] = None,
) -> TelemetryHistory:
    rows, total = await service.telemetry(mission_id, start, end, max_points)
    return TelemetryHistory(
        points=[TelemetryPoint.model_validate(r) for r in rows],
        total=total,
        downsampled=len(rows) < total,
    )


@router.get("/events")
async def list_events(
    service: History,
    start: FromQuery = None,
    end: ToQuery = None,
    mission_id: int | None = None,
) -> list[EventRecord]:
    return [EventRecord.model_validate(e) for e in await service.events(mission_id, start, end)]
