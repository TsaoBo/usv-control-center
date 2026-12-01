"""GET /api/history/telemetry、GET /api/events（FR-43、50–55）。

TODO：尚未實作。路由只做驗證與轉換，規則放在 services（CLAUDE.md 規則 4）。
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api", tags=["history"])
