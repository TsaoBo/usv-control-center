"""確認 ORM 模型能產生合法的 MySQL DDL，且索引與 architecture.md 第 7 節一致。不需要連線資料庫。"""

from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

from app.db.models import Base


def ddl(table: str) -> str:
    return str(CreateTable(Base.metadata.tables[table]).compile(dialect=mysql.dialect()))


def test_all_tables_defined() -> None:
    assert set(Base.metadata.tables) == {
        "users",
        "missions",
        "mission_waypoints",
        "telemetry",
        "commands",
        "events",
    }


def test_timestamps_have_millisecond_precision() -> None:
    assert "ts DATETIME(3)" in ddl("telemetry")


def test_lat_lon_are_decimal() -> None:
    assert "lat NUMERIC(10, 7)" in ddl("telemetry")


def test_query_indexes_exist() -> None:
    def index_names(table: str) -> set[str]:
        return {i.name for i in Base.metadata.tables[table].indexes if i.name}

    assert {"ix_telemetry_ts", "ix_telemetry_mission_ts"} <= index_names("telemetry")
    assert {"ix_commands_ts", "ix_commands_mission_ts"} <= index_names("commands")
    assert {"ix_events_ts", "ix_events_mission_ts"} <= index_names("events")
