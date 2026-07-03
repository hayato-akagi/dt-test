"""scene_layout.py の静的レイアウト座標に関する軽量テスト。

`build_static_scene`自体はブラウザ描画（実viserサーバー）に依存するため
対象外とし（dt-front/README.md 6節）、`recipe_player`が座標解決の基準として
参照する`STATIC_POSITIONS`のデータ整合性のみを検証する。
"""

from __future__ import annotations

from app import scene_layout


def test_static_positions_contains_required_keys():
    required = {
        "unit1",
        "unit2",
        "unit3",
        "robot1",
        "robot2",
        "robot3",
        "shelf1",
        "shelf2",
        "tool_stand",
        "stage1_home",
        "stage2_home",
    }
    assert required.issubset(scene_layout.STATIC_POSITIONS.keys())


def test_units_are_not_colocated():
    positions = [scene_layout.UNIT1, scene_layout.UNIT2, scene_layout.UNIT3]
    assert len(set(positions)) == 3


def test_robot_bases_match_unit_centers():
    assert scene_layout.ROBOT_BASES["robot1"] == scene_layout.UNIT1
    assert scene_layout.ROBOT_BASES["robot2"] == scene_layout.UNIT2
    assert scene_layout.ROBOT_BASES["robot3"] == scene_layout.UNIT3


def test_rail_down_connects_unit1_side_to_unit2_side():
    start, end = scene_layout.RAIL_DOWN
    assert start[1] > end[1]  # Unit1側（上）からUnit2側（下）へ向かう


def test_rail_up_connects_unit2_side_to_unit3_side():
    start, end = scene_layout.RAIL_UP
    assert start[1] < end[1]  # Unit2側（下）からUnit3側（上）へ向かう


def test_stage_homes_match_rail_starts():
    assert scene_layout.STAGE1_HOME == scene_layout.RAIL_DOWN[0]
    assert scene_layout.STAGE2_HOME == scene_layout.RAIL_UP[0]
