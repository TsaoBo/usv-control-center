"""DATETIME 欄位不帶時區：寫入前轉成 UTC naive，讀出後由 schemas 補回 UTC（CLAUDE.md 規則 11）。"""

from datetime import datetime, timezone


def to_db(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value
    return value.astimezone(timezone.utc).replace(tzinfo=None)
