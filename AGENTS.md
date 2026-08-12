# AGENTS.md

## Repo context

Telegram group companion bot: aiogram 3.x + local Ollama LLM (chat + vision), SQLite via aiosqlite.
- **Read `CLAUDE.md` first** — it's the deepest, currently-accurate architecture doc (response pipeline, wiring, invariants).
- Product spec: `alice.md`. Feature status & plan: `ROADMAP.md` (Phases 0–6 done, Phase 7 not started). Owner commands: `COMMANDS.md`.
- There is **no linter, formatter, or type-checker** configured.

## Commands

```bash
python -m bot.main                          # run locally (or: make run)
python -m unittest discover -s tests -v     # all tests
python -m unittest tests.test_triggers -v                    # single module
python -m unittest tests.test_triggers.TriggerTests.test_name_mention_triggers -v  # single test
```

- Setup: `python -m venv .venv`, `pip install -r requirements.txt`, `cp .env.example .env` then set `BOT_TOKEN`. Config validates at import time — a placeholder/missing `BOT_TOKEN` raises on startup, not later.
- Makefile: `install`, `run`, `docker-build`, `docker-up`, `docker-down`, `docker-logs`.

## Architecture (non-obvious invariants)

- **Services are module-level singletons** via the `init_x()` / `get_x()` pattern, never constructed ad hoc. Wire order in `bot/main.py:on_startup` is load-bearing (later services depend on earlier): `mark_start → init_db → init_prompts → init_memory → init_relationship → init_cooldown → init_llm → init_vision → init_response`.
- **Handlers are thin** — aiogram `Router` callbacks only parse updates and delegate to `bot/services/`.
- **One response pipeline**: `ResponseService.process_message` (bot/services/response.py). Order: muted-chat short-circuit → `evaluate_trigger` → `CooldownService` gate → `get_prompt_for_user` → (`DEBUG_TRIGGERS=true` short-circuits to debug reply, no LLM) → history + media description → typing indicator → `llm.generate_reply` → split/send → persist → `record_interaction` → background fact extraction.
- **Invariants inside the pipeline** an agent could easily break:
  - The incoming message is already persisted by `MemoryMiddleware` before the pipeline runs; `_build_history` drops the newest stored entry.
  - `record_interaction` (special-user counter) fires only **after** a successfully sent LLM reply, never before generation.
  - Random interjections are gated by `_is_chat_active`, computed from the already-pruned short-term window (no extra table). `ACTIVE_CHAT_MIN_MESSAGES=0` disables the gate.
- **Chat routing**: `media_router` owns photo/video/animation; `group_router` owns text/documents — keep the two disjoint so one update isn't double-handled. Order in `main.py`: `commands → media → group`, then a private-chat fallback. Owner commands are private-chat-only and must use `OwnerFilter()`, never an in-handler id check.
- **Prompts are files, not code**: personality/ton e live in `bot/prompts/` (`base.txt`, `friendly.txt`, `stages/stage_0..4.txt`, `fact_extraction.txt`). Edit the txt files and restart to reload; loaded/cached by `PromptService`.
- **Data model**: `messages` (pruned rolling window, `SHORT_TERM_MEMORY_SIZE`), `participants`, `relationship_state` (single row), `bot_settings` (key/value — muted chats are a JSON array under `muted_chats`, same pattern as `bot_name`), `extracted_facts`, plus a never-pruned `chat_stats` (source of truth for `/stats`).
- **Fail gracefully is a hard invariant**: Ollama/DB/Telegram failures are caught and logged; the bot stays alive. Never log `BOT_TOKEN` (see `Settings.log_summary()`). Vision/ffmpeg failures silently skip the reply.
- **aiogram 3.x only** — do not introduce aiogram 2 idioms.

## Tests quirks

- Tests build services directly against a temp sqlite DB and pass `Settings(BOT_TOKEN="test_token_12345")` — they don't need `.env` or a real DB. They must not import `bot.main`.
- Only two modules exist (`test_triggers.py`, `test_prompts.py`); add tests alongside in `tests/` using the same self-contained pattern.