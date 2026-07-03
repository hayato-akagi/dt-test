import pytest

from app.logic.time_calc import estimate_move_duration
from app.models.recipe import ActionType


def test_estimate_move_duration_zero_distance_returns_base_time() -> None:
    duration = estimate_move_duration(0.0, ActionType.MOVE_JOINT)
    assert duration == pytest.approx(0.5)


def test_estimate_move_duration_scales_with_distance() -> None:
    short = estimate_move_duration(1.0, ActionType.MOVE_JOINT)
    long = estimate_move_duration(2.0, ActionType.MOVE_JOINT)
    assert long > short


def test_estimate_move_duration_transport_uses_its_own_speed_profile() -> None:
    move_joint = estimate_move_duration(3.0, ActionType.MOVE_JOINT)
    transport = estimate_move_duration(3.0, ActionType.TRANSPORT)
    assert move_joint != transport


def test_estimate_move_duration_negative_distance_raises() -> None:
    with pytest.raises(ValueError):
        estimate_move_duration(-1.0, ActionType.MOVE_JOINT)
