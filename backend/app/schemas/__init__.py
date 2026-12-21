from typing import Annotated
from pydantic import BaseModel, EmailStr, Field, StringConstraints

def text(limit: int):
    return Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=limit)]

class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

class Refresh(BaseModel):
    refresh_token: str

class Start(BaseModel):
    activity: text(60)

class Priorities(BaseModel):
    priorities: list[text(120)] = Field(min_length=3, max_length=3)

class Done(BaseModel):
    done: bool

class Score(BaseModel):
    score: int | None = Field(None, ge=0, le=100)  # omitted: computed from priorities
    note: str = Field("", max_length=500)
