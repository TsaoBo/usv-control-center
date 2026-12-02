"""missions.status 跟著船端狀態走（architecture.md 第 5 節）。"""

import pytest
from httpx import AsyncClient

from app.ros.fake_bridge import FakeBridge
from app.schemas.enums import VesselState
from tests.helpers import create_mission, mission_status, status


async def test_start_stop_resume_complete(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.IDLE, mission_id))
    assert await mission_status(auth_client, mission_id) == "DRAFT"

    for state, reason, expected in (
        (VesselState.RUNNING, "start", "RUNNING"),
        (VesselState.PAUSED, "stop", "PAUSED"),
        (VesselState.RUNNING, "resume", "RUNNING"),
        (VesselState.IDLE, "mission_completed", "COMPLETED"),
    ):
        await fake_bridge.emit_status(status(state, mission_id, reason))
        assert await mission_status(auth_client, mission_id) == expected

    mission = (await auth_client.get(f"/api/missions/{mission_id}")).json()
    assert mission["started_at"].endswith("Z")
    assert mission["ended_at"] >= mission["started_at"]

    # 已結束的任務不會被舊狀態重新打開
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    assert await mission_status(auth_client, mission_id) == "COMPLETED"


async def test_estop_locked_aborts_mission(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.PAUSED, mission_id))
    await fake_bridge.emit_status(status(VesselState.ESTOP_LOCKED, mission_id))

    assert await mission_status(auth_client, mission_id) == "ABORTED"


@pytest.mark.parametrize("vessel_mission", [True, False])
@pytest.mark.parametrize("reason", ["reset_estop", "", "mission_uploaded"])
@pytest.mark.parametrize("previous", [VesselState.RUNNING, VesselState.PAUSED])
async def test_idle_without_completion_reason_aborts(
    auth_client: AsyncClient,
    fake_bridge: FakeBridge,
    previous: VesselState,
    reason: str,
    vessel_mission: bool,
) -> None:
    """漏收 ESTOP_LOCKED（例如後端重啟）或模擬節點重啟時，不可以誤判為完成。"""
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(previous, mission_id))
    await fake_bridge.emit_status(
        status(VesselState.IDLE, mission_id if vessel_mission else None, reason)
    )

    assert await mission_status(auth_client, mission_id) == "ABORTED"


async def test_missed_resume_still_completes(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.PAUSED, mission_id, "stop"))
    await fake_bridge.emit_status(status(VesselState.IDLE, mission_id, "mission_completed"))

    assert await mission_status(auth_client, mission_id) == "COMPLETED"
