"""測試用的船端訊息與常用操作。"""

from datetime import datetime, timezone
from typing import Any

from httpx import AsyncClient

from app.schemas.enums import VesselState
from app.schemas.ws import StatusMessage, TelemetryMessage


def telemetry(
    battery: float = 100.0, ts: datetime | None = None, speed: float = 1.0
) -> TelemetryMessage:
    return TelemetryMessage(
        ts=ts or datetime.now(timezone.utc),
        lat=25.16,
        lon=121.78,
        heading_deg=90.0,
        speed_mps=speed,
        battery_pct=battery,
    )


def status(
    state: VesselState = VesselState.IDLE, mission_id: int | None = None, reason: str = ""
) -> StatusMessage:
    return StatusMessage(
        state=state, mission_id=mission_id, current_waypoint=None, is_loop=False, reason=reason
    )


def mission_body(name: str = "港口巡邏 A", points: int = 4) -> dict[str, Any]:
    return {
        "name": name,
        "is_loop": True,
        "waypoints": [{"lat": 25.16 + i * 0.001, "lon": 121.78} for i in range(points)],
    }


async def create_mission(client: AsyncClient, name: str = "港口巡邏 A") -> int:
    resp = await client.post("/api/missions", json=mission_body(name))
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


async def mission_status(client: AsyncClient, mission_id: int) -> str:
    return (await client.get(f"/api/missions/{mission_id}")).json()["status"]
