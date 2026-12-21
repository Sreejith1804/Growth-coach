import os
from datetime import date, datetime, timedelta

os.environ.update(DATABASE_URL="sqlite:///./test.db", JWT_SECRET="t" * 40, TIMEZONE="Asia/Kolkata")
import pytest
from fastapi.testclient import TestClient
from app.core import security
from app.core.db import Base, SessionLocal, engine
from app.core.time_utils import now_utc
from app.main import app
from app.models import Activity, TimeSession
from app.services.scoring import score_for, streak

client = TestClient(app)
API = "/api/v1"
USER = {"email": "a@example.com", "password": "password123"}


@pytest.fixture(autouse=True)
def fresh():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    security._hits.clear()


def register():
    r = client.post(f"{API}/auth/register", json=USER)
    assert r.status_code == 201
    tok = r.json()
    return tok, {"Authorization": f"Bearer {tok['access_token']}"}


def test_auth_and_error_shape():
    tok, h = register()
    dup = client.post(f"{API}/auth/register", json=USER)
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "email_exists"

    assert client.post(f"{API}/auth/login", json=USER).status_code == 200
    assert client.post(f"{API}/auth/login", json={**USER, "password": "wrongpass1"}).status_code == 401

    ref = client.post(f"{API}/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    assert ref.status_code == 200
    new_tok = ref.json()
    # rotated refresh token cannot be reused
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": tok["refresh_token"]}).status_code == 401
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": tok["access_token"]}).status_code == 401

    # logout revokes current refresh token
    out = client.post(f"{API}/auth/logout", json={"refresh_token": new_tok["refresh_token"]}, headers=h)
    assert out.status_code == 200
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": new_tok["refresh_token"]}).status_code == 401
    assert client.get(f"{API}/time/current").status_code == 401


def test_login_rate_limit():
    codes = [client.post(f"{API}/auth/login", json=USER).status_code for _ in range(6)]
    assert codes[-1] == 429


def test_activities_and_one_at_a_time_rule():
    _, h = register()
    acts = client.get(f"{API}/time/activities", headers=h).json()
    names = {a["name"] for a in acts}
    assert {"Reading", "Editing practice", "English practice", "Coding", "Job search", "Other"} <= names

    created = client.post(f"{API}/time/activities", json={"name": "Guitar", "colour": "#22C55E"}, headers=h)
    assert created.status_code == 201
    gid = created.json()["id"]
    assert client.patch(f"{API}/time/activities/{gid}", json={"archived": True}, headers=h).json()["archived"] is True

    r1 = client.post(f"{API}/time/start", json={"activity": "Coding", "note": "API work"}, headers=h)
    assert r1.status_code == 201
    assert r1.json()["stopped_previous"] is None

    # Starting a new session automatically stops the old one and says so
    r2 = client.post(f"{API}/time/start", json={"activity": "Reading"}, headers=h)
    assert r2.status_code == 201
    assert r2.json()["stopped_previous"]["activity"] == "Coding"
    assert "Stopped previous session" in r2.json()["message"]

    cur = client.get(f"{API}/time/current", headers=h).json()
    assert cur["session"]["activity"] == "Reading"

    stop_r = client.post(f"{API}/time/stop", json={"note": "Finished chapter"}, headers=h)
    assert stop_r.status_code == 200
    assert stop_r.json()["session"]["note"] == "Finished chapter"
    assert client.post(f"{API}/time/stop", headers=h).status_code == 409


def test_forgotten_session_rule_and_session_crud():
    _, h = register()
    with SessionLocal() as db:
        act = db.query(Activity).filter_by(user_id=1, name="Coding").first()
        old_start = now_utc() - timedelta(hours=14)
        db.add(TimeSession(user_id=1, activity_id=act.id, activity=act.name, started_at=old_start))
        db.commit()

    cur = client.get(f"{API}/time/current", headers=h).json()
    assert cur["session"] is None
    assert cur["auto_closed_forgotten"]["forgotten"] is True

    sess_list = client.get(f"{API}/time/sessions", headers=h).json()
    assert len(sess_list) == 1
    sid = sess_list[0]["id"]
    assert sess_list[0]["duration_seconds"] == 12 * 3600

    edited = client.patch(f"{API}/time/sessions/{sid}", json={"note": "Forgot to stop"}, headers=h)
    assert edited.status_code == 200
    assert edited.json()["note"] == "Forgot to stop"

    deleted = client.delete(f"{API}/time/sessions/{sid}", headers=h)
    assert deleted.status_code == 200
    assert client.get(f"{API}/time/sessions", headers=h).json() == []


def test_week_boundary_is_clipped_in_local_time():
    _, h = register()
    with SessionLocal() as db:  # Sun 23:00 to Mon 01:00 IST
        act = db.query(Activity).filter_by(user_id=1, name="Coding").first()
        db.add(
            TimeSession(
                user_id=1,
                activity_id=act.id,
                activity="Coding",
                started_at=datetime(2026, 12, 13, 17, 30),
                ended_at=datetime(2026, 12, 13, 19, 30),
            )
        )
        db.commit()
    r = client.get(f"{API}/time/weekly?day=2026-12-14", headers=h).json()
    assert r["seconds_by_activity"] == {"coding": 3600}


def test_plan_formula_override_and_resave_warning():
    _, h = register()
    acts = client.get(f"{API}/time/activities", headers=h).json()
    coding_id = next(a["id"] for a in acts if a["name"] == "Coding")

    with SessionLocal() as db:
        # 30 minutes of Coding on 2026-12-21 IST (10:00 - 10:30 IST -> 04:30 - 05:00 UTC)
        db.add(
            TimeSession(
                user_id=1,
                activity_id=coding_id,
                activity="Coding",
                started_at=datetime(2026, 12, 21, 4, 30),
                ended_at=datetime(2026, 12, 21, 5, 0),
            )
        )
        db.commit()

    url = f"{API}/plans/2026-12-21"
    assert client.put(url, json={"priorities": ["a", "b"]}, headers=h).status_code == 422
    r_save = client.put(
        url,
        json={
            "priorities": [
                {"text": "Build API", "activity_id": coding_id},
                {"text": "Read docs"},
                {"text": "Workout"},
            ]
        },
        headers=h,
    )
    assert r_save.status_code == 200
    assert client.get(url, headers=h).status_code == 200

    client.patch(f"{url}/priorities/0", json={"done": True}, headers=h)
    # 70% * (1/3) + 30% * (0.5/1.0) = 23.33 + 15.0 = 38
    scored = client.put(f"{url}/score", json={"note": "steady"}, headers=h).json()
    assert scored["score"] == 38
    assert "formula:" in scored["computation"]

    # Re-saving priorities without confirm_clear_score warns and preserves score
    warn = client.put(url, json={"priorities": ["x", "y", "z"]}, headers=h)
    assert warn.status_code == 409
    assert warn.json()["error"]["code"] == "score_exists_warning"
    assert client.get(url, headers=h).json()["score"] == 38

    # Override requires a note
    assert client.put(f"{url}/score", json={"score": 85, "note": ""}, headers=h).status_code == 422
    ov = client.put(f"{url}/score", json={"score": 85, "note": "Good deep focus"}, headers=h).json()
    assert ov["score"] == 85

    hist = client.get(f"{API}/plans/history", headers=h).json()
    assert len(hist["entries"]) == 1
    assert len(hist["weekly_chart"]) == 7


def test_scoring_rules_and_streak():
    score, _ = score_for([{"done": True}] * 3)
    assert score == 100
    blended, _ = score_for([{"done": True, "activity_id": 1}, {"done": False}, {"done": False}], {1: 3600})
    assert blended == 53  # 70*(1/3) + 30*(1.0) = 53.33 -> 53
    days = {date(2026, 12, 19), date(2026, 12, 20)}
    assert streak(days, date(2026, 12, 21)) == 2
    assert streak(days, date(2026, 12, 23)) == 0


def test_distraction_check_and_summary():
    _, h = register()
    s1 = client.post(f"{API}/time/start", json={"activity": "Coding"}, headers=h).json()["session"]["id"]
    client.post(f"{API}/time/stop", headers=h)
    s2 = client.post(f"{API}/time/start", json={"activity": "Coding"}, headers=h).json()["session"]["id"]
    client.post(f"{API}/time/stop", headers=h)

    c1 = client.post(f"{API}/focus/checks", json={"session_id": s1, "rating": "focused"}, headers=h)
    assert c1.status_code == 201
    c2 = client.post(
        f"{API}/focus/checks",
        json={"session_id": s2, "rating": "distracted", "reason": "Checked Instagram reels"},
        headers=h,
    )
    assert c2.status_code == 201
    assert c2.json()["reason_group"] == "phone_social"

    checks = client.get(f"{API}/focus/checks", headers=h).json()
    assert len(checks) == 2

    summary = client.get(f"{API}/focus/summary", headers=h).json()
    assert summary["focused_share"] == 0.5
    assert summary["by_activity"][0]["focused_share"] == 0.5
    assert summary["by_reason"][0]["reason_group"] == "phone_social"
