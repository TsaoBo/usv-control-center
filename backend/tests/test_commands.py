"""指令 API 與 E-Stop（FR-30–36、NFR-02、NFR-04、CLAUDE.md 規則 6）。"""

import asyncio

import pytest
from fastapi import FastAPI
from httpx import AsyncClient

from app.config import Settings
from app.db.repositories.uow import UnitOfWork
from app.ros.fake_bridge import FakeBridge
from app.ros.protocol import BridgeCommandResult
from app.schemas.enums import CommandType, VesselState
from app.services.command_service import CommandService
from app.services.errors import VesselTimeoutError
from app.services.mission_tracker import MissionTracker
from app.services.vessel_state import VesselStateService
from app.ws.hub import Hub
from tests.helpers import create_mission, mission_status, status

# architecture.md 第 5 節（ESTOP 另外測）
ALLOWED = {
    (VesselState.IDLE, CommandType.START),
    (VesselState.RUNNING, CommandType.STOP),
    (VesselState.PAUSED, CommandType.RESUME),
    (VesselState.ESTOP_LOCKED, CommandType.RESET_ESTOP),
}
NORMAL = [c for c in CommandType if c != CommandType.ESTOP]


async def send(client: AsyncClient, command: str):  # type: ignore[no-untyped-def]
    return await client.post("/api/commands", json={"type": command})


async def mission_commands(app: FastAPI, client: AsyncClient, mission_id: int) -> list[dict]:
    await app.state.command_service.drain()
    return (await client.get(f"/api/missions/{mission_id}/commands")).json()


@pytest.mark.parametrize("state", list(VesselState))
@pytest.mark.parametrize("command", NORMAL)
async def test_precheck_matches_state_table(
    auth_client: AsyncClient, fake_bridge: FakeBridge, state: VesselState, command: CommandType
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(state, mission_id))

    resp = await send(auth_client, command.value)

    if (state, command) in ALLOWED:
        assert resp.status_code == 200, resp.text
        assert fake_bridge.sent_commands == [command]
    else:
        assert resp.status_code == 409
        assert resp.json()["error"]["code"] == "INVALID_STATE"
        assert fake_bridge.sent_commands == []


async def test_rejected_command_is_recorded(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))

    resp = await send(auth_client, "RESUME")

    assert resp.json() == {"error": {"code": "INVALID_STATE", "message": "航行中，無法續航"}}
    [record] = await mission_commands(app, auth_client, mission_id)
    assert record["command"] == "RESUME"
    assert record["accepted"] is False
    assert record["message"] == "航行中，無法續航"
    assert record["ts"].endswith("Z")
    assert record["latency_ms"] >= 0


async def test_accepted_start_and_stop_are_recorded_on_the_mission(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.IDLE, mission_id))
    fake_bridge.next_command_result = BridgeCommandResult(True, "啟動", VesselState.RUNNING)

    resp = await send(auth_client, "START")
    body = resp.json()
    assert (body["accepted"], body["message"], body["state"]) == (True, "啟動", "RUNNING")
    assert body["latency_ms"] >= 0

    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    await send(auth_client, "STOP")

    records = await mission_commands(app, auth_client, mission_id)
    assert [r["command"] for r in records] == ["START", "STOP"]


