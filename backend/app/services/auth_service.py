"""密碼雜湊（bcrypt）、JWT 簽發與驗證、啟動時建立預設帳號（FR-01、02、NFR-08）。"""

import asyncio
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.config import Settings
from app.db.repositories.uow import UowFactory
from app.services.errors import UnauthorizedError

logger = logging.getLogger(__name__)

JWT_ALGORITHM = "HS256"


@dataclass(frozen=True)
class TokenClaims:
    user_id: int
    username: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        # bcrypt 不接受超過 72 bytes 的密碼
        return False


class AuthService:
    def __init__(self, settings: Settings, uow_factory: UowFactory) -> None:
        self._settings = settings
        self._uow = uow_factory

    async def ensure_admin(self) -> None:
        """帳密以環境變數為準：沒有帳號就建立，密碼改過就更新雜湊（FR-01）。"""
        username = self._settings.admin_username
        password = self._settings.admin_password
        async with self._uow() as uow:
            user = await uow.users.get_by_username(username)
            if user is None:
                await uow.users.add(username, await asyncio.to_thread(hash_password, password))
                logger.info("已建立預設帳號 %s", username)
            elif not await asyncio.to_thread(verify_password, password, user.password_hash):
                new_hash = await asyncio.to_thread(hash_password, password)
                await uow.users.set_password_hash(user, new_hash)
                logger.info("已依設定更新帳號 %s 的密碼", username)
            await uow.commit()

    async def login(self, username: str, password: str) -> tuple[str, datetime]:
        async with self._uow() as uow:
            user = await uow.users.get_by_username(username)
        # bcrypt 刻意很慢，放到執行緒才不會卡住事件迴圈上的其他請求，例如 E-Stop（NFR-04）
        if user is None or not await asyncio.to_thread(
            verify_password, password, user.password_hash
        ):
            raise UnauthorizedError("帳號或密碼錯誤", code="INVALID_CREDENTIALS")
        return self.issue_token(user.id, user.username)

    def issue_token(self, user_id: int, username: str) -> tuple[str, datetime]:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        expires_at = now + timedelta(hours=self._settings.jwt_expire_hours)
        token = jwt.encode(
            {"sub": str(user_id), "username": username, "iat": now, "exp": expires_at},
            self._settings.jwt_secret,
            algorithm=JWT_ALGORITHM,
        )
        return token, expires_at

    def verify_token(self, token: str) -> TokenClaims:
        """只驗簽章與效期、不查 DB，資料庫故障時 E-Stop 仍可使用（CLAUDE.md 規則 6）。"""
        try:
            payload = jwt.decode(
                token,
                self._settings.jwt_secret,
                algorithms=[JWT_ALGORITHM],
                options={"require": ["exp", "sub"]},
            )
            return TokenClaims(
                user_id=int(payload["sub"]),
                username=str(payload.get("username", "")),
                expires_at=datetime.fromtimestamp(payload["exp"], timezone.utc),
            )
        except (jwt.InvalidTokenError, ValueError) as exc:
            raise UnauthorizedError("登入已失效，請重新登入") from exc
