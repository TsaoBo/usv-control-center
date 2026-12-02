"""狀態轉換表（architecture.md 第 5 節）與航線載入（FR-21、22、25、30–35）。"""

import pytest
from usv_simulator.state_machine import Command, State, StateMachine, Waypoint

WAYPOINTS = [Waypoint(25.161, 121.78, 2.0, 0.0), Waypoint(25.162, 121.78, 1.5, 10.0)]

# （起始狀態, 指令）→ 結果狀態；不在表中的組合一律拒絕且狀態不變
TRANSITIONS = {
    (State.IDLE, Command.START): State.RUNNING,
    (State.IDLE, Command.ESTOP): State.ESTOP_LOCKED,
    (State.RUNNING, Command.STOP): State.PAUSED,
    (State.RUNNING, Command.ESTOP): State.ESTOP_LOCKED,
    (State.PAUSED, Command.RESUME): State.RUNNING,
    (State.PAUSED, Command.ESTOP): State.ESTOP_LOCKED,
    (State.ESTOP_LOCKED, Command.RESET_ESTOP): State.IDLE,
    (State.ESTOP_LOCKED, Command.ESTOP): State.ESTOP_LOCKED,
}


def machine_in(state: State, is_loop: bool = False) -> StateMachine:
    machine = StateMachine()
    assert machine.load_mission(7, is_loop, WAYPOINTS)[0]
    path = {
        State.IDLE: [],
        State.RUNNING: [Command.START],
        State.PAUSED: [Command.START, Command.STOP],
        State.ESTOP_LOCKED: [Command.ESTOP],
    }[state]
    for command in path:
        assert machine.handle(command)[0]
    assert machine.state is state
    return machine


@pytest.mark.parametrize("state", list(State))
@pytest.mark.parametrize("command", list(Command))
def test_transition_table(state: State, command: Command) -> None:
    machine = machine_in(state)
    accepted, message, new_state = machine.handle(command)

    assert accepted == ((state, command) in TRANSITIONS)
    assert new_state == machine.state == TRANSITIONS.get((state, command), state)
    assert message


def test_estop_is_accepted_without_a_mission() -> None:
    machine = StateMachine()
    assert machine.handle(Command.ESTOP)[0]
    assert machine.state is State.ESTOP_LOCKED


def test_start_without_mission_is_rejected_with_reason() -> None:
    accepted, message, state = StateMachine().handle(Command.START)
    assert not accepted
    assert "尚未上傳航線" in message
    assert state is State.IDLE


def test_locked_rejection_message() -> None:
    assert machine_in(State.ESTOP_LOCKED).handle(Command.START)[1] == "鎖定中，無法啟動"


def test_unknown_command_is_rejected() -> None:
    machine = StateMachine()
    assert not machine.handle(99)[0]
    assert machine.state is State.IDLE


def test_stop_and_resume_keep_progress() -> None:
    machine = machine_in(State.RUNNING)
    machine.advance_waypoint()
    machine.handle(Command.STOP)
    assert machine.current_waypoint == 1
    machine.handle(Command.RESUME)
    assert machine.current_waypoint == 1


def test_estop_aborts_mission_and_reset_requires_new_upload() -> None:
    machine = machine_in(State.RUNNING)
    machine.handle(Command.ESTOP)
    assert (machine.mission_id, machine.current_waypoint) == (7, -1)
    assert machine.handle(Command.RESET_ESTOP)[0]
    assert not machine.handle(Command.START)[0]


def test_non_loop_mission_completes_to_idle() -> None:
    machine = machine_in(State.RUNNING)
    machine.advance_waypoint()
    machine.advance_waypoint()
    assert machine.state is State.IDLE
    assert machine.reason == "mission_completed"
    assert (machine.mission_id, machine.current_waypoint) == (7, -1)
    assert not machine.handle(Command.START)[0]


def test_loop_mission_returns_to_first_waypoint() -> None:
    machine = machine_in(State.RUNNING, is_loop=True)
    machine.advance_waypoint()
    machine.advance_waypoint()
    assert machine.state is State.RUNNING
    assert machine.current_waypoint == 0


@pytest.mark.parametrize("state", [State.RUNNING, State.PAUSED, State.ESTOP_LOCKED])
def test_upload_only_in_idle(state: State) -> None:
    machine = machine_in(state)
    accepted, message = machine.load_mission(8, False, WAYPOINTS)
    assert not accepted
    assert "無法上傳航線" in message
    assert machine.mission_id == 7


@pytest.mark.parametrize(
    "waypoint",
    [
        Waypoint(91.0, 121.0, 2.0, 0.0),
        Waypoint(25.0, 181.0, 2.0, 0.0),
        Waypoint(25.0, 121.0, 0.05, 0.0),
        Waypoint(25.0, 121.0, 3.1, 0.0),
        Waypoint(25.0, 121.0, float("nan"), 0.0),
        Waypoint(25.0, 121.0, 2.0, -1.0),
        Waypoint(25.0, 121.0, 2.0, 601.0),
        Waypoint(25.0, 121.0, 2.0, float("nan")),
    ],
)
def test_invalid_waypoint_is_rejected(waypoint: Waypoint) -> None:
    machine = StateMachine()
    accepted, message = machine.load_mission(1, False, [WAYPOINTS[0], waypoint])
    assert not accepted
    assert "第 2 個航點" in message
    assert not machine.has_mission


def test_waypoint_limits_are_inclusive_even_as_float32() -> None:
    float32_of_point_one = 0.10000000149011612
    limits = [
        Waypoint(25.0, 121.0, float32_of_point_one, 0.0),
        Waypoint(25.0, 121.0, 3.0, 600.0),
    ]
    assert StateMachine().load_mission(1, False, limits)[0]


def test_empty_mission_and_negative_id_are_rejected() -> None:
    assert not StateMachine().load_mission(1, False, [])[0]
    assert not StateMachine().load_mission(-1, False, WAYPOINTS)[0]


@pytest.mark.parametrize("state", [State.IDLE, State.PAUSED, State.ESTOP_LOCKED])
def test_auto_stop_only_affects_running(state: State) -> None:
    machine = machine_in(state)
    assert not machine.auto_stop("low_battery")
    assert machine.state is state
