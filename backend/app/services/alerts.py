"""Moteur d'alertes : juge les N dernieres mesures enregistrees en base."""
from datetime import timedelta, timezone

from ..models import (Agent, Alert, AlertRule, AlertState, Check, Metric,
                      Notification, utcnow)
from .notify import channels

# metrique, seuil, echecs consecutifs, severite
DEFAULTS = [("cpu", 90, 3, "warning"), ("ram", 90, 3, "warning"),
            ("disk", 90, 3, "critical"), ("latency", 200, 3, "warning"),
            ("loss", 20, 3, "warning"), ("ping_down", None, 3, "critical"),
            ("port_down", None, 3, "critical"), ("agent_silent", 90, 1, "critical")]


def seed_rules(db):
    if not db.query(AlertRule).first():
        for metric, threshold, fails, severity in DEFAULTS:
            db.add(AlertRule(metric=metric, threshold=threshold,
                             fail_count=fails, severity=severity))
        db.commit()


def aware(moment):  # SQLite oublie le fuseau (les dates sont en UTC)
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def is_silent(agent, limit, now):
    delay = max(limit or 90, 3 * agent.interval_s)
    return (now - aware(agent.last_seen_at)).total_seconds() > delay


def series(db, agent, rule, depth):
    """{sujet: [(mauvais, valeur), ...]}, de la mesure la plus recente a la plus ancienne."""
    limit, result = rule.threshold, {}
    if rule.metric in ("cpu", "ram", "disk"):
        rows = (db.query(Metric).filter_by(agent_id=agent.id)
                .order_by(Metric.collected_at.desc(), Metric.id.desc()).limit(depth).all())
        if not rows:
            return {}
        if rule.metric == "disk":
            for disk in rows[0].disks:
                mount = disk["mount"]
                result[mount] = [(d["pct"] >= limit, d["pct"]) for row in rows
                                 for d in row.disks if d["mount"] == mount]
        else:
            values = [getattr(row, rule.metric + "_pct") for row in rows]
            result[""] = [(v >= limit, v) for v in values]
        return result

    kind = "tcp" if rule.metric == "port_down" else "ping"
    rows = (db.query(Check).filter_by(agent_id=agent.id, kind=kind)
            .order_by(Check.collected_at.desc(), Check.id.desc()).limit(depth * 50).all())
    current = set()  # cibles presentes dans le dernier rapport
    for row in rows:
        subject = f"{row.target}:{row.port}" if kind == "tcp" else row.target
        if row.collected_at == rows[0].collected_at:
            current.add(subject)
        if subject not in current:
            continue
        if rule.metric in ("ping_down", "port_down"):
            sample = (not row.success, None)
        else:
            value = row.latency_ms if rule.metric == "latency" else row.loss_pct
            if value is None or not row.success:
                continue  # la panne totale releve de ping_down
            sample = (value >= limit, value)
        result.setdefault(subject, []).append(sample)
    return result


def queue(db, alert, event):
    for channel in channels():
        db.add(Notification(alert_id=alert.id, channel=channel, event=event))


def apply(db, agent, rule, subject, samples, now):
    state = db.get(AlertState, (rule.id, agent.id, subject))
    if state is None:
        state = AlertState(rule_id=rule.id, agent_id=agent.id, subject=subject)
        db.add(state)
    fails, recovers = max(1, rule.fail_count), max(1, rule.recover_count)
    if rule.metric == "agent_silent":
        fails = recovers = 1
    active = state.active_alert_id

    if not active and len(samples) >= fails and all(bad for bad, _ in samples[:fails]):
        value = samples[0][1]
        message = f"{agent.name} : {rule.metric} {subject}".strip()
        if value is not None:
            message += f" = {value:g} (seuil {rule.threshold:g})"
        alert = Alert(rule_id=rule.id, agent_id=agent.id, subject=subject,
                      severity=rule.severity, message=message, value=value, started_at=now)
        db.add(alert)
        db.flush()
        state.active_alert_id = alert.id
        last = state.last_notified_at
        if last is None or now - aware(last) >= timedelta(seconds=rule.cooldown_s):
            queue(db, alert, "triggered")
            state.last_notified_at = now
    elif active and len(samples) >= recovers and not any(b for b, _ in samples[:recovers]):
        alert = db.get(Alert, active)
        alert.resolved_at = now
        state.active_alert_id = None
        # pas de "resolu" si l'alerte n'avait pas ete annoncee
        if db.query(Notification).filter_by(alert_id=alert.id, event="triggered").first():
            queue(db, alert, "resolved")


def close_removed(db, agent, rule, now):
    """Ferme les alertes dont la cible n'est plus dans le dernier rapport."""
    kind = "tcp" if rule.metric == "port_down" else "ping"
    last = db.query(Metric.collected_at).filter_by(agent_id=agent.id).order_by(
        Metric.collected_at.desc()).limit(1).scalar()
    if last is None:
        return
    targets = {f"{c.target}:{c.port}" if kind == "tcp" else c.target for c in
               db.query(Check).filter_by(agent_id=agent.id, kind=kind, collected_at=last)}
    for state in db.query(AlertState).filter_by(rule_id=rule.id, agent_id=agent.id):
        if state.active_alert_id and state.subject not in targets:
            db.get(Alert, state.active_alert_id).resolved_at = now
            state.active_alert_id = None


def evaluate(db, now=None):
    now = now or utcnow()
    rules = db.query(AlertRule).filter_by(enabled=True).all()
    for agent in db.query(Agent).filter_by(enabled=True).all():
        if agent.last_seen_at is None:
            continue
        mine = [r for r in rules if r.agent_id in (None, agent.id)]
        limits = [r.threshold for r in mine if r.metric == "agent_silent"]
        silent = is_silent(agent, limits[0] if limits else None, now)
        for rule in mine:
            if rule.metric == "agent_silent":
                gone = is_silent(agent, rule.threshold, now)
                apply(db, agent, rule, "", [(gone, None)], now)
            elif not silent:  # ne pas juger des donnees anciennes
                depth = max(1, rule.fail_count, rule.recover_count)
                for subject, samples in series(db, agent, rule, depth).items():
                    apply(db, agent, rule, subject, samples, now)
                if rule.metric in ("ping_down", "port_down", "latency", "loss"):
                    close_removed(db, agent, rule, now)
        db.commit()
