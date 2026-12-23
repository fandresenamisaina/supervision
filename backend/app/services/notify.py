"""Envoi Discord et Telegram. Test manuel : python -m app.services.notify"""
import logging

import httpx

from ..config import get_settings
from ..models import Alert, Notification, utcnow

log = logging.getLogger("uvicorn.error")
MAX_ATTEMPTS = 5


def channels():
    s = get_settings()
    found = []
    if s.discord_webhook_url:
        found.append("discord")
    if s.telegram_bot_token and s.telegram_chat_id:
        found.append("telegram")
    return found


def send(channel, text):
    s = get_settings()
    if channel == "discord":
        url = s.discord_webhook_url
        body = {"content": text[:1900], "allowed_mentions": {"parse": []}}
    else:
        url = f"https://api.telegram.org/bot{s.telegram_bot_token}/sendMessage"
        body = {"chat_id": s.telegram_chat_id, "text": text[:4000]}
    try:
        response = httpx.post(url, json=body, timeout=10)
    except Exception as err:  # ne jamais journaliser l'URL : elle contient un secret
        log.warning("%s : envoi impossible (%s)", channel, type(err).__name__)
        return False
    if not response.is_success:
        log.warning("%s : HTTP %s", channel, response.status_code)
    return response.is_success


def flush(db):
    """Envoie les messages en attente, avec 5 essais au maximum."""
    pending = db.query(Notification).filter_by(status="pending").order_by(Notification.id)
    for note in pending.limit(20).all():
        alert = db.get(Alert, note.alert_id)
        title = "RESOLU" if note.event == "resolved" else f"ALERTE {alert.severity.upper()}"
        note.attempts += 1
        if send(note.channel, f"[{title}] {alert.message}"):
            note.status, note.sent_at = "sent", utcnow()
        elif note.attempts >= MAX_ATTEMPTS:
            note.status = "failed"
        db.commit()


if __name__ == "__main__":
    if not channels():
        print("Aucun canal configure dans backend/.env")
    for name in channels():
        print(name, "OK" if send(name, "Test de supervision") else "ECHEC")
