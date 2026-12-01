"""POST /api/auth/login（FR-01）。

TODO：尚未實作。路由只做驗證與轉換，規則放在 services（CLAUDE.md 規則 4）。
"""

from fastapi import APIRouter

router = APIRouter(prefix="/api/auth", tags=["auth"])
