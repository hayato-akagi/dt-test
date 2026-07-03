import pytest

from app.logic.dependency_resolver import CyclicDependencyError, resolve
from app.models.recipe import ActionType, TimelineEvent


def _event(event_id: str, actor: str, duration_sec: float, depends_on: list[str] | None = None) -> TimelineEvent:
    return TimelineEvent(
        event_id=event_id,
        depends_on=depends_on or [],
        time_offset=None,
        duration_sec=duration_sec,
        actor=actor,
        action=ActionType.MOVE_JOINT,
        target=None,
        params={},
    )


def test_resolve_simple_chain_uses_explicit_depends_on() -> None:
    events = [
        _event("a", "robot1", 2.0),
        _event("b", "robot1", 3.0, depends_on=["a"]),
    ]

    resolved = {e.event_id: e for e in resolve(events)}

    assert resolved["a"].time_offset == 0.0
    assert resolved["b"].time_offset == 2.0


def test_resolve_empty_depends_on_chains_to_previous_same_actor_event() -> None:
    events = [
        _event("a", "robot1", 2.0),
        _event("b", "robot1", 3.0),  # depends_on=[] -> 暗黙的にaへチェーン
    ]

    resolved = {e.event_id: e for e in resolve(events)}

    assert resolved["a"].time_offset == 0.0
    assert resolved["b"].time_offset == 2.0


def test_resolve_multiple_depends_on_uses_max_completion_time() -> None:
    events = [
        _event("a", "robot1", 2.0),
        _event("b", "robot2", 5.0),
        _event("join", "robot1", 1.0, depends_on=["a", "b"]),
    ]

    resolved = {e.event_id: e for e in resolve(events)}

    assert resolved["a"].time_offset == 0.0
    assert resolved["b"].time_offset == 0.0
    # join は a(完了2.0) と b(完了5.0) の最大値である5.0を起点とする
    assert resolved["join"].time_offset == 5.0


def test_resolve_parallel_actors_may_overlap() -> None:
    events = [
        _event("a", "robot1", 2.0),
        _event("b", "robot2", 2.0),
    ]

    resolved = {e.event_id: e for e in resolve(events)}

    # 異なるactorで依存関係がなければ同じtime_offsetになってよい（並列動作）
    assert resolved["a"].time_offset == resolved["b"].time_offset == 0.0


def test_resolve_cyclic_dependency_raises() -> None:
    events = [
        _event("a", "robot1", 1.0, depends_on=["b"]),
        _event("b", "robot1", 1.0, depends_on=["a"]),
    ]

    with pytest.raises(CyclicDependencyError):
        resolve(events)


def test_resolve_unknown_dependency_raises_value_error() -> None:
    events = [_event("a", "robot1", 1.0, depends_on=["does_not_exist"])]

    with pytest.raises(ValueError):
        resolve(events)
