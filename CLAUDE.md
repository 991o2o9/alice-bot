# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Alice Bot is a Telegram group companion bot built on **aiogram 3.x**, powered by a **local Ollama LLM** (chat + vision). It chats with everyone in a group in a friendly tone, but develops a gradual romantic/flirty relationship (stages 0–4) with one designated "special" user. Full product spec: `alice.md`. Owner command reference: `COMMANDS.md`. Development plan and current phase status: `ROADMAP.md` (check this file to see what's implemented — Phases 0–6 are done, Phase 7 (optional production/deployment hardening) is not started).

## Commands

```bash
# Setup
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then set BOT_TOKEN (and OWNER_ID)

# Run
python -m bot.main          # or: make run

# Tests
python -m unittest discover -s tests -v
python -m unittest tests.test_triggers -v          # single module
python -m unittest tests.test_triggers.TriggerTests.test_name_mention_triggers -v  # single test

# Docker
docker compose up -d --build   # or: make docker-build && make docker-up
docker compose logs -f bot     # or: make docker-logs
docker compose down            # or: make docker-down
```

There is no linter/formatter/type-checker configured in this repo yet.

## Architecture

**Layering principle**: handlers are thin (aiogram `Router` callbacks that parse Telegram updates and delegate); all business logic lives in `bot/services/`. Services are initialized once in `on_startup` (`bot/main.py`) and wired together via module-level singletons (`init_x()` / `get_x()` pattern used consistently across `services/` and `database/db.py`) rather than dependency injection.

**Startup wiring order** (see `bot/main.py:on_startup`), because later services depend on earlier ones:
```
mark_start() → init_db → init_prompts → init_memory(db, settings) → init_relationship(db, settings, prompts)
        → init_cooldown → init_llm → init_vision → init_response(settings, memory, relationship, cooldown, llm)
        → init_proactive(settings, memory, relationship, llm)
```

**Proactive messaging** (`bot/services/proactive.py`): unlike the rest of the bot, `ProactiveService` is not triggered by an incoming update — `ProactiveService.start(bot)` (called from `on_startup`, stopped in `on_shutdown`) launches a background `asyncio` loop that wakes up every `PROACTIVE_CHECK_INTERVAL_SECONDS` and, per known chat (from `chat_stats`, skipping muted chats), probabilistically does one of: interject with an LLM-generated topic in an active chat (`PROACTIVE_ACTIVE_CHANCE`), revive a chat silent for `PROACTIVE_SILENCE_TIMEOUT_SECONDS` (`PROACTIVE_SILENCE_CHANCE`), or — only in chats where the special user has actually spoken, and only rarely, scaling with `PROACTIVE_SPECIAL_MENTION_BASE_CHANCE * (stage + 1)` — send them a personal message with an HTML `tg://user?id=` mention. All three reuse `PromptService.assemble_system_prompt` and `LLMService.generate_reply`, and share a single per-chat cooldown (`PROACTIVE_COOLDOWN_SECONDS`, tracked independently from `CooldownService`). Off by default (`PROACTIVE_ENABLED=false`).

**Response pipeline** (`bot/services/response.py: ResponseService.process_message`) — the core orchestration, called from `group`/`media` handlers on every incoming message:
1. Muted-chat check: `relationship.is_chat_muted()` short-circuits everything below if the owner muted this chat via `/mute`.
2. `triggers.evaluate_trigger()` decides if a reply is warranted (bot mention, name mention, question heuristics, media, or low-probability random interjection — weighted 3x if the special user is speaking, and gated by `is_chat_active` so it never fires in a quiet chat; see below).
3. `cooldown.CooldownService` gates the reply against `REPLY_COOLDOWN_SECONDS` (per-chat).
4. `relationship.get_prompt_for_user()` picks the system prompt: if the sender is the special user, `base.txt` + `stages/stage_N.txt` for their current stage; otherwise `base.txt` + `friendly.txt`, plus an extra-context block of known facts about the sender.
5. If `DEBUG_TRIGGERS=true`, short-circuits to a debug reply (trigger/stage info) instead of calling the LLM.
6. Otherwise builds group-chat history from short-term memory (each line labeled `DisplayName: content` so the model can follow multi-person context), appends a media description if the trigger came from a photo/video (see below), shows a typing indicator (`_typing_indicator`, refreshed every 4s) while calling `llm.generate_reply()`. The reply is split (not truncated) across up to `MAX_REPLY_PARTS` Telegram messages if it exceeds `TELEGRAM_MESSAGE_LIMIT`, sent, persisted as an assistant message, and only *then* does `relationship.record_interaction()` bump the special user's counter (not before generation — a failed LLM call must not count as an interaction).
7. After a real (non-debug) reply, a background task (`ResponseService._extract_facts`) calls the LLM again with `fact_extraction.txt` and stores any new facts via the memory service.

**Activity gating** (`ResponseService._is_chat_active`): random interjections only fire if the chat had at least `ACTIVE_CHAT_MIN_MESSAGES` messages within the last `ACTIVE_CHAT_WINDOW_SECONDS`, computed from the already-pruned short-term message window (cheap — no extra table). Set `ACTIVE_CHAT_MIN_MESSAGES=0` to disable this gate.

