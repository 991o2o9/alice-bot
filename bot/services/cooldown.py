"""Reply cooldown tracking."""

from __future__ import annotations

import logging
import time

logger = logging.getLogger(__name__)


class CooldownService:
    def __init__(self, cooldown_seconds: float) -> None:
        self._cooldown_seconds = cooldown_seconds
        self._last_reply_at: dict[int, float] = {}

    def is_allowed(self, chat_id: int) -> bool:
        if self._cooldown_seconds <= 0:
            return True

        last = self._last_reply_at.get(chat_id)
        if last is None:
            return True

        elapsed = time.monotonic() - last
        if elapsed < self._cooldown_seconds:
            logger.debug(
                "Cooldown active for chat %s (%.1fs / %.1fs)",
                chat_id,
                elapsed,
                self._cooldown_seconds,
            )
            return False
        return True

    def mark_reply(self, chat_id: int) -> None:
        self._last_reply_at[chat_id] = time.monotonic()

    def seconds_remaining(self, chat_id: int) -> float:
        last = self._last_reply_at.get(chat_id)
        if last is None:
            return 0.0
        elapsed = time.monotonic() - last
        return max(0.0, self._cooldown_seconds - elapsed)


_cooldown: CooldownService | None = None


def init_cooldown(cooldown_seconds: float) -> CooldownService:
    global _cooldown
    _cooldown = CooldownService(cooldown_seconds)
    return _cooldown


def get_cooldown() -> CooldownService:
    if _cooldown is None:
        raise RuntimeError("Cooldown service has not been initialized")
    return _cooldown
