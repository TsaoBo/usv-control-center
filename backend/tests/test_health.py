from httpx import AsyncClient

from app.ros.fake_bridge import FakeBridge


async def test_health_is_public(client: AsyncClient, fake_bridge: FakeBridge) -> None:
    resp = await client.get("/api/health")

    assert resp.status_code == 200
    assert resp.json() == {
        "status": "ok",
        "bridge_mode": "fake",
        "db": True,
        "vessel_connected": False,
    }
    assert fake_bridge.started
