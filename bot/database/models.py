"""SQLite schema definitions and record types."""

from dataclasses import dataclass
from datetime import datetime

SCHEMA_VERSION = 1

CREATE_TABLES_SQL = """
CREATE TABLE IF NOT EXISTS schema_version (
    version INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS participants (
    user_id     INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL DEFAULT '',
    facts       TEXT NOT NULL DEFAULT '[]',
    updated_at  TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    chat_id    INTEGER NOT NULL,
    user_id    INTEGER NOT NULL,
    role       TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content    TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_chat_created
    ON messages (chat_id, created_at DESC);

CREATE TABLE IF NOT EXISTS relationship_state (
    id                 INTEGER PRIMARY KEY CHECK (id = 1),
    special_user_id    INTEGER,
    stage              INTEGER NOT NULL DEFAULT 0,
    interaction_count  INTEGER NOT NULL DEFAULT 0,
    notes              TEXT NOT NULL DEFAULT '',
    last_interaction   TEXT
);

INSERT OR IGNORE INTO relationship_state (id) VALUES (1);

CREATE TABLE IF NOT EXISTS bot_settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS extracted_facts (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id           INTEGER NOT NULL,
    fact              TEXT NOT NULL,
    source_message_id INTEGER,
    created_at        TEXT NOT NULL,
    UNIQUE (user_id, fact)
);

CREATE INDEX IF NOT EXISTS idx_extracted_facts_user
    ON extracted_facts (user_id);

CREATE TABLE IF NOT EXISTS chat_stats (
    chat_id       INTEGER PRIMARY KEY,
    message_count INTEGER NOT NULL DEFAULT 0,
    reply_count   INTEGER NOT NULL DEFAULT 0,
    last_activity TEXT
);
"""


@dataclass
class Participant:
    user_id: int
    display_name: str
    facts: list[str]
    updated_at: datetime


@dataclass
class StoredMessage:
    id: int
    chat_id: int
    user_id: int
    role: str
    content: str
    created_at: datetime


@dataclass
class ExtractedFact:
    id: int
    user_id: int
    fact: str
    source_message_id: int | None
    created_at: datetime


@dataclass
class RelationshipState:
    special_user_id: int | None
    stage: int
    interaction_count: int
    notes: str
    last_interaction: datetime | None


@dataclass
class ChatStats:
    chat_id: int
    message_count: int
    reply_count: int
    last_activity: datetime | None
