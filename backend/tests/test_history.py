"""遙測寫入、歷史查詢與降採樣（FR-50、51、55、NFR-03）。"""

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.db.repositories.uow import SessionFactory, UnitOfWork
from app.ros.fake_bridge import FakeBridge
from app.schemas.enums import VesselState
from app.services.history_service import downsample_indices
from tests.helpers import create_mission, status, telemetry

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
RANGE = "from=2026-01-01T00:00:00Z&to=2026-01-02T00:00:00Z"


@pytest.mark.parametrize(("total", "limit"), [(0, 10), (5, 10), (10, 10), (86_400, 2000), (7, 2)])
def test_downsample_indices(total: int, limit: int) -> None:
    indices = downsample_indices(total, limit)

    assert len(indices) == min(total, limit)
    assert indices == sorted(set(indices))
    if total:
        assert (indices[0], indices[-1]) == (0, total - 1)


async def seed(session_factory: SessionFactory, count: int, mission_id: int | None = None) -> None:
    async with UnitOfWork(session_factory) as uow:
        # 倒著寫入，確認查詢結果依時間排序而不是依主鍵
        for i in reversed(range(count)):
            await uow.telemetry.add(
                ts=BASE + timedelta(seconds=i),
                mission_id=mission_id,
                lat=25.16,
                lon=121.78,
                heading_deg=0,
                speed_mps=1,
                battery_pct=50,
                state=VesselState.RUNNING,
            )
        await uow.commit()


async def test_query_by_time_range_and_downsample(
    auth_client: AsyncClient, session_factory: SessionFactory
) -> None:
    await seed(session_factory, 50)

    body = (await auth_client.get(f"/api/history/telemetry?{RANGE}")).json()
    assert (body["total"], len(body["points"]), body["downsampled"]) == (50, 50, False)
    assert body["points"][0]["ts"] == "2026-01-01T00:00:00Z"

    body = (await auth_client.get(f"/api/history/telemetry?{RANGE}&max_points=10")).json()
    times = [p["ts"] for p in body["points"]]
    assert (body["total"], len(times), body["downsampled"]) == (50, 10, True)
    assert times == sorted(times)
    assert (times[0], times[-1]) == ("2026-01-01T00:00:00Z", "2026-01-01T00:00:49Z")


async def test_max_points_cannot_exceed_configured_limit(
    app: FastAPI, auth_client: AsyncClient, session_factory: SessionFactory
) -> None:
    app.state.history_service._max_points = 20
    await seed(session_factory, 30)

    for query in (RANGE, f"{RANGE}&max_points=1000"):
        body = (await auth_client.get(f"/api/history/telemetry?{query}")).json()
        assert len(body["points"]) == 20


async def test_query_by_mission(auth_client: AsyncClient, session_factory: SessionFactory) -> None:
    mission_id = await create_mission(auth_client)
    await seed(session_factory, 3, mission_id)
    await seed(session_factory, 2)

    body = (await auth_client.get(f"/api/history/telemetry?mission_id={mission_id}")).json()

    assert body["total"] == 3
    assert {p["mission_id"] for p in body["points"]} == {mission_id}


@pytest.mark.parametrize(
    ("query", "code"),
    [
        ("", 400),
        ("from=2026-01-01T00:00:00Z", 400),
        ("from=2026-01-02T00:00:00Z&to=2026-01-01T00:00:00Z", 400),
        ("mission_id=1&max_points=1", 400),
        ("mission_id=999999", 404),
    ],
)
async def test_history_parameter_errors(auth_client: AsyncClient, query: str, code: int) -> None:
    resp = await auth_client.get(f"/api/history/telemetry?{query}")

    assert resp.status_code == code
    assert "error" in resp.json()


async def test_recorder_writes_latest_telemetry_under_active_mission(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    recorder = app.state.recorder
    mission_id = await create_mission(auth_client)

    await recorder.record_once()  # 還沒有任何資料
    # 上傳後、啟動前的資料不屬於任務
    await fake_bridge.emit_status(status(VesselState.IDLE, mission_id))
    await fake_bridge.emit_telemetry(telemetry(ts=BASE))
    await recorder.record_once()

    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    await fake_bridge.emit_telemetry(telemetry(ts=BASE + timedelta(seconds=1)))
    await fake_bridge.emit_telemetry(telemetry(ts=BASE + timedelta(seconds=2), speed=2.5))
    await recorder.record_once()
    await recorder.record_once()  # 同一筆不重複寫

    app.state.vessel._link_timeout_sec = -1
    await app.state.vessel.check_link()
    await recorder.record_once()

    body = (await auth_client.get(f"/api/history/telemetry?{RANGE}")).json()
    assert [(p["mission_id"], p["state"]) for p in body["points"]] == [
        (None, "IDLE"),
        (mission_id, "RUNNING"),
    ]
    assert body["points"][1]["speed_mps"] == 2.5
