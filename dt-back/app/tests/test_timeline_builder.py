from app.logic.dependency_resolver import resolve
from app.logic.timeline_builder import (
    build_unit123_transfer_objects,
    build_unit123_transfer_process,
)
from app.models.recipe import ActionType


def test_build_unit123_transfer_process_time_offsets_are_unresolved() -> None:
    events = build_unit123_transfer_process({})

    assert len(events) > 0
    assert all(event.time_offset is None for event in events)


def test_build_unit123_transfer_process_contains_expected_action_sequence() -> None:
    events = build_unit123_transfer_process({})
    actions = [event.action for event in events]

    # ①〜⑥工程で使われるaction種別が一通り含まれること
    assert ActionType.MOVE_JOINT in actions
    assert ActionType.GRASP in actions
    assert ActionType.RELEASE in actions
    assert ActionType.TOOL_CHANGE in actions
    assert ActionType.TRANSPORT in actions

    # ④工程：robot2のツールチェンジはhandA→handBの順で2回発生する
    tool_changes = [event for event in events if event.action == ActionType.TOOL_CHANGE]
    assert [tc.params["hand_type"] for tc in tool_changes] == ["handA", "handB"]

    # ②⑥工程：搬送台の移動はunit1->unit2、unit2->unit3の順
    transports = [event for event in events if event.action == ActionType.TRANSPORT]
    assert [(t.params["from"], t.params["to"]) for t in transports] == [
        ("unit1", "unit2"),
        ("unit2", "unit3"),
    ]


def test_build_unit123_transfer_process_has_join_point_for_stage_arrival() -> None:
    events = build_unit123_transfer_process({})
    by_id = {event.event_id: event for event in events}

    # robot2がstage1からpart1を掴む直前のgraspイベントは、
    # robot2自身の接近動作とstage1の到着(transport)の両方に依存すること
    grasp_events = [e for e in events if e.action == ActionType.GRASP and e.actor == "robot2"]
    first_grasp = grasp_events[0]
    assert len(first_grasp.depends_on) >= 2

    depended_actors = {by_id[dep_id].actor for dep_id in first_grasp.depends_on}
    assert "robot2" in depended_actors
    assert "stage1" in depended_actors


def test_build_unit123_transfer_process_resolves_without_error() -> None:
    events = build_unit123_transfer_process({})
    resolved = resolve(events)

    assert all(event.time_offset is not None for event in resolved)
    total_duration = max(event.time_offset + event.duration_sec for event in resolved)
    assert total_duration > 0


def test_build_unit123_transfer_objects_contains_expected_entities() -> None:
    objects = build_unit123_transfer_objects()
    object_ids = {obj.object_id for obj in objects}

    assert {"robot1", "robot2", "part1", "stage1", "stage2", "shelf1", "shelf2"} <= object_ids
