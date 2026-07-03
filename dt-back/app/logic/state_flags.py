"""状態・異常系判定（未実装・予約）。

dt-back/README.md 3.6節に基づき、呼び出し箇所のみ用意する。
- 空振り検知：grasp時にtargetがactorの到達範囲内に存在しない場合
- 衝突・重複検知：release時にparent_to先へ既に別オブジェクトが存在する場合
現時点ではオブジェクトの実在・占有状態を追跡する仕組みがないため、
常に「エラーなし」を返す。
"""

from __future__ import annotations

from app.models.recipe import ErrorInfo, TimelineEvent


def check_grasp(event: TimelineEvent) -> ErrorInfo | None:
    """空振り検知（未実装）。"""
    # TODO: 別セッションで実装。オブジェクトの実在・到達可能性判定が必要。
    del event
    return None


def check_release(event: TimelineEvent) -> ErrorInfo | None:
    """衝突・重複検知（未実装）。"""
    # TODO: 別セッションで実装。配置先の占有状態判定が必要。
    del event
    return None


def check_timeline(events: list[TimelineEvent]) -> ErrorInfo | None:
    """timeline全体を検査し、最初に検出されたエラーを返す（現時点では常にNone）。"""
    for event in events:
        if event.action.value == "grasp":
            error = check_grasp(event)
        elif event.action.value == "release":
            error = check_release(event)
        else:
            error = None

        if error is not None:
            return error

    return None
