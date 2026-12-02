"""路由共用的 dependency。"""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.services.auth_service import AuthService, TokenClaims
from app.services.command_service import CommandService
from app.services.errors import UnauthorizedError
from app.services.history_service import HistoryService
from app.services.mission_service import MissionService
from app.services.vessel_state import VesselStateService

_bearer = HTTPBearer(auto_error=False)


def get_auth_service(request: Request) -> AuthService:
    return request.app.state.auth_service


def get_command_service(request: Request) -> CommandService:
    return request.app.state.command_service


def get_mission_service(request: Request) -> MissionService:
    return request.app.state.mission_service


def get_history_service(request: Request) -> HistoryService:
    return request.app.state.history_service


def get_vessel(request: Request) -> VesselStateService:
    return request.app.state.vessel


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> TokenClaims:
    if credentials is None:
        raise UnauthorizedError("尚未登入")
    return auth.verify_token(credentials.credentials)


CurrentUser = Annotated[TokenClaims, Depends(current_user)]
Missions = Annotated[MissionService, Depends(get_mission_service)]
History = Annotated[HistoryService, Depends(get_history_service)]
