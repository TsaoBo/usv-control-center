"""各 schema 共用的型別。"""

from datetime import datetime, timezone
from typing import Annotated

from pydantic import AfterValidator


def as_utc(value: datetime) -> datetime:
    """沒帶時區的時間一律視為 UTC（DB 讀出的值、省略 Z 的查詢參數）。"""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


# 序列化結果固定是帶 Z 的 ISO 8601（CLAUDE.md 規則 11）
UtcDatetime = Annotated[datetime, AfterValidator(as_utc)]
