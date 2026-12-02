"""initial schema

Revision ID: 18f3487a781f
Revises:
Create Date: 2026-12-01 09:02:59.530143
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import mysql

from alembic import op

revision: str = "18f3487a781f"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"),
            server_default=sa.text("now(3)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("username"),
    )
    op.create_table(
        "missions",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("is_loop", sa.Boolean(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("DRAFT", "RUNNING", "PAUSED", "COMPLETED", "ABORTED", name="missionstatus"),
            nullable=False,
        ),
        sa.Column("created_by", sa.Integer(), nullable=False),
        sa.Column("cloned_from", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"),
            server_default=sa.text("now(3)"),
            nullable=False,
        ),
        sa.Column(
            "started_at", sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"), nullable=True
        ),
        sa.Column(
            "ended_at", sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"), nullable=True
        ),
        sa.ForeignKeyConstraint(
            ["cloned_from"],
            ["missions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "commands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ts", sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=True),
        sa.Column(
            "command",
            sa.Enum("START", "STOP", "RESUME", "ESTOP", "RESET_ESTOP", name="commandtype"),
            nullable=False,
        ),
        sa.Column("accepted", sa.Boolean(), nullable=False),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["mission_id"],
            ["missions.id"],
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_commands_mission_ts", "commands", ["mission_id", "ts"], unique=False)
    op.create_index("ix_commands_ts", "commands", ["ts"], unique=False)
    op.create_table(
        "events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("ts", sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"), nullable=False),
        sa.Column(
            "type",
            sa.Enum(
                "LOW_BATTERY",
                "BATTERY_CRITICAL",
                "LINK_LOST",
                "LINK_RESTORED",
                "AUTO_STOP",
                name="eventtype",
            ),
            nullable=False,
        ),
        sa.Column("level", sa.Enum("INFO", "WARN", "CRITICAL", name="eventlevel"), nullable=False),
        sa.Column("message", sa.String(length=255), nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["mission_id"],
            ["missions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_events_mission_ts", "events", ["mission_id", "ts"], unique=False)
    op.create_index("ix_events_ts", "events", ["ts"], unique=False)
    op.create_table(
        "mission_waypoints",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("lat", sa.Numeric(precision=10, scale=7), nullable=False),
        sa.Column("lon", sa.Numeric(precision=10, scale=7), nullable=False),
        sa.Column("speed_mps", sa.Float(), nullable=False),
        sa.Column("hold_sec", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["mission_id"], ["missions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("mission_id", "seq", name="uq_waypoint_mission_seq"),
    )
    op.create_table(
        "telemetry",
        sa.Column("id", sa.BigInteger(), nullable=False),
        sa.Column("ts", sa.DateTime().with_variant(mysql.DATETIME(fsp=3), "mysql"), nullable=False),
        sa.Column("mission_id", sa.Integer(), nullable=True),
        sa.Column("lat", sa.Numeric(precision=10, scale=7), nullable=False),
        sa.Column("lon", sa.Numeric(precision=10, scale=7), nullable=False),
        sa.Column("heading_deg", sa.Float(), nullable=False),
        sa.Column("speed_mps", sa.Float(), nullable=False),
        sa.Column("battery_pct", sa.Float(), nullable=False),
        sa.Column(
            "state",
            sa.Enum("IDLE", "RUNNING", "PAUSED", "ESTOP_LOCKED", name="vesselstate"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["mission_id"],
            ["missions.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_telemetry_mission_ts", "telemetry", ["mission_id", "ts"], unique=False)
    op.create_index("ix_telemetry_ts", "telemetry", ["ts"], unique=False)


def downgrade() -> None:
    # MySQL 不允許單獨刪掉外鍵正在使用的索引，索引會隨資料表一起刪除。
    # 順序：先刪參照別人的表，再刪被參照的表。
    op.drop_table("telemetry")
    op.drop_table("mission_waypoints")
    op.drop_table("events")
    op.drop_table("commands")
    op.drop_table("missions")
    op.drop_table("users")
