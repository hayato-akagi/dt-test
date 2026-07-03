"""特定プロセスごとのtimeline（TimelineEventリスト）構築。

プロジェクトルートREADME.md 6節の①〜⑥工程（Unit1→Unit2→Unit3 搬送プロセス）
に対応する build_unit123_transfer_process を提供する。

各イベントのtime_offsetはこの時点ではNoneのままとし、
dependency_resolver.resolve()が後で確定させる。
"""

from __future__ import annotations

from typing import Any

from app.logic.time_calc import estimate_move_duration
from app.models.recipe import ActionType, ObjectDef, ObjectType, Pose, TimelineEvent

# TODO: 実際のロボット関節姿勢・移動距離は未定義。実機データ・scene座標系が
# 整備され次第、プレースホルダの値を差し替えること。
_APPROACH_DISTANCE_M = 0.8
_CARRY_DISTANCE_M = 1.2
_TRANSPORT_DISTANCE_M = 3.0
_GRASP_RELEASE_SEC = 0.5
_TOOL_CHANGE_PAUSE_SEC = 1.0


def _dummy_joints() -> list[float]:
    # TODO: 実際の目標関節角に差し替える
    return [0.0, -1.57, 1.57, 0.0, 1.57, 0.0]


def _default_pose() -> Pose:
    # TODO: scene_layout等の実座標と連携させる
    return Pose(position=[0.0, 0.0, 0.0], rotation=[0.0, 0.0, 0.0, 1.0])


def build_unit123_transfer_process(params: dict[str, Any] | None = None) -> list[TimelineEvent]:
    """①〜⑥工程のTimelineEventリストを構築する。

    ① Unit1: robot1が部品1を棚1(shelf1)→台1(stage1)へ移載
    ② 搬送: 台1がUnit1→Unit2へ移動
    ③ Unit2: robot2がハンドA装着、部品1を台1(stage1)→棚2(shelf2)へ移載
    ④ Unit2: robot2がハンドA→ハンドBへツールチェンジ
    ⑤ Unit2: robot2がハンドBで部品1を棚2(shelf2)→台2(stage2)へ移載
    ⑥ 搬送: 台2がUnit2→Unit3へ移動
    """
    del params  # 現時点では未使用（将来、初期姿勢等の上書きに使用予定）

    events: list[TimelineEvent] = []

    # --- ① robot1: shelf1 -> stage1 ---
    events.append(
        TimelineEvent(
            event_id="evt_001",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_APPROACH_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot1",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_002",
            depends_on=[],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot1",
            action=ActionType.GRASP,
            target="part1",
            params={"hand_type": "handA"},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_003",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_CARRY_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot1",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_004",
            depends_on=[],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot1",
            action=ActionType.RELEASE,
            target="part1",
            params={"parent_to": "stage1"},
        )
    )

    # --- ② stage1: unit1 -> unit2 ---
    events.append(
        TimelineEvent(
            event_id="evt_005",
            depends_on=["evt_004"],
            time_offset=None,
            duration_sec=estimate_move_duration(_TRANSPORT_DISTANCE_M, ActionType.TRANSPORT),
            actor="stage1",
            action=ActionType.TRANSPORT,
            target=None,
            params={"from": "unit1", "to": "unit2"},
        )
    )

    # --- ③ robot2: handA装着 -> stage1からpart1取得 -> shelf2へ移載 ---
    events.append(
        TimelineEvent(
            event_id="evt_006",
            depends_on=[],
            time_offset=None,
            duration_sec=_TOOL_CHANGE_PAUSE_SEC + _GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.TOOL_CHANGE,
            target=None,
            params={"hand_type": "handA", "pause_sec": _TOOL_CHANGE_PAUSE_SEC},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_007",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_APPROACH_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot2",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    # 合流点：robot2の接近完了(evt_007)とstage1のUnit2到着(evt_005)の両方を待つ
    events.append(
        TimelineEvent(
            event_id="evt_008",
            depends_on=["evt_007", "evt_005"],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.GRASP,
            target="part1",
            params={"hand_type": "handA"},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_009",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_CARRY_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot2",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_010",
            depends_on=[],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.RELEASE,
            target="part1",
            params={"parent_to": "shelf2"},
        )
    )

    # --- ④ robot2: handA -> handB ---
    events.append(
        TimelineEvent(
            event_id="evt_011",
            depends_on=[],
            time_offset=None,
            duration_sec=_TOOL_CHANGE_PAUSE_SEC + _GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.TOOL_CHANGE,
            target=None,
            params={"hand_type": "handB", "pause_sec": _TOOL_CHANGE_PAUSE_SEC},
        )
    )

    # --- ⑤ robot2: shelf2からpart1取得 -> stage2へ移載（handB） ---
    events.append(
        TimelineEvent(
            event_id="evt_012",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_APPROACH_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot2",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_013",
            depends_on=[],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.GRASP,
            target="part1",
            params={"hand_type": "handB"},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_014",
            depends_on=[],
            time_offset=None,
            duration_sec=estimate_move_duration(_CARRY_DISTANCE_M, ActionType.MOVE_JOINT),
            actor="robot2",
            action=ActionType.MOVE_JOINT,
            target=None,
            params={"robot_joints": _dummy_joints()},
        )
    )
    events.append(
        TimelineEvent(
            event_id="evt_015",
            depends_on=[],
            time_offset=None,
            duration_sec=_GRASP_RELEASE_SEC,
            actor="robot2",
            action=ActionType.RELEASE,
            target="part1",
            params={"parent_to": "stage2"},
        )
    )

    # --- ⑥ stage2: unit2 -> unit3 ---
    events.append(
        TimelineEvent(
            event_id="evt_016",
            depends_on=["evt_015"],
            time_offset=None,
            duration_sec=estimate_move_duration(_TRANSPORT_DISTANCE_M, ActionType.TRANSPORT),
            actor="stage2",
            action=ActionType.TRANSPORT,
            target=None,
            params={"from": "unit2", "to": "unit3"},
        )
    )

    return events


def build_unit123_transfer_objects() -> list[ObjectDef]:
    """①〜⑥工程で登場するオブジェクトの初期状態一覧を構築する。"""
    return [
        ObjectDef(object_id="robot1", type=ObjectType.ROBOT, initial_parent="unit1", initial_pose=_default_pose()),
        ObjectDef(object_id="robot2", type=ObjectType.ROBOT, initial_parent="unit2", initial_pose=_default_pose()),
        ObjectDef(object_id="shelf1", type=ObjectType.FIXTURE, initial_parent="unit1", initial_pose=_default_pose()),
        ObjectDef(object_id="shelf2", type=ObjectType.FIXTURE, initial_parent="unit2", initial_pose=_default_pose()),
        ObjectDef(object_id="stage1", type=ObjectType.TRANSPORT, initial_parent="unit1", initial_pose=_default_pose()),
        ObjectDef(object_id="stage2", type=ObjectType.TRANSPORT, initial_parent="unit2", initial_pose=_default_pose()),
        ObjectDef(object_id="part1", type=ObjectType.WORKPIECE, initial_parent="shelf1", initial_pose=_default_pose()),
    ]
