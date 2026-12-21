from datetime import date, datetime
from sqlalchemy import JSON, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.db import Base

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(200))

class TimeSession(Base):
    __tablename__ = "time_sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    activity: Mapped[str] = mapped_column(String(60))
    started_at: Mapped[datetime]  # naive UTC
    ended_at: Mapped[datetime | None]
    # the database itself allows only one running timer per user
    __table_args__ = (Index("one_running", "user_id", unique=True,
        sqlite_where=text("ended_at IS NULL"), postgresql_where=text("ended_at IS NULL")),)

class DailyPlan(Base):
    __tablename__ = "daily_plans"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    day: Mapped[date]
    priorities: Mapped[list] = mapped_column(JSON)
    score: Mapped[int | None]
    note: Mapped[str | None] = mapped_column(String(500))
    __table_args__ = (UniqueConstraint("user_id", "day"),)

class Conversation(Base):
    __tablename__ = "conversations"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

class Turn(Base):
    __tablename__ = "turns"
    id: Mapped[int] = mapped_column(primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey("conversations.id"), index=True)
    said: Mapped[str] = mapped_column(String(2000))
    reply: Mapped[str] = mapped_column(String(2000))
    feedback: Mapped[dict | None] = mapped_column(JSON)

class Mistake(Base):
    __tablename__ = "mistakes"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    category: Mapped[str] = mapped_column(String(60))
    example: Mapped[str] = mapped_column(String(2000))
    count: Mapped[int]
    __table_args__ = (UniqueConstraint("user_id", "category"),)
