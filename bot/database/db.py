"""Database connection and queries."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import aiosqlite

from bot.database.models import (
    ChatStats,
    CREATE_TABLES_SQL,
    ExtractedFact,
    Participant,
    RelationshipState,
    SCHEMA_VERSION,
    StoredMessage,
)

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


def _parse_dt(value: str | None) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(value)


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._conn: aiosqlite.Connection | None = None

    async def connect(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = await aiosqlite.connect(self.path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL")
        await self._conn.execute("PRAGMA foreign_keys=ON")
        await self.init_schema()
        logger.info("Database connected: %s", self.path)

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None
            logger.info("Database connection closed")

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database is not connected")
        return self._conn

    async def init_schema(self) -> None:
        await self.conn.executescript(CREATE_TABLES_SQL)
        cursor = await self.conn.execute(
            "SELECT version FROM schema_version ORDER BY version DESC LIMIT 1"
        )
        row = await cursor.fetchone()
        if row is None:
            await self.conn.execute(
                "INSERT INTO schema_version (version) VALUES (?)",
                (SCHEMA_VERSION,),
            )
        await self.conn.commit()

    # --- Messages (short-term memory) ---

    async def add_message(
        self,
        chat_id: int,
        user_id: int,
        role: str,
        content: str,
    ) -> int:
        now = _iso(_utc_now())
        cursor = await self.conn.execute(
            """
            INSERT INTO messages (chat_id, user_id, role, content, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (chat_id, user_id, role, content, now),
        )
        await self.conn.commit()
        return cursor.lastrowid or 0

    async def get_recent_messages(
        self, chat_id: int, limit: int
    ) -> list[StoredMessage]:
        cursor = await self.conn.execute(
            """
            SELECT id, chat_id, user_id, role, content, created_at
            FROM messages
            WHERE chat_id = ?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (chat_id, limit),
        )
        rows = await cursor.fetchall()
        messages = [
            StoredMessage(
                id=row["id"],
                chat_id=row["chat_id"],
                user_id=row["user_id"],
                role=row["role"],
                content=row["content"],
                created_at=_parse_dt(row["created_at"]),  # type: ignore[arg-type]
            )
            for row in rows
        ]
        messages.reverse()
        return messages

    async def prune_messages(self, chat_id: int, keep: int) -> int:
        cursor = await self.conn.execute(
            """
            DELETE FROM messages
            WHERE chat_id = ?
              AND id NOT IN (
                  SELECT id FROM messages
                  WHERE chat_id = ?
                  ORDER BY created_at DESC
                  LIMIT ?
              )
            """,
            (chat_id, chat_id, keep),
        )
        await self.conn.commit()
        return cursor.rowcount

    async def count_messages(self, chat_id: int) -> int:
        cursor = await self.conn.execute(
            "SELECT COUNT(*) AS cnt FROM messages WHERE chat_id = ?",
            (chat_id,),
        )
        row = await cursor.fetchone()
        return int(row["cnt"]) if row else 0

    # --- Participants (long-term memory) ---

    async def upsert_participant(
        self, user_id: int, display_name: str
    ) -> Participant:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            INSERT INTO participants (user_id, display_name, facts, updated_at)
            VALUES (?, ?, '[]', ?)
            ON CONFLICT(user_id) DO UPDATE SET
                display_name = excluded.display_name,
                updated_at = excluded.updated_at
            """,
            (user_id, display_name, now),
        )
        await self.conn.commit()
        participant = await self.get_participant(user_id)
        if participant is None:
            raise RuntimeError(f"Failed to upsert participant {user_id}")
        return participant

    async def get_participant(self, user_id: int) -> Participant | None:
        cursor = await self.conn.execute(
            """
            SELECT user_id, display_name, facts, updated_at
            FROM participants
            WHERE user_id = ?
            """,
            (user_id,),
        )
        row = await cursor.fetchone()
        if row is None:
            return None
        return Participant(
            user_id=row["user_id"],
            display_name=row["display_name"],
            facts=json.loads(row["facts"]),
            updated_at=_parse_dt(row["updated_at"]),  # type: ignore[arg-type]
        )

    async def list_participants(self) -> list[Participant]:
        cursor = await self.conn.execute(
            """
            SELECT user_id, display_name, facts, updated_at
            FROM participants
            ORDER BY updated_at DESC
            """
        )
        rows = await cursor.fetchall()
        return [
            Participant(
                user_id=row["user_id"],
                display_name=row["display_name"],
                facts=json.loads(row["facts"]),
                updated_at=_parse_dt(row["updated_at"]),  # type: ignore[arg-type]
            )
            for row in rows
        ]

    async def set_participant_facts(
        self, user_id: int, facts: list[str]
    ) -> None:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            UPDATE participants
            SET facts = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (json.dumps(facts, ensure_ascii=False), now, user_id),
        )
        await self.conn.commit()

    async def append_participant_fact(self, user_id: int, fact: str) -> bool:
        participant = await self.get_participant(user_id)
        if participant is None:
            await self.upsert_participant(user_id, "")
            participant = await self.get_participant(user_id)
        assert participant is not None
        normalized = fact.strip()
        if not normalized or normalized in participant.facts:
            return False
        participant.facts.append(normalized)
        await self.set_participant_facts(user_id, participant.facts)
        return True

    # --- Extracted facts ---

    async def add_extracted_fact(
        self,
        user_id: int,
        fact: str,
        source_message_id: int | None = None,
    ) -> bool:
        normalized = fact.strip()
        if not normalized:
            return False
        now = _iso(_utc_now())
        try:
            await self.conn.execute(
                """
                INSERT INTO extracted_facts (user_id, fact, source_message_id, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (user_id, normalized, source_message_id, now),
            )
            await self.conn.commit()
            return True
        except aiosqlite.IntegrityError:
            return False

    async def get_extracted_facts(self, user_id: int) -> list[ExtractedFact]:
        cursor = await self.conn.execute(
            """
            SELECT id, user_id, fact, source_message_id, created_at
            FROM extracted_facts
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        )
        rows = await cursor.fetchall()
        return [
            ExtractedFact(
                id=row["id"],
                user_id=row["user_id"],
                fact=row["fact"],
                source_message_id=row["source_message_id"],
                created_at=_parse_dt(row["created_at"]),  # type: ignore[arg-type]
            )
            for row in rows
        ]

    async def list_all_extracted_facts(self) -> list[ExtractedFact]:
        cursor = await self.conn.execute(
            """
            SELECT id, user_id, fact, source_message_id, created_at
            FROM extracted_facts
            ORDER BY created_at DESC
            """
        )
        rows = await cursor.fetchall()
        return [
            ExtractedFact(
                id=row["id"],
                user_id=row["user_id"],
                fact=row["fact"],
                source_message_id=row["source_message_id"],
                created_at=_parse_dt(row["created_at"]),  # type: ignore[arg-type]
            )
            for row in rows
        ]

    # --- Relationship state ---

    async def get_relationship_state(self) -> RelationshipState:
        cursor = await self.conn.execute(
            """
            SELECT special_user_id, stage, interaction_count, notes, last_interaction
            FROM relationship_state
            WHERE id = 1
            """
        )
        row = await cursor.fetchone()
        if row is None:
            return RelationshipState(
                special_user_id=None,
                stage=0,
                interaction_count=0,
                notes="",
                last_interaction=None,
            )
        return RelationshipState(
            special_user_id=row["special_user_id"],
            stage=row["stage"],
            interaction_count=row["interaction_count"],
            notes=row["notes"],
            last_interaction=_parse_dt(row["last_interaction"]),
        )

    async def set_special_user(self, user_id: int | None) -> RelationshipState:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            UPDATE relationship_state
            SET special_user_id = ?, interaction_count = 0, stage = 0,
                last_interaction = ?
            WHERE id = 1
            """,
            (user_id, now),
        )
        await self.conn.commit()
        return await self.get_relationship_state()

    async def set_stage(self, stage: int, reset_counter: bool = True) -> RelationshipState:
        stage = max(0, min(4, stage))
        if reset_counter:
            await self.conn.execute(
                """
                UPDATE relationship_state
                SET stage = ?, interaction_count = 0
                WHERE id = 1
                """,
                (stage,),
            )
        else:
            await self.conn.execute(
                "UPDATE relationship_state SET stage = ? WHERE id = 1",
                (stage,),
            )
        await self.conn.commit()
        return await self.get_relationship_state()

    async def increment_interaction(self) -> RelationshipState:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            UPDATE relationship_state
            SET interaction_count = interaction_count + 1,
                last_interaction = ?
            WHERE id = 1
            """,
            (now,),
        )
        await self.conn.commit()
        return await self.get_relationship_state()

    async def set_notes(self, notes: str) -> None:
        await self.conn.execute(
            "UPDATE relationship_state SET notes = ? WHERE id = 1",
            (notes,),
        )
        await self.conn.commit()

    # --- Bot settings ---

    async def get_setting(self, key: str) -> str | None:
        cursor = await self.conn.execute(
            "SELECT value FROM bot_settings WHERE key = ?",
            (key,),
        )
        row = await cursor.fetchone()
        return row["value"] if row else None

    async def set_setting(self, key: str, value: str) -> None:
        await self.conn.execute(
            """
            INSERT INTO bot_settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
            """,
            (key, value),
        )
        await self.conn.commit()

    # --- Chat stats (cumulative, not pruned like `messages`) ---

    async def increment_chat_message_count(self, chat_id: int) -> None:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            INSERT INTO chat_stats (chat_id, message_count, reply_count, last_activity)
            VALUES (?, 1, 0, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                message_count = message_count + 1,
                last_activity = excluded.last_activity
            """,
            (chat_id, now),
        )
        await self.conn.commit()

    async def increment_chat_reply_count(self, chat_id: int) -> None:
        now = _iso(_utc_now())
        await self.conn.execute(
            """
            INSERT INTO chat_stats (chat_id, message_count, reply_count, last_activity)
            VALUES (?, 0, 1, ?)
            ON CONFLICT(chat_id) DO UPDATE SET
                reply_count = reply_count + 1,
                last_activity = excluded.last_activity
            """,
            (chat_id, now),
        )
        await self.conn.commit()

    async def get_all_chat_stats(self) -> list[ChatStats]:
        cursor = await self.conn.execute(
            """
            SELECT chat_id, message_count, reply_count, last_activity
            FROM chat_stats
            ORDER BY message_count DESC
            """
        )
        rows = await cursor.fetchall()
        return [
            ChatStats(
                chat_id=row["chat_id"],
                message_count=row["message_count"],
                reply_count=row["reply_count"],
                last_activity=_parse_dt(row["last_activity"]),
            )
            for row in rows
        ]

    # --- Long-term memory cleanup ---

    async def clear_long_term_memory(self) -> dict[str, int]:
        """Clear long-term memory but preserve relationship state."""
        stats: dict[str, int] = {}

        cursor = await self.conn.execute(
            "UPDATE participants SET facts = '[]', updated_at = ?",
            (_iso(_utc_now()),),
        )
        stats["participants_reset"] = cursor.rowcount

        cursor = await self.conn.execute("DELETE FROM extracted_facts")
        stats["extracted_facts_deleted"] = cursor.rowcount

        await self.conn.commit()
        return stats


_db: Database | None = None


async def init_db(path: Path) -> Database:
    global _db
    _db = Database(path)
    await _db.connect()
    return _db


def get_db() -> Database:
    if _db is None:
        raise RuntimeError("Database has not been initialized")
    return _db


async def close_db() -> None:
    global _db
    if _db is not None:
        await _db.close()
        _db = None
