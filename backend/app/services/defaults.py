from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Activity, LearningPreference, NewsSource

DEFAULT_ACTIVITIES = [
    ("Reading", "#4FD1B5"),
    ("Editing practice", "#60A5FA"),
    ("English practice", "#F59E0B"),
    ("Coding", "#A78BFA"),
    ("Job search", "#F472B6"),
    ("Other", "#94A3B8"),
]

DEFAULT_NEWS_SOURCES = [
    ("The Hindu", "https://www.thehindu.com/news/national/feeder/default.rss", "india"),
    ("BBC India", "https://feeds.bbci.co.uk/news/world/asia/india/rss.xml", "india"),
    ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml", "world"),
]

ALL_TRACKS = ["business", "personal_finance", "tech_trends", "new_skill"]


def ensure_user_defaults(db: Session, user_id: int) -> None:
    """Seed default activities, news sources, and learning preferences once per user."""
    if not db.scalar(select(Activity.id).where(Activity.user_id == user_id).limit(1)):
        for name, colour in DEFAULT_ACTIVITIES:
            db.add(Activity(user_id=user_id, name=name, colour=colour))
    if not db.scalar(select(NewsSource.id).where(NewsSource.user_id == user_id).limit(1)):
        for name, url, cat in DEFAULT_NEWS_SOURCES:
            db.add(NewsSource(user_id=user_id, name=name, feed_url=url, category=cat))
    if not db.scalar(select(LearningPreference.id).where(LearningPreference.user_id == user_id).limit(1)):
        db.add(LearningPreference(user_id=user_id, enabled_tracks=list(ALL_TRACKS), next_track_index=0))
    db.flush()
