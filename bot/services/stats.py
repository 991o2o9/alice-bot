"""Process uptime tracking."""

from __future__ import annotations

import time

_start_time: float | None = None


def mark_start() -> None:
    global _start_time
    _start_time = time.monotonic()


def get_uptime_seconds() -> float:
    if _start_time is None:
        return 0.0
    return time.monotonic() - _start_time


def format_uptime(seconds: float) -> str:
    total = int(seconds)
    days, remainder = divmod(total, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, secs = divmod(remainder, 60)

    parts: list[str] = []
    if days:
        parts.append(f"{days}d")
    if hours or days:
        parts.append(f"{hours}h")
    if minutes or hours or days:
        parts.append(f"{minutes}m")
    parts.append(f"{secs}s")
    return " ".join(parts)
