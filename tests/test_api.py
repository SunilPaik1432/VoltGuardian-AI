import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import jwt
import pytest
import sqlalchemy as sa
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

os.environ.setdefault("DEMO_PASSWORD", "VoltDemo!42")
os.environ.setdefault("JWT_SECRET", uuid4().hex)
import app
import storage


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = sa.create_engine("sqlite:///" + str(tmp_path / "unit.db"))
    monkeypatch.setattr(storage, "db", db)
    monkeypatch.setattr(storage, "pg", False)
    monkeypatch.setattr(app, "cache", None)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    app.counts.clear()
    with TestClient(app.app) as c:
        yield c
    db.dispose()


def auth(name="admin"):
    token = jwt.encode(
        dict(sub=name, exp=int(time.time()) + 600), app.secret, algorithm="HS256"
    )
    return {"Authorization": "Bearer " + token, "Idempotency-Key": str(uuid4())}


def test_full_recovery(client):
    def act(action, user="admin", code=200, **body):
        r = client.post("/incidents/1/" + action, json=body, headers=auth(user))
        assert r.status_code == code, r.text
        return r.json()

    act("close", code=409)
    act("assign", "partner", 403, technician="tech1")
    act("check", "partner")
    act("check", code=409)
    act("assign", technician="tech1")
    act("start", "tech2", 403)
    act("start", "admin", 403)
    act("start", "tech1")
    act("repair", "admin", 403, evidence="Invalid self approval")
    act("repair", "tech1", 422, evidence="x" * 20)
    act("repair", "tech1", evidence="Network module replaced and tested")
    for fault in ["healthy", "battery", "healthy"]:
        assert act("sample", "tech1", fault=fault)["status"] == "repaired"
        act("close", code=409)
    assert act("sample", fault="healthy")["status"] == "verified"
    act("close", "tech1", 403)
    act("sample", fault="charger")
    act("close", code=409)
    act("sample", fault="healthy")
    act("sample", fault="healthy")
    act("close")
    act("close", code=409)
    storage.migrate()
    state = client.get("/state", headers=auth()).json()
    assert state["stations"][1]["online"]
    case = state["incidents"][-1]
    assert (
        case["closed"]
        and case["downtime_seconds"] >= 1200
        and len(case["events"]) == 13
    )
    public = client.get("/state", headers=auth("driver")).json()["incidents"][-1]
    assert not public["events"] and not public["evidence"]


def test_race_and_retry(client):
    body = dict(fault="charger", station_id=3)
    h = auth("partner")

    def race(headers):
        return client.post("/report", headers=headers, json=body)

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(race, [h] * 4))
        assert all(r.json() == dict(id=3, status="reported") for r in results)
        body.update(station_id=4)
        assert race(h).status_code == 409
        assert sorted(
            r.status_code for r in pool.map(race, [auth() for _ in range(4)])
        ) == [200, 409, 409, 409]
    assert storage.revision() == 4
    for op in ["DELETE FROM audit", "UPDATE audit SET actor=1"]:
        with pytest.raises(sa.exc.DatabaseError), storage.db.begin() as c:
            c.exec_driver_sql(op)


def test_auth_validation(client):
    assert client.get("/state").status_code == 401
    assert (
        client.get("/state", headers={"Authorization": "Bearer bad"}).status_code == 401
    )
    for u, p, code in [
        ("admin", "wrong", 401),
        ("fake", app.password, 401),
        ("partner", app.password, 200),
    ]:
        r = client.post("/login", json=dict(username=u, password=p))
        assert r.status_code == code
    assert app.decode(r.json()["token"])["sub"] == "partner"
    body = dict(fault="power", station_id=3)
    for payload, code in [
        (body, 403),
        (body | dict(extra=2), 422),
        (body | dict(station_id=True), 422),
    ]:
        assert (
            client.post("/report", headers=auth("driver"), json=payload).status_code
            == code
        )
    assert (
        client.post(
            "/report", json=body | dict(station_id=500), headers=auth()
        ).status_code
        == 404
    )
    assert (
        client.post("/incidents/1/assign", json={}, headers=auth()).status_code == 422
    )
    for _ in range(21):
        r = client.post("/login", json=dict(username="admin", password="x"))
    assert r.status_code == 429


def test_notifications(client):
    origin = {"origin": "http://localhost:3017"}
    with pytest.raises(WebSocketDisconnect), client.websocket_connect("/ws"):
        pass
    with client.websocket_connect("/ws", headers=origin) as ws:
        ws.send_text(auth()["Authorization"][7:])
        assert ws.receive_json()["revision"] == 2
        client.post("/report", json=dict(fault="power", station_id=5), headers=auth())
        assert (
            ws.receive_json()["revision"]
            == client.get("/health").json()["revision"]
            == 3
        )
        ws.send_text("end")
        assert ws.receive()["code"] == 1008
    with client.websocket_connect("/ws", headers=origin) as ws:
        ws.send_text("bad")
        assert ws.receive()["code"] == 1008


def test_retry_transient(client, monkeypatch):
    original = storage.db.begin
    attempts = []

    def flaky():
        attempts.append(1)
        if len(attempts) < 3:
            raise sa.exc.OperationalError("busy", {}, None)
        return original()

    monkeypatch.setattr(storage.db, "begin", flaky)
    assert client.post("/incidents/2/check", json={}, headers=auth()).status_code == 200
    assert len(attempts) == 3

def test_cache_fallback(client, monkeypatch):
    from unittest.mock import MagicMock

    cache = MagicMock()
    monkeypatch.setattr(app, "cache", cache)
    execute = cache.pipeline.return_value.incr.return_value.expire.return_value.execute
    execute.return_value = [301, True]
    assert client.get("/state", headers=auth()).status_code == 429
    execute.side_effect = app.redis.ConnectionError()
    assert client.get("/state", headers=auth()).status_code == 200


def test_stale_recovery(client, monkeypatch):
    from datetime import timedelta
    from domain import now

    def submit(action, user="admin", **body):
        return client.post("/incidents/2/" + action, headers=auth(user), json=body)

    assert submit("assign", technician="tech2").is_success
    assert submit("start", "tech2").is_success
    assert submit("repair", "tech2", evidence="Simulated sensor test complete").is_success
    for _ in range(2):
        assert submit("sample", fault="healthy").is_success
    monkeypatch.setattr(storage, "now", lambda: now() + timedelta(minutes=11))
    assert submit("close").status_code == 409
    assert submit("sample", fault="healthy").is_success
    assert submit("close").is_success
