"""Ping (commande systeme) et test de ports TCP (socket)."""
import os
import platform
import re
import socket
import subprocess
import sys
import time

# "temps<1ms" (Windows FR), "time=0.045 ms" (Linux et Windows EN)
REPLY = re.compile(r"(?:time|temps)\s*[=<]\s*(\d+(?:[.,]\d+)?)\s*ms", re.IGNORECASE)
# Refuse tout ce qui pourrait passer pour une option de commande
HOST = re.compile(r"^[A-Za-z0-9:][A-Za-z0-9.:_-]{0,252}$")


def valid_host(host):
    return isinstance(host, str) and bool(HOST.match(host))


def parse_ping(output, sent):
    times = [float(t.replace(",", ".")) for t in REPLY.findall(output)][:sent]
    latency = round(sum(times) / len(times), 2) if times else None
    return {"success": bool(times), "latency_ms": latency,
            "loss_pct": round(100 * (sent - len(times)) / sent, 1)}


def ping(host, count=4):
    if platform.system() == "Windows":
        cmd = ["ping", "-n", str(count), "-w", "1000", host]
    else:
        cmd = ["ping", "-n", "-c", str(count), "-W", "1", host]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=count * 3,
                              env={**os.environ, "LC_ALL": "C"})
        output = done.stdout.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        output = ""
    except OSError as err:  # commande ping absente ou bloquee
        print(f"ping indisponible : {err}", file=sys.stderr)
        output = ""
    return {"kind": "ping", "target": host, "port": None, **parse_ping(output, count)}


def check_port(host, port, timeout=2.0):
    start = time.perf_counter()
    try:
        with socket.create_connection((host, port), timeout=timeout):
            latency = round((time.perf_counter() - start) * 1000, 2)
        ok = True
    except OSError:
        latency, ok = None, False
    return {"kind": "tcp", "target": host, "port": port, "success": ok,
            "latency_ms": latency, "loss_pct": None}