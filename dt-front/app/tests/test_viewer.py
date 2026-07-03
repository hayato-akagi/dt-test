"""サービス間接続の骨格を検証するスモークテスト。

recipe_player 等の実処理は別セッションで実装されるため、ここでは
dt-back の /generate-recipe を呼び出す接続コードのみを検証する。
"""

import httpx

from app import viewer


def test_fetch_recipe_calls_dt_back(monkeypatch) -> None:
    calls: dict[str, object] = {}

    class DummyResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, str]:
            return {"recipe_id": "rcp_test"}

    def fake_post(url: str, json: dict[str, str], timeout: float) -> DummyResponse:
        calls["url"] = url
        calls["json"] = json
        return DummyResponse()

    monkeypatch.setattr(httpx, "post", fake_post)

    result = viewer.fetch_recipe("unit123_transfer")

    assert result == {"recipe_id": "rcp_test"}
    assert calls["url"] == f"{viewer.DT_BACK_URL}/generate-recipe"
    assert calls["json"] == {"process": "unit123_transfer"}
