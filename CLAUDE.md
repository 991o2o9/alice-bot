# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Alice Bot is a Telegram group companion bot built on **aiogram 3.x**, powered by a **local Ollama LLM**. It chats with everyone in a group in a friendly tone, but develops a gradual romantic/flirty relationship (stages 0–4) with one designated "special" user. Full product spec: `alice.md`. Development plan and current phase status: `ROADMAP.md` (check this file to see what's implemented vs. stubbed — Phases 0–3 are done, Phase 4 (Ollama integration) is in progress, Phases 5–7 are not started).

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
init_db → init_prompts → init_memory(db, settings) → init_relationship(db, settings, prompts)
        → init_cooldown → init_response(settings, memory, relationship, cooldown)
```

**Response pipeline** (`bot/services/response.py: ResponseService.process_message`) — the core orchestration, called from group handlers on every incoming message:
1. `triggers.evaluate_trigger()` decides if a reply is warranted (bot mention, name mention, question heuristics, media, or low-probability random interjection — weighted 3x if the special user is speaking).
2. `cooldown.CooldownService` gates the reply against `REPLY_COOLDOWN_SECONDS` (per-chat).
3. `relationship.get_prompt_for_user()` picks the system prompt: if the sender is the special user, `base.txt` + `stages/stage_N.txt` for their current stage; otherwise `base.txt` + `friendly.txt`.
4. If the sender is special, `relationship.record_interaction()` bumps their interaction counter and may auto-advance the stage (thresholds in `relationship.py: STAGE_UP_THRESHOLDS`).
5. **Phase 4 TODO**: the actual Ollama call and message send are not yet wired — currently this step is a no-op unless `DEBUG_TRIGGERS=true`, in which case it replies with trigger/stage debug info instead of a real LLM response. When implementing this step, `bot/services/llm.py` is currently a stub.

**Prompts are files, not code** (`bot/prompts/`): `base.txt` (personality/boundaries), `friendly.txt` (non-special-user tone), `stages/stage_0.txt`…`stage_4.txt` (per-stage romantic tone), `fact_extraction.txt` (template for the not-yet-implemented LLM fact-extraction step). `PromptService` (`bot/services/prompts.py`) loads and caches these by path and assembles `base + mode-specific` text; edit prompt files directly rather than embedding copy in Python.

**Data model** (`bot/database/models.py`, SQLite via `aiosqlite`, single file at `DATABASE_PATH`, WAL mode): `messages` (short-term rolling window, pruned to `SHORT_TERM_MEMORY_SIZE`), `participants` (per-user facts as JSON), `relationship_state` (single-row table: special_user_id, stage, interaction_count), `bot_settings` (key/value overrides, e.g. bot name set via `/set_name`), `extracted_facts`. All CRUD lives in `bot/database/db.py: Database` — there's one `Database` instance behind `init_db()`/`get_db()`, no ORM.

**Chat routing**: `bot/handlers/commands.py` handles owner-only commands and only works in private chat (guarded by `bot/filters/owner.py: OwnerFilter`, checked against `OWNER_ID`). `bot/handlers/group.py` handles group messages (join greeting + the trigger pipeline). A private-chat fallback in `main.py` politely rejects free-text DMs from the owner (group conversation in DMs isn't supported). Never expose owner/admin commands through the group router.

**Config** (`bot/config.py`): a single `pydantic-settings` `Settings` object loaded once from `.env` (see `.env.example` for the authoritative list of variables with descriptions), exposed as `bot.config.settings`. All settings are validated at import time — invalid `.env` values raise on startup, not later.

### aiogram 3 conventions to follow

- One `Router` per domain (`commands`, `group`, `media`), included in `dp` inside `bot/main.py`, not registered ad hoc elsewhere.
- Owner-only handlers use `OwnerFilter()` as an additional filter, not manual `if user.id != OWNER_ID` checks inside the handler body.
- Prefer `aiogram 3.x` async patterns throughout (do not introduce aiogram 2.x idioms — the whole codebase is aiogram 3).

### Security/robustness invariants

- Never log `BOT_TOKEN` or full prompt contents at INFO level (`Settings.log_summary()` intentionally excludes the token).
- Ollama/DB/Telegram failures must be caught and logged — the bot should stay alive (this matters especially once Phase 4/5 add network calls to Ollama).
- Owner commands must reject non-owner users via `OwnerFilter`, not an in-handler check.
