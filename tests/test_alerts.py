import os
import sys
from datetime import timedelta
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite://"  # base en memoire, la vraie n'est pas touchee
os.environ["DISCORD_WEBHOOK_URL"] = "http://test.invalid"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.database import SessionLocal, init_db  # noqa: E402
from app.models import Agent, Alert, Check, Metric, Notification, utcnow  # noqa: E402
from app.services.alerts import evaluate, seed_rules  # noqa: E402


def test_declenchement_resolution_et_silence():
    init_db()
    with SessionLocal() as db:
        seed_rules(db)
        now = utcnow()
        agent = Agent(name="t", key_hash="x", last_seen_at=now)
        db.add(agent)
        db.commit()

        def report(i, cpu):
            db.add(Metric(agent_id=agent.id, report_id=str(i), cpu_pct=cpu, ram_pct=10,
                          disks=[], collected_at=now + timedelta(seconds=i)))
            db.commit()
            evaluate(db, now)

        report(1, 99)
        report(2, 99)
        assert db.query(Alert).count() == 0  # pas avant 3 echecs
        report(3, 99)
        report(4, 99)
        assert db.query(Alert).count() == 1  # pas de doublon
        report(5, 5)
        report(6, 5)
        assert db.query(Alert).one().resolved_at is not None
        assert [n.event for n in db.query(Notification)] == ["triggered", "resolved"]

        evaluate(db, now + timedelta(minutes=5))
        assert db.query(Alert).filter(Alert.message.contains("agent_silent")).count() == 1


def test_cible_retiree_ferme_l_alerte():
    with SessionLocal() as db:
        now = utcnow()
        agent = Agent(name="p", key_hash="y", last_seen_at=now)
        db.add(agent)
        db.commit()
        for i in range(4):
            when = now + timedelta(seconds=i)
            db.add(Metric(agent_id=agent.id, report_id=str(i), cpu_pct=1, ram_pct=1,
                          disks=[], collected_at=when))
            if i < 3:  # le 4e rapport ne contient plus le port
                db.add(Check(agent_id=agent.id, collected_at=when, kind="tcp",
                             target="h", port=80, success=False))
            db.commit()
            evaluate(db, now)
        assert db.query(Alert).filter_by(agent_id=agent.id).one().resolved_at is not None
