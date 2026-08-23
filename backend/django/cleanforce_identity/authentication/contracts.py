from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class PasswordLoginContract(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1)


class PasswordResetRequestContract(BaseModel):
    email: str = Field(min_length=3)


class PasswordResetCompleteContract(BaseModel):
    email: str = Field(min_length=3)
    token: str = Field(min_length=8)
    password: str = Field(min_length=8)


class ReauthCancelContract(BaseModel):
    challenge_id: str = Field(min_length=1)


class ReauthVerifyPasswordContract(BaseModel):
    challenge_id: str = Field(min_length=1)
    password: str = Field(min_length=1)


class ReauthChallengeProjection(BaseModel):
    challenge_id: str
    actor_user_id: str
    meaning: str
    callback_target: str
    status: Literal["pending", "verified", "expired", "failed", "cancelled", "consumed"]
    created_at: datetime
    verified_at: datetime | None = None
    expires_at: datetime


class PasswordResetDispatchProjection(BaseModel):
    status: str
    message: str


class PasswordResetCompleteProjection(BaseModel):
    status: str
    message: str
