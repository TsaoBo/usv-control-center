"""POST /api/auth/login（FR-01）。公開端點。"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import get_auth_service
from app.schemas.auth import LoginRequest, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login")
async def login(
    body: LoginRequest, auth: Annotated[AuthService, Depends(get_auth_service)]
) -> TokenResponse:
    token, expires_at = await auth.login(body.username, body.password)
    return TokenResponse(access_token=token, expires_at=expires_at)
