"""ロボット動作（move_joint・transport等）の所要時間予測（仮実装）。

TODO: 実機の速度プロファイル・加減速特性、座標系に基づく実距離計算を
反映した予測関数に置き換える。現時点では移動距離に対する線形モデル
（基準時間 + 距離/速度）で近似する。
"""

from __future__ import annotations

from app.models.recipe import ActionType

# TODO: 実機データに基づくキャリブレーションが必要
_BASE_SEC: dict[ActionType, float] = {
    ActionType.MOVE_JOINT: 0.5,
    ActionType.TRANSPORT: 1.0,
}
_SPEED_M_PER_SEC: dict[ActionType, float] = {
    ActionType.MOVE_JOINT: 0.5,
    ActionType.TRANSPORT: 0.3,
}
_DEFAULT_BASE_SEC = 0.5
_DEFAULT_SPEED_M_PER_SEC = 0.5


def estimate_move_duration(distance_m: float, action: ActionType) -> float:
    """開始位置・終了位置間の距離(m)から所要時間(秒)を推定する。

    現時点ではdistance_mを直接受け取る簡易版。始点・終点の座標からの
    距離計算（scene座標系との連携）は別途対応する。
    """
    if distance_m < 0:
        raise ValueError("distance_m must be non-negative")

    base = _BASE_SEC.get(action, _DEFAULT_BASE_SEC)
    speed = _SPEED_M_PER_SEC.get(action, _DEFAULT_SPEED_M_PER_SEC)
    return base + distance_m / speed
