"""Relationship stage logic for the selected person."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass

from bot.config import Settings
from bot.database.db import Database
from bot.database.models import RelationshipState
from bot.services.prompts import AssembledPrompt, PromptService, get_prompts

logger = logging.getLogger(__name__)

BOT_NAME_SETTING_KEY = "bot_name"
BOT_LANGUAGE_SETTING_KEY = "bot_language"
MUTED_CHATS_SETTING_KEY = "muted_chats"
BOT_INTERESTS_SETTING_KEY = "bot_interests"
BOT_PERSONA_NOTES_SETTING_KEY = "bot_persona_notes"

LANGUAGE_CODES = ("auto", "ru", "en")

STAGE_NAMES = {
    0: "Acquaintance",
    1: "Friendly interest",
    2: "Light flirting",
    3: "Romantic",
    4: "Close",
}

# Messages at current stage before auto stage-up (from alice.md ranges, midpoints)
STAGE_UP_THRESHOLDS = {
    0: 12,
    1: 25,
    2: 32,
    3: 40,
}


@dataclass(frozen=True)
class PromptSelection:
    prompt: AssembledPrompt
    is_special_user: bool
    stage: int
    interaction_count: int


class RelationshipService:
    def __init__(
        self,
        db: Database,
        settings: Settings,
        prompts: PromptService | None = None,
    ) -> None:
        self._db = db
        self._settings = settings
        self._prompts = prompts

    @property
    def prompts(self) -> PromptService:
        if self._prompts is None:
            return get_prompts()
        return self._prompts

    async def get_state(self) -> RelationshipState:
        return await self._db.get_relationship_state()

    async def get_bot_name(self) -> str:
        stored = await self._db.get_setting(BOT_NAME_SETTING_KEY)
        raw = stored or self._settings.bot_name
        return self._primary_name(raw)

    async def get_bot_name_aliases(self) -> list[str]:
        stored = await self._db.get_setting(BOT_NAME_SETTING_KEY)
        raw = stored or self._settings.bot_name
        return self._name_aliases(raw)

    @staticmethod
    def _primary_name(raw: str) -> str:
        return next((a for a in RelationshipService._name_aliases(raw)), "Alice")

    @staticmethod
    def _name_aliases(raw: str) -> list[str]:
        seen: list[str] = []
        for part in raw.split(","):
            alias = part.strip()
            if alias and alias not in seen:
                seen.append(alias)
        return seen

    async def set_bot_name(self, name: str) -> str:
        cleaned = name.strip()
        if not cleaned:
            raise ValueError("Bot name cannot be empty")
        await self._db.set_setting(BOT_NAME_SETTING_KEY, cleaned)
        logger.info("Bot name updated to %r", cleaned)
        return cleaned

    async def get_language(self) -> str:
        stored = await self._db.get_setting(BOT_LANGUAGE_SETTING_KEY)
        lang = (stored or self._settings.bot_language).strip().lower()
        if lang not in LANGUAGE_CODES:
            return self._settings.bot_language
        return lang

    async def set_language(self, code: str) -> str:
        normalized = code.strip().lower()
        if normalized not in LANGUAGE_CODES:
            raise ValueError(f"Language must be one of: {', '.join(LANGUAGE_CODES)}")
        await self._db.set_setting(BOT_LANGUAGE_SETTING_KEY, normalized)
        logger.info("Bot language set to %r", normalized)
        return normalized

    async def get_bot_interests(self) -> str:
        stored = await self._db.get_setting(BOT_INTERESTS_SETTING_KEY)
        return (stored or self._settings.bot_interests).strip()

    async def set_bot_interests(self, interests: str) -> str:
        cleaned = interests.strip()
        await self._db.set_setting(BOT_INTERESTS_SETTING_KEY, cleaned)
        logger.info("Bot interests updated to %r", cleaned)
        return cleaned

    async def get_bot_persona_notes(self) -> str:
        stored = await self._db.get_setting(BOT_PERSONA_NOTES_SETTING_KEY)
        return (stored or "").strip()

    async def set_bot_persona_notes(self, notes: str) -> str:
        cleaned = notes.strip()
        await self._db.set_setting(BOT_PERSONA_NOTES_SETTING_KEY, cleaned)
        logger.info("Bot persona notes updated to %r", cleaned)
        return cleaned

    async def get_muted_chats(self) -> set[int]:
        stored = await self._db.get_setting(MUTED_CHATS_SETTING_KEY)
        if not stored:
            return set()
        return set(json.loads(stored))

    async def _set_muted_chats(self, chats: set[int]) -> None:
        await self._db.set_setting(MUTED_CHATS_SETTING_KEY, json.dumps(sorted(chats)))

    async def mute_chat(self, chat_id: int) -> None:
        chats = await self.get_muted_chats()
        chats.add(chat_id)
        await self._set_muted_chats(chats)
        logger.info("Chat %s muted", chat_id)

    async def unmute_chat(self, chat_id: int) -> None:
        chats = await self.get_muted_chats()
        chats.discard(chat_id)
        await self._set_muted_chats(chats)
        logger.info("Chat %s unmuted", chat_id)

    async def is_chat_muted(self, chat_id: int) -> bool:
        return chat_id in await self.get_muted_chats()

    async def get_special_user_id(self) -> int | None:
        state = await self.get_state()
        return state.special_user_id

    async def set_special_user(self, user_id: int) -> RelationshipState:
        state = await self._db.set_special_user(user_id)
        logger.info("Special user set to %s (stage reset to 0)", user_id)
        return state

    async def get_stage(self) -> int:
        state = await self.get_state()
        return state.stage

    async def set_stage(self, stage: int) -> RelationshipState:
        clamped = max(0, min(4, stage))
        state = await self._db.set_stage(clamped, reset_counter=True)
        logger.info("Stage manually set to %s (%s)", clamped, STAGE_NAMES[clamped])
        return state

    async def stage_up(self) -> RelationshipState:
        state = await self.get_state()
        if state.stage >= 4:
            return state
        return await self.set_stage(state.stage + 1)

    async def stage_down(self) -> RelationshipState:
        state = await self.get_state()
        if state.stage <= 0:
            return state
        return await self.set_stage(state.stage - 1)

    async def record_interaction(self, user_id: int) -> RelationshipState:
        state = await self.get_state()
        if state.special_user_id != user_id:
            return state

        state = await self._db.increment_interaction()
        logger.debug(
            "Special user interaction count: %s (stage %s)",
            state.interaction_count,
            state.stage,
        )

        if state.stage < 4:
            threshold = STAGE_UP_THRESHOLDS.get(state.stage)
            if threshold is not None and state.interaction_count >= threshold:
                new_stage = state.stage + 1
                state = await self._db.set_stage(new_stage, reset_counter=True)
                logger.info(
                    "Auto stage-up to %s (%s) after %s interactions",
                    new_stage,
                    STAGE_NAMES[new_stage],
                    threshold,
                )
        return state

    async def get_prompt_for_user(
        self,
        user_id: int,
        extra_context: str | None = None,
        language: str = "auto",
    ) -> PromptSelection:
        state = await self.get_state()
        is_special = state.special_user_id == user_id
        interests = await self.get_bot_interests()
        persona_notes = await self.get_bot_persona_notes()

        if is_special:
            assembled = self.prompts.assemble_system_prompt(
                mode="stage",
                stage=state.stage,
                extra_context=extra_context,
                language=language,
                interests=interests,
                persona_notes=persona_notes,
            )
        else:
            assembled = self.prompts.assemble_system_prompt(
                mode="friendly",
                extra_context=extra_context,
                language=language,
                interests=interests,
                persona_notes=persona_notes,
            )

        return PromptSelection(
            prompt=assembled,
            is_special_user=is_special,
            stage=state.stage if is_special else -1,
            interaction_count=state.interaction_count if is_special else 0,
        )

    def format_stage_summary(self, state: RelationshipState) -> str:
        special = (
            f"<code>{state.special_user_id}</code>"
            if state.special_user_id is not None
            else "not set"
        )
        stage_name = STAGE_NAMES.get(state.stage, "Unknown")
        threshold = STAGE_UP_THRESHOLDS.get(state.stage)
        progress = (
            f"{state.interaction_count}/{threshold} to next stage"
            if threshold is not None and state.stage < 4
            else "max stage (manual only)"
            if state.stage >= 4
            else f"{state.interaction_count} interactions"
        )
        return (
            f"<b>Relationship stage</b>\n"
            f"Special user: {special}\n"
            f"Stage: {state.stage} — {stage_name}\n"
            f"Interactions at stage: {progress}"
        )


_relationship: RelationshipService | None = None


def init_relationship(
    db: Database,
    settings: Settings,
    prompts: PromptService | None = None,
) -> RelationshipService:
    global _relationship
    _relationship = RelationshipService(db, settings, prompts)
    return _relationship


def get_relationship() -> RelationshipService:
    if _relationship is None:
        raise RuntimeError("Relationship service has not been initialized")
    return _relationship
