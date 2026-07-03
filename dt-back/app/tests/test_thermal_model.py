import pytest

from app.logic.thermal_model import estimate_wait_duration


def test_estimate_wait_duration_already_at_target_returns_zero() -> None:
    assert estimate_wait_duration(50.0, 50.0) == 0.0


def test_estimate_wait_duration_within_tolerance_returns_zero() -> None:
    duration = estimate_wait_duration(49.8, 50.0, {"tolerance_c": 0.5})
    assert duration == 0.0


def test_estimate_wait_duration_positive_delta_returns_positive_duration() -> None:
    duration = estimate_wait_duration(20.0, 60.0, {"heating_rate_per_sec": 0.01, "tolerance_c": 0.5})
    assert duration > 0.0


def test_estimate_wait_duration_higher_rate_reduces_duration() -> None:
    slow = estimate_wait_duration(20.0, 60.0, {"heating_rate_per_sec": 0.01})
    fast = estimate_wait_duration(20.0, 60.0, {"heating_rate_per_sec": 0.05})
    assert fast < slow


def test_estimate_wait_duration_invalid_rate_raises() -> None:
    with pytest.raises(ValueError):
        estimate_wait_duration(20.0, 60.0, {"heating_rate_per_sec": 0.0})


def test_estimate_wait_duration_invalid_tolerance_raises() -> None:
    with pytest.raises(ValueError):
        estimate_wait_duration(20.0, 60.0, {"tolerance_c": 0.0})
