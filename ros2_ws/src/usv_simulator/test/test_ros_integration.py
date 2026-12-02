"""模擬節點 ↔ 後端 RosBridge 的整合測試：實際走 DDS，驗證 QoS 相容與訊息轉換。

需要 ROS 2 與後端套件；沒有時整個檔案跳過。
"""

import asyncio
import os
import threading
import time
from collections.abc import Awaitable, Callable, Iterator

import pytest

pytest.importorskip("rclpy")
pytest.importorskip("usv_interfaces")
pytest.importorskip("app.ros.bridge_node")

# 用獨立的 domain，避免和 compose 裡正在跑的節點互相干擾
os.environ["ROS_DOMAIN_ID"] = str(50 + os.getpid() % 50)

import rclpy  # noqa: E402
from app.ros.bridge_node import RosBridge  # noqa: E402
from app.ros.protocol import WaypointData  # noqa: E402
from app.schemas.enums import CommandType, VesselState  # noqa: E402
from app.schemas.ws import StatusMessage, TelemetryMessage  # noqa: E402
from rclpy.executors import SingleThreadedExecutor  # noqa: E402
from rclpy.parameter import Parameter  # noqa: E402
from usv_simulator.simulator_node import SimulatorNode  # noqa: E402

WAYPOINTS = [WaypointData(25.165, 121.78, 2.0, 0.0)]


class Recorder:
    def __init__(self) -> None:
        self.telemetry: list[TelemetryMessage] = []
        self.statuses: list[StatusMessage] = []

    async def on_telemetry(self, message: TelemetryMessage) -> None:
        self.telemetry.append(message)

    async def on_status(self, message: StatusMessage) -> None:
        self.statuses.append(message)


async def wait_until(condition: Callable[[], bool], timeout: float = 10.0) -> None:
    deadline = time.monotonic() + timeout
    while True:
        if condition():
            return
        assert time.monotonic() < deadline, "等待逾時"
        await asyncio.sleep(0.05)


