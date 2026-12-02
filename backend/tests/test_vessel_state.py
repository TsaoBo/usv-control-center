"""最新船況與失聯偵測（FR-11、12、14、41）。"""

from httpx import AsyncClient

from app.ros.fake_bridge import FakeBridge
from app.schemas.enums import VesselState
from app.schemas.ws import LinkMessage
from app.services.vessel_state import VesselStateService
from app.ws.hub import Hub
from tests.helpers import status, telemetry


class RecordingHub(Hub):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[object] = []

    async def broadcast(self, message: object) -> None:
        self.messages.append(message)


async def test_link_is_lost_after_3_seconds_without_telemetry() -> None:
    now = [100.0]
    hub = RecordingHub()
    vessel = VesselStateService(hub, 3.0, clock=lambda: now[0])
    changes: list[bool] = []

    async def on_link(connected: bool) -> None:
        changes.append(connected)

    vessel.link_subscribers.append(on_link)
    await vessel.update_telemetry(telemetry())

    now[0] += 3.0
    await vessel.check_link()
    assert vessel.vessel_connected

    now[0] += 0.1
    await vessel.check_link()
    await vessel.check_link()

    assert not vessel.vessel_connected
    assert changes == [True, False]
    assert hub.messages[-1] == LinkMessage(vessel_connected=False)
    assert vessel.snapshot_messages() == []


async def test_failing_subscriber_does_not_stop_others() -> None:
    vessel = VesselStateService(Hub(), 3.0)
    seen: list[VesselState] = []

    async def broken(*_: object) -> None:
        raise RuntimeError("db down")

    async def working(_: object, current: object) -> None:
        seen.append(current.state)  # type: ignore[attr-defined]

    vessel.status_subscribers += [broken, working]
    await vessel.update_status(status())

    assert seen == [VesselState.IDLE]


async def test_vessel_state_endpoint(auth_client: AsyncClient, fake_bridge: FakeBridge) -> None:
    resp = await auth_client.get("/api/vessel/state")
    assert resp.json() == {"telemetry": None, "status": None, "vessel_connected": False}

    await fake_bridge.emit_telemetry(telemetry(battery=77))
    await fake_bridge.emit_status(status(VesselState.PAUSED))
    body = (await auth_client.get("/api/vessel/state")).json()

    assert body["vessel_connected"] is True
    assert body["telemetry"]["battery_pct"] == 77
    assert body["telemetry"]["ts"].endswith("Z")
    assert body["status"]["state"] == "PAUSED"
