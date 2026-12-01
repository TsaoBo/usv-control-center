"""FastAPI 入口：組裝路由，並在 lifespan 中啟動／關閉 bridge 與背景工作。"""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, commands, health, history, missions, vessel
from app.config import Settings, get_settings
from app.ros import create_bridge
from app.ros.protocol import Bridge
from app.ws.hub import Hub

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(settings: Settings | None = None, bridge: Bridge | None = None) -> FastAPI:
    """測試可傳入自己的 settings 與 FakeBridge。"""
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings
        app.state.bridge = bridge or create_bridge(settings)
        app.state.hub = Hub()
        # TODO：建立預設帳號、VesselState、TelemetryRecorder、AlertService，並註冊 bridge listeners
        await app.state.bridge.start()
        try:
            yield
        finally:
            await app.state.bridge.stop()

    app = FastAPI(title="USV Control Center API", version="0.1.0", lifespan=lifespan)
    for module in (health, auth, vessel, missions, commands, history):
        app.include_router(module.router)
    # TODO：app.add_api_websocket_route("/ws", ...)
    return app


app = create_app()
