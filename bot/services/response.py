"""Message response pipeline (LLM integration in Phase 4)."""

from __future__ import annotations

import logging

from aiogram.types import Message

from bot.config import Settings
from bot.services.cooldown import CooldownService
from bot.services.memory import MemoryService
from bot.services.relationship import RelationshipService
from bot.services.triggers import TriggerResult, evaluate_trigger

logger = logging.getLogger(__name__)


class ResponseService:
    def __init__(
        self,
        settings: Settings,
        memory: MemoryService,
        relationship: RelationshipService,
        cooldown: CooldownService,
    ) -> None:
        self._settings = settings
        self._memory = memory
        self._relationship = relationship
        self._cooldown = cooldown
        self._bot_id: int | None = None
        self._bot_username: str | None = None

    async def bind_bot_identity(self, bot_id: int, bot_username: str | None) -> None:
        self._bot_id = bot_id
        self._bot_username = bot_username

    async def process_message(
        self,
        message: Message,
        *,
        is_media: bool = False,
    ) -> TriggerResult | None:
        if message.from_user is None or self._bot_id is None:
            return None

        bot_name = await self._relationship.get_bot_name()
        special_user_id = await self._relationship.get_special_user_id()

        trigger = evaluate_trigger(
            message,
            bot_name=bot_name,
            bot_id=self._bot_id,
            bot_username=self._bot_username,
            special_user_id=special_user_id,
            random_reply_probability=self._settings.random_reply_probability,
            is_media=is_media,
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

        selection = await self._relationship.get_prompt_for_user(message.from_user.id)
        logger.info(
            "Prompt selected — chat=%s user=%s special=%s stage=%s mode=%s trigger=%s",
            message.chat.id,
            message.from_user.id,
            selection.is_special_user,
            selection.stage,
            selection.prompt.mode,
            trigger.reason,
        )

        if selection.is_special_user:
            await self._relationship.record_interaction(message.from_user.id)

        if self._settings.debug_triggers:
            await message.reply(
                f"[debug] trigger=<code>{trigger.reason}</code>\n"
                f"mode=<code>{selection.prompt.mode}</code>\n"
                f"stage=<code>{selection.stage}</code>\n"
                f"special=<code>{selection.is_special_user}</code>"
            )
            self._cooldown.mark_reply(message.chat.id)
            return trigger

        # Phase 4: call LLM with selection.prompt.system_prompt and send reply.
        logger.debug(
            "LLM step skipped (Phase 4) — would reply to chat %s",
            message.chat.id,
        )
        return trigger


_response: ResponseService | None = None


def init_response(
    settings: Settings,
    memory: MemoryService,
    relationship: RelationshipService,
    cooldown: CooldownService,
) -> ResponseService:
    global _response
    _response = ResponseService(settings, memory, relationship, cooldown)
    return _response


def get_response() -> ResponseService:
    if _response is None:
        raise RuntimeError("Response service has not been initialized")
    return _response