async def test_vessel_rejection_is_returned_as_result(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    await fake_bridge.emit_status(status(VesselState.RUNNING))
    fake_bridge.next_command_result = BridgeCommandResult(False, "船端拒絕", VesselState.PAUSED)

    resp = await send(auth_client, "STOP")

    assert resp.status_code == 200
    assert resp.json()["accepted"] is False
    assert resp.json()["message"] == "船端拒絕"


async def test_timeout_returns_504_and_is_recorded(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    fake_bridge.raise_timeout = True

    resp = await send(auth_client, "STOP")

    assert resp.status_code == 504
    assert resp.json()["error"]["code"] == "VESSEL_TIMEOUT"
    # 一般指令不重送
    assert fake_bridge.sent_commands == [CommandType.STOP]
    [record] = await mission_commands(app, auth_client, mission_id)
    assert (record["accepted"], record["message"]) == (False, "船端沒有回應（逾時）")


async def test_start_requires_uploaded_draft_mission(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    await fake_bridge.emit_status(status(VesselState.IDLE))
    assert (await send(auth_client, "START")).status_code == 409

    await fake_bridge.emit_status(status(VesselState.IDLE, 999_999))
    assert (await send(auth_client, "START")).status_code == 409

    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    await fake_bridge.emit_status(status(VesselState.IDLE, mission_id, "mission_completed"))
    resp = await send(auth_client, "START")

    assert resp.status_code == 409
    assert "複製" in resp.json()["error"]["message"]
    assert fake_bridge.sent_commands == []


async def test_command_without_known_status_is_left_to_the_vessel(
    auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    resp = await send(auth_client, "STOP")

    assert resp.status_code == 200
    assert fake_bridge.sent_commands == [CommandType.STOP]


async def test_invalid_command_type_is_400(auth_client: AsyncClient) -> None:
    assert (await send(auth_client, "FLY")).status_code == 400


# ---- E-Stop ----


@pytest.mark.parametrize("state", [None, *VesselState])
async def test_estop_is_accepted_in_every_state(
    auth_client: AsyncClient, fake_bridge: FakeBridge, state: VesselState | None
) -> None:
    if state is not None:
        await fake_bridge.emit_status(status(state))
    fake_bridge.next_command_result = BridgeCommandResult(True, "ok", VesselState.ESTOP_LOCKED)

    resp = await send(auth_client, "ESTOP")

    assert resp.status_code == 200
    assert resp.json()["state"] == "ESTOP_LOCKED"
    assert fake_bridge.sent_commands == [CommandType.ESTOP]


async def test_estop_has_no_rate_limit(auth_client: AsyncClient, fake_bridge: FakeBridge) -> None:
    responses = await asyncio.gather(*(send(auth_client, "ESTOP") for _ in range(20)))

    assert {r.status_code for r in responses} == {200}
    assert len(fake_bridge.sent_commands) == 20


async def test_estop_aborts_running_mission_and_is_recorded(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))

    await send(auth_client, "ESTOP")

    [record] = await mission_commands(app, auth_client, mission_id)
    assert (record["command"], record["accepted"]) == ("ESTOP", True)
    assert await mission_status(auth_client, mission_id) == "ABORTED"


async def test_estop_unconfirmed_returns_504_after_retries(
    app: FastAPI, auth_client: AsyncClient, fake_bridge: FakeBridge
) -> None:
    mission_id = await create_mission(auth_client)
    await fake_bridge.emit_status(status(VesselState.RUNNING, mission_id))
    fake_bridge.raise_timeout = True

    resp = await send(auth_client, "ESTOP")

    assert resp.status_code == 504
    assert "E-Stop 未確認" in resp.json()["error"]["message"]
    assert len(fake_bridge.sent_commands) > 1
    [record] = await mission_commands(app, auth_client, mission_id)
    assert record["accepted"] is False
    # 沒有確認停船，不能擅自把任務標記為中止
    assert await mission_status(auth_client, mission_id) == "RUNNING"


# 以下直接測 service，不需要資料庫


class ScriptedBridge(FakeBridge):
    """依序執行指定行為：error、reject、ok、hang，或延遲幾秒後成功。"""

    def __init__(self, *script: str | float) -> None:
        super().__init__()
        self.script = list(script)
        self.sent_at: list[float] = []

    async def send_command(self, command: CommandType, timeout_sec: float) -> BridgeCommandResult:
        self.sent_commands.append(command)
        self.sent_at.append(asyncio.get_running_loop().time())
        step = self.script.pop(0) if len(self.script) > 1 else self.script[0]
        if step == "error":
            raise ConnectionError("send failed")
        if step == "hang":
            await asyncio.Event().wait()
        if step == "reject":
            return BridgeCommandResult(False, "拒絕", VesselState.RUNNING)
        if isinstance(step, float):
            await asyncio.sleep(step)
        return BridgeCommandResult(True, "ok", VesselState.ESTOP_LOCKED)


def broken_uow() -> UnitOfWork:
    raise ConnectionError("database is down")


def make_service(bridge: FakeBridge, uow=broken_uow, **overrides: float) -> CommandService:  # type: ignore[no-untyped-def]
    settings = Settings(**overrides)  # type: ignore[arg-type]
    vessel = VesselStateService(Hub(), 3.0)
    return CommandService(settings, bridge, uow, vessel, MissionTracker(uow))


async def test_estop_resends_every_200ms_for_at_most_2_seconds() -> None:
    bridge = ScriptedBridge("error")
    service = make_service(bridge)
    loop = asyncio.get_running_loop()
    started = loop.time()

    with pytest.raises(VesselTimeoutError):
        await service.execute(CommandType.ESTOP, 1)

    assert 1.9 <= loop.time() - started < 2.3
    assert len(bridge.sent_commands) == 10
    gaps = [b - a for a, b in zip(bridge.sent_at, bridge.sent_at[1:], strict=False)]
    assert all(0.18 <= gap <= 0.3 for gap in gaps)
    await service.drain()


async def test_estop_gives_up_within_limit_when_bridge_hangs() -> None:
    service = make_service(ScriptedBridge("hang"))
    loop = asyncio.get_running_loop()
    started = loop.time()

    with pytest.raises(VesselTimeoutError):
        await service.execute(CommandType.ESTOP, 1)

    assert loop.time() - started < 2.3
    await service.drain()


@pytest.mark.parametrize("first", ["error", "reject", "hang"])
async def test_estop_succeeds_on_retry(first: str) -> None:
    bridge = ScriptedBridge(first, first, "ok")
    service = make_service(bridge)

    result = await service.execute(CommandType.ESTOP, 1)

    assert result.accepted
    assert len(bridge.sent_commands) == 3
    await service.drain()


async def test_estop_accepts_a_reply_slower_than_the_retry_interval() -> None:
    bridge = ScriptedBridge(0.5, "hang")
    service = make_service(bridge)

    result = await service.execute(CommandType.ESTOP, 1)

    assert result.accepted
    assert 400 <= result.latency_ms < 800
    await service.drain()


async def test_estop_is_not_delayed_by_a_stuck_database() -> None:
    class StuckUow:
        async def __aenter__(self) -> None:
            await asyncio.sleep(1)
            raise ConnectionError("database timeout")

        async def __aexit__(self, *_: object) -> None:
            return None

    service = make_service(ScriptedBridge("ok"), uow=StuckUow)

    result = await asyncio.wait_for(service.execute(CommandType.ESTOP, 1), 0.2)

    assert result.accepted
    assert result.latency_ms < 200
    await service.drain()


async def test_estop_does_not_wait_for_a_pending_command() -> None:
    bridge = ScriptedBridge("hang", "ok")
    service = make_service(bridge, command_timeout_sec=1.0)
    stop = asyncio.create_task(service.execute(CommandType.STOP, 1))
    await asyncio.sleep(0.01)

    result = await asyncio.wait_for(service.execute(CommandType.ESTOP, 1), 0.2)

    assert result.accepted
    assert not stop.done()
    with pytest.raises(VesselTimeoutError):
        await stop
    await service.drain()


async def test_normal_command_result_survives_database_failure() -> None:
    service = make_service(ScriptedBridge("ok"))
    service._vessel.status = status(VesselState.RUNNING)

    result = await service.execute(CommandType.STOP, 1)

    assert result.accepted
