"""Chats in the Ultron window: split history, names from the model, deletion."""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from ultron.server import chats, ultron_brain

LOCAL = {"origin": "http://localhost:5173", "host": "localhost"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENJARVIS_HOME", str(tmp_path))
    monkeypatch.setattr(
        ultron_brain, "_history_file", lambda: tmp_path / "ultron_history.jsonl"
    )
    app = FastAPI()
    app.include_router(ultron_brain.ultron_router)
    return TestClient(app)


def add(client, chat, text, n, role="user"):
    e = {"id": f"{chat}-{n}", "role": role, "text": text, "ts": n}
    if chat:
        e["chat"] = chat
    r = client.post("/v1/ultron/history", json={"entries": [e]}, headers=LOCAL)
    assert r.json()["added"] == 1


def answer(monkeypatch, content, calls=None):
    def post(url, **kw):
        if calls is not None:
            calls.append(url)
        if isinstance(content, Exception):
            raise content
        body = {"choices": [{"message": {"content": content}}]}
        return httpx.Response(200, json=body, request=httpx.Request("POST", url))

    monkeypatch.setattr(chats.httpx, "post", post)


def listed(client):
    return client.get("/v1/ultron/chats", headers=LOCAL).json()["chats"]


def test_old_lines_are_the_main_chat_and_chats_stay_apart(client, tmp_path):
    old = {"id": "o", "ts": 1, "role": "user", "text": "before chats", "from": "pc"}
    (tmp_path / "ultron_history.jsonl").write_text(json.dumps(old) + "\n", "utf-8")
    add(client, "c1", "hello", 5)
    assert [c["id"] for c in listed(client)] == ["c1", "main"]
    get = lambda c: [  # noqa: E731
        e["text"]
        for e in client.get(f"/v1/ultron/history?chat={c}", headers=LOCAL).json()[
            "entries"
        ]
    ]
    assert get("main") == ["before chats"] and get("c1") == ["hello"]
    assert get("") == ["before chats", "hello"]  # the phone app's old call


def test_named_once_from_the_first_message(client, monkeypatch):
    add(client, "c1", "run a bug bounty on example.com", 1)
    add(client, "c1", "thanks", 2)
    assert listed(client)[0]["named"] is False
    calls = []
    answer(monkeypatch, '"Bug bounty request."\n', calls)
    url = "/v1/ultron/chats/c1/name"
    for _ in range(2):
        r = client.post(url, json={}, headers=LOCAL)
        assert r.json()["title"] == "Bug bounty request"
    assert len(calls) == 1
    assert listed(client)[0]["title"] == "Bug bounty request"


def test_local_naming_never_calls_the_cloud(client, monkeypatch):
    add(client, "c1", "private", 1)
    calls = []
    answer(monkeypatch, "Private matter", calls)
    client.post("/v1/ultron/chats/c1/name", json={"local": True}, headers=LOCAL)
    assert calls == [f"{ultron_brain.LOCAL_URL}/v1/chat/completions"]


def test_failed_naming_shows_the_message_and_is_retried(client, monkeypatch):
    add(client, "c1", "what is the tallest mountain in the whole wide world", 1)
    answer(monkeypatch, httpx.ConnectError("down"))
    r = client.post("/v1/ultron/chats/c1/name", json={}, headers=LOCAL)
    assert r.json()["title"].startswith("what is the tallest")
    assert listed(client)[0]["named"] is False


def test_delete_removes_only_that_chat(client, tmp_path, monkeypatch):
    add(client, "", "old one", 1)
    add(client, "c1", "keep me", 2)
    add(client, "c2", "drop me", 3)
    answer(monkeypatch, "A name")
    client.post("/v1/ultron/chats/c2/name", json={}, headers=LOCAL)
    ultron_brain._DRAFTS["voice-c2"] = {"x": 1}
    r = client.delete("/v1/ultron/chats/c2", headers=LOCAL)
    assert r.json() == {"deleted": 1}
    assert [c["id"] for c in listed(client)] == ["c1", "main"]
    assert "drop me" not in (tmp_path / "ultron_history.jsonl").read_text("utf-8")
    assert "c2" not in chats._titles() and "voice-c2" not in ultron_brain._DRAFTS


def test_bad_ids_and_foreign_sites_are_refused(client):
    add(client, "", "safe", 1)
    assert client.delete("/v1/ultron/chats/a.b", headers=LOCAL).status_code == 400
    evil = {"origin": "https://evil.example", "host": "localhost"}
    assert client.delete("/v1/ultron/chats/main", headers=evil).status_code == 403
    assert len(listed(client)) == 1
