from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.ros.fake_bridge import FakeBridge


@pytest.fixture
def settings() -> Settings:
    return Settings(bridge_mode="fake", jwt_secret="test-secret")


@pytest.fixture
def fake_bridge() -> FakeBridge:
    return FakeBridge()


@pytest.fixture
async def client(settings: Settings, fake_bridge: FakeBridge) -> AsyncIterator[AsyncClient]:
    app = create_app(settings=settings, bridge=fake_bridge)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as c:
            yield c


# TODO：需要資料庫的測試，連到 settings.test_database_url，每個測試結束後 rollback
