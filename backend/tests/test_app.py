import os
from datetime import date, datetime
os.environ.update(DATABASE_URL="sqlite:///./test.db", JWT_SECRET="t" * 40, TIMEZONE="Asia/Kolkata")
import pytest
from fastapi.testclient import TestClient
from app.core import security
from app.core.db import Base, SessionLocal, engine
from app.main import app
from app.models import TimeSession
from app.services.scoring import score_for, streak

client = TestClient(app)
USER = {"email": "a@example.com", "password": "password123"}

@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    security._hits.clear()

def register():
    tok = client.post("/auth/register", json=USER).json()
    return tok, {"Authorization": f"Bearer {tok['access_token']}"}

def test_auth():
    tok, _ = register()
    assert client.post("/auth/register", json=USER).status_code == 409
    assert client.post("/auth/login", json=USER).status_code == 200
    assert client.post("/auth/login", json={**USER, "password": "wrongpass1"}).status_code == 401
    assert client.post("/auth/refresh", json={"refresh_token": tok["refresh_token"]}).status_code == 200
    assert client.post("/auth/refresh", json={"refresh_token": tok["access_token"]}).status_code == 401
    assert client.get("/time/current").status_code == 401

def test_login_rate_limit():
    codes = [client.post("/auth/login", json=USER).status_code for _ in range(6)]
    assert codes[-1] == 429

def test_timer():
    _, h = register()
    assert client.post("/time/start", json={"activity": "Coding"}, headers=h).status_code == 201
    assert client.post("/time/start", json={"activity": "reading"}, headers=h).status_code == 409
    assert client.post("/time/stop", headers=h).status_code == 200
    assert client.post("/time/stop", headers=h).status_code == 409

def test_week_boundary_is_clipped_in_local_time():
    _, h = register()
    with SessionLocal() as db:  # Sun 23:00 to Mon 01:00 IST
        db.add(TimeSession(user_id=1, activity="coding",
            started_at=datetime(2026, 12, 13, 17, 30), ended_at=datetime(2026, 12, 13, 19, 30)))
        db.commit()
    r = client.get("/time/weekly?day=2026-12-14", headers=h).json()
    assert r["seconds_by_activity"] == {"coding": 3600}

def test_plan_and_score():
    _, h = register()
    url = "/plans/2026-12-21"
    assert client.put(url, json={"priorities": ["a", "b"]}, headers=h).status_code == 422
    client.put(url, json={"priorities": ["a", "b", "c"]}, headers=h)
    client.patch(url + "/priorities/0", json={"done": True}, headers=h)
    assert client.put(url + "/score", json={"note": "ok"}, headers=h).json()["score"] == 33
    assert client.put(url + "/score", json={"score": 101}, headers=h).status_code == 422

def test_scoring_rules():
    assert score_for([{"done": True}] * 3) == 100
    days = {date(2026, 12, 19), date(2026, 12, 20)}
    assert streak(days, date(2026, 12, 21)) == 2
    assert streak(days, date(2026, 12, 23)) == 0
