from datetime import date, datetime
from typing import Annotated, Literal
from pydantic import BaseModel, EmailStr, Field, StringConstraints


def text(limit: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class Refresh(BaseModel):
    refresh_token: text(2048)


class ActivityCreate(BaseModel):
    name: text(60)
    colour: Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")] = "#4FD1B5"


class ActivityUpdate(BaseModel):
    name: text(60) | None = None
    colour: Annotated[str, StringConstraints(pattern=r"^#[0-9A-Fa-f]{6}$")] | None = None
    archived: bool | None = None


class StartSession(BaseModel):
    activity_id: int | None = None
    activity: text(60) | None = None
    note: str | None = Field(None, max_length=500)


class StopSession(BaseModel):
    note: str | None = Field(None, max_length=500)


class UpdateSession(BaseModel):
    activity_id: int | None = None
    started_at: datetime | None = None
    ended_at: datetime | None = None
    note: str | None = Field(None, max_length=500)


class PriorityInput(BaseModel):
    text: text(120)
    activity_id: int | None = None


class Priorities(BaseModel):
    priorities: list[PriorityInput | text(120)] = Field(min_length=3, max_length=3)
    confirm_clear_score: bool = False


class Done(BaseModel):
    done: bool


class Score(BaseModel):
    score: int | None = Field(None, ge=0, le=100)
    note: str = Field("", max_length=500)


class FocusCheckCreate(BaseModel):
    session_id: int
    rating: Literal["focused", "partly_focused", "distracted"]
    reason: str | None = Field(None, max_length=200)
