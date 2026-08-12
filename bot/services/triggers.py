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
    r"\bчто нравится\b",
    r"\bчто скажешь\b",
    r"\bкак тебе\b",
    r"\bкто хочет\b",
    r"\bсколько стоит\b",
    r"\bесть ли\b",
    r"\bнравится ли\b",
)

# Question words that signal a question when they open the message (or follow
# a light filler/pronoun prefix like "а тебе что...").
_QUESTION_WORD = (
    r"что|кто|как|где|куда|откуда|когда|почему|зачем|какой|какая|какое|"
    r"какие|каких|каким|какую|сколько|чей|чья|чьё|чьи|кому|кем|который|"
    r"которая|которое|которые|подскажи|посоветуй|посоветуешь|поможешь|"
    r"помоги|можно|what|where|when|why|who|how|which"
)

_LEADING_QUESTION_RE = re.compile(
    r"^\s*"
    r"(?:(?:а|и|ну|так|вот|вообще|короче|кстати|слушай|слышь)\s*,?\s*)?"
    r"(?:(?:ты|вы|тебе|вам|мне|нам|мы|у\s+тебя|у\s+вас)\s*,?\s*)?"
    rf"\b(?:{_QUESTION_WORD})\b(?!-)",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TriggerResult:
    should_reply: bool
    reason: str
    confidence: float = 1.0


def _contains_name(text: str, bot_name: str) -> bool:
    if not bot_name:
        return False

    for alias in bot_name.split(","):
        alias = alias.strip()
        if not alias:
            continue
        if _name_exact_in(text, alias) or _name_fuzzy_in(text, alias):
            return True
    return False


def _name_exact_in(text: str, alias: str) -> bool:
    pattern = rf"(?<!\w){re.escape(alias)}(?!\w)"
    return bool(re.search(pattern, text, re.IGNORECASE))


def _name_fuzzy_in(text: str, alias: str, max_edits: int = 1) -> bool:
    if len(alias) < 3:
        return False
    alias_lower = alias.lower()
    first_letters = set(re.findall(r"[\w]+", alias_lower))
    if not first_letters:
        return False
    head = alias_lower[:1].upper() + alias_lower[:1].lower()
    for word in re.findall(r"(?<!\w)[\w]+", text):
        if word == alias:
            continue
        if not word[:1] in head:
            continue
        if _levenshtein(word.lower(), alias_lower) <= max_edits:
            return True
    return False


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(
                min(
                    previous[j] + 1,
                    current[j - 1] + 1,
                    previous[j - 1] + (ca != cb),
                )
            )
        previous = current
    return previous[-1]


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
    if any(re.search(pattern, lowered) for pattern in QUESTION_PATTERNS):
        return True
    # A message that opens with a question word (with an optional filler /
    # pronoun prefix) is treated as a direct question, e.g. "а тебе что нравится".
    return bool(_LEADING_QUESTION_RE.match(lowered))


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
    is_reply_to_bot: bool = False,
    prev_was_bot: bool = False,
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

    if is_reply_to_bot:
        return TriggerResult(True, "reply_to_bot", 0.9)

    if _expects_response(text):
        return TriggerResult(True, "response_expected", 0.7)

    if prev_was_bot:
        return TriggerResult(True, "continuation", 0.75)

    probability = random_reply_probability if is_chat_active else 0.0
    if user and special_user_id is not None and user.id == special_user_id:
        probability = min(1.0, probability * 3)

    if probability > 0 and random.random() < probability:
        reason = "random_interjection"
        if user and special_user_id is not None and user.id == special_user_id:
            reason = "random_interjection_special_user"
        return TriggerResult(True, reason, probability)

    return TriggerResult(False, "no_trigger", 0.0)
