"""任務 CRUD、複製、上傳到船上。只有 DRAFT 可以修改或刪除（FR-20–25、54）。"""

import asyncio
import logging

from app.config import Settings
from app.db.models import Command, Mission
from app.db.repositories.uow import IntegrityError, UnitOfWork, UowFactory
from app.ros.protocol import Bridge, WaypointData
from app.schemas.enums import MissionStatus, VesselState
from app.schemas.missions import MissionInput, UploadResult
from app.services.errors import InvalidStateError, NotFoundError, VesselTimeoutError
from app.services.vessel_state import VesselStateService

logger = logging.getLogger(__name__)

_NAME_MAX = 100
_CLONE_SUFFIX = "（複製）"


def _waypoints_from_input(data: MissionInput) -> list[WaypointData]:
    return [WaypointData(w.lat, w.lon, w.speed_mps, w.hold_sec) for w in data.waypoints]


def _waypoints_from_mission(mission: Mission) -> list[WaypointData]:
    return [
        WaypointData(float(w.lat), float(w.lon), w.speed_mps, w.hold_sec) for w in mission.waypoints
    ]


async def _require(uow: UnitOfWork, mission_id: int) -> Mission:
    mission = await uow.missions.get(mission_id)
    if mission is None:
        raise NotFoundError("找不到任務")
    return mission


def _require_draft(mission: Mission, action: str) -> None:
    if mission.status != MissionStatus.DRAFT:
        raise InvalidStateError(f"只有草稿任務可以{action}")


class MissionService:
    def __init__(
        self,
        settings: Settings,
        bridge: Bridge,
        uow_factory: UowFactory,
        vessel: VesselStateService,
    ) -> None:
        self._settings = settings
        self._bridge = bridge
        self._uow = uow_factory
        self._vessel = vessel

    async def list_page(
        self, statuses: list[MissionStatus] | None, limit: int, offset: int
    ) -> tuple[list[Mission], int]:
        async with self._uow() as uow:
            return await uow.missions.list_page(statuses, limit, offset)

    async def get(self, mission_id: int) -> Mission:
        async with self._uow() as uow:
            return await _require(uow, mission_id)

    async def create(self, data: MissionInput, user_id: int) -> Mission:
        async with self._uow() as uow:
            mission_id = await uow.missions.add(
                data.name, data.is_loop, _waypoints_from_input(data), user_id
            )
            await uow.commit()
            return await _require(uow, mission_id)

    async def update(self, mission_id: int, data: MissionInput) -> Mission:
        async with self._uow() as uow:
            mission = await _require(uow, mission_id)
            _require_draft(mission, "修改")
            await uow.missions.replace(
                mission, data.name, data.is_loop, _waypoints_from_input(data)
            )
            await uow.commit()
            return await _require(uow, mission_id)

    async def delete(self, mission_id: int) -> None:
        async with self._uow() as uow:
            mission = await _require(uow, mission_id)
            _require_draft(mission, "刪除")
            try:
                await uow.missions.delete(mission)
                await uow.commit()
            except IntegrityError as exc:
                raise InvalidStateError("任務已有執行紀錄，無法刪除") from exc

    async def clone(self, mission_id: int, user_id: int) -> Mission:
        async with self._uow() as uow:
            source = await _require(uow, mission_id)
            name = source.name[: _NAME_MAX - len(_CLONE_SUFFIX)] + _CLONE_SUFFIX
            clone_id = await uow.missions.add(
                name,
                source.is_loop,
                _waypoints_from_mission(source),
                user_id,
                cloned_from=source.id,
            )
            await uow.commit()
            return await _require(uow, clone_id)

    async def upload(self, mission_id: int) -> UploadResult:
        """把草稿送到船上（FR-25）。任務狀態要等 START 後才改變。"""
        mission = await self.get(mission_id)
        _require_draft(mission, "上傳")
        status = self._vessel.status
        if status is not None and status.state != VesselState.IDLE:
            raise InvalidStateError("船不在待命狀態，無法上傳航線")

        timeout = self._settings.command_timeout_sec
        try:
            result = await asyncio.wait_for(
                self._bridge.set_mission(
                    mission.id, mission.is_loop, _waypoints_from_mission(mission), timeout
                ),
                timeout + 0.2,
            )
        except (TimeoutError, asyncio.TimeoutError) as exc:
            raise VesselTimeoutError("船端沒有回應（逾時），無法確認航線是否上傳") from exc
        except Exception as exc:
            logger.exception("上傳航線失敗")
            raise VesselTimeoutError("無法與船端通訊") from exc
        if not result.accepted:
            raise InvalidStateError(result.message or "船端拒絕這條航線")
        return UploadResult(accepted=True, message=result.message)

    async def list_commands(self, mission_id: int) -> list[Command]:
        async with self._uow() as uow:
            await _require(uow, mission_id)
            return await uow.commands.list_for_mission(mission_id)
