"""測試共用 fixture。

需要資料庫的測試連到 usv_test：先跑 Alembic 遷移，每個測試包在一個交易裡，結束後 rollback。
"""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from alembic import command
from app.config import Settings
from app.db.repositories.uow import SessionFactory
from app.main import create_app
from app.ros.fake_bridge import FakeBridge

BACKEND_DIR = Path(__file__).resolve().parents[1]
ADMIN_PASSWORD = "test-admin-password"


@pytest.fixture
def settings() -> Settings:
    return Settings(
        bridge_mode="fake",
        jwt_secret="test-secret-with-at-least-32-bytes!!",
        jwt_expire_hours=8,
        admin_username="admin",
        admin_password=ADMIN_PASSWORD,
        # 背景寫入在測試中不自動觸發，由測試直接呼叫 record_once()
        record_hz=0.001,
        command_timeout_sec=0.2,
        estop_retry_interval_sec=0.02,
        estop_retry_total_sec=0.2,
        history_max_points=2000,
    )


@pytest.fixture
def fake_bridge() -> FakeBridge:
    return FakeBridge()


@pytest.fixture(scope="session")
def migrated_db() -> str:
    url = Settings().test_database_url

    async def ping() -> None:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.connect():
                pass
        finally:
            await engine.dispose()

    try:
        asyncio.run(ping())
    except Exception as exc:
        pytest.skip(f"連不到測試資料庫，DB 測試未驗證：{type(exc).__name__}")

    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.attributes["database_url"] = url
    command.upgrade(config, "head")
    return url


@pytest.fixture
async def session_factory(migrated_db: str) -> AsyncIterator[SessionFactory]:
    engine = create_async_engine(migrated_db, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        maker = async_sessionmaker(
            bind=connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        )
        # 所有 session 共用一條連線（才能整個 rollback），所以要一個一個來
        lock = asyncio.Lock()

        @asynccontextmanager
        async def factory() -> AsyncIterator[AsyncSession]:
            async with lock, maker() as session:
                yield session

        yield factory
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
async def app(
    settings: Settings, fake_bridge: FakeBridge, session_factory: SessionFactory
) -> AsyncIterator[FastAPI]:
    application = create_app(settings=settings, bridge=fake_bridge, session_factory=session_factory)
    async with application.router.lifespan_context(application):
        yield application


@pytest.fixture
async def client(app: FastAPI) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


@pytest.fixture
async def auth_client(client: AsyncClient) -> AsyncClient:
    resp = await client.post(
        "/api/auth/login", json={"username": "admin", "password": ADMIN_PASSWORD}
    )
    client.headers["Authorization"] = f"Bearer {resp.json()['access_token']}"
    return client
