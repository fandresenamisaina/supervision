"""Lecture seule, pour le tableau de bord."""
from datetime import datetime, timedelta, timezone
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Agent, Alert, AlertRule, Check, Metric, utcnow
from ..security import require_read

router = APIRouter(prefix="/api/v1", tags=["lecture"],
                   dependencies=[Depends(require_read)])

Range = Literal["1h", "24h", "7d"]
SPANS = {"1h": timedelta(hours=1), "24h": timedelta(hours=24), "7d": timedelta(days=7)}
MAX_POINTS = 200


def utc(value: datetime | None) -> datetime | None:
    # SQLite oublie le fuseau : tout est enregistre en UTC
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def row(item) -> dict:
    data = {c.name: getattr(item, c.name) for c in item.__table__.columns}
    return {k: utc(v) if isinstance(v, datetime) else v for k, v in data.items()}


def average(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def buckets(items, span: timedelta):
    """Regroupe les mesures pour limiter la taille de la reponse."""
    size = span.total_seconds() / MAX_POINTS
    groups = {}
    for item in items:
        groups.setdefault(int(utc(item.collected_at).timestamp() // size), []).append(item)
    return [groups[key] for key in sorted(groups)]


def history(db: Session, model, agent_id: int, span: timedelta):
    if db.get(Agent, agent_id) is None:
        raise HTTPException(404, "Agent introuvable")
    return db.scalars(select(model).where(
        model.agent_id == agent_id, model.collected_at >= utcnow() - span
    ).order_by(model.collected_at)).all()


@router.get("/overview")
def overview(db: Session = Depends(get_db)):
    now = utcnow()
    agents = []
    for agent in db.scalars(select(Agent).order_by(Agent.name)):
        seen = utc(agent.last_seen_at)
        age = max(0, round((now - seen).total_seconds())) if seen else None
        if not agent.enabled:
            state = "disabled"
        elif age is None:
            state = "never"
        else:
            state = "stale" if age > 3 * agent.interval_s else "ok"
        metric = db.scalar(select(Metric).where(Metric.agent_id == agent.id)
                           .order_by(Metric.collected_at.desc()).limit(1))
        checks = [] if metric is None else db.scalars(select(Check).where(
            Check.agent_id == agent.id, Check.collected_at == metric.collected_at)
            .order_by(Check.id)).all()
        active = db.scalars(select(Alert.id).where(
            Alert.agent_id == agent.id, Alert.resolved_at.is_(None))).all()
        agents.append({"id": agent.id, "name": agent.name, "os": agent.os,
                       "state": state, "age_s": age, "interval_s": agent.interval_s,
                       "last_seen_at": seen,
                       "metrics": None if metric is None else row(metric),
                       "checks": [row(c) for c in checks],
                       "active_alerts": len(active)})
    return {"server_time": now, "agents": agents}


@router.get("/agents/{agent_id}/metrics")
def metrics(agent_id: int, span: Range = Query("1h", alias="range"),
            db: Session = Depends(get_db)):
    points = []
    for group in buckets(history(db, Metric, agent_id, SPANS[span]), SPANS[span]):
        mounts = {}
        for item in group:
            for disk in item.disks:
                mounts.setdefault(disk["mount"], []).append(disk["pct"])
        points.append({"t": utc(group[-1].collected_at),
                       "cpu": average(i.cpu_pct for i in group),
                       "ram": average(i.ram_pct for i in group),
                       "disks": {m: average(v) for m, v in mounts.items()}})
    return {"agent_id": agent_id, "range": span, "points": points}


@router.get("/agents/{agent_id}/checks")
def checks(agent_id: int, span: Range = Query("1h", alias="range"),
           db: Session = Depends(get_db)):
    series = {}
    for item in history(db, Check, agent_id, SPANS[span]):
        series.setdefault((item.kind, item.target, item.port), []).append(item)
    result = []
    for (kind, target, port), items in series.items():
        points = [{"t": utc(g[-1].collected_at),
                   "latency_ms": average(i.latency_ms for i in g),
                   "loss_pct": average(i.loss_pct for i in g),
                   "up": all(i.success for i in g)}
                  for g in buckets(items, SPANS[span])]
        result.append({"kind": kind, "target": target, "port": port, "points": points})
    return {"agent_id": agent_id, "range": span, "series": result}


@router.get("/alerts")
def alerts(status: Literal["all", "active", "resolved"] = "all",
           limit: int = Query(50, ge=1, le=200), before_id: int | None = None,
           db: Session = Depends(get_db)):
    query = select(Alert, Agent.name).join(Agent, Agent.id == Alert.agent_id)
    if status == "active":
        query = query.where(Alert.resolved_at.is_(None))
    elif status == "resolved":
        query = query.where(Alert.resolved_at.is_not(None))
    if before_id:
        query = query.where(Alert.id < before_id)
    found = db.execute(query.order_by(Alert.id.desc()).limit(limit)).all()
    return {"alerts": [{**row(alert), "agent_name": name} for alert, name in found]}


@router.get("/rules")
def rules(db: Session = Depends(get_db)):
    return {"rules": [row(r) for r in db.scalars(select(AlertRule).order_by(AlertRule.id))]}