class SimulatorThread:
    def __init__(self) -> None:
        self._context = rclpy.Context()
        rclpy.init(context=self._context)
        self.node = SimulatorNode(context=self._context)
        self._executor = SingleThreadedExecutor(context=self._context)
        self._executor.add_node(self.node)
        self._thread = threading.Thread(target=self._executor.spin, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._executor.shutdown()
        self._thread.join(timeout=2.0)
        self.node.destroy_node()
        rclpy.shutdown(context=self._context)


@pytest.fixture
def simulator() -> Iterator[SimulatorThread]:
    thread = SimulatorThread()
    yield thread
    thread.stop()


def run_with_bridge(scenario: Callable[[RosBridge, Recorder], Awaitable[None]]) -> None:
    async def main() -> None:
        bridge = RosBridge(heartbeat_hz=2.0)
        recorder = Recorder()
        bridge.set_listeners(recorder.on_telemetry, recorder.on_status)
        await bridge.start()
        try:
            await scenario(bridge, recorder)
        finally:
            await bridge.stop()

    asyncio.run(main())


def test_telemetry_and_status_reach_the_bridge(simulator: SimulatorThread) -> None:
    async def scenario(_bridge: RosBridge, recorder: Recorder) -> None:
        await wait_until(lambda: recorder.statuses and len(recorder.telemetry) >= 5)
        first = len(recorder.telemetry)
        await asyncio.sleep(2.0)
        # 5Hz（FR-12）
        assert 8 <= len(recorder.telemetry) - first <= 12
        latest = recorder.telemetry[-1]
        assert latest.lat == pytest.approx(25.16)
        assert latest.battery_pct == pytest.approx(100.0)
        assert latest.ts.utcoffset().total_seconds() == 0
        assert abs(latest.ts.timestamp() - time.time()) < 0.5
        status = recorder.statuses[-1]
        assert status.state is VesselState.IDLE
        assert status.mission_id is None
        assert status.current_waypoint is None

    run_with_bridge(scenario)


def test_mission_and_command_round_trip(simulator: SimulatorThread) -> None:
    async def scenario(bridge: RosBridge, recorder: Recorder) -> None:
        rejected = await bridge.send_command(CommandType.START, 2.0)
        assert not rejected.accepted
        assert rejected.message
        assert rejected.state is VesselState.IDLE

        assert (await bridge.set_mission(3, True, WAYPOINTS, 2.0)).accepted
        for command, state in [
            (CommandType.START, VesselState.RUNNING),
            (CommandType.STOP, VesselState.PAUSED),
            (CommandType.RESUME, VesselState.RUNNING),
        ]:
            result = await bridge.send_command(command, 1.0)
            assert (result.accepted, result.state) == (True, state)

        await wait_until(lambda: recorder.statuses[-1].state is VesselState.RUNNING)
        assert recorder.statuses[-1].mission_id == 3
        assert recorder.statuses[-1].current_waypoint == 0
        assert recorder.statuses[-1].is_loop
        assert not (await bridge.set_mission(4, False, WAYPOINTS, 1.0)).accepted

        started = time.monotonic()
        results = await asyncio.gather(
            *(bridge.send_command(CommandType.ESTOP, 1.0) for _ in range(5))
        )
        # NFR-02
        assert time.monotonic() - started < 0.2
        assert all(r.accepted and r.state is VesselState.ESTOP_LOCKED for r in results)
        reset = await bridge.send_command(CommandType.RESET_ESTOP, 1.0)
        assert (reset.accepted, reset.state) == (True, VesselState.IDLE)

    run_with_bridge(scenario)


def test_low_battery_parameter_triggers_auto_stop(simulator: SimulatorThread) -> None:
    async def scenario(bridge: RosBridge, recorder: Recorder) -> None:
        await bridge.set_mission(1, False, WAYPOINTS, 2.0)
        await bridge.send_command(CommandType.START, 1.0)
        # 整數值也要能設定
        result = simulator.node.set_parameters([Parameter("battery_pct", value=9)])
        assert result[0].successful
        await wait_until(lambda: recorder.statuses[-1].reason == "low_battery")
        assert recorder.statuses[-1].state is VesselState.PAUSED
        invalid = Parameter("battery_pct", value=150)
        assert not simulator.node.set_parameters([invalid])[0].successful

    run_with_bridge(scenario)


def test_stopping_the_bridge_makes_the_vessel_stop(simulator: SimulatorThread) -> None:
    async def scenario(bridge: RosBridge, recorder: Recorder) -> None:
        await bridge.set_mission(1, False, WAYPOINTS, 2.0)
        await bridge.send_command(CommandType.START, 1.0)
        # 心跳持續時，超過逾時門檻也不會停
        await asyncio.sleep(6.0)
        assert recorder.statuses[-1].state is VesselState.RUNNING
        await bridge.stop()

        await asyncio.sleep(6.0)
        reconnected = RosBridge(heartbeat_hz=2.0)
        after = Recorder()
        reconnected.set_listeners(after.on_telemetry, after.on_status)
        await reconnected.start()
        try:
            await wait_until(lambda: bool(after.statuses))
            assert after.statuses[-1].reason == "heartbeat_timeout"
            await asyncio.sleep(1.5)
            # 恢復連線後不會自動續航（FR-42）
            assert after.statuses[-1].state is VesselState.PAUSED
        finally:
            await reconnected.stop()

    run_with_bridge(scenario)


def test_service_calls_time_out_without_a_vessel() -> None:
    async def scenario(bridge: RosBridge, _recorder: Recorder) -> None:
        with pytest.raises(TimeoutError):
            await bridge.send_command(CommandType.ESTOP, 0.3)
        with pytest.raises(TimeoutError):
            await bridge.set_mission(1, False, WAYPOINTS, 0.3)

    run_with_bridge(scenario)


def test_unresponsive_vessel_times_out(simulator: SimulatorThread) -> None:
    async def scenario(bridge: RosBridge, recorder: Recorder) -> None:
        await wait_until(lambda: bool(recorder.statuses))
        assert (await bridge.send_command(CommandType.ESTOP, 2.0)).accepted
        # 服務仍在 discovery 中，但節點不再處理請求
        simulator._executor.shutdown()
        with pytest.raises(TimeoutError):
            await bridge.send_command(CommandType.ESTOP, 0.3)

    run_with_bridge(scenario)
