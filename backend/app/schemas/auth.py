"""POST /api/auth/login（FR-01）。"""

from pydantic import BaseModel, Field

from app.schemas.common import UtcDatetime


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class TokenResponse(BaseModel):
    access_token: str
    expires_at: UtcDatetime
