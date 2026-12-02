"""歷史軌跡、告警事件查詢與降採樣（FR-43、50–55）。"""

from datetime import datetime

from app.db.models import Event, Telemetry
from app.db.repositories.uow import UowFactory
from app.services.errors import BadRequestError, NotFoundError

_EVENTS_LIMIT = 1000


def downsample_indices(total: int, max_points: int) -> list[int]:
    """在 0..total-1 中平均挑出最多 max_points（至少 2）個索引，一定包含頭尾。"""
    if total <= max_points:
        return list(range(total))
    step = (total - 1) / (max_points - 1)
    return [round(i * step) for i in range(max_points)]


def _check_range(start: datetime | None, end: datetime | None) -> None:
    if start is not None and end is not None and start > end:
        raise BadRequestError("起始時間不可以晚於結束時間")


class HistoryService:
    def __init__(self, uow_factory: UowFactory, max_points: int) -> None:
        self._uow = uow_factory
        self._max_points = max_points

    async def telemetry(
        self,
        mission_id: int | None,
        start: datetime | None,
        end: datetime | None,
        max_points: int | None,
    ) -> tuple[list[Telemetry], int]:
        """回傳（降採樣後的資料, 降採樣前的筆數）。"""
        if mission_id is None and (start is None or end is None):
            raise BadRequestError("請指定 mission_id，或同時指定 from 與 to")
        _check_range(start, end)
        # 用戶端只能要求更少的點；上限由設定調整（FR-55）
        limit = min(max_points or self._max_points, self._max_points)
        async with self._uow() as uow:
            if mission_id is not None and await uow.missions.get(mission_id) is None:
                raise NotFoundError("找不到任務")
            ids = await uow.telemetry.list_ids(mission_id, start, end)
            picked = [ids[i] for i in downsample_indices(len(ids), limit)]
            return await uow.telemetry.list_by_ids(picked), len(ids)

    async def events(
        self, mission_id: int | None, start: datetime | None, end: datetime | None
    ) -> list[Event]:
        _check_range(start, end)
        async with self._uow() as uow:
            return await uow.events.list_latest(mission_id, start, end, _EVENTS_LIMIT)
