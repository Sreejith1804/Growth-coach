"""full_modules

Revision ID: c4e9a1b2d3f4
Revises: 87ca0f1b7e59
Create Date: 2026-12-21 19:55:00.000000
"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "c4e9a1b2d3f4"
down_revision: Union[str, Sequence[str], None] = "87ca0f1b7e59"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _now_default():
    return sa.text("CURRENT_TIMESTAMP")


def upgrade() -> None:
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("jti", sa.String(length=64), nullable=False),
        sa.Column("revoked", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("jti"),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])

    op.create_table(
        "activities",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=60), nullable=False),
        sa.Column("colour", sa.String(length=16), nullable=False, server_default="#4FD1B5"),
        sa.Column("archived", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "name"),
    )
    op.create_index("ix_activities_user_id", "activities", ["user_id"])

    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("save_tutor_audio", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))

    with op.batch_alter_table("time_sessions") as batch:
        batch.add_column(sa.Column("activity_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("note", sa.String(length=500), nullable=True))
        batch.add_column(sa.Column("forgotten", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.create_foreign_key("fk_time_sessions_activity_id", "activities", ["activity_id"], ["id"])
        batch.create_index("ix_time_sessions_activity_id", ["activity_id"])

    with op.batch_alter_table("daily_plans") as batch:
        batch.add_column(sa.Column("computation", sa.String(length=300), nullable=True))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))

    op.create_table(
        "focus_checks",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("session_id", sa.Integer(), nullable=False),
        sa.Column("rating", sa.String(length=20), nullable=False),
        sa.Column("reason", sa.String(length=200), nullable=True),
        sa.Column("reason_group", sa.String(length=40), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["session_id"], ["time_sessions.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("session_id"),
    )
    op.create_index("ix_focus_checks_user_id", "focus_checks", ["user_id"])

    with op.batch_alter_table("conversations") as batch:
        batch.add_column(sa.Column("topic", sa.String(length=40), nullable=False, server_default="casual_chat"))
        batch.add_column(sa.Column("started_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("ended_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))

    with op.batch_alter_table("turns") as batch:
        batch.drop_column("said")
        batch.drop_column("reply")
        batch.drop_column("feedback")
        batch.add_column(sa.Column("user_id", sa.Integer(), nullable=False, server_default="1"))
        batch.add_column(sa.Column("role", sa.String(length=20), nullable=False, server_default="user"))
        batch.add_column(sa.Column("transcript", sa.String(length=2000), nullable=False, server_default=""))
        batch.add_column(sa.Column("audio_reference", sa.String(length=255), nullable=True))
        batch.add_column(sa.Column("confidence", sa.Float(), nullable=True))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.create_foreign_key("fk_turns_user_id", "users", ["user_id"], ["id"])
        batch.create_index("ix_turns_user_id", ["user_id"])

    op.create_table(
        "corrections",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("turn_id", sa.Integer(), nullable=False),
        sa.Column("original_sentence", sa.String(length=2000), nullable=False),
        sa.Column("corrected_sentence", sa.String(length=2000), nullable=False),
        sa.Column("reason", sa.String(length=500), nullable=False),
        sa.Column("better_phrasing", sa.String(length=2000), nullable=False),
        sa.Column("error_category", sa.String(length=60), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["turn_id"], ["turns.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_corrections_turn_id", "corrections", ["turn_id"])
    op.create_index("ix_corrections_user_id", "corrections", ["user_id"])

    with op.batch_alter_table("mistakes") as batch:
        batch.add_column(sa.Column("last_seen_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()))
        batch.add_column(sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()))

    op.create_table(
        "news_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("feed_url", sa.String(length=500), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "feed_url"),
    )
    op.create_index("ix_news_sources_user_id", "news_sources", ["user_id"])

    op.create_table(
        "news_items",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(length=400), nullable=False),
        sa.Column("link", sa.String(length=600), nullable=False),
        sa.Column("source", sa.String(length=100), nullable=False),
        sa.Column("category", sa.String(length=20), nullable=False),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("raw_summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("saved", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("read", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_news_items_user_id", "news_items", ["user_id"])

    op.create_table(
        "briefings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("item_ids", sa.JSON(), nullable=False),
        sa.Column("generated_text", sa.Text(), nullable=False),
        sa.Column("used_fallback", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "day"),
    )
    op.create_index("ix_briefings_user_id", "briefings", ["user_id"])

    op.create_table(
        "weekly_reviews",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("week_start", sa.Date(), nullable=False),
        sa.Column("stats", sa.JSON(), nullable=False),
        sa.Column("generated_text", sa.Text(), nullable=False),
        sa.Column("suggested_plan", sa.JSON(), nullable=False),
        sa.Column("accepted_plan", sa.JSON(), nullable=True),
        sa.Column("accepted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "week_start"),
    )
    op.create_index("ix_weekly_reviews_user_id", "weekly_reviews", ["user_id"])

    op.create_table(
        "learning_preferences",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("enabled_tracks", sa.JSON(), nullable=False),
        sa.Column("next_track_index", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
    )

    op.create_table(
        "lessons",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("track", sa.String(length=40), nullable=False),
        sa.Column("topic_slug", sa.String(length=120), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "day"),
    )
    op.create_index("ix_lessons_user_id", "lessons", ["user_id"])

    op.create_table(
        "quizzes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("lesson_id", sa.Integer(), nullable=False),
        sa.Column("questions", sa.JSON(), nullable=False),
        sa.Column("answers", sa.JSON(), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["lesson_id"], ["lessons.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lesson_id"),
    )
    op.create_index("ix_quizzes_user_id", "quizzes", ["user_id"])

    op.create_table(
        "expenses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("note", sa.String(length=200), nullable=False, server_default=""),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_expenses_user_id", "expenses", ["user_id"])

    op.create_table(
        "budgets",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("monthly_limit_paise", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "category"),
    )
    op.create_index("ix_budgets_user_id", "budgets", ["user_id"])

    op.create_table(
        "savings_goals",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("target_paise", sa.Integer(), nullable=False),
        sa.Column("saved_paise", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_savings_goals_user_id", "savings_goals", ["user_id"])

    op.create_table(
        "strength_snapshots",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("ranked_activities", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_strength_snapshots_user_id", "strength_snapshots", ["user_id"])

    op.create_table(
        "reflection_notes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("snapshot_id", sa.Integer(), nullable=True),
        sa.Column("month", sa.String(length=7), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=_now_default()),
        sa.ForeignKeyConstraint(["snapshot_id"], ["strength_snapshots.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_reflection_notes_user_id", "reflection_notes", ["user_id"])


def downgrade() -> None:
    op.drop_table("reflection_notes")
    op.drop_table("strength_snapshots")
    op.drop_table("savings_goals")
    op.drop_table("budgets")
    op.drop_table("expenses")
    op.drop_table("quizzes")
    op.drop_table("lessons")
    op.drop_table("learning_preferences")
    op.drop_table("weekly_reviews")
    op.drop_table("briefings")
    op.drop_table("news_items")
    op.drop_table("news_sources")
    with op.batch_alter_table("mistakes") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("last_seen_at")
    op.drop_table("corrections")
    with op.batch_alter_table("turns") as batch:
        batch.drop_index("ix_turns_user_id")
        batch.drop_constraint("fk_turns_user_id", type_="foreignkey")
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("confidence")
        batch.drop_column("audio_reference")
        batch.drop_column("transcript")
        batch.drop_column("role")
        batch.drop_column("user_id")
        batch.add_column(sa.Column("said", sa.String(length=2000), nullable=False, server_default=""))
        batch.add_column(sa.Column("reply", sa.String(length=2000), nullable=False, server_default=""))
        batch.add_column(sa.Column("feedback", sa.JSON(), nullable=True))
    with op.batch_alter_table("conversations") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("ended_at")
        batch.drop_column("started_at")
        batch.drop_column("topic")
    op.drop_table("focus_checks")
    with op.batch_alter_table("daily_plans") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("computation")
    with op.batch_alter_table("time_sessions") as batch:
        batch.drop_index("ix_time_sessions_activity_id")
        batch.drop_constraint("fk_time_sessions_activity_id", type_="foreignkey")
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("forgotten")
        batch.drop_column("note")
        batch.drop_column("activity_id")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("updated_at")
        batch.drop_column("created_at")
        batch.drop_column("save_tutor_audio")
    op.drop_table("activities")
    op.drop_table("refresh_tokens")
