"""Proactive, unprompted messaging — the bot speaking without being triggered.

Runs as a background loop (see ``start``/``stop``) that periodically looks at
every chat the bot has seen and decides, probabilistically, whether to:

- interject with a topic/question of its own in an active chat,
- revive a chat that's gone quiet for a while, or
- send the special user a personal, unprompted message (rare, scales with stage).

All of this reuses the same prompt assembly and LLM plumbing as the reactive
pipeline in ``response.py`` — the only difference is *what* triggers a reply.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import random
import time
from datetime import UTC, datetime, timedelta

from aiogram import Bot
from aiogram.utils.text_decorations import html_decoration

from bot.config import Settings
from bot.services.llm import LLMError, LLMService
from bot.services.memory import MemoryService
from bot.services.prompts import get_prompts
from bot.services.relationship import RelationshipService

logger = logging.getLogger(__name__)

TOPIC_PROMPT = (
    "You are about to send the *first* message in this group chat, unprompted — "
    "nobody asked you anything and nobody has spoken in a while. Start a short, "
    "natural conversation starter or question of your own, grounded in your own "
    "interests. 1-2 sentences, casual, like a real person texting a group chat out "
    "of the blue. No greeting like 'hi everyone', just say the thing."
)

SPECIAL_PROMPT_TEMPLATE = (
    "You are about to message {name} directly in the group chat, unprompted — "
    "nobody asked you anything, you just felt like reaching out to them "
    "specifically. Write a short, natural message (1-2 sentences) fitting your "
    "current relationship stage with them — a question, a random thought, or just "
    "checking in. Casual, like a real person texting someone they're into. Do not "
    "greet them by name, that will be prepended automatically."
)


def _mention_html(user_id: int, display_name: str) -> str:
    name = display_name if display_name and not display_name.isdigit() else "эй"
    return f'<a href="tg://user?id={user_id}">{html_decoration.quote(name)}</a>'


class ProactiveService:
    def __init__(
        self,
        settings: Settings,
        memory: MemoryService,
        relationship: RelationshipService,
        llm: LLMService,
    ) -> None:
        self._settings = settings
        self._memory = memory
        self._relationship = relationship
        self._llm = llm
        self._bot_id: int | None = None
        self._last_proactive_at: dict[int, float] = {}
        self._task: asyncio.Task | None = None

    def bind_bot_id(self, bot_id: int) -> None:
        self._bot_id = bot_id

    def start(self, bot: Bot) -> None:
        if not self._settings.proactive_enabled:
            logger.info("Proactive messaging disabled (PROACTIVE_ENABLED=false)")
            return
        if self._task is not None:
            return
        self._task = asyncio.create_task(self._loop(bot))
        logger.info(
            "Proactive messaging loop started (interval=%ss)",
            self._settings.proactive_check_interval_seconds,
        )

    async def stop(self) -> None:
        if self._task is None:
            return
        self._task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await self._task
        self._task = None

    async def _loop(self, bot: Bot) -> None:
        interval = self._settings.proactive_check_interval_seconds
        while True:
            await asyncio.sleep(interval)
            try:
                await self._tick(bot)
            except Exception:
                logger.exception("Proactive tick failed")

    async def _tick(self, bot: Bot) -> None:
        chats = await self._memory.get_all_chat_stats()
        for chat_stat in chats:
            chat_id = chat_stat.chat_id
            if await self._relationship.is_chat_muted(chat_id):
                continue
            if not self._cooldown_ok(chat_id):
                continue
            await self._maybe_act(bot, chat_id)

    def _cooldown_ok(self, chat_id: int) -> bool:
        last = self._last_proactive_at.get(chat_id)
        if last is None:
            return True
        return time.monotonic() - last >= self._settings.proactive_cooldown_seconds

    def _mark_sent(self, chat_id: int) -> None:
        self._last_proactive_at[chat_id] = time.monotonic()

    async def _maybe_act(self, bot: Bot, chat_id: int) -> None:
        recent = await self._memory.get_recent_messages(chat_id)

        special_id = await self._relationship.get_special_user_id()
        if special_id is not None and any(m.user_id == special_id for m in recent):
            state = await self._relationship.get_state()
            chance = min(
                1.0,
                self._settings.proactive_special_mention_base_chance * (state.stage + 1),
            )
            if random.random() < chance:
                sent = await self._send_special_mention(bot, chat_id, special_id, state.stage)
                if sent:
                    self._mark_sent(chat_id)
                return

        last_created_at = recent[-1].created_at if recent else None
        is_silent = last_created_at is None or (
            datetime.now(UTC) - last_created_at
            >= timedelta(seconds=self._settings.proactive_silence_timeout_seconds)
        )

        if is_silent:
            if random.random() < self._settings.proactive_silence_chance:
                sent = await self._send_topic(bot, chat_id)
                if sent:
                    self._mark_sent(chat_id)
            return

        if self._is_chat_active(recent) and random.random() < self._settings.proactive_active_chance:
            sent = await self._send_topic(bot, chat_id)
            if sent:
                self._mark_sent(chat_id)

    def _is_chat_active(self, recent: list) -> bool:
        if self._settings.active_chat_min_messages <= 0:
            return True
        threshold = datetime.now(UTC) - timedelta(
            seconds=self._settings.active_chat_window_seconds
        )
        count = sum(1 for m in recent if m.created_at and m.created_at >= threshold)
        return count >= self._settings.active_chat_min_messages

    async def _send_topic(self, bot: Bot, chat_id: int) -> bool:
        assembled = get_prompts().assemble_system_prompt(
            mode="friendly",
            language=await self._relationship.get_language(),
            interests=await self._relationship.get_bot_interests(),
            persona_notes=await self._relationship.get_bot_persona_notes(),
        )
        try:
            text = await self._llm.generate_reply(assembled.system_prompt, [], TOPIC_PROMPT)
        except LLMError:
            logger.exception("Proactive topic generation failed in chat %s", chat_id)
            return False

        text = text.strip()
        if not text or self._bot_id is None:
            return False

        try:
            await bot.send_message(chat_id, text)
        except Exception:
            logger.exception("Failed to send proactive message in chat %s", chat_id)
            return False

        await self._memory.store_assistant_message(
            chat_id=chat_id, user_id=self._bot_id, content=text
        )
        logger.info("Sent proactive interjection in chat %s", chat_id)
        return True

    async def _send_special_mention(
        self, bot: Bot, chat_id: int, special_id: int, stage: int
    ) -> bool:
        display_name = await self._memory.get_display_name(special_id)
        assembled = get_prompts().assemble_system_prompt(
            mode="stage",
            stage=stage,
            language=await self._relationship.get_language(),
            interests=await self._relationship.get_bot_interests(),
            persona_notes=await self._relationship.get_bot_persona_notes(),
        )
        try:
            text = await self._llm.generate_reply(
                assembled.system_prompt,
                [],
                SPECIAL_PROMPT_TEMPLATE.format(name=display_name),
            )
        except LLMError:
            logger.exception(
                "Proactive special-user generation failed in chat %s", chat_id
            )
            return False

        text = text.strip()
        if not text or self._bot_id is None:
            return False

        mention = _mention_html(special_id, display_name)
        full_text = f"{mention}, {text}"

        try:
            await bot.send_message(chat_id, full_text)
        except Exception:
            logger.exception(
                "Failed to send proactive special-user message in chat %s", chat_id
            )
            return False

        await self._memory.store_assistant_message(
            chat_id=chat_id, user_id=self._bot_id, content=text
        )
        logger.info("Sent proactive special-user mention in chat %s", chat_id)
        return True


_proactive: ProactiveService | None = None


def init_proactive(
    settings: Settings,
    memory: MemoryService,
    relationship: RelationshipService,
    llm: LLMService,
) -> ProactiveService:
    global _proactive
    _proactive = ProactiveService(settings, memory, relationship, llm)
    return _proactive


def get_proactive() -> ProactiveService:
    if _proactive is None:
        raise RuntimeError("Proactive service has not been initialized")
    return _proactive
