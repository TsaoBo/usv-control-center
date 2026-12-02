"""任務 CRUD、clone、upload、GET /{id}/commands（FR-20–25、54）。"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.deps import CurrentUser, Missions, current_user
from app.schemas.enums import MissionStatus
from app.schemas.missions import (
    CommandRecord,
    MissionDetail,
    MissionInput,
    MissionPage,
    MissionSummary,
    UploadResult,
)

router = APIRouter(prefix="/api/missions", tags=["missions"], dependencies=[Depends(current_user)])


@router.get("")
async def list_missions(
    service: Missions,
    statuses: Annotated[list[MissionStatus] | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> MissionPage:
    missions, total = await service.list_page(statuses, limit, offset)
    items = [MissionSummary.model_validate(m) for m in missions]
    return MissionPage(items=items, total=total, limit=limit, offset=offset)


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_mission(body: MissionInput, user: CurrentUser, service: Missions) -> MissionDetail:
    return MissionDetail.model_validate(await service.create(body, user.user_id))


@router.get("/{mission_id}")
async def get_mission(mission_id: int, service: Missions) -> MissionDetail:
    return MissionDetail.model_validate(await service.get(mission_id))


@router.put("/{mission_id}")
async def update_mission(mission_id: int, body: MissionInput, service: Missions) -> MissionDetail:
    return MissionDetail.model_validate(await service.update(mission_id, body))


@router.delete("/{mission_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_mission(mission_id: int, service: Missions) -> Response:
    await service.delete(mission_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{mission_id}/clone", status_code=status.HTTP_201_CREATED)
async def clone_mission(mission_id: int, user: CurrentUser, service: Missions) -> MissionDetail:
    return MissionDetail.model_validate(await service.clone(mission_id, user.user_id))


@router.post("/{mission_id}/upload")
async def upload_mission(mission_id: int, service: Missions) -> UploadResult:
    return await service.upload(mission_id)


@router.get("/{mission_id}/commands")
async def mission_commands(mission_id: int, service: Missions) -> list[CommandRecord]:
    return [CommandRecord.model_validate(c) for c in await service.list_commands(mission_id)]
