"""Reception des rapports des agents."""
from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Agent, Check, Metric, utcnow
from ..schemas import Report
from ..security import require_agent

router = APIRouter(prefix="/api/v1/agent", tags=["agent"])


@router.post("/reports")
def receive_report(report: Report, agent: Agent = Depends(require_agent),
                   db: Session = Depends(get_db)):
    now = utcnow()
    agent.last_seen_at, agent.os, agent.interval_s = now, report.os, report.interval_s
    duplicate = db.scalar(select(Metric.id).where(
        Metric.agent_id == agent.id, Metric.report_id == report.report_id))
    if duplicate:
        db.commit()
        return {"status": "duplicate"}
    db.add(Metric(agent_id=agent.id, report_id=report.report_id,
                  collected_at=report.collected_at, received_at=now,
                  cpu_pct=report.cpu_pct, ram_pct=report.ram_pct,
                  disks=[d.model_dump() for d in report.disks]))
    db.add_all(Check(agent_id=agent.id, collected_at=report.collected_at,
                     **c.model_dump()) for c in report.checks)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "duplicate"}
    return {"status": "ok"}
