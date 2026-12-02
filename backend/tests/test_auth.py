"""FR-01、FR-02、NFR-08。"""

from datetime import datetime, timedelta, timezone

import jwt
import pytest
from httpx import AsyncClient

from app.config import Settings
from app.db.repositories.uow import SessionFactory, UnitOfWork
from app.services.auth_service import AuthService
from tests.conftest import ADMIN_PASSWORD

PROTECTED = [
    ("GET", "/api/vessel/state"),
    ("GET", "/api/missions"),
    ("POST", "/api/missions"),
    ("GET", "/api/missions/1"),
    ("PUT", "/api/missions/1"),
    ("DELETE", "/api/missions/1"),
    ("POST", "/api/missions/1/clone"),
    ("POST", "/api/missions/1/upload"),
    ("GET", "/api/missions/1/commands"),
    ("POST", "/api/commands"),
    ("GET", "/api/events"),
    ("GET", "/api/history/telemetry?mission_id=1"),
]


async def test_login_issues_token_valid_for_8_hours(client: AsyncClient) -> None:
    resp = await client.post(
        "/api/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}
    )

    assert resp.status_code == 200
    body = resp.json()
    assert body["expires_at"].endswith("Z")
    lifetime = datetime.fromisoformat(body["expires_at"][:-1] + "+00:00") - datetime.now(
        timezone.utc
    )
    assert timedelta(hours=7, minutes=59) < lifetime <= timedelta(hours=8)

    resp = await client.get(
        "/api/missions", headers={"Authorization": f"Bearer {body['access_token']}"}
    )
    assert resp.status_code == 200


@pytest.mark.parametrize(
    ("username", "password"),
    [("admin", "wrong"), ("nobody", ADMIN_PASSWORD), ("admin", "x" * 100)],
)
async def test_login_rejects_bad_credentials(
    client: AsyncClient, username: str, password: str
) -> None:
    resp = await client.post("/api/auth/login", json={"username": username, "password": password})

    assert resp.status_code == 401
    assert resp.json() == {"error": {"code": "INVALID_CREDENTIALS", "message": "帳號或密碼錯誤"}}


async def test_login_validation_error_uses_common_format(client: AsyncClient) -> None:
    resp = await client.post("/api/auth/login", json={"username": "admin"})

    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


@pytest.mark.parametrize(("method", "path"), PROTECTED)
async def test_protected_endpoints_require_token(
    client: AsyncClient, method: str, path: str
) -> None:
    resp = await client.request(method, path)

    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "UNAUTHORIZED"


async def test_expired_and_forged_tokens_are_rejected(
    client: AsyncClient, settings: Settings
) -> None:
    now = datetime.now(timezone.utc)
    expired = jwt.encode(
        {"sub": "1", "exp": now - timedelta(seconds=1)}, settings.jwt_secret, algorithm="HS256"
    )
    forged = jwt.encode(
        {"sub": "1", "exp": now + timedelta(hours=1)},
        "another-secret-with-at-least-32-bytes",
        algorithm="HS256",
    )

    for token in (expired, forged, "not-a-jwt"):
        resp = await client.get("/api/missions", headers={"Authorization": f"Bearer {token}"})
        assert resp.status_code == 401


async def test_admin_password_is_hashed_and_follows_settings(
    session_factory: SessionFactory, settings: Settings
) -> None:
    def uow() -> UnitOfWork:
        return UnitOfWork(session_factory)

    await AuthService(settings, uow).ensure_admin()
    async with uow() as work:
        user = await work.users.get_by_username("admin")
    assert user is not None and user.password_hash.startswith("$2")

    changed = settings.model_copy(update={"admin_password": "new-password"})
    service = AuthService(changed, uow)
    await service.ensure_admin()
    await service.login("admin", "new-password")


async def test_unknown_route_uses_common_format(client: AsyncClient) -> None:
    resp = await client.get("/api/nope")

    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "NOT_FOUND"
