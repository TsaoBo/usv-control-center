"""告警觸發與紀錄（FR-40、41、43、54）。"""

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.ros.fake_bridge import FakeBridge
from app.schemas.enums import VesselState
from tests.helpers import create_mission, status, telemetry


async def events(client: AsyncClient, query: str = "") -> list[dict]:
    resp = await client.get(f"/api/events{query}")
    assert resp.status_code == 200, resp.text
    return resp.json()


async def test_low_battery_warns_once_then_critical_once(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    for battery in (25, 20, 19.9, 15, 20.2, 15, 9, 8):
        await fake_bridge.emit_telemetry(telemetry(battery=battery))

    assert [(e["type"], e["level"]) for e in await events(auth_client)] == [
        ("LOW_BATTERY", "WARN"),
        ("BATTERY_CRITICAL", "CRITICAL"),
    ]


async def test_battery_alert_rearms_after_recharge(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    for battery in (9, 100, 15):
        await fake_bridge.emit_telemetry(telemetry(battery=battery))

    assert [e["type"] for e in await events(auth_client)] == ["BATTERY_CRITICAL", "LOW_BATTERY"]


async def test_link_lost_and_restored(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    await fake_bridge.emit_telemetry(telemetry())
    assert await events(auth_client) == []

    app.state.vessel._link_timeout_sec = -1
    await app.state.vessel.check_link()
    await fake_bridge.emit_telemetry(telemetry())

    assert [(e["type"], e["level"]) for e in await events(auth_client)] == [
        ("LINK_LOST", "CRITICAL"),
        ("LINK_RESTORED", "INFO"),
    ]


@pytest.mark.parametrize(
    ("reason", "level"), [("low_battery", "CRITICAL"), ("heartbeat_timeout", "WARN")]
)
async def test_auto_stop_is_recorded_once_on_the_mission(
    auth_client: AsyncClient, fake_bridge: FakeBridge, reason: str, level: str
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    await fake_bridge.emit_status(status(VesselState.PAUSED, mission_id, reason))
    await fake_bridge.emit_status(status(VesselState.PAUSED, mission_id, reason))

    [event] = await events(auth_client, f"?mission_id={mission_id}")
    assert (event["type"], event["level"], event["mission_id"]) == ("AUTO_STOP", level, mission_id)


async def test_manual_stop_is_not_an_alert(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    await fake_bridge.emit_status(status(VesselState.RUNNING))
    await fake_bridge.emit_status(status(VesselState.PAUSED, reason="stop"))

    assert await events(auth_client) == []


async def test_events_can_be_filtered_by_time(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    await fake_bridge.emit_telemetry(telemetry(battery=15))
    [event] = await events(auth_client)
    assert event["ts"].endswith("Z")

    assert len(await events(auth_client, "?from=2000-01-01T00:00:00Z")) == 1
    assert await events(auth_client, "?to=2000-01-01T00:00:00Z") == []
    resp = await auth_client.get("/api/events?from=2030-01-02T00:00:00Z&to=2030-01-01T00:00:00Z")
    assert resp.status_code == 400
