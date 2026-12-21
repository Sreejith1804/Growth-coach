import json
from datetime import date, datetime, timedelta
from test_app import API, client, fresh, register  # noqa: F401
from app.core.db import SessionLocal
from app.core.time_utils import today_ist
from app.models import Activity, DailyPlan, Lesson, TimeSession
from app.services import llm, news as news_svc


SAMPLE_RSS_A = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>The Hindu</title>
<item><title>India launches new AI research mission</title>
<link>https://example.com/india-ai-1</link>
<description>Government announces funding for regional AI compute centres.</description></item>
<item><title>Monsoon arrival updates in South India</title>
<link>https://example.com/monsoon</link>
<description>Coastal districts expect steady rainfall this week.</description></item>
</channel></rss>"""

SAMPLE_RSS_B = """<?xml version="1.0"?>
<rss version="2.0"><channel><title>BBC</title>
<item><title>India launches new AI research mission today</title>
<link>https://bbc.example.com/india-ai-dup</link>
<description>New compute centres planned across India.</description></item>
<item><title>Global chip supply stabilizes in Q4</title>
<link>https://bbc.example.com/chips</link>
<description>Manufacturers report shorter lead times for server parts.</description></item>
</channel></rss>"""


def test_news_dedup_cache_and_fallback(monkeypatch):
    assert client.get("/health").status_code == 200
    _, h = register()
    sources = client.get(f"{API}/news/sources", headers=h).json()
    assert len(sources) == 3
    src_id = sources[0]["id"]
    assert client.patch(f"{API}/news/sources/{src_id}", json={"value": True}, headers=h).status_code == 200

    class FakeFetcher:
        def fetch(self, url, source, category):
            xml = SAMPLE_RSS_A if "thehindu" in url else SAMPLE_RSS_B
            return news_svc.parse_feed_xml(xml, source, category)

    monkeypatch.setattr(news_svc, "get_fetcher", FakeFetcher)
    b1 = client.get(f"{API}/news/briefing?day=2026-12-20", headers=h).json()
    assert b1["used_fallback"] is False
    # Duplicate "India launches new AI research mission" merged, leaving 3 unique stories
    titles = [i["title"] for i in b1["items"]]
    assert len(titles) == 3
    assert client.post(f"{API}/news/briefing/regenerate?day=2026-12-20", headers=h).status_code == 200
    # Re-fetch cached briefing id to verify item operations
    b1 = client.get(f"{API}/news/briefing?day=2026-12-20", headers=h).json()

    item_id = b1["items"][0]["id"]
    assert client.patch(f"{API}/news/items/{item_id}/save", json={"value": True}, headers=h).json()["saved"] is True
    assert client.patch(f"{API}/news/items/{item_id}/read", json={"value": True}, headers=h).json()["read"] is True
    assert len(client.get(f"{API}/news/saved", headers=h).json()) == 1
    assert client.post(f"{API}/news/briefing/audio?day=2026-12-20", headers=h).status_code == 200

    # Feed failure on the next day falls back to yesterday's briefing
    class FailingFetcher:
        def fetch(self, url, source, category):
            raise RuntimeError("network down")

    monkeypatch.setattr(news_svc, "get_fetcher", FailingFetcher)
    b2 = client.get(f"{API}/news/briefing?day=2026-12-21", headers=h).json()
    assert b2["used_fallback"] is True
    assert len(b2["items"]) == 3


def test_scheduled_news_job(monkeypatch):
    _, h = register()

    class FakeFetcher:
        def fetch(self, url, source, category):
            return news_svc.parse_feed_xml(SAMPLE_RSS_A, source, category)

    monkeypatch.setattr(news_svc, "get_fetcher", FakeFetcher)
    from app.jobs.fetch_news import run_daily_news_fetch

    assert run_daily_news_fetch() == 1
    b = client.get(f"{API}/news/briefing", headers=h).json()
    assert len(b["items"]) == 2


def test_weekly_review_grounded_in_stats(monkeypatch):
    _, h = register()
    empty_rev = client.get(f"{API}/weekly/review?week_start=2026-12-14", headers=h).json()
    assert empty_rev["stats"]["has_enough_data"] is False
    assert "not enough logged data" in empty_rev["generated_text"].lower()

    with SessionLocal() as db:
        act = db.query(Activity).filter_by(user_id=1, name="Coding").first()
        db.add(
            TimeSession(
                user_id=1,
                activity_id=act.id,
                activity="Coding",
                started_at=datetime(2026, 12, 15, 4, 0),
                ended_at=datetime(2026, 12, 15, 6, 0),
            )
        )
        db.add(
            DailyPlan(
                user_id=1,
                day=date(2026, 12, 15),
                priorities=[{"text": "Code API", "done": True}, {"text": "Write tests", "done": False}, {"text": "Walk", "done": False}],
                score=60,
            )
        )
        db.commit()

    captured = {}

    class GroundedLLM:
        def complete(self, system, user):
            captured["payload"] = json.loads(user)
            return json.dumps(
                {
                    "narrative": f"You logged {captured['payload']['total_hours_this_week']}h with average score {captured['payload']['average_score']}.",
                    "suggested_plan": ["Finish Write tests", "Keep Coding 2h", "Walk daily"],
                }
            )

    monkeypatch.setattr(llm, "get_llm", GroundedLLM)
    rev = client.post(f"{API}/weekly/review/regenerate?week_start=2026-12-14", headers=h).json()
    assert captured["payload"]["total_hours_this_week"] == 2.0
    assert "2.0h" in rev["generated_text"]

    acc = client.put(
        f"{API}/weekly/review/accept?week_start=2026-12-14",
        json={"accepted_plan": ["Ship Module 6", "Practice English"]},
        headers=h,
    ).json()
    assert acc["accepted_plan"] == ["Ship Module 6", "Practice English"]


def test_learning_rotation_and_30_day_no_repeat():
    _, h = register()
    tracks = client.get(f"{API}/learning/tracks", headers=h).json()
    assert len(tracks["enabled_tracks"]) == 4
    upd_tracks = client.put(f"{API}/learning/tracks", json={"enabled_tracks": ["business", "personal_finance", "tech_trends", "new_skill"]}, headers=h)
    assert upd_tracks.status_code == 200

    # Simulate 30 days of lessons and verify track rotation + zero duplicate slugs in 30 days
    today = today_ist()
    seen_slugs = set()
    seen_tracks = []
    with SessionLocal() as db:
        from app.services.learning import pick_next_topic

        pref_idx = 0
        for offset in range(29, 0, -1):
            d = today - timedelta(days=offset)
            track, pref_idx, slug, title = pick_next_topic(tracks["enabled_tracks"], pref_idx, seen_slugs)
            assert slug not in seen_slugs
            seen_slugs.add(slug)
            seen_tracks.append(track)
            db.add(Lesson(user_id=1, day=d, track=track, topic_slug=slug, title=title, body="Lesson body"))
        from app.models import LearningPreference

        pref = db.query(LearningPreference).filter_by(user_id=1).first()
        pref.next_track_index = pref_idx
        db.commit()

    # Fixed rotation check on first 4 days
    assert seen_tracks[:4] == ["business", "personal_finance", "tech_trends", "new_skill"]

    todays = client.get(f"{API}/learning/today", headers=h).json()
    assert todays["lesson"]["topic_slug"] not in seen_slugs
    lid = todays["lesson"]["id"]

    sub = client.post(f"{API}/learning/lessons/{lid}/quiz", json={"answers": [0, 1, 2]}, headers=h).json()
    assert sub["quiz"]["score"] == 100
    assert len(client.get(f"{API}/learning/history", headers=h).json()) == 30


def test_money_paise_and_80_percent_nudge():
    _, h = register()
    assert client.put(f"{API}/money/budgets/food", json={"monthly_limit_paise": 100000}, headers=h).status_code == 200
    assert len(client.get(f"{API}/money/budgets", headers=h).json()) == 1
    e1 = client.post(
        f"{API}/money/expenses",
        json={"amount_paise": 85050, "category": "Food", "note": "Groceries", "day": "2026-12-10"},
        headers=h,
    )
    assert e1.status_code == 201
    assert e1.json()["amount_rupees"] == "850.50"
    eid = e1.json()["id"]
    assert len(client.get(f"{API}/money/expenses?month=2026-12", headers=h).json()) == 1
    assert client.patch(f"{API}/money/expenses/{eid}", json={"note": "Weekly groceries"}, headers=h).json()["note"] == "Weekly groceries"

    summary = client.get(f"{API}/money/summary?month=2026-12", headers=h).json()
    assert summary["total_paise"] == 85050
    assert summary["nudges"][0]["level"] == "warning"
    assert summary["nudges"][0]["percent_used"] == 85.0 or summary["nudges"][0]["percent_used"] == 85.1

    goal = client.post(
        f"{API}/money/goals",
        json={"name": "Emergency fund", "target_paise": 5000000, "saved_paise": 1000000},
        headers=h,
    ).json()
    assert goal["progress_percent"] == 20.0
    assert len(client.get(f"{API}/money/goals", headers=h).json()) == 1
    upd = client.patch(f"{API}/money/goals/{goal['id']}", json={"saved_paise": 2500000}, headers=h).json()
    assert upd["progress_percent"] == 50.0
    assert client.delete(f"{API}/money/expenses/{eid}", headers=h).status_code == 200


def test_strengths_minimum_30_days_and_ranking():
    _, h = register()
    early = client.get(f"{API}/strengths/current", headers=h).json()
    assert early["ready"] is False
    assert early["days_remaining"] == 30

    with SessionLocal() as db:
        coding = db.query(Activity).filter_by(user_id=1, name="Coding").first()
        reading = db.query(Activity).filter_by(user_id=1, name="Reading").first()
        base = date(2026, 11, 1)
        for i in range(30):
            d = base + timedelta(days=i)
            start = datetime(d.year, d.month, d.day, 4, 0)
            db.add(TimeSession(user_id=1, activity_id=coding.id, activity="Coding", started_at=start, ended_at=start + timedelta(minutes=90)))
            if i < 5:
                db.add(TimeSession(user_id=1, activity_id=reading.id, activity="Reading", started_at=start + timedelta(hours=2), ended_at=start + timedelta(hours=2, minutes=20)))
            db.add(DailyPlan(user_id=1, day=d, priorities=[{"text": "a", "done": True}, {"text": "b", "done": True}, {"text": "c", "done": False}], score=80))
        db.commit()

    res = client.get(f"{API}/strengths/current", headers=h).json()
    assert res["ready"] is True
    assert res["days_remaining"] == 0
    ranked = res["snapshot"]["ranked_activities"]
    assert ranked[0]["name"] == "Coding"
    assert ranked[0]["days_active"] == 30
    assert "pattern" in res["snapshot"]["explanation"].lower()

    ref = client.post(f"{API}/strengths/reflections", json={"note": "Enjoyed backend coding most"}, headers=h)
    assert ref.status_code == 201
    assert len(client.get(f"{API}/strengths/snapshots", headers=h).json()) == 1
    assert len(client.get(f"{API}/strengths/reflections", headers=h).json()) == 1
