"""Agent de supervision. `--once` affiche un rapport sans rien envoyer."""
import argparse
import json
import logging
import os
import platform
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

try:
    import tomllib
except ImportError:  # Python 3.10
    import tomli as tomllib

from collectors import collect_system
from network import check_port, ping, valid_host

BASE = Path(__file__).resolve().parent
log = logging.getLogger("agent")


def load_env(path):
    if path.exists():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())


def load_config(path):
    if not path.exists():
        sys.exit(f"Fichier absent : {path} (copiez config.example.toml)")
    cfg = tomllib.loads(path.read_text(encoding="utf-8-sig"))
    pings = cfg.get("ping", [])
    ports = [(t.get("host"), p) for t in cfg.get("tcp", []) for p in t.get("ports", [])]
    for host in pings + [h for h, _ in ports]:
        if not valid_host(host):
            sys.exit(f"Cible invalide : {host!r}")
    if any(not isinstance(p, int) or not 0 < p < 65536 for _, p in ports):
        sys.exit("Port invalide (1 a 65535)")
    if len(pings) > 20 or len(ports) > 50:
        sys.exit("Trop de cibles (20 pings et 50 ports au maximum)")
    return {"interval_s": max(10, int(cfg.get("interval_s", 30))),
            "ping": pings, "ports": ports}


def build_report(cfg):
    with ThreadPoolExecutor(max_workers=10) as pool:
        jobs = [pool.submit(ping, h) for h in cfg["ping"]]
        jobs += [pool.submit(check_port, h, p) for h, p in cfg["ports"]]
        system = collect_system()
        checks = [job.result() for job in jobs]
    return {"report_id": str(uuid.uuid4()),
            "collected_at": datetime.now(timezone.utc).isoformat(),
            "os": platform.system(), "interval_s": cfg["interval_s"],
            **system, "checks": checks}


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Evite d'envoyer la cle a une autre adresse."""
    def redirect_request(self, *args, **kwargs):
        return None


OPENER = urllib.request.build_opener(NoRedirect)


def send(url, key, report):
    """True si le rapport peut etre retire de la file."""
    request = urllib.request.Request(
        url, data=json.dumps(report).encode(), method="POST",
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                 "User-Agent": "supervision-agent/1.0"})
    try:
        with OPENER.open(request, timeout=90):
            return True
    except urllib.error.HTTPError as err:
        log.warning("Serveur : HTTP %s", err.code)
        return err.code in (400, 413, 422)  # rapport refuse : inutile de reessayer
    except (urllib.error.URLError, OSError) as err:
        log.warning("API injoignable : %s", err)
        return False


def api_endpoint():
    base = os.environ.get("API_URL", "").rstrip("/")
    parsed = urlparse(base)
    local = parsed.hostname in ("127.0.0.1", "localhost", "::1")
    insecure = os.environ.get("ALLOW_INSECURE_HTTP") == "1"
    if parsed.scheme != "https" and not (parsed.scheme == "http" and (local or insecure)):
        sys.exit("API_URL doit commencer par https:// (http autorise en local)")
    return base + "/api/v1/agent/reports"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="affiche un rapport, sans envoi")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    load_env(BASE / ".env")
    cfg = load_config(BASE / "config.toml")
    if args.once:
        print(json.dumps(build_report(cfg), indent=2))
        return
    url, key = api_endpoint(), os.environ.get("AGENT_KEY")
    if not key:
        sys.exit("AGENT_KEY manquante dans agent/.env")
    queue = deque(maxlen=20)  # conserve les derniers rapports pendant une coupure
    while True:
        start = time.monotonic()
        queue.append(build_report(cfg))
        while queue and send(url, key, queue[0]):
            queue.popleft()
        log.info("%d rapport(s) en attente", len(queue))
        time.sleep(max(1, cfg["interval_s"] - (time.monotonic() - start)))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("Arret de l'agent")