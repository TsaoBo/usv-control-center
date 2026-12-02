"""POST /api/commands（FR-30–36）。

這條路由不可以加 rate limit、排隊或任何需要資料庫的 dependency（CLAUDE.md 規則 6）。
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, get_command_service
from app.schemas.commands import CommandRequest, CommandResult
from app.services.command_service import CommandService

router = APIRouter(prefix="/api/commands", tags=["commands"])


@router.post("")
async def send_command(
    body: CommandRequest,
    user: CurrentUser,
    service: Annotated[CommandService, Depends(get_command_service)],
) -> CommandResult:
    return await service.execute(body.type, user.user_id)
