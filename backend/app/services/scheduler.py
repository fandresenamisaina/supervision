"""Boucle de fond : alertes puis notifications, toutes les 10 secondes."""
import asyncio
import logging

from ..database import SessionLocal
from .alerts import evaluate
from .notify import flush

log = logging.getLogger("uvicorn.error")


def tick():
    with SessionLocal() as db:
        evaluate(db)
        flush(db)


async def run(period=10):
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            log.exception("Erreur du moteur d'alertes")
        await asyncio.sleep(period)
