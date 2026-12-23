"""Mesures locales, sans droits administrateur."""
import psutil


def collect_disks():
    disks = []
    for part in psutil.disk_partitions(all=False):
        if "cdrom" in part.opts or part.fstype in ("", "squashfs"):
            continue
        try:
            usage = psutil.disk_usage(part.mountpoint)
        except OSError:  # lecteur vide ou acces refuse
            continue
        disks.append({"mount": part.mountpoint, "pct": usage.percent,
                      "total_gb": round(usage.total / 1024**3, 1)})
    return disks


def collect_system():
    return {
        "cpu_pct": psutil.cpu_percent(interval=1),
        "ram_pct": psutil.virtual_memory().percent,
        "disks": collect_disks(),
    }