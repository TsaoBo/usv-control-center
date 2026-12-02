"""整艘船的行為：航行、停留、循環、停止、E-Stop、低電量與心跳逾時。時間用模擬的快轉。"""

import math
import random
from collections.abc import Callable

import pytest
from usv_simulator import kinematics
from usv_simulator.simulation import START_LAT, START_LON, Simulation
from usv_simulator.state_machine import Command, State, Waypoint

DT = 0.2


def offset(north_m: float, east_m: float, speed: float = 2.0, hold: float = 0.0) -> Waypoint:
    lat = START_LAT + math.degrees(north_m / 6_371_000.0)
    lon = START_LON + math.degrees(east_m / (6_371_000.0 * math.cos(math.radians(START_LAT))))
    return Waypoint(lat, lon, speed, hold)


class Clock:
    def __init__(self, sim: Simulation) -> None:
        self.sim = sim
        self.now = 0.0

    def run(self, seconds: float, heartbeat: bool = True) -> None:
        for _ in range(round(seconds / DT)):
            self.now += DT
            if heartbeat:
                self.sim.heartbeat(self.now)
            self.sim.tick(self.now, DT)

    def run_until(self, condition: Callable[[], bool], limit: float = 600.0) -> float:
        started = self.now
        while not condition():
            assert self.now - started < limit, "條件一直沒有成立"
            self.run(DT)
        return self.now - started


def started(waypoints: list[Waypoint], is_loop: bool = False) -> Clock:
    sim = Simulation(now=0.0)
    assert sim.set_mission(1, is_loop, waypoints)[0]
    assert sim.command(Command.START)[0]
    return Clock(sim)


def wait_for_waypoint(clock: Clock, index: int, limit: float = 600.0) -> None:
    clock.run_until(lambda: clock.sim.machine.current_waypoint == index, limit)


def distance_to(sim: Simulation, waypoint: Waypoint) -> float:
    return kinematics.distance_bearing(sim.pose.lat, sim.pose.lon, waypoint.lat, waypoint.lon)[0]


def test_visits_every_waypoint_then_returns_to_idle() -> None:
    route = [offset(60, 0), offset(60, 60), offset(0, 60)]
    clock = started(route)
    for index in (1, 2):
        wait_for_waypoint(clock, index)
        assert distance_to(clock.sim, route[index - 1]) <= kinematics.ARRIVAL_RADIUS_M + 1.0
    clock.run_until(lambda: clock.sim.machine.state is State.IDLE)
    assert clock.sim.machine.reason == "mission_completed"
    assert distance_to(clock.sim, route[2]) <= kinematics.ARRIVAL_RADIUS_M + 1.0
    clock.run(10)
    assert clock.sim.pose.speed_mps == 0.0


def test_sails_at_the_waypoint_speed() -> None:
    clock = started([offset(200, 0, speed=1.5)])
    clock.run(20)
    assert clock.sim.pose.speed_mps == pytest.approx(1.5)


def test_holds_for_the_configured_time() -> None:
    clock = started([offset(30, 0, hold=10.0), offset(90, 0)])
    clock.run_until(lambda: distance_to(clock.sim, offset(30, 0)) <= kinematics.ARRIVAL_RADIUS_M)
    clock.run_until(lambda: clock.sim.pose.speed_mps == 0.0)
    held = clock.run_until(lambda: clock.sim.machine.current_waypoint == 1)
    assert held == pytest.approx(10.0, abs=2 * DT)


def test_remaining_hold_time_survives_stop_and_resume() -> None:
    clock = started([offset(30, 0, hold=10.0), offset(90, 0)])
    clock.run_until(lambda: clock.sim.pose.speed_mps == 0.0 and clock.now > 5)
    clock.run(6)
    clock.sim.command(Command.STOP)
    clock.run(60)
    assert clock.sim.machine.current_waypoint == 0
    clock.sim.command(Command.RESUME)
    remaining = clock.run_until(lambda: clock.sim.machine.current_waypoint == 1)
    assert remaining < 5.0