**Stats & mute** (`bot/services/stats.py`, `bot/database/models.py: chat_stats`): `chat_stats` is a dedicated, never-pruned table (unlike `messages`, which is pruned to `SHORT_TERM_MEMORY_SIZE`) incremented on every `store_user_message`/`store_assistant_message` call — it's the source of truth for lifetime message/reply counts shown by `/stats`. Muted chats are stored as a JSON array under the `muted_chats` key in `bot_settings` (same pattern as `bot_name`), via `RelationshipService.mute_chat`/`unmute_chat`/`is_chat_muted`.

**Media understanding** (`bot/services/vision.py`, `bot/handlers/media.py`): photo/video/animation messages in groups are handled by their own router, separate from `group.py`'s text/document router (registered before `group_router` in `main.py`, but they match disjoint message types so ordering only matters for clarity). Photos are downloaded in-memory and described directly; videos are downloaded to a `tempfile.TemporaryDirectory()`, key frames pulled via an `ffmpeg` subprocess (`fps=1/N`, capped at `MAX_VIDEO_FRAMES`), each frame described, and the descriptions combined. The resulting description is passed into `response.process_message(message, is_media=True, media_description=...)`, which folds it into the LLM's user-turn content as `[shared media] <description>`. Oversized files (`MAX_DOWNLOAD_BYTES`, Telegram's 20MB cap) and overlong videos (`MAX_VIDEO_DURATION_SECONDS`) are skipped before download. Vision/ffmpeg failures are logged and the bot silently skips the reply — never crashes.

**Prompts are files, not code** (`bot/prompts/`): `base.txt` (personality/boundaries), `friendly.txt` (non-special-user tone), `stages/stage_0.txt`…`stage_4.txt` (per-stage romantic tone), `fact_extraction.txt` (template for the not-yet-implemented LLM fact-extraction step). `PromptService` (`bot/services/prompts.py`) loads and caches these by path and assembles `base + mode-specific` text; edit prompt files directly rather than embedding copy in Python. `base.txt` has two placeholders substituted at assembly time (not just at load time): `{LANGUAGE}` and `{INTERESTS}` — the latter is the owner-configured interests text (see below), replaced with an empty string when unset. `assemble_system_prompt` also accepts an optional `persona_notes` string appended as its own `## Personal quirks` block.

**Bot persona** (`RelationshipService.get_bot_interests`/`set_bot_interests`, `get_bot_persona_notes`/`set_bot_persona_notes`): owner-configurable interests and free-form tone/quirk notes, stored in `bot_settings` (same `bot_name` pattern) and set via the `/set_prompt` guided FSM in `commands.py` (`SetPromptStates`: `waiting_interests` → `waiting_persona_notes`, `/skip` keeps the current value, `/cancel` aborts). Both are threaded into every assembled system prompt — in `ResponseService.process_message` for reactive replies and in `ProactiveService` for unprompted ones — so the same persona shows up everywhere. Humanization (casual/imperfect texting tone) is instead baked as static instructions directly into `base.txt`, not per-runtime data.

**Data model** (`bot/database/models.py`, SQLite via `aiosqlite`, single file at `DATABASE_PATH`, WAL mode): `messages` (short-term rolling window, pruned to `SHORT_TERM_MEMORY_SIZE`), `participants` (per-user facts as JSON), `relationship_state` (single-row table: special_user_id, stage, interaction_count), `bot_settings` (key/value overrides, e.g. bot name set via `/set_name`), `extracted_facts`. All CRUD lives in `bot/database/db.py: Database` — there's one `Database` instance behind `init_db()`/`get_db()`, no ORM.

**Chat routing**: `bot/handlers/commands.py` handles owner-only commands and only works in private chat (guarded by `bot/filters/owner.py: OwnerFilter`, checked against `OWNER_ID`). `bot/handlers/group.py` handles group messages (join greeting + the trigger pipeline). A private-chat fallback in `main.py` politely rejects free-text DMs from the owner (group conversation in DMs isn't supported). Never expose owner/admin commands through the group router.

**Config** (`bot/config.py`): a single `pydantic-settings` `Settings` object loaded once from `.env` (see `.env.example` for the authoritative list of variables with descriptions), exposed as `bot.config.settings`. All settings are validated at import time — invalid `.env` values raise on startup, not later.

### aiogram 3 conventions to follow

- One `Router` per domain (`commands`, `group`, `media`), included in `dp` inside `bot/main.py`, not registered ad hoc elsewhere. `media_router` owns photo/video/animation; `group_router` owns text and (unsupported-for-vision) documents — keep them disjoint to avoid double-handling the same update.
- Owner-only handlers use `OwnerFilter()` as an additional filter, not manual `if user.id != OWNER_ID` checks inside the handler body.
- Prefer `aiogram 3.x` async patterns throughout (do not introduce aiogram 2.x idioms — the whole codebase is aiogram 3).

### Security/robustness invariants

- Never log `BOT_TOKEN` or full prompt contents at INFO level (`Settings.log_summary()` intentionally excludes the token).
- Ollama/vision/DB/Telegram failures must be caught and logged — the bot should stay alive; `llm.py`/`vision.py` retry transient HTTP failures with exponential backoff before giving up.
- Owner commands must reject non-owner users via `OwnerFilter`, not an in-handler check.
