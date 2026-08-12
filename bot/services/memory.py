"""Short-term and long-term memory management."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from bot.config import Settings
from bot.database.db import Database
from bot.database.models import ChatStats, ExtractedFact, Participant, StoredMessage

logger = logging.getLogger(__name__)


@dataclass
class MemoryContext:
    recent_messages: list[StoredMessage]
    participant: Participant | None
    extracted_facts: list[ExtractedFact]


class MemoryService:
    def __init__(self, db: Database, settings: Settings) -> None:
        self._db = db
        self._settings = settings

    @property
    def short_term_limit(self) -> int:
        return self._settings.short_term_memory_size

    async def store_user_message(
        self,
        chat_id: int,
        user_id: int,
        display_name: str,
        content: str,
    ) -> int:
        await self._db.upsert_participant(user_id, display_name)
        message_id = await self._db.add_message(
            chat_id=chat_id,
            user_id=user_id,
            role="user",
            content=content,
        )
        await self._db.increment_chat_message_count(chat_id)
        pruned = await self._db.prune_messages(chat_id, self.short_term_limit)
        if pruned:
            logger.debug(
                "Pruned %d old message(s) in chat %s", pruned, chat_id
            )
        return message_id

    async def store_assistant_message(
        self,
        chat_id: int,
        user_id: int,
        content: str,
    ) -> int:
        message_id = await self._db.add_message(
            chat_id=chat_id,
            user_id=user_id,
            role="assistant",
            content=content,
        )
        await self._db.increment_chat_reply_count(chat_id)
        await self._db.prune_messages(chat_id, self.short_term_limit)
        return message_id

    async def get_recent_messages(
        self, chat_id: int, limit: int | None = None
    ) -> list[StoredMessage]:
        return await self._db.get_recent_messages(
            chat_id, limit or self.short_term_limit
        )

    async def upsert_participant(
        self, user_id: int, display_name: str
    ) -> Participant:
        return await self._db.upsert_participant(user_id, display_name)

    async def get_display_name(self, user_id: int) -> str:
        participant = await self._db.get_participant(user_id)
        if participant and participant.display_name:
            return participant.display_name
        return str(user_id)

    async def get_participant(self, user_id: int) -> Participant | None:
        return await self._db.get_participant(user_id)

    async def get_extracted_facts(self, user_id: int) -> list[ExtractedFact]:
        return await self._db.get_extracted_facts(user_id)

    async def add_participant_fact(self, user_id: int, fact: str) -> bool:
        return await self._db.append_participant_fact(user_id, fact)

    async def add_extracted_fact(
        self,
        user_id: int,
        fact: str,
        source_message_id: int | None = None,
    ) -> bool:
        return await self._db.add_extracted_fact(user_id, fact, source_message_id)

    async def get_context(self, chat_id: int, user_id: int) -> MemoryContext:
        recent_messages = await self.get_recent_messages(chat_id)
        participant = await self._db.get_participant(user_id)
        extracted_facts = await self._db.get_extracted_facts(user_id)
        return MemoryContext(
            recent_messages=recent_messages,
            participant=participant,
            extracted_facts=extracted_facts,
        )

    async def get_memory_overview(self) -> dict[str, Any]:
        participants = await self._db.list_participants()
        all_facts = await self._db.list_all_extracted_facts()
        relationship = await self._db.get_relationship_state()
        return {
            "participants": participants,
            "extracted_facts": all_facts,
            "relationship": relationship,
        }

    async def clear_long_term_memory(self) -> dict[str, int]:
        stats = await self._db.clear_long_term_memory()
        logger.info("Long-term memory cleared: %s", stats)
        return stats

    async def get_all_chat_stats(self) -> list[ChatStats]:
        return await self._db.get_all_chat_stats()

    def format_memory_overview(self, overview: dict[str, Any]) -> str:
        lines: list[str] = ["<b>Long-term memory</b>", ""]

        participants: list[Participant] = overview["participants"]
        if not participants:
            lines.append("No participant profiles stored yet.")
        else:
            lines.append(f"<b>Participants ({len(participants)})</b>")
            for p in participants[:20]:
                name = p.display_name or "Unknown"
                lines.append(f"• <code>{p.user_id}</code> — {name}")
                for fact in p.facts[:5]:
                    lines.append(f"  – {fact}")
                if len(p.facts) > 5:
                    lines.append(f"  … and {len(p.facts) - 5} more fact(s)")
            if len(participants) > 20:
                lines.append(f"… and {len(participants) - 20} more participant(s)")

        extracted: list[ExtractedFact] = overview["extracted_facts"]
        lines.append("")
        if not extracted:
            lines.append("No extracted facts yet.")
        else:
            lines.append(f"<b>Extracted facts ({len(extracted)})</b>")
            for item in extracted[:30]:
                lines.append(
                    f"• <code>{item.user_id}</code>: {item.fact}"
                )
            if len(extracted) > 30:
                lines.append(f"… and {len(extracted) - 30} more fact(s)")

        relationship = overview["relationship"]
        lines.append("")
        lines.append("<b>Relationship state</b> (preserved on /clear_memory)")
        special = relationship.special_user_id
        lines.append(
            f"Special user: <code>{special}</code> | "
            f"Stage: {relationship.stage} | "
            f"Interactions: {relationship.interaction_count}"
        )

        text = "\n".join(lines)
        if len(text) > 4000:
            return text[:3990] + "\n… (truncated)"
        return text


_memory: MemoryService | None = None


def init_memory(db: Database, settings: Settings) -> MemoryService:
    global _memory
    _memory = MemoryService(db, settings)
    return _memory


def get_memory() -> MemoryService:
    if _memory is None:
        raise RuntimeError("Memory service has not been initialized")
    return _memory
