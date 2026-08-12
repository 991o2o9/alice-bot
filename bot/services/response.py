"""Message response pipeline — trigger evaluation, memory, prompts, and LLM."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import AsyncIterator

from aiogram import Bot
from aiogram.types import Message

from bot.config import Settings
from bot.services.cooldown import CooldownService
from bot.services.llm import ChatMessage, LLMError, LLMService
from bot.services.memory import MemoryService
from bot.services.prompts import get_prompts
from bot.services.relationship import RelationshipService
from bot.services.triggers import TriggerResult, evaluate_trigger

logger = logging.getLogger(__name__)

TELEGRAM_MESSAGE_LIMIT = 4000
MAX_REPLY_PARTS = 3
HISTORY_MESSAGES_FOR_FACTS = 10
TYPING_ACTION_INTERVAL_SECONDS = 4.0


@asynccontextmanager
async def _typing_indicator(bot: Bot, chat_id: int) -> AsyncIterator[None]:
    async def _loop() -> None:
        while True:
            try:
                await bot.send_chat_action(chat_id, "typing")
            except Exception:
                logger.debug("Failed to send typing action in chat %s", chat_id, exc_info=True)
            await asyncio.sleep(TYPING_ACTION_INTERVAL_SECONDS)

    task = asyncio.create_task(_loop())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


def _split_reply(
    text: str,
    limit: int = TELEGRAM_MESSAGE_LIMIT,
    max_parts: int = MAX_REPLY_PARTS,
) -> list[str]:
    text = text.strip()
    if not text:
        return []
    if len(text) <= limit:
        return [text]

    chunks: list[str] = []
    remaining = text
    while remaining and len(chunks) < max_parts:
        if len(remaining) <= limit:
            chunks.append(remaining)
            remaining = ""
            break
        cut = remaining.rfind("\n", 0, limit)
        if cut <= 0:
            cut = limit
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()

    if remaining and chunks:
        chunks[-1] = chunks[-1][: limit - 1].rstrip() + "…"

    return chunks


class ResponseService:
    def __init__(
        self,
        settings: Settings,
        memory: MemoryService,
        relationship: RelationshipService,
        cooldown: CooldownService,
        llm: LLMService,
    ) -> None:
        self._settings = settings
        self._memory = memory
        self._relationship = relationship
        self._cooldown = cooldown
        self._llm = llm
        self._bot_id: int | None = None
        self._bot_username: str | None = None
        self._background_tasks: set[asyncio.Task] = set()

    async def bind_bot_identity(self, bot_id: int, bot_username: str | None) -> None:
        self._bot_id = bot_id
        self._bot_username = bot_username

    async def process_message(
        self,
        message: Message,
        *,
        is_media: bool = False,
        media_description: str | None = None,
    ) -> TriggerResult | None:
        if message.from_user is None or self._bot_id is None:
            return None

        if await self._relationship.is_chat_muted(message.chat.id):
            logger.debug("Chat %s is muted — skipping", message.chat.id)
            return TriggerResult(False, "muted", 0.0)

        bot_name = ",".join(await self._relationship.get_bot_name_aliases())
        special_user_id = await self._relationship.get_special_user_id()
        is_chat_active = await self._is_chat_active(message.chat.id)
        is_reply_to_bot = bool(
            message.reply_to_message
            and message.reply_to_message.from_user
            and message.reply_to_message.from_user.id == self._bot_id
        )
        prev_was_bot = await self._prev_message_was_bot(message.chat.id)

        trigger = evaluate_trigger(
            message,
            bot_name=bot_name,
            bot_id=self._bot_id,
            bot_username=self._bot_username,
            special_user_id=special_user_id,
            random_reply_probability=self._settings.random_reply_probability,
            is_media=is_media,
            is_chat_active=is_chat_active,
            is_reply_to_bot=is_reply_to_bot,
            prev_was_bot=prev_was_bot,
        )

        if not trigger.should_reply:
            logger.debug(
                "No reply in chat %s from user %s: %s",
                message.chat.id,
                message.from_user.id,
                trigger.reason,
            )
            return trigger

        if not self._cooldown.is_allowed(message.chat.id):
            logger.info(
                "Reply skipped (cooldown) in chat %s, trigger was: %s",
                message.chat.id,
                trigger.reason,
            )
            return TriggerResult(False, "cooldown", 0.0)

        selection = await self._relationship.get_prompt_for_user(
            message.from_user.id,
            language=await self._relationship.get_language(),
        )
        logger.info(
            "Prompt selected — chat=%s user=%s special=%s stage=%s mode=%s trigger=%s",
            message.chat.id,
            message.from_user.id,
            selection.is_special_user,
            selection.stage,
            selection.prompt.mode,
            trigger.reason,
        )

        if self._settings.debug_triggers:
            await message.reply(
                f"[debug] trigger=<code>{trigger.reason}</code>\n"
                f"mode=<code>{selection.prompt.mode}</code>\n"
                f"stage=<code>{selection.stage}</code>\n"
                f"special=<code>{selection.is_special_user}</code>"
            )
            self._cooldown.mark_reply(message.chat.id)
            if selection.is_special_user:
                await self._relationship.record_interaction(message.from_user.id)
            return trigger

        user_text = (message.text or message.caption or "").strip()
        if is_media and media_description:
            media_note = f"[shared media] {media_description}"
            user_text = f"{user_text}\n{media_note}" if user_text else media_note
        if not user_text:
            logger.debug("No text/caption/media description to respond to in chat %s", message.chat.id)
            return trigger

        display_name = await self._memory.get_display_name(message.from_user.id)
        extra_context = await self._build_extra_context(message.from_user.id, display_name)

        assembled = get_prompts().assemble_system_prompt(
            mode=selection.prompt.mode,
            stage=selection.stage if selection.is_special_user else None,
            extra_context=extra_context,
            language=await self._relationship.get_language(),
            interests=await self._relationship.get_bot_interests(),
            persona_notes=await self._relationship.get_bot_persona_notes(),
        )
        history = await self._build_history(message.chat.id)

        try:
            async with _typing_indicator(message.bot, message.chat.id):
                reply_text = await self._llm.generate_reply(
                    assembled.system_prompt,
                    history,
                    f"{display_name}: {user_text}",
                )
        except LLMError:
            logger.exception("LLM reply generation failed in chat %s", message.chat.id)
            return trigger

        reply_parts = _split_reply(reply_text)
        if not reply_parts:
            logger.warning("Empty LLM reply in chat %s — skipping send", message.chat.id)
            return trigger

        await message.reply(reply_parts[0])
        for part in reply_parts[1:]:
            await message.answer(part)

        self._cooldown.mark_reply(message.chat.id)
        await self._memory.store_assistant_message(
            chat_id=message.chat.id,
            user_id=self._bot_id,
            content=reply_text.strip(),
        )
        if selection.is_special_user:
            await self._relationship.record_interaction(message.from_user.id)

        self._spawn_background(
            self._extract_facts(message.chat.id, message.from_user.id, display_name, user_text)
        )

        return trigger

    async def _is_chat_active(self, chat_id: int) -> bool:
        if self._settings.active_chat_min_messages <= 0:
            return True

        recent = await self._memory.get_recent_messages(chat_id)
        threshold = datetime.now(UTC) - timedelta(
            seconds=self._settings.active_chat_window_seconds
        )
        count = sum(
            1
            for m in recent
            if m.created_at is not None and m.created_at >= threshold
        )
        return count >= self._settings.active_chat_min_messages

    async def _prev_message_was_bot(self, chat_id: int) -> bool:
        stored = await self._memory.get_recent_messages(chat_id)
        if len(stored) < 2:
            return False
        prev = stored[-2]
        if prev.user_id != self._bot_id:
            return False
        window = timedelta(seconds=max(60, self._settings.active_chat_window_seconds))
        if prev.created_at is None:
            return False
        return datetime.now(UTC) - prev.created_at <= window

    async def _build_history(self, chat_id: int) -> list[ChatMessage]:
        stored_messages = await self._memory.get_recent_messages(chat_id)
        # The message currently being handled was already persisted by
        # MemoryMiddleware before this pipeline ran — it's the newest entry.
        if stored_messages:
            stored_messages = stored_messages[:-1]

        history: list[ChatMessage] = []
        for stored in stored_messages:
            if stored.role == "assistant":
                history.append(ChatMessage("assistant", stored.content))
            else:
                name = await self._memory.get_display_name(stored.user_id)
                history.append(ChatMessage("user", f"{name}: {stored.content}"))
        return history

    async def _build_extra_context(self, user_id: int, display_name: str) -> str | None:
        participant = await self._memory.get_participant(user_id)
        extracted_facts = await self._memory.get_extracted_facts(user_id)

        facts: list[str] = list(participant.facts) if participant else []
        for extracted in extracted_facts:
            if extracted.fact not in facts:
                facts.append(extracted.fact)

        if not facts:
            return None

        lines = [f"Known facts about {display_name}:"]
        lines.extend(f"- {fact}" for fact in facts[:20])
        return "\n".join(lines)

    async def _extract_facts(
        self,
        chat_id: int,
        user_id: int,
        display_name: str,
        latest_message: str,
    ) -> None:
        try:
            participant = await self._memory.upsert_participant(user_id, display_name)
            known_facts = "\n".join(participant.facts) if participant.facts else "(none)"

            recent = await self._memory.get_recent_messages(chat_id, HISTORY_MESSAGES_FOR_FACTS)
            recent_lines: list[str] = []
            for m in recent:
                if m.role != "user":
                    continue
                name = await self._memory.get_display_name(m.user_id)
                recent_lines.append(f"{name}: {m.content}")
            recent_text = "\n".join(recent_lines)

            prompt = get_prompts().get_fact_extraction_template().format(
                display_name=display_name,
                user_id=user_id,
                known_facts=known_facts,
                recent_messages=recent_text,
                latest_message=latest_message,
            )

            result = await self._llm.extract_facts(prompt)
        except LLMError:
            logger.exception("Fact extraction failed for user %s in chat %s", user_id, chat_id)
            return

        for line in result.splitlines():
            fact = line.strip(" -\t")
            if not fact or fact.upper() == "NONE":
                continue
            added = await self._memory.add_extracted_fact(user_id, fact)
            if added:
                await self._memory.add_participant_fact(user_id, fact)

    def _spawn_background(self, coro) -> None:
        task = asyncio.create_task(coro)
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)


_response: ResponseService | None = None


def init_response(
    settings: Settings,
    memory: MemoryService,
    relationship: RelationshipService,
    cooldown: CooldownService,
    llm: LLMService,
) -> ResponseService:
    global _response
    _response = ResponseService(settings, memory, relationship, cooldown, llm)
    return _response


def get_response() -> ResponseService:
    if _response is None:
        raise RuntimeError("Response service has not been initialized")
    return _response
