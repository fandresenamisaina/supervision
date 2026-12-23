"""Gestion des agents et des seuils (cle d'administration)."""
import secrets

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Agent, AlertRule
from ..schemas import AgentCreate, AgentUpdate, RuleCreate, RuleUpdate
from ..security import hash_key, require_admin

router = APIRouter(prefix="/api/v1/admin", tags=["admin"],
                   dependencies=[Depends(require_admin)])


def find(db: Session, model, item_id: int):
    item = db.get(model, item_id)
    if item is None:
        raise HTTPException(404, "Introuvable")
    return item


def save(db: Session):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Nom deja utilise ou reference invalide")


def rule_dict(rule: AlertRule):
    return {c.name: getattr(rule, c.name) for c in AlertRule.__table__.columns}


@router.post("/agents", status_code=201)
def create_agent(body: AgentCreate, db: Session = Depends(get_db)):
    key = secrets.token_urlsafe(32)
    agent = Agent(name=body.name, key_hash=hash_key(key))
    db.add(agent)
    save(db)
    return {"id": agent.id, "name": agent.name, "key": key}


@router.patch("/agents/{agent_id}")
def update_agent(agent_id: int, body: AgentUpdate, db: Session = Depends(get_db)):
    agent = find(db, Agent, agent_id)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(agent, field, value)
    save(db)
    return {"id": agent.id, "name": agent.name, "enabled": agent.enabled}


@router.delete("/agents/{agent_id}", status_code=204)
def delete_agent(agent_id: int, db: Session = Depends(get_db)):
    db.delete(find(db, Agent, agent_id))
    db.commit()
    return Response(status_code=204)


@router.post("/agents/{agent_id}/rotate-key")
def rotate_key(agent_id: int, db: Session = Depends(get_db)):
    agent = find(db, Agent, agent_id)
    key = secrets.token_urlsafe(32)
    agent.key_hash = hash_key(key)
    db.commit()
    return {"id": agent.id, "key": key}


@router.post("/rules", status_code=201)
def create_rule(body: RuleCreate, db: Session = Depends(get_db)):
    rule = AlertRule(**body.model_dump())
    db.add(rule)
    save(db)
    return rule_dict(rule)


@router.patch("/rules/{rule_id}")
def update_rule(rule_id: int, body: RuleUpdate, db: Session = Depends(get_db)):
    rule = find(db, AlertRule, rule_id)
    for field, value in body.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(rule, field, value)
    save(db)
    return rule_dict(rule)


@router.delete("/rules/{rule_id}", status_code=204)
def delete_rule(rule_id: int, db: Session = Depends(get_db)):
    db.delete(find(db, AlertRule, rule_id))
    db.commit()
    return Response(status_code=204)
