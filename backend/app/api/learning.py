from datetime import timedelta
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.security import AppError, current_user
from app.core.time_utils import iso_utc, now_utc, today_ist
from app.models import LearningPreference, Lesson, Quiz
from app.services import learning as learning_svc, llm
from app.services.defaults import ensure_user_defaults

router = APIRouter(prefix="/learning", tags=["learning"])


class TracksUpdate(BaseModel):
    enabled_tracks: list[str] = Field(min_length=1, max_length=4)


class QuizSubmit(BaseModel):
    answers: list[int] = Field(min_length=1, max_length=5)


def _lesson_out(lesson: Lesson, quiz: Quiz) -> dict:
    sanitized_qs = [
        {
            "question": q["question"],
            "options": q["options"],
            **({"correct_index": q["correct_index"]} if quiz.score is not None else {}),
        }
        for q in quiz.questions
    ]
    return {
        "lesson": {
            "id": lesson.id,
            "user_id": lesson.user_id,
            "day": lesson.day.isoformat(),
            "track": lesson.track,
            "topic_slug": lesson.topic_slug,
            "title": lesson.title,
            "body": lesson.body,
            "created_at": iso_utc(lesson.created_at),
            "updated_at": iso_utc(lesson.updated_at),
        },
        "quiz": {
            "id": quiz.id,
            "lesson_id": quiz.lesson_id,
            "questions": sanitized_qs,
            "answers": quiz.answers,
            "score": quiz.score,
            "submitted_at": iso_utc(quiz.submitted_at),
        },
    }


def _get_or_create_pref(db: Session, uid: int) -> LearningPreference:
    ensure_user_defaults(db, uid)
    pref = db.scalar(select(LearningPreference).where(LearningPreference.user_id == uid))
    db.flush()
    return pref


@router.get("/tracks")
def get_tracks(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    pref = _get_or_create_pref(db, uid)
    db.commit()
    return {
        "all_tracks": learning_svc.TRACK_ORDER,
        "enabled_tracks": pref.enabled_tracks,
        "next_track_index": pref.next_track_index,
    }


@router.put("/tracks")
def set_tracks(body: TracksUpdate, uid: int = Depends(current_user), db: Session = Depends(get_db)):
    invalid = [t for t in body.enabled_tracks if t not in learning_svc.TRACK_ORDER]
    if invalid:
        raise AppError(422, "invalid_track", f"Unknown track(s): {', '.join(invalid)}")
    pref = _get_or_create_pref(db, uid)
    ordered = [t for t in learning_svc.TRACK_ORDER if t in body.enabled_tracks]
    pref.enabled_tracks = ordered
    pref.next_track_index = pref.next_track_index % len(ordered)
    db.commit()
    return {
        "all_tracks": learning_svc.TRACK_ORDER,
        "enabled_tracks": pref.enabled_tracks,
        "next_track_index": pref.next_track_index,
    }


@router.get("/today")
def today_lesson(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    today = today_ist()
    lesson = db.scalar(select(Lesson).where(Lesson.user_id == uid, Lesson.day == today))
    if lesson:
        quiz = db.scalar(select(Quiz).where(Quiz.lesson_id == lesson.id))
        return _lesson_out(lesson, quiz)

    pref = _get_or_create_pref(db, uid)
    cutoff = today - timedelta(days=29)
    recent_slugs = set(
        db.scalars(select(Lesson.topic_slug).where(Lesson.user_id == uid, Lesson.day >= cutoff)).all()
    )
    track, next_idx, slug, title = learning_svc.pick_next_topic(
        pref.enabled_tracks, pref.next_track_index, recent_slugs
    )
    body, questions = learning_svc.generate_lesson_content(llm.get_llm(), track, title)

    lesson = Lesson(user_id=uid, day=today, track=track, topic_slug=slug, title=title, body=body)
    db.add(lesson)
    db.flush()
    quiz = Quiz(user_id=uid, lesson_id=lesson.id, questions=questions)
    db.add(quiz)
    pref.next_track_index = next_idx
    db.commit()
    return _lesson_out(lesson, quiz)


@router.post("/lessons/{lesson_id}/quiz")
def submit_quiz(
    lesson_id: int,
    body: QuizSubmit,
    uid: int = Depends(current_user),
    db: Session = Depends(get_db),
):
    lesson = db.get(Lesson, lesson_id)
    if not lesson or lesson.user_id != uid:
        raise AppError(404, "lesson_not_found", "Lesson not found")
    quiz = db.scalar(select(Quiz).where(Quiz.lesson_id == lesson.id, Quiz.user_id == uid))
    if len(body.answers) != len(quiz.questions):
        raise AppError(422, "answer_count_mismatch", f"Expected {len(quiz.questions)} answers")
    correct = sum(1 for a, q in zip(body.answers, quiz.questions) if a == q["correct_index"])
    quiz.answers = body.answers
    quiz.score = round(100 * correct / len(quiz.questions))
    quiz.submitted_at = now_utc()
    db.commit()
    return _lesson_out(lesson, quiz)


@router.get("/history")
def history(uid: int = Depends(current_user), db: Session = Depends(get_db)):
    lessons = db.scalars(select(Lesson).where(Lesson.user_id == uid).order_by(Lesson.day.desc())).all()
    quizzes = {
        q.lesson_id: q for q in db.scalars(select(Quiz).where(Quiz.user_id == uid)).all()
    }
    return [
        {
            "id": l.id,
            "day": l.day.isoformat(),
            "track": l.track,
            "topic_slug": l.topic_slug,
            "title": l.title,
            "score": quizzes[l.id].score if l.id in quizzes else None,
            "submitted_at": iso_utc(quizzes[l.id].submitted_at) if l.id in quizzes else None,
        }
        for l in lessons
    ]
