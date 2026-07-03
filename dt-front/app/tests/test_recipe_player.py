"""recipe_player.RecipePlayer のユニットテスト（dt-front/README.md 6節）。

ブラウザ描画は対象外とし、`time_offset`順の状態更新・親子関係切替・
色切替・座標補間・倍速/一時停止の時間進行ロジックのみを検証する。
"""

from __future__ import annotations

import pytest

from app.playback.recipe_player import HAND_COLORS, RecipePlayer

STATIC_POSITIONS = {
    "unit1": (-2.5, 2.5, 0.0),
    "unit2": (0.0, 0.0, 0.0),
    "unit3": (2.5, 2.5, 0.0),
}


def _pose(position=(0.0, 0.0, 0.0)):
    return {"position": list(position), "rotation": [0.0, 0.0, 0.0, 1.0]}


def _object(object_id, type_, initial_parent=None, position=(0.0, 0.0, 0.0)):
    return {
        "object_id": object_id,
        "type": type_,
        "initial_parent": initial_parent,
        "initial_pose": _pose(position),
    }


def _event(event_id, action, actor, time_offset, duration_sec, target=None, params=None, depends_on=None):
    return {
        "event_id": event_id,
        "depends_on": depends_on or [],
        "time_offset": time_offset,
        "duration_sec": duration_sec,
        "actor": actor,
        "action": action,
        "target": target,
        "params": params or {},
    }


def _recipe(objects, timeline, total_duration_sec=None, error=None):
    return {
        "recipe_id": "rcp_test",
        "generated_at": "2026-07-02T00:00:00+09:00",
        "total_duration_sec": total_duration_sec
        if total_duration_sec is not None
        else max((e["time_offset"] + e["duration_sec"] for e in timeline), default=0.0),
        "objects": objects,
        "timeline": timeline,
        "error": error,
    }


# --- move_joint --------------------------------------------------------


