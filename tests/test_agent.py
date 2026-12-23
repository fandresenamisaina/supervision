import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))

from network import parse_ping, valid_host  # noqa: E402


def test_ping_windows_francais():
    out = "temps<1ms TTL=128\nMinimum = 0ms\ntemps<1ms TTL=128\n"
    assert parse_ping(out, 2) == {"success": True, "latency_ms": 1.0, "loss_pct": 0.0}


def test_ping_linux_avec_perte():
    out = "64 bytes from 1.1.1.1: icmp_seq=1 ttl=57 time=12.5 ms\n"
    assert parse_ping(out, 4) == {"success": True, "latency_ms": 12.5, "loss_pct": 75.0}


def test_cible_dangereuse_refusee():
    assert not valid_host("-t")
    assert not valid_host("a b & calc")
    assert valid_host("192.168.56.10")