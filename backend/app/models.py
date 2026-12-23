"""Tables, identiques a docs/schema.sql."""
from datetime import datetime, timezone

from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base

TS = DateTime(timezone=True)


def utcnow():
    return datetime.now(timezone.utc)


def fk(target, ondelete="CASCADE", **kwargs):
    return mapped_column(ForeignKey(target, ondelete=ondelete), **kwargs)


class Agent(Base):
    __tablename__ = "agents"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    key_hash: Mapped[str] = mapped_column(unique=True)
    os: Mapped[str | None]
    interval_s: Mapped[int] = mapped_column(default=30)
    enabled: Mapped[bool] = mapped_column(default=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(TS)
    created_at: Mapped[datetime] = mapped_column(TS, default=utcnow)


class Metric(Base):
    __tablename__ = "metrics"
    __table_args__ = (UniqueConstraint("agent_id", "report_id"),
                      Index("ix_metrics_agent_time", "agent_id", "collected_at"))
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = fk("agents.id")
    report_id: Mapped[str]
    collected_at: Mapped[datetime] = mapped_column(TS)
    received_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    cpu_pct: Mapped[float]
    ram_pct: Mapped[float]
    disks: Mapped[list] = mapped_column(JSON)


class Check(Base):
    __tablename__ = "checks"
    __table_args__ = (CheckConstraint("kind IN ('ping','tcp')"),
                      Index("ix_checks_agent_time", "agent_id", "collected_at"))
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int] = fk("agents.id")
    collected_at: Mapped[datetime] = mapped_column(TS)
    kind: Mapped[str]
    target: Mapped[str]
    port: Mapped[int | None]
    success: Mapped[bool]
    latency_ms: Mapped[float | None]
    loss_pct: Mapped[float | None]


class MetricHourly(Base):
    __tablename__ = "metrics_hourly"
    agent_id: Mapped[int] = fk("agents.id", primary_key=True)
    hour: Mapped[datetime] = mapped_column(TS, primary_key=True)
    cpu_avg: Mapped[float | None]
    cpu_max: Mapped[float | None]
    ram_avg: Mapped[float | None]
    ram_max: Mapped[float | None]


class AlertRule(Base):
    __tablename__ = "alert_rules"
    __table_args__ = (CheckConstraint(
        "metric IN ('cpu','ram','disk','latency','loss',"
        "'ping_down','port_down','agent_silent')"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    agent_id: Mapped[int | None] = fk("agents.id")
    metric: Mapped[str]
    threshold: Mapped[float | None]
    fail_count: Mapped[int] = mapped_column(default=3)
    recover_count: Mapped[int] = mapped_column(default=2)
    cooldown_s: Mapped[int] = mapped_column(default=900)
    severity: Mapped[str] = mapped_column(default="warning")
    enabled: Mapped[bool] = mapped_column(default=True)


class Alert(Base):
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    rule_id: Mapped[int | None] = fk("alert_rules.id", "SET NULL")
    agent_id: Mapped[int] = fk("agents.id")
    subject: Mapped[str] = mapped_column(default="")
    severity: Mapped[str]
    message: Mapped[str]
    value: Mapped[float | None]
    started_at: Mapped[datetime] = mapped_column(TS, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(TS)


class AlertState(Base):
    __tablename__ = "alert_states"
    rule_id: Mapped[int] = fk("alert_rules.id", primary_key=True)
    agent_id: Mapped[int] = fk("agents.id", primary_key=True)
    subject: Mapped[str] = mapped_column(primary_key=True, default="")
    failures: Mapped[int] = mapped_column(default=0)
    successes: Mapped[int] = mapped_column(default=0)
    active_alert_id: Mapped[int | None] = fk("alerts.id", "SET NULL")
    last_notified_at: Mapped[datetime | None] = mapped_column(TS)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    alert_id: Mapped[int] = fk("alerts.id")
    channel: Mapped[str]
    event: Mapped[str]
    status: Mapped[str] = mapped_column(default="pending")
    attempts: Mapped[int] = mapped_column(default=0)
    sent_at: Mapped[datetime | None] = mapped_column(TS)
