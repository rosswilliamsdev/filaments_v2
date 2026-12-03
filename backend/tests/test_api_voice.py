"""/api/filaments with dictation, /api/guide and /api/dictations (add-voice-guide)."""

import json

import pytest

from filaments import services
from filaments.models import Dictation, Filament

pytestmark = pytest.mark.django_db

CAPTURE = {"title": "Feed speed", "body": "The feed feels slow.", "tags": ["ui"]}


def send(client, method: str, url: str, payload):
    return getattr(client, method)(url, json.dumps(payload), content_type="application/json")


def messages(response) -> list[tuple[str, str]]:
    return [(e["loc"][-1], e["msg"]) for e in response.json()["detail"]]


# --- Filaments with dictation ----------------------------------------------------


def test_create_with_dictation(client):
    raw = "so um the feed, like, kind of feels slow\n"
    response = send(client, "post", "/api/filaments", CAPTURE | {"dictation": raw})

    assert response.status_code == 201
    assert "dictation" not in response.json()
    assert Dictation.objects.get().text == raw


def test_create_with_blank_dictation(client):
    response = send(client, "post", "/api/filaments", CAPTURE | {"dictation": "  "})

    assert response.status_code == 422
    assert messages(response) == [("dictation", "Dictation can't be empty")]
    assert Filament.all_objects.count() == 0


def test_addition_with_dictation(client):
    created = send(client, "post", "/api/filaments", CAPTURE | {"dictation": "first"}).json()
    response = send(
        client,
        "patch",
        f"/api/filaments/{created['id']}",
        {"body": "The feed feels slow.\n\nAlso on wifi.", "dictation": "also on wifi"},
    )

    assert response.status_code == 200
    assert response.json()["body"].endswith("Also on wifi.")
    texts = list(Dictation.objects.values_list("text", flat=True))
    assert texts == ["first", "also on wifi"]


def test_dictation_without_body(client):
    created = send(client, "post", "/api/filaments", CAPTURE).json()
    response = send(
        client, "patch", f"/api/filaments/{created['id']}", {"dictation": "also on wifi"}
    )

    assert response.status_code == 422
    assert messages(response)[0][1] == "Send the new body with the dictation"
    assert Dictation.objects.count() == 0


# --- Guide -----------------------------------------------------------------------


def test_get_guide(client):
    response = client.get("/api/guide")

    assert response.status_code == 200
    body = response.json()
    assert body["text"].startswith("# Writing guide")
    assert body["version"] == services.guide_version(services.get_guide())


def test_put_guide(client):
    version = client.get("/api/guide").json()["version"]
    response = send(client, "put", "/api/guide", {"text": "# Rules\n", "version": version})

    assert response.status_code == 200
    assert response.json()["text"] == "# Rules\n"
    assert response.json()["version"] != version
    assert client.get("/api/guide").json()["text"] == "# Rules\n"


def test_put_guide_stale(client):
    version = client.get("/api/guide").json()["version"]
    send(client, "put", "/api/guide", {"text": "# From the web\n", "version": version})
    response = send(client, "put", "/api/guide", {"text": "# From Claude\n", "version": version})

    assert response.status_code == 409
    assert response.json() == {"detail": "The guide changed since you read it"}
    assert services.get_guide().text == "# From the web\n"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("a" * 4001, "The guide is too long (4,000 characters max)"),
        (" ", "The guide can't be empty"),
    ],
)
def test_put_guide_invalid(client, text, message):
    version = client.get("/api/guide").json()["version"]
    response = send(client, "put", "/api/guide", {"text": text, "version": version})

    assert response.status_code == 422
    assert messages(response) == [("text", message)]


@pytest.mark.parametrize(("method", "url"), [("get", "/api/guide"), ("get", "/api/dictations")])
def test_token_required(anon_client, method, url):
    assert getattr(anon_client, method)(url).status_code == 401


def test_put_guide_token_required(anon_client):
    response = send(anon_client, "put", "/api/guide", {"text": "x", "version": "v"})
    assert response.status_code == 401


# --- Dictations ------------------------------------------------------------------


def test_list_dictations(client):
    send(client, "post", "/api/filaments", CAPTURE | {"title": "Older", "dictation": "first"})
    send(client, "post", "/api/filaments", CAPTURE | {"title": "Newer", "dictation": "second"})
    send(client, "post", "/api/filaments", CAPTURE | {"title": "Not dictated"})

    body = client.get("/api/dictations").json()
    assert body["total"] == 2 and body["limit"] == 5 and body["offset"] == 0
    assert [(i["title"], i["text"]) for i in body["items"]] == [
        ("Newer", "second"),
        ("Older", "first"),
    ]
    item = body["items"][0]
    assert item["body"] == CAPTURE["body"]
    assert set(item) == {"filament_id", "title", "body", "text", "received_at"}


def test_list_dictations_skips_deleted(client):
    created = send(client, "post", "/api/filaments", CAPTURE | {"dictation": "words"}).json()
    client.delete(f"/api/filaments/{created['id']}")

    assert client.get("/api/dictations").json()["total"] == 0


def test_list_dictations_limit(client):
    response = client.get("/api/dictations?limit=21")
    assert response.status_code == 422
