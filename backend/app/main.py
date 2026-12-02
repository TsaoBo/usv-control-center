"""FastAPI 入口：組裝路由，並在 lifespan 中啟動／關閉 bridge 與背景工作。"""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, commands, health, history, missions, vessel
from app.api.errors import register_error_handlers
from app.config import Settings, get_settings
from app.db.repositories.uow import SessionFactory, UnitOfWork
from app.db.session import SessionLocal
from app.ros import create_bridge
from app.ros.protocol import Bridge
from app.services.alert_service import AlertService
from app.services.auth_service import AuthService
from app.services.command_service import CommandService
from app.services.health_service import HealthService
from app.services.history_service import HistoryService
from app.services.mission_service import MissionService
from app.services.mission_tracker import MissionTracker
from app.services.periodic import run_periodic
from app.services.telemetry_recorder import TelemetryRecorder
from app.services.vessel_state import VesselStateService
from app.ws import log_filter
from app.ws.endpoint import websocket_endpoint
from app.ws.hub import Hub

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

LINK_CHECK_INTERVAL_SEC = 0.25


def create_app(
    settings: Settings | None = None,
    bridge: Bridge | None = None,
    session_factory: SessionFactory | None = None,
) -> FastAPI:
    """測試可傳入自己的 settings、FakeBridge 與連到測試資料庫的 session factory。"""
    settings = settings or get_settings()
    sessions: SessionFactory = session_factory or SessionLocal

    def uow_factory() -> UnitOfWork:
        return UnitOfWork(sessions)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        log_filter.install()
        state = app.state
        state.settings = settings
        state.bridge = bridge or create_bridge(settings)
        state.hub = Hub()
        state.vessel = VesselStateService(state.hub, settings.vessel_link_timeout_sec)
        state.tracker = MissionTracker(uow_factory)
        state.alert_service = AlertService(
            state.hub,
            uow_factory,
            state.tracker,
            settings.low_battery_warn_pct,
            settings.low_battery_stop_pct,
        )
        state.recorder = TelemetryRecorder(uow_factory, state.vessel, state.tracker)
        state.auth_service = AuthService(settings, uow_factory)
        state.command_service = CommandService(
            settings, state.bridge, uow_factory, state.vessel, state.tracker
        )
        state.mission_service = MissionService(settings, state.bridge, uow_factory, state.vessel)
        state.history_service = HistoryService(uow_factory, settings.history_max_points)
        state.health_service = HealthService(uow_factory)

        # tracker 要排在告警前面，告警事件才掛得到正確的任務
        state.vessel.status_subscribers += [state.tracker.on_status, state.alert_service.on_status]
        state.vessel.telemetry_subscribers.append(state.alert_service.on_telemetry)
        state.vessel.link_subscribers.append(state.alert_service.on_link)

        await state.auth_service.ensure_admin()
        state.bridge.set_listeners(state.vessel.update_telemetry, state.vessel.update_status)
        await state.bridge.start()
        tasks = [
            asyncio.create_task(run_periodic(LINK_CHECK_INTERVAL_SEC, state.vessel.check_link)),
            asyncio.create_task(run_periodic(1 / settings.record_hz, state.recorder.record_once)),
        ]
        try:
            yield
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            await state.command_service.drain()
            await state.bridge.stop()
            await state.hub.close_all()

    app = FastAPI(title="USV Control Center API", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    for module in (health, auth, vessel, missions, commands, history):
        app.include_router(module.router)
    app.add_api_websocket_route("/ws", websocket_endpoint)
    return app


app = create_app()
