import pytest

from app.main import create_app


@pytest.fixture
def client():
    return create_app().test_client()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_create_list_and_delete_note(client):
    created = client.post("/notes", json={"title": "Study", "body": "DevOps"})
    assert created.status_code == 201
    assert client.get("/notes").json == [created.json]
    assert client.delete(f"/notes/{created.json['id']}").status_code == 204
    assert client.get("/notes").json == []


@pytest.mark.parametrize("payload", [{}, {"title": "  "}, {"title": 5}, {"title": "x" * 101}, []])
def test_invalid_note_is_rejected(client, payload):
    assert client.post("/notes", json=payload).status_code == 400


def test_missing_note(client):
    assert client.delete("/notes/999").status_code == 404


def test_simulated_crash_returns_500(client):
    assert client.post("/notes", json={"title": "crash"}).status_code == 500


def test_metrics(client):
    client.get("/health")
    assert b"http_requests_total" in client.get("/metrics").data
