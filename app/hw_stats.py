"""Small stdlib-only Raspberry Pi hardware stats helper.

Reads CPU temperature, memory use, load average, disk use, and uptime from
Linux's proc/sysfs interfaces. Results are cached briefly so frequent UI polls
do not do redundant file reads.
"""

from __future__ import annotations

import os
import threading
import time
from pathlib import Path

_CACHE_LOCK = threading.Lock()
_CACHE = {"ts": 0.0, "data": {}}
_CACHE_SECONDS = 1.5

_TEMP_PATHS = (
    "/sys/class/thermal/thermal_zone0/temp",
    "/sys/class/hwmon/hwmon0/temp1_input",
)


def _read_temp_c() -> float | None:
    for raw_path in _TEMP_PATHS:
        path = Path(raw_path)
        try:
            raw = path.read_text(encoding="ascii").strip()
            value = int(raw)
        except (OSError, ValueError):
            continue
        if value > 1000:
            value = value / 1000.0
        if -40.0 <= value <= 150.0:
            return round(float(value), 1)
    return None


def _read_meminfo_mb() -> tuple[float | None, float | None]:
    values: dict[str, int] = {}
    try:
        text = Path("/proc/meminfo").read_text(encoding="ascii", errors="replace")
    except OSError:
        return None, None
    for line in text.splitlines():
        if ":" not in line:
            continue
        key, rest = line.split(":", 1)
        parts = rest.strip().split()
        if not parts:
            continue
        try:
            values[key.strip()] = int(parts[0])
        except ValueError:
            continue
    total_kb = values.get("MemTotal")
    avail_kb = values.get("MemAvailable")
    if avail_kb is None:
        free = values.get("MemFree", 0)
        buffers = values.get("Buffers", 0)
        cached = values.get("Cached", 0)
        avail_kb = free + buffers + cached
    if not total_kb or total_kb <= 0:
        return None, None
    total_mb = total_kb / 1024.0
    avail_mb = max(0.0, min(float(avail_kb) / 1024.0, total_mb))
    return round(total_mb, 1), round(max(0.0, total_mb - avail_mb), 1)


def _read_load() -> tuple[float | None, float | None, float | None]:
    try:
        one, five, fifteen = os.getloadavg()
        return round(one, 2), round(five, 2), round(fifteen, 2)
    except (OSError, AttributeError):
        return None, None, None


def _read_disk() -> tuple[float | None, float | None, float | None]:
    try:
        st = os.statvfs("/")
        total = float(st.f_blocks * st.f_frsize)
        free = float(st.f_bavail * st.f_frsize)
        if total <= 0:
            return None, None, None
        used = max(0.0, total - free)
        gib = 1024.0**3
        return (
            round(total / gib, 1),
            round(free / gib, 1),
            round(used / total * 100.0, 1),
        )
    except (OSError, AttributeError):
        return None, None, None


def _read_uptime() -> int | None:
    try:
        text = Path("/proc/uptime").read_text(encoding="ascii").strip()
        return int(float(text.split()[0]))
    except (OSError, ValueError, IndexError):
        return None


def _collect() -> dict:
    temp_c = _read_temp_c()
    mem_total_mb, mem_used_mb = _read_meminfo_mb()
    load1, load5, load15 = _read_load()
    disk_total_gb, disk_free_gb, disk_percent = _read_disk()
    uptime_seconds = _read_uptime()
    mem_percent = None
    if mem_total_mb and mem_used_mb is not None and mem_total_mb > 0:
        mem_percent = round(mem_used_mb / mem_total_mb * 100.0, 1)
    return {
        "temp_c": temp_c,
        "mem_total_mb": mem_total_mb,
        "mem_used_mb": mem_used_mb,
        "mem_percent": mem_percent,
        "load1": load1,
        "load5": load5,
        "load15": load15,
        "cpu_count": os.cpu_count() or 1,
        "disk_total_gb": disk_total_gb,
        "disk_free_gb": disk_free_gb,
        "disk_percent": disk_percent,
        "uptime_seconds": uptime_seconds,
    }


def get_system_stats() -> dict:
    now = time.monotonic()
    with _CACHE_LOCK:
        if _CACHE["data"] and now - _CACHE["ts"] < _CACHE_SECONDS:
            return dict(_CACHE["data"])
    data = _collect()
    with _CACHE_LOCK:
        _CACHE["ts"] = now
        _CACHE["data"] = data
        return dict(data)
