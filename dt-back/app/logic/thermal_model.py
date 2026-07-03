"""加温・浸漬モデル（仮実装）。

TODO: 熱力学的な微分方程式（数値積分等）に基づく実機モデルへ置き換える。
現時点ではニュートンの加熱則を仮定した解析近似（指数収束モデル）で概算する。
"""

from __future__ import annotations

import math
from typing import Any

# TODO: 実機の加温装置特性に基づくキャリブレーションが必要
_DEFAULT_HEATING_RATE_PER_SEC = 0.01
_DEFAULT_TOLERANCE_C = 0.5


def estimate_wait_duration(
    initial_temp_c: float,
    target_temp_c: float,
    model_params: dict[str, Any] | None = None,
) -> float:
    """初期温度から目標温度到達までの所要時間(秒)を推定する。

    T(t) = target - (target - initial) * exp(-k * t) というニュートンの
    加熱則を仮定し、目標温度との差が許容誤差(tolerance_c)以内に収束する
    時刻を解析的に求める。
    """
    model_params = model_params or {}
    rate = model_params.get("heating_rate_per_sec", _DEFAULT_HEATING_RATE_PER_SEC)
    tolerance = model_params.get("tolerance_c", _DEFAULT_TOLERANCE_C)

    if rate <= 0:
        raise ValueError("heating_rate_per_sec must be positive")
    if tolerance <= 0:
        raise ValueError("tolerance_c must be positive")

    delta = target_temp_c - initial_temp_c
    if abs(delta) <= tolerance:
        return 0.0

    # tolerance = |delta| * exp(-k*t) を t について解く
    ratio = tolerance / abs(delta)
    duration = -math.log(ratio) / rate
    return max(duration, 0.0)