def test_move_joint_interpolates_linearly_over_duration():
    objects = [_object("robot1", "robot", "unit1")]
    timeline = [
        _event("evt1", "move_joint", "robot1", 0.0, 2.0, params={"robot_joints": [0.0, 2.0, 4.0]})
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(0.0)
    assert player.get_state("robot1").joints == pytest.approx([0.0, 0.0, 0.0])

    player.seek(1.0)
    assert player.get_state("robot1").joints == pytest.approx([0.0, 1.0, 2.0])

    player.seek(2.0)
    assert player.get_state("robot1").joints == pytest.approx([0.0, 2.0, 4.0])


def test_move_joint_second_event_starts_from_previous_target():
    objects = [_object("robot1", "robot", "unit1")]
    timeline = [
        _event("evt1", "move_joint", "robot1", 0.0, 1.0, params={"robot_joints": [1.0]}),
        _event("evt2", "move_joint", "robot1", 1.0, 1.0, params={"robot_joints": [3.0]}),
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(1.5)
    assert player.get_state("robot1").joints == pytest.approx([2.0])


# --- grasp / release -----------------------------------------------------


def test_grasp_reparents_target_to_actor_at_event_start():
    objects = [
        _object("robot1", "robot", "unit1"),
        _object("part1", "workpiece", "shelf1"),
    ]
    timeline = [_event("evt1", "grasp", "robot1", 5.0, 0.5, target="part1", params={"hand_type": "handA"})]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(4.9)
    assert player.get_state("part1").parent == "shelf1"

    player.seek(5.0)
    assert player.get_state("part1").parent == "robot1"


def test_release_reparents_target_to_parent_to():
    objects = [
        _object("robot1", "robot", "unit1"),
        _object("part1", "workpiece", "robot1"),
    ]
    timeline = [
        _event("evt1", "release", "robot1", 3.0, 1.0, target="part1", params={"parent_to": "stage1"})
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(2.0)
    assert player.get_state("part1").parent == "robot1"

    player.seek(3.0)
    assert player.get_state("part1").parent == "stage1"


# --- tool_change ---------------------------------------------------------


def test_tool_change_pauses_before_switching_color():
    objects = [_object("robot2", "robot", "unit2")]
    timeline = [
        _event(
            "evt1",
            "tool_change",
            "robot2",
            0.0,
            2.0,
            params={"hand_type": "handB", "pause_sec": 1.0},
        )
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(0.5)
    assert player.get_hand_color("robot2") == HAND_COLORS["handA"]

    player.seek(1.0)
    assert player.get_hand_color("robot2") == HAND_COLORS["handB"]

    player.seek(2.0)
    assert player.get_hand_color("robot2") == HAND_COLORS["handB"]


# --- transport -------------------------------------------------------------


def test_transport_interpolates_position_between_locations():
    objects = [_object("stage1", "transport", "unit1")]
    timeline = [
        _event(
            "evt1",
            "transport",
            "stage1",
            0.0,
            4.0,
            params={"from": "unit1", "to": "unit2"},
        )
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(0.0)
    assert player.world_position("stage1") == pytest.approx(STATIC_POSITIONS["unit1"])

    player.seek(2.0)
    midpoint = tuple(
        (a + b) / 2 for a, b in zip(STATIC_POSITIONS["unit1"], STATIC_POSITIONS["unit2"])
    )
    assert player.world_position("stage1") == pytest.approx(midpoint)

    player.seek(4.0)
    assert player.world_position("stage1") == pytest.approx(STATIC_POSITIONS["unit2"])


# --- wait ------------------------------------------------------------------


def test_wait_does_not_change_actor_state_but_time_still_advances():
    objects = [_object("beaker1", "workpiece", "unit2")]
    timeline = [_event("evt1", "wait", "beaker1", 0.0, 5.0, params={"model": "thermal"})]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    before = player.get_state("beaker1").position[:]
    player.seek(3.0)
    assert player.get_state("beaker1").position == before
    assert player.t == pytest.approx(3.0)


# --- parallel events -------------------------------------------------------


def test_parallel_events_for_different_actors_are_both_applied():
    objects = [
        _object("robot1", "robot", "unit1"),
        _object("stage2", "transport", "unit2"),
    ]
    timeline = [
        _event("evt1", "move_joint", "robot1", 0.0, 2.0, params={"robot_joints": [1.0]}),
        _event(
            "evt2",
            "transport",
            "stage2",
            0.0,
            2.0,
            params={"from": "unit2", "to": "unit3"},
        ),
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(1.0)
    assert player.get_state("robot1").joints == pytest.approx([0.5])
    midpoint = tuple(
        (a + b) / 2 for a, b in zip(STATIC_POSITIONS["unit2"], STATIC_POSITIONS["unit3"])
    )
    assert player.world_position("stage2") == pytest.approx(midpoint)


def test_wait_runs_in_parallel_with_other_actor_events():
    objects = [
        _object("beaker1", "workpiece", "unit2"),
        _object("robot1", "robot", "unit1"),
    ]
    timeline = [
        _event("evt1", "wait", "beaker1", 0.0, 10.0, params={"model": "thermal"}),
        _event("evt2", "move_joint", "robot1", 0.0, 2.0, params={"robot_joints": [3.0]}),
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(2.0)
    assert player.get_state("robot1").joints == pytest.approx([3.0])
    assert player.t == pytest.approx(2.0)  # wait (10s) is still in progress


# --- speed / pause -----------------------------------------------------


def test_advance_scales_by_speed():
    objects = [_object("robot1", "robot", "unit1")]
    timeline = [_event("evt1", "move_joint", "robot1", 0.0, 10.0, params={"robot_joints": [10.0]})]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.set_speed(2.0)
    player.advance(1.0)  # 1 wall-second * 2x = 2s of playback time
    assert player.t == pytest.approx(2.0)
    assert player.get_state("robot1").joints == pytest.approx([2.0])


def test_paused_playback_does_not_advance_time():
    objects = [_object("robot1", "robot", "unit1")]
    timeline = [_event("evt1", "move_joint", "robot1", 0.0, 10.0, params={"robot_joints": [10.0]})]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.advance(3.0)
    assert player.t == pytest.approx(3.0)

    player.pause()
    player.advance(5.0)
    assert player.t == pytest.approx(3.0)

    player.resume()
    player.advance(1.0)
    assert player.t == pytest.approx(4.0)


def test_toggle_pause_flips_state():
    objects = [_object("robot1", "robot", "unit1")]
    player = RecipePlayer(_recipe(objects, []), static_positions=STATIC_POSITIONS)

    assert player.paused is False
    assert player.toggle_pause() is True
    assert player.paused is True
    assert player.toggle_pause() is False


# --- depends_on is read but ignored for scheduling --------------------------


def test_depends_on_is_not_used_for_ordering_only_time_offset_is():
    objects = [_object("robot1", "robot", "unit1")]
    # evt2 lists evt1 as a dependency, but its time_offset is earlier;
    # dt-front must trust time_offset only (dt-back already resolved ordering).
    timeline = [
        _event("evt1", "move_joint", "robot1", 5.0, 1.0, params={"robot_joints": [5.0]}),
        _event(
            "evt2",
            "move_joint",
            "robot1",
            0.0,
            1.0,
            params={"robot_joints": [1.0]},
            depends_on=["evt1"],
        ),
    ]
    player = RecipePlayer(_recipe(objects, timeline), static_positions=STATIC_POSITIONS)

    player.seek(1.0)
    # evt2 (time_offset=0) has already applied and finished; evt1 (time_offset=5)
    # has not started yet, so the joint value reflects evt2's target.
    assert player.get_state("robot1").joints == pytest.approx([1.0])


def test_unresolved_time_offset_raises():
    objects = [_object("robot1", "robot", "unit1")]
    timeline = [_event("evt1", "move_joint", "robot1", None, 1.0, params={"robot_joints": [1.0]})]
    with pytest.raises(ValueError):
        RecipePlayer(_recipe(objects, timeline, total_duration_sec=1.0), static_positions=STATIC_POSITIONS)


# --- error recipes -----------------------------------------------------------


def test_error_recipe_has_empty_timeline():
    objects = [_object("robot1", "robot", "unit1")]
    recipe = _recipe(objects, [], total_duration_sec=0.0)
    recipe["error"] = {"code": "GRASP_ON_EMPTY", "event_id": "evt_00X", "message": "boom"}
    player = RecipePlayer(recipe, static_positions=STATIC_POSITIONS)

    assert player.timeline == []
    assert player.error is not None


# --- world_position parent-chain resolution ---------------------------------


def test_world_position_resolves_through_dynamic_parent_chain():
    objects = [
        _object("robot1", "robot", "unit1"),
        _object("part1", "workpiece", "robot1", position=(0.1, 0.2, 0.3)),
    ]
    player = RecipePlayer(_recipe(objects, []), static_positions=STATIC_POSITIONS)

    expected = tuple(a + b for a, b in zip(STATIC_POSITIONS["unit1"], (0.1, 0.2, 0.3)))
    assert player.world_position("part1") == pytest.approx(expected)
