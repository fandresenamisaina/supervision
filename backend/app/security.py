"""Cles d'acces et limitation de debit."""
import hashlib
import secrets
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .database import get_db
from .models import Agent

bearer = HTTPBearer(auto_error=False)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> str:
    if credentials is None:
        raise HTTPException(401, "Cle manquante")
    return credentials.credentials


def same(given: str, expected: str) -> bool:
    # Une cle non configuree (vide) refuse tout
    return bool(expected) and secrets.compare_digest(given.encode(), expected.encode())


def require_agent(key: str = Depends(token), db: Session = Depends(get_db)) -> Agent:
    agent = db.scalar(select(Agent).where(Agent.key_hash == hash_key(key)))
    if agent is None:
        raise HTTPException(401, "Cle invalide")
    if not agent.enabled:
        raise HTTPException(403, "Agent desactive")
    return agent


def require_read(key: str = Depends(token)) -> None:
    settings = get_settings()
    if not (same(key, settings.read_key) or same(key, settings.admin_key)):
        raise HTTPException(401, "Cle invalide")


def require_admin(key: str = Depends(token)) -> None:
    if not same(key, get_settings().admin_key):
        raise HTTPException(401, "Cle invalide")


class RateLimiter:
    """Fenetre glissante en memoire (une seule instance du serveur)."""

    def __init__(self, limit: int = 300, window_s: int = 60):
        self.limit, self.window_s = limit, window_s
        self.hits: dict[str, deque] = defaultdict(deque)

    def allow(self, client: str) -> bool:
        now = time.monotonic()
        if len(self.hits) > 10_000:
            self.hits.clear()
        queue = self.hits[client]
        while queue and now - queue[0] > self.window_s:
            queue.popleft()
        if len(queue) >= self.limit:
            return False
        queue.append(now)
        return True
