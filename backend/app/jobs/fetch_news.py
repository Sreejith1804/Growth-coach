import logging
from sqlalchemy import select
from app.api.news import generate_briefing_for_user
from app.core.db import SessionLocal
from app.core.time_utils import today_ist
from app.models import User

log = logging.getLogger("coach.jobs")


def run_daily_news_fetch() -> int:
    """Fetch and cache today's news briefing for every user. Returns count processed."""
    day = today_ist()
    processed = 0
    with SessionLocal() as db:
        user_ids = list(db.scalars(select(User.id)).all())
        for uid in user_ids:
            try:
                generate_briefing_for_user(db, uid, day, replace=False)
                processed += 1
            except Exception as exc:
                log.warning("news fetch failed for user %s: %s", uid, type(exc).__name__)
    return processed


if __name__ == "__main__":
    count = run_daily_news_fetch()
    print(f"Processed daily briefing for {count} user(s)")
