"""ORM 模型。★ 共用契約，對應 architecture.md 第 7 節。

schema 只能透過 Alembic 遷移修改（CLAUDE.md 規則 10）：
改完這裡後執行 `alembic revision --autogenerate -m "..."` 並檢查產生的檔案。
"""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects import mysql
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.schemas.enums import CommandType, EventLevel, EventType, MissionStatus, VesselState

LatLon = Numeric(10, 7)
# DATETIME(3)：精確到毫秒，一律存 UTC（CLAUDE.md 規則 11）
TS = DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now(3))


class Mission(Base):
    __tablename__ = "missions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    is_loop: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[MissionStatus] = mapped_column(
        Enum(MissionStatus, native_enum=True), default=MissionStatus.DRAFT
    )
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    cloned_from: Mapped[int | None] = mapped_column(ForeignKey("missions.id"))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now(3))
    started_at: Mapped[datetime | None] = mapped_column(TS)
    ended_at: Mapped[datetime | None] = mapped_column(TS)

    waypoints: Mapped[list["MissionWaypoint"]] = relationship(
        back_populates="mission", order_by="MissionWaypoint.seq", cascade="all, delete-orphan"
    )


class MissionWaypoint(Base):
    __tablename__ = "mission_waypoints"
    __table_args__ = (UniqueConstraint("mission_id", "seq", name="uq_waypoint_mission_seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    mission_id: Mapped[int] = mapped_column(ForeignKey("missions.id", ondelete="CASCADE"))
    seq: Mapped[int] = mapped_column(Integer)
    lat: Mapped[Decimal] = mapped_column(LatLon)
    lon: Mapped[Decimal] = mapped_column(LatLon)
    speed_mps: Mapped[float] = mapped_column(Float)
    hold_sec: Mapped[float] = mapped_column(Float, default=0)

    mission: Mapped[Mission] = relationship(back_populates="waypoints")


class Telemetry(Base):
    __tablename__ = "telemetry"
    __table_args__ = (
        Index("ix_telemetry_ts", "ts"),
        Index("ix_telemetry_mission_ts", "mission_id", "ts"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    ts: Mapped[datetime] = mapped_column(TS)
    mission_id: Mapped[int | None] = mapped_column(ForeignKey("missions.id"))
    lat: Mapped[Decimal] = mapped_column(LatLon)
    lon: Mapped[Decimal] = mapped_column(LatLon)
    heading_deg: Mapped[float] = mapped_column(Float)
    speed_mps: Mapped[float] = mapped_column(Float)
    battery_pct: Mapped[float] = mapped_column(Float)
    state: Mapped[VesselState] = mapped_column(Enum(VesselState, native_enum=True))


class Command(Base):
    __tablename__ = "commands"
    __table_args__ = (
        Index("ix_commands_ts", "ts"),
        Index("ix_commands_mission_ts", "mission_id", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(TS)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    mission_id: Mapped[int | None] = mapped_column(ForeignKey("missions.id"))
    command: Mapped[CommandType] = mapped_column(Enum(CommandType, native_enum=True))
    accepted: Mapped[bool] = mapped_column(Boolean)
    message: Mapped[str] = mapped_column(String(255), default="")
    latency_ms: Mapped[int] = mapped_column(Integer)


class Event(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index("ix_events_ts", "ts"),
        Index("ix_events_mission_ts", "mission_id", "ts"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    ts: Mapped[datetime] = mapped_column(TS)
    type: Mapped[EventType] = mapped_column(Enum(EventType, native_enum=True))
    level: Mapped[EventLevel] = mapped_column(Enum(EventLevel, native_enum=True))
    message: Mapped[str] = mapped_column(String(255))
    mission_id: Mapped[int | None] = mapped_column(ForeignKey("missions.id"))
