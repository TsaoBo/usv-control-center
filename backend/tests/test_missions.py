"""任務 CRUD、複製、上傳（FR-21–25）。"""

import pytest
from httpx import AsyncClient

from app.ros.fake_bridge import FakeBridge
from app.ros.protocol import BridgeMissionResult
from app.schemas.enums import VesselState
from tests.helpers import create_mission, mission_body, mission_status, status


async def test_create_and_load_mission(auth_client: AsyncClient) -> None:
    body = mission_body()
    body["waypoints"][1].update(speed_mps=1.5, hold_sec=10)

    mission_id = (await auth_client.post("/api/missions", json=body)).json()["id"]
    loaded = (await auth_client.get(f"/api/missions/{mission_id}")).json()

    assert loaded["name"] == "港口巡邏 A"
    assert loaded["is_loop"] is True
    assert loaded["status"] == "DRAFT"
    assert loaded["created_at"].endswith("Z")
    assert [w["seq"] for w in loaded["waypoints"]] == [0, 1, 2, 3]
    assert loaded["waypoints"][0]["speed_mps"] == 2.0
    assert loaded["waypoints"][0]["hold_sec"] == 0
    assert loaded["waypoints"][1]["speed_mps"] == pytest.approx(1.5)
    assert loaded["waypoints"][1]["hold_sec"] == 10
    assert loaded["waypoints"][1]["lat"] == pytest.approx(25.161)


@pytest.mark.parametrize(
    "waypoint",
    [
        {"speed_mps": 0.05},
        {"speed_mps": 3.1},
        {"hold_sec": -1},
        {"hold_sec": 601},
        {"lat": 91},
        {"lon": -181},
    ],
)
async def test_waypoint_ranges_are_validated(
    auth_client: AsyncClient, waypoint: dict[str, float]
) -> None:
    body = mission_body(points=1)
    body["waypoints"][0].update(waypoint)

    resp = await auth_client.post("/api/missions", json=body)

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


async def test_name_and_waypoints_are_required(auth_client: AsyncClient) -> None:
    assert (await auth_client.post("/api/missions", json=mission_body("  "))).status_code == 400
    empty = mission_body(points=0)
    assert (await auth_client.post("/api/missions", json=empty)).status_code == 400


async def test_list_supports_status_filter_and_pagination(auth_client: AsyncClient) -> None:
    ids = [await create_mission(auth_client, f"任務 {i}") for i in range(3)]

    page = (await auth_client.get("/api/missions?status=DRAFT&limit=2&offset=0")).json()
    assert page["total"] >= 3
    assert [m["id"] for m in page["items"]] == [ids[2], ids[1]]

    page = (await auth_client.get("/api/missions?status=COMPLETED")).json()
    assert page["items"] == []


async def test_update_replaces_waypoints_and_delete_removes(auth_client: AsyncClient) -> None:
    mission_id = await create_mission(auth_client)

    resp = await auth_client.put(f"/api/missions/{mission_id}", json=mission_body("新名稱", 2))
    assert resp.status_code == 200
    assert resp.json()["name"] == "新名稱"
    assert len(resp.json()["waypoints"]) == 2

    assert (await auth_client.delete(f"/api/missions/{mission_id}")).status_code == 204
    resp = await auth_client.get(f"/api/missions/{mission_id}")
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"


async def test_executed_mission_is_locked_but_can_be_cloned(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    assert await mission_status(auth_client, mission_id) == "RUNNING"

    for resp in (
        await auth_client.put(f"/api/missions/{mission_id}", json=mission_body()),
        await auth_client.delete(f"/api/missions/{mission_id}"),
        await auth_client.post(f"/api/missions/{mission_id}/upload"),
    ):
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "INVALID_STATE"

    resp = await auth_client.post(f"/api/missions/{mission_id}/clone")
    assert resp.status_code == 201
    clone = resp.json()
    assert clone["status"] == "DRAFT"
    assert clone["cloned_from"] == mission_id
    assert clone["started_at"] is None
    assert len(clone["waypoints"]) == 4


async def test_deleting_clone_source_keeps_the_clone(auth_client: AsyncClient) -> None:
    source = await create_mission(auth_client)
    clone = (await auth_client.post(f"/api/missions/{source}/clone")).json()["id"]

    assert (await auth_client.delete(f"/api/missions/{source}")).status_code == 204
    assert (await auth_client.get(f"/api/missions/{clone}")).json()["cloned_from"] is None


async def test_upload_sends_waypoints_to_vessel(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status())

    resp = await auth_client.post(f"/api/missions/{mission_id}/upload")

    assert resp.status_code == 200
    assert resp.json() == {"accepted": True, "message": "ok"}
    sent_id, is_loop, waypoints = fake_bridge.sent_missions[0]
    assert (sent_id, is_loop, len(waypoints)) == (mission_id, True, 4)
    assert waypoints[0].speed_mps == 2.0
    assert await mission_status(auth_client, mission_id) == "DRAFT"


@pytest.mark.parametrize(
    "state", [VesselState.RUNNING, VesselState.PAUSED, VesselState.ESTOP_LOCKED]
)
async def test_upload_requires_idle_vessel(
    auth_client: AsyncClient, fake_bridge: FakeBridge, state: VesselState
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(state))

    resp = await auth_client.post(f"/api/missions/{mission_id}/upload")

    assert resp.status_code == 409
    assert fake_bridge.sent_missions == []


async def test_upload_rejected_or_timed_out(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)

    fake_bridge.next_mission_result = BridgeMissionResult(False, "船不在待命")
    resp = await auth_client.post(f"/api/missions/{mission_id}/upload")
    assert resp.status_code == 409
    assert resp.json()["error"]["message"] == "船不在待命"

    fake_bridge.raise_timeout = True
    resp = await auth_client.post(f"/api/missions/{mission_id}/upload")
    assert resp.status_code == 504
    assert resp.json()["error"]["code"] == "VESSEL_TIMEOUT"
