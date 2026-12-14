from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr


class InvitationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr


class InvitationResponse(BaseModel):
    id: str
    email: EmailStr
    created_at: datetime
    expires_at: datetime
    consumed_at: datetime | None
    revoked_at: datetime | None


class InvitationCreated(InvitationResponse):
    token: str
    invite_url: str


class UserStatusUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["active", "disabled"]


class ManagedUserResponse(BaseModel):
    id: str
    email: EmailStr
    display_name: str
    role: str
    status: str
