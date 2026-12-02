import pytest
from usv_simulator.battery import Battery


def test_full_battery_lasts_about_an_hour_at_max_speed() -> None:
    battery = Battery()
    for _ in range(1800):
        battery.drain(3.0, 1.0)
    assert battery.pct == pytest.approx(50.0)
    for _ in range(1800):
        battery.drain(3.0, 1.0)
    assert battery.pct == pytest.approx(0.0, abs=1e-6)


def test_drain_is_linear_in_speed_and_zero_when_stopped() -> None:
    battery = Battery()
    battery.drain(0.0, 3600.0)
    assert battery.pct == 100.0
    battery.drain(1.5, 3600.0)
    assert battery.pct == pytest.approx(50.0)


def test_never_below_zero() -> None:
    battery = Battery(1.0)
    battery.drain(3.0, 3600.0)
    assert battery.pct == 0.0


def test_set_validates_range() -> None:
    battery = Battery()
    battery.set(9)
    assert battery.pct == 9.0
    for invalid in (-1, 101, float("nan")):
        with pytest.raises(ValueError):
            battery.set(invalid)
    assert battery.pct == 9.0
