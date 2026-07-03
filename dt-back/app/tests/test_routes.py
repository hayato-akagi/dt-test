"""`/generate-recipe` が timeline_builder -> dependency_resolver を経て
正しいレシピJSON構造を返すことを確認するテスト。
"""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_generate_recipe_unit123_transfer_returns_resolved_recipe() -> None:
    response = client.post("/generate-recipe", json={"process": "unit123_transfer"})
    assert response.status_code == 200

    body = response.json()
    assert set(body.keys()) == {
        "recipe_id",
        "generated_at",
        "total_duration_sec",
        "objects",
        "timeline",
        "error",
    }
    assert body["error"] is None
    assert len(body["objects"]) > 0
    assert len(body["timeline"]) > 0

    # time_offsetがNoneのイベントが外部に出ないこと（dt-back/README.md 3.7節末尾）
    assert all(event["time_offset"] is not None for event in body["timeline"])
    assert body["total_duration_sec"] > 0
    assert body["total_duration_sec"] == max(
        event["time_offset"] + event["duration_sec"] for event in body["timeline"]
    )


def test_generate_recipe_unknown_process_returns_400() -> None:
    response = client.post("/generate-recipe", json={"process": "no_such_process"})
    assert response.status_code == 400


def test_generate_recipe_requires_process_field() -> None:
    response = client.post("/generate-recipe", json={})
    assert response.status_code == 422