def test_loop_goes_back_to_the_first_waypoint() -> None:
    clock = started([offset(40, 0), offset(40, 40)], is_loop=True)
    for index in (1, 0, 1, 0):
        wait_for_waypoint(clock, index)
    assert clock.sim.machine.state is State.RUNNING


@pytest.mark.parametrize("is_loop", [False, True])
def test_waypoints_inside_the_turning_circle_are_still_reached(is_loop: bool) -> None:
    rng = random.Random(1)
    for _ in range(100):
        route = [offset(rng.uniform(-20, 20), rng.uniform(-20, 20), speed=3.0) for _ in range(3)]
        clock = started(route, is_loop)
        clock.sim.pose.speed_mps = 3.0
        clock.sim.pose.heading_deg = rng.uniform(0, 360)
        for index in (1, 2):
            wait_for_waypoint(clock, index, limit=120)


def test_stop_decelerates_and_resume_continues_to_the_same_waypoint() -> None:
    clock = started([offset(300, 0)])
    clock.run(20)
    clock.sim.command(Command.STOP)
    clock.run(DT)
    assert 0.0 < clock.sim.pose.speed_mps < 2.0
    clock.run(5)
    assert clock.sim.pose.speed_mps == 0.0
    assert clock.sim.machine.current_waypoint == 0

    stopped_at = distance_to(clock.sim, offset(300, 0))
    clock.sim.command(Command.RESUME)
    clock.run(10)
    assert distance_to(clock.sim, offset(300, 0)) < stopped_at


@pytest.mark.parametrize("before", [[], [Command.STOP]])
def test_estop_zeroes_speed_immediately(before: list[Command]) -> None:
    clock = started([offset(300, 0)])
    clock.run(20)
    for command in before:
        clock.sim.command(command)
    assert clock.sim.pose.speed_mps > 0
    assert clock.sim.command(Command.ESTOP)[0]
    assert clock.sim.pose.speed_mps == 0.0
    position = (clock.sim.pose.lat, clock.sim.pose.lon)
    clock.run(5)
    assert (clock.sim.pose.lat, clock.sim.pose.lon) == position


@pytest.mark.parametrize(("battery", "state"), [(15.0, State.RUNNING), (9.0, State.PAUSED)])
def test_low_battery_auto_stop(battery: float, state: State) -> None:
    clock = started([offset(300, 0)])
    clock.run(10)
    clock.sim.battery.set(battery)
    clock.run(1)
    assert clock.sim.machine.state is state
    if state is State.PAUSED:
        assert clock.sim.machine.reason == "low_battery"


def test_resume_with_critical_battery_stops_again() -> None:
    clock = started([offset(300, 0)])
    clock.sim.battery.set(9.0)
    clock.run(1)
    assert clock.sim.command(Command.RESUME)[0]
    clock.run(DT)
    assert clock.sim.machine.state is State.PAUSED


def test_heartbeat_timeout_stops_and_never_resumes_by_itself() -> None:
    clock = started([offset(300, 0)])
    clock.run(10)
    clock.run(4.8, heartbeat=False)
    assert clock.sim.machine.state is State.RUNNING
    clock.run(0.6, heartbeat=False)
    assert clock.sim.machine.state is State.PAUSED
    assert clock.sim.machine.reason == "heartbeat_timeout"

    clock.run(30)
    assert clock.sim.machine.state is State.PAUSED
    assert clock.sim.pose.speed_mps == 0.0
    assert clock.sim.command(Command.RESUME)[0]
    clock.run(5)
    assert clock.sim.machine.state is State.RUNNING


def test_never_receiving_a_heartbeat_counts_as_lost() -> None:
    clock = started([offset(300, 0)])
    clock.run(5.4, heartbeat=False)
    assert clock.sim.machine.state is State.PAUSED


def test_new_mission_does_not_inherit_hold_progress() -> None:
    clock = started([offset(10, 0, hold=100.0)])
    clock.run(30)
    clock.sim.command(Command.ESTOP)
    clock.sim.command(Command.RESET_ESTOP)
    assert clock.sim.set_mission(2, False, [offset(200, 0)])[0]
    clock.sim.command(Command.START)
    clock.run(10)
    assert clock.sim.pose.speed_mps > 0
