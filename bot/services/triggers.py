"""Smart reply trigger detection."""

from __future__ import annotations

import logging
import random
import re
from dataclasses import dataclass

from aiogram.types import Message

logger = logging.getLogger(__name__)

QUESTION_PATTERNS = (
    r"\?",
    r"\bwhat do you think\b",
    r"\bwdyt\b",
    r"\banyone\b",
    r"\beveryone\b",
    r"\bwho knows\b",
    r"\bcan someone\b",
    r"\bdoes anyone\b",
    r"\bwhat about\b",
    r"\bhow about\b",
    r"\byour opinion\b",
    r"\bчто думаешь\b",
    r"\bкак думаешь\b",
    r"\bкто знает\b",
    r"\bкак вам\b",
    r"\bкак вам\b",
)


@dataclass(frozen=True)
class TriggerResult:
    should_reply: bool
    reason: str
    confidence: float = 1.0


def _contains_name(text: str, bot_name: str) -> bool:
    if not bot_name:
        return False
    pattern = rf"(?<!\w){re.escape(bot_name)}(?!\w)"
    return bool(re.search(pattern, text, re.IGNORECASE))


def _is_bot_mentioned(message: Message, bot_id: int, bot_username: str | None) -> bool:
    if not message.entities:
        return False

    text = message.text or message.caption or ""
    for entity in message.entities:
        if entity.type == "mention" and bot_username:
            mention = text[entity.offset : entity.offset + entity.length]
            if mention.lower() == f"@{bot_username.lower()}":
                return True
        if entity.type == "text_mention" and entity.user and entity.user.id == bot_id:
            return True
    return False


def _expects_response(text: str) -> bool:
    lowered = text.lower()
    return any(re.search(pattern, lowered) for pattern in QUESTION_PATTERNS)


def evaluate_trigger(
    message: Message,
    *,
    bot_name: str,
    bot_id: int,
    bot_username: str | None,
    special_user_id: int | None,
    random_reply_probability: float,
    is_media: bool = False,
    is_chat_active: bool = True,
) -> TriggerResult:
    text = (message.text or message.caption or "").strip()
    user = message.from_user

    if is_media:
        return TriggerResult(True, "media", 0.95)

    if not text:
        return TriggerResult(False, "empty_message", 0.0)

    if _is_bot_mentioned(message, bot_id, bot_username):
        return TriggerResult(True, "bot_mention", 1.0)

    if _contains_name(text, bot_name):
        return TriggerResult(True, "name_mention", 0.95)

    if _expects_response(text):
        return TriggerResult(True, "response_expected", 0.7)

    probability = random_reply_probability if is_chat_active else 0.0
    if user and special_user_id is not None and user.id == special_user_id:
        probability = min(1.0, probability * 3)

    if probability > 0 and random.random() < probability:
        reason = "random_interjection"
        if user and special_user_id is not None and user.id == special_user_id:
            reason = "random_interjection_special_user"
        return TriggerResult(True, reason, probability)

    return TriggerResult(False, "no_trigger", 0.0)
