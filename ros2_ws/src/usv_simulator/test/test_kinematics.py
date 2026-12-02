import pytest
from usv_simulator import kinematics
from usv_simulator.kinematics import HoldTimer, Pose


def test_distance_and_bearing() -> None:
    distance, bearing = kinematics.distance_bearing(25.0, 121.0, 25.001, 121.0)
    assert distance == pytest.approx(111.2, abs=0.5)
    assert bearing == pytest.approx(0.0, abs=0.01)
    assert kinematics.distance_bearing(25.0, 121.0, 25.0, 121.001)[1] == pytest.approx(90.0, 0.01)
    assert kinematics.distance_bearing(25.0, 121.0, 25.0, 120.999)[1] == pytest.approx(270.0, 0.01)


def test_heading_error_takes_the_short_way() -> None:
    assert kinematics.heading_error(350.0, 10.0) == pytest.approx(20.0)
    assert kinematics.heading_error(10.0, 350.0) == pytest.approx(-20.0)


def test_acceleration_and_turn_rate_are_limited() -> None:
    pose = Pose(25.0, 121.0)
    kinematics.step(pose, 3.0, 90.0, 1.0)
    assert pose.speed_mps == pytest.approx(kinematics.ACCEL_MPS2)
    assert pose.heading_deg == pytest.approx(kinematics.MAX_TURN_RATE_DPS)


def test_deceleration_keeps_heading_and_does_not_reverse() -> None:
    pose = Pose(25.0, 121.0, heading_deg=45.0, speed_mps=0.2)
    kinematics.step(pose, 0.0, None, 1.0)
    assert pose.speed_mps == 0.0
    assert pose.heading_deg == 45.0


def test_moving_north_increases_latitude_only() -> None:
    pose = Pose(25.0, 121.0, speed_mps=3.0)
    kinematics.step(pose, 3.0, None, 1.0)
    distance, _ = kinematics.distance_bearing(25.0, 121.0, pose.lat, pose.lon)
    assert distance == pytest.approx(3.0, abs=0.01)
    assert pose.lat > 25.0
    assert pose.lon == pytest.approx(121.0)


def test_speed_is_reduced_when_target_is_inside_turning_circle() -> None:
    assert kinematics.guidance_speed(3.0, 200.0, 90.0, stop_at_target=False) == 3.0
    assert kinematics.guidance_speed(3.0, 8.0, 90.0, stop_at_target=False) < 1.5


def test_braking_before_a_hold_waypoint() -> None:
    assert kinematics.guidance_speed(3.0, 100.0, 0.0, stop_at_target=True) == 3.0
    near = kinematics.guidance_speed(3.0, kinematics.ARRIVAL_RADIUS_M, 0.0, stop_at_target=True)
    assert near == kinematics.APPROACH_SPEED_MPS


def test_hold_timer_counts_only_after_the_vessel_stops() -> None:
    hold = HoldTimer()
    assert not hold.update(1.0, 0.5, 10.0)
    assert not hold.update(1.0, 0.0, 0.6)
    assert hold.update(1.0, 0.0, 0.4)


def test_no_hold_completes_immediately() -> None:
    assert HoldTimer().update(0.0, 3.0, 0.2)
