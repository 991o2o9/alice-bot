# Alice Bot — Development Roadmap

> **Last updated:** August 12, 2026  
> **Specification:** [alice.md](alice.md)  
> **Status:** Phases 0–6 and 8 complete — Phase 7 (optional) remains

This document is the primary development plan for Alice Bot. Each phase includes concrete tasks, affected modules, dependencies, and Definition of Done (DoD) criteria. Use the checkboxes to track progress as work is completed.

---

## Current Status

The repository has **memory, relationship stages, prompts, group trigger logic, real Ollama-backed replies, photo/video understanding, and a full owner command set**. The bot greets groups, evaluates when to reply (gated by per-chat mute state and, for random interjections, recent chat activity), selects prompts, describes photos/videos via a vision model when relevant, shows a typing indicator, calls Ollama for a response, splits/sends it, and extracts long-term facts in the background (unless `DEBUG_TRIGGERS=true`, which still short-circuits to a debug reply instead of calling the LLM). The owner can inspect usage via `/stats` and mute/unmute individual chats.

### What is implemented

| Area | Status | Notes |
|------|--------|-------|
| Project structure | ✅ Done | Matches [alice.md](alice.md) layout: `bot/handlers/`, `services/`, `database/`, `prompts/` |
| Dependencies | ✅ Done | `requirements.txt`: aiogram 3.x, aiosqlite, python-dotenv, aiohttp, pydantic-settings |
| Configuration | ✅ Done | `bot/config.py` with pydantic-settings validation; full `.env.example` |
| Entry point | ✅ Done | `bot/main.py` — startup/shutdown hooks, graceful polling stop, Ollama health check |
| Private commands | ✅ Done | Owner commands for setup, memory, stages, stats, mute |
| Logging | ✅ Done | `bot/logging_config.py` with `LOG_LEVEL` env control |
| Docker | ✅ Done | `Dockerfile` (incl. ffmpeg), `docker-compose.yml`, `.dockerignore`, Makefile |
| Prompts | ✅ Done | `base.txt`, stages 0–4, `friendly.txt`, `fact_extraction.txt` |
| Database | ✅ Done | SQLite schema, aiosqlite layer, auto-init on startup |
| Services | ✅ Done | memory, prompts, relationship, triggers, cooldown, response, llm, vision all done |
| Group handlers | ✅ Done | Greeting on join, text/media trigger pipeline |
| Media handlers | ✅ Done | `bot/handlers/media.py` — photo + video/animation, ffmpeg frame extraction |
| Owner commands (full set) | ✅ Done | Stage/memory/stats/mute commands, `/help` |
| Ollama integration | ✅ Done | `bot/services/llm.py` — chat completion, retries, health check, fact extraction |
| Vision integration | ✅ Done | `bot/services/vision.py` — image/video-frame description, retries |
| Tests | ✅ Partial | `tests/test_prompts.py`, `tests/test_triggers.py` |

### Existing file inventory

```
alice-bot/
├── alice.md                  # Full product specification
├── README.md                 # Quick-start guide (skeleton)
├── requirements.txt
├── .env.example
├── .gitignore                # Python + .env + data/
├── data/.gitkeep             # DB directory placeholder
└── bot/
    ├── main.py               # Entry point (working)
    ├── config.py             # Settings from .env (working)
    ├── handlers/
    │   ├── commands.py       # /start, /id (working)
    │   ├── group.py          # stub
    │   └── media.py          # stub
    ├── services/
    │   ├── llm.py            # stub
    │   ├── vision.py         # stub
    │   ├── memory.py         # stub
    │   └── relationship.py   # stub
    ├── database/
    │   ├── models.py         # stub
    │   └── db.py             # stub
    └── prompts/
        ├── base.txt
        ├── fact_extraction.txt
        └── stages/stage_0.txt … stage_4.txt
```

---

## Overall Vision

Alice is a **Telegram group companion bot** powered by a **local LLM (Ollama)** for maximum privacy. It participates in group conversations with a friendly tone for everyone, while gradually developing a **romantic/flirty relationship** with one designated person — controlled by **relationship stages (0–4)**.

### Core capabilities (target state)

1. **Context-aware responses** — short-term message history + long-term participant memory stored in SQLite.
2. **Dual personality** — friendly/neutral for the group; stage-based romantic style for the selected person.
3. **Smart triggers** — responds when mentioned by name, @tagged, asked a question, sent media, or (rarely) joins active conversation.
4. **Media understanding** — photos and videos described via Ollama vision models; descriptions fed into the LLM.
5. **Owner control** — private-chat commands to configure the bot, manage memory, stages, and stats.
6. **Local-first** — all inference runs on the user's machine; optional Docker deployment later.

### Relationship stages (from specification)

| Stage | Name | Style | Auto-transition threshold |
|-------|------|-------|---------------------------|
| 0 | Acquaintance | Polite, neutral, cautious | 10–15 messages |
| 1 | Friendly interest | Warm, light compliments | +20–30 messages |
| 2 | Light flirting | Jokes, hints, emojis | +25–40 messages |
| 3 | Romantic | Personal, warm, caring | +30–50 messages |
| 4 | Close | Almost girlfriend-like (group-appropriate) | Manual or many interactions |

---

## Development Phases

---

### Phase 0: Infrastructure & Developer Experience

**Goal:** Solidify the foundation so every subsequent phase can be built, tested, and deployed reliably — locally and via Docker.

**Depends on:** Nothing (starting point).

#### Tasks

- [x] Extend `bot/config.py` with validation (e.g. pydantic-settings or stricter dataclass validation)
- [x] Add config options: `LOG_LEVEL`, `OLLAMA_TIMEOUT`, `SHORT_TERM_MEMORY_SIZE`, reply cooldown settings
- [x] Document all env vars in `.env.example` with inline comments
- [x] Replace basic `logging.basicConfig` with structured logging module (`bot/logging_config.py` or similar)
- [x] Add log level control via `LOG_LEVEL` env var
- [x] Create `Dockerfile` (Python 3.11+ slim, non-root user, `python -m bot.main` as CMD)
- [x] Create `docker-compose.yml`:
  - Bot service
  - Volume mount for `data/` (SQLite persistence)
  - Env file reference
- [x] Create `.dockerignore` (`.venv`, `data/`, `.env`, `__pycache__`, etc.)
- [x] Update `README.md` with Docker build/run instructions
- [x] Add graceful shutdown handling in `bot/main.py` (cleanup on SIGTERM)
- [x] Add startup health log: config summary (without secrets), DB path, Ollama URL
- [x] (Optional) Add `Makefile` or `scripts/run.sh` for common dev commands
- [x] Translate user-facing bot messages in `commands.py` to English (align with codebase language)

#### Files / modules

| Action | Path |
|--------|------|
| Modify | `bot/config.py`, `bot/main.py`, `.env.example`, `README.md` |
| Create | `Dockerfile`, `docker-compose.yml`, `.dockerignore` |
| Create (optional) | `bot/logging_config.py`, `Makefile` |

#### Definition of Done

- [x] `docker compose up` starts the bot with a valid `.env` and persists `data/` across restarts
- [x] Log level is configurable without code changes
- [x] README documents both local and Docker workflows
- [x] All configuration is documented in `.env.example`
- [x] Bot shuts down cleanly on container stop

---

### Phase 1: Database & Memory System

**Goal:** Persist chat history, participant profiles, and long-term facts in SQLite. Provide owner commands to inspect and clear memory.

**Depends on:** Phase 0 (stable config, logging, data directory).

#### Tasks

**Database layer**

- [x] Define SQL schema in `bot/database/models.py`:
  - `participants` — user_id, display_name, facts (JSON/text), updated_at
  - `messages` — chat_id, user_id, role, content, timestamp (short-term history)
  - `relationship_state` — special_user_id, stage, interaction_count, notes, last_interaction
  - `bot_settings` — key/value store (bot name override, per-chat settings)
  - `extracted_facts` — user_id, fact, source_message_id, created_at
- [x] Implement `bot/database/db.py`:
  - [x] Async connection pool via `aiosqlite`
  - [x] Schema initialization / migration on startup
  - [x] CRUD helpers for each table
- [x] Ensure `data/` directory is created automatically if missing
- [x] Wire DB init into `bot/main.py` startup lifecycle

**Memory service**

- [x] Implement `bot/services/memory.py`:
  - [x] **Short-term:** store and retrieve last N messages per chat (configurable, default 15–25)
  - [x] **Long-term:** participant profile upsert, fact append/dedup
  - [x] `get_context(chat_id, user_id)` — combined recent messages + relevant facts
  - [x] `clear_long_term_memory()` — owner-triggered wipe
- [x] Persist every incoming group/private message relevant to context
- [x] Add message pruning for short-term window (keep last N only)

**Handlers**

- [x] Add owner-only filter middleware or helper (`bot/filters/owner.py`)
- [x] Implement `/memory` — show stored facts and profiles (paginated if large)
- [x] Implement `/clear_memory` — confirm + clear long-term memory (keep or reset relationship state — document choice)

#### Files / modules

| Action | Path |
|--------|------|
| Implement | `bot/database/models.py`, `bot/database/db.py` |
| Implement | `bot/services/memory.py` |
| Modify | `bot/handlers/commands.py` |
| Create | `bot/filters/owner.py` (or `bot/middlewares/owner.py`) |
| Modify | `bot/main.py`, `bot/config.py` |
| Create (optional) | `bot/database/migrations/` |

#### Definition of Done

- [x] SQLite file created at `data/bot_memory.db` on first run
- [x] Messages stored and retrievable per chat
- [x] `/memory` shows what the bot remembers (owner only, private chat)
- [x] `/clear_memory` clears long-term data and confirms success
- [x] Short-term window respects configured size
- [x] DB errors are logged and do not crash the bot

---

### Phase 2: Relationship Stages & Prompt System

**Goal:** Implement the 0–4 relationship stage model, owner commands to manage it, and a prompt assembly pipeline that selects the right system prompt per interlocutor.

**Depends on:** Phase 1 (relationship state and participant data in DB).

#### Tasks

**Prompt files**

- [x] Write `bot/prompts/base.txt` — bot personality (name, age, character, speech style, boundaries)
- [x] Write `bot/prompts/stages/stage_0.txt` … `stage_4.txt` — stage-specific instructions
- [x] Write `bot/prompts/fact_extraction.txt` — template for LLM fact extraction (used in Phase 4)
- [x] Create `bot/services/prompts.py` — load, cache, and assemble prompts

**Relationship service**

- [x] Implement `bot/services/relationship.py`:
  - [x] Get/set `special_user_id`
  - [x] Get/set current stage (0–4)
  - [x] Increment interaction counter on relevant messages
  - [x] Auto stage-up logic based on message count thresholds (from spec)
  - [x] Manual stage up/down override
  - [x] `get_prompt_for_user(user_id)` → base + stage prompt or base + friendly prompt

**Owner commands**

- [x] `/set_special <user_id>` — designate the romantic target
- [x] `/stage` — show current stage name, number, interaction count
- [x] `/stage_up` / `/stage_down` — manual stage adjustment (clamp 0–4)
- [x] `/set_name Name` — update bot display name for name-based triggers (persist to DB + config)

**Integration (without full LLM yet)**

- [x] Unit-test prompt selection: special user at stage 2 gets stage_2 prompt; others get friendly variant
- [x] Log selected prompt/stage on each would-be response (dry-run until Phase 4)

#### Files / modules

| Action | Path |
|--------|------|
| Implement | `bot/services/relationship.py`, `bot/services/prompts.py` |
| Write content | `bot/prompts/base.txt`, `bot/prompts/stages/*.txt`, `bot/prompts/fact_extraction.txt` |
| Modify | `bot/handlers/commands.py`, `bot/database/models.py`, `bot/database/db.py` |
| Create (optional) | `tests/test_relationship.py`, `tests/test_prompts.py` |

#### Definition of Done

- [x] Owner can set special user and view/adjust stage via commands
- [x] Stage auto-increments when interaction thresholds are met
- [x] Prompt assembly returns correct template for special vs regular users
- [x] Bot name stored and retrievable for trigger matching (Phase 3)
- [x] All five stage prompt files contain usable content (not placeholders)

---

### Phase 3: Group Logic & Smart Triggers

**Goal:** Make the bot behave correctly in group chats — greet on join, decide when to reply, avoid spam, and route messages separately from private owner chat.

**Depends on:** Phase 1 (message storage), Phase 2 (prompt selection, bot name, special user).

#### Tasks

**Group handlers**

- [x] Implement `bot/handlers/group.py` router and register in `main.py`
- [x] Handle `chat_member` / bot added to group → send greeting message (from spec)
- [x] Handle incoming group text messages through a unified pipeline

**Trigger engine**

- [x] Create `bot/services/triggers.py`:
  - [x] Name mention detection (case-insensitive, word boundary, configurable bot name)
  - [x] @username / bot mention detection
  - [x] Question / response-expected heuristics (?, direct address, opinion requests)
  - [x] Random low-probability interjection (higher weight if special user is active)
  - [x] Media messages → almost always trigger (delegates to Phase 5)
- [x] Return structured `TriggerResult(reason, should_reply, confidence)`

**Anti-spam**

- [x] Create `bot/services/cooldown.py` or embed in triggers:
  - [x] Per-chat cooldown (minimum seconds between bot replies)
  - [x] Per-user rate limit (optional)
  - [x] Configurable via env: `REPLY_COOLDOWN_SECONDS`, `RANDOM_REPLY_PROBABILITY`
- [x] Skip reply if cooldown active (log reason)

**Chat routing**

- [x] Separate routers: private (owner commands) vs group (conversation)
- [x] Ignore or minimally handle private non-command messages from non-owners (define policy)
- [x] Store group messages via memory service on every relevant update

**Response pipeline stub**

- [x] Build `bot/services/response.py` skeleton:
  1. Evaluate trigger
  2. Load memory context
  3. Select prompt via relationship service
  4. *(Phase 4)* Call LLM
  5. Send reply + update memory/counters
- [x] For now, optional echo/debug mode: reply with trigger reason when `DEBUG_TRIGGERS=true`

#### Files / modules

| Action | Path |
|--------|------|
| Implement | `bot/handlers/group.py`, `bot/services/triggers.py`, `bot/services/response.py` |
| Create | `bot/services/cooldown.py` |
| Modify | `bot/main.py`, `bot/config.py`, `.env.example` |
| Create (optional) | `tests/test_triggers.py` |

#### Definition of Done

- [x] Bot sends greeting when added to a new group
- [x] Bot replies when name-mentioned or @tagged
- [x] Bot does not reply to every message (cooldown enforced)
- [x] Trigger reasons are logged for debugging
- [x] Private owner commands still work independently of group logic
- [x] Response pipeline callable end-to-end (LLM step can be mocked)

---

### Phase 4: Ollama Integration (LLM Brain)

**Goal:** Connect the response pipeline to Ollama for real AI-generated replies, including context assembly, fact extraction, and robust error handling.

**Depends on:** Phase 1 (memory), Phase 2 (prompts), Phase 3 (triggers + response pipeline).

#### Tasks

**LLM service**

- [x] Implement `bot/services/llm.py`:
  - [x] Async HTTP client for Ollama API (`/api/chat` or `/api/generate`)
  - [x] Configurable model, base URL, timeout, max tokens
  - [x] `generate_reply(system_prompt, messages, user_message)` → str
  - [x] Retry with exponential backoff on transient failures
  - [x] Timeout handling — fallback message or silent skip (configurable)
- [x] Health check: verify Ollama reachable on startup (warn if not)

**Context assembly**

- [x] Build chat message list for Ollama from short-term memory
- [x] Inject long-term facts about the sender into system prompt
- [ ] Inject media description placeholder (filled in Phase 5 — vision not implemented yet)

**Fact extraction**

- [x] After each bot reply (or periodically), call LLM with `fact_extraction.txt` prompt
- [x] Parse and store extracted facts via memory service
- [x] Deduplicate similar facts

**Integration**

- [x] Wire `response.py` to call `llm.generate_reply()` and send result to chat
- [x] Update interaction counter and check auto stage-up after successful reply
- [x] Handle empty/toxic/too-long responses (truncate, sanitize)

**Dependencies**

- [x] Add any missing HTTP client deps if not covered by aiohttp (Ollama uses REST) — none needed, `aiohttp` already present

#### Files / modules

| Action | Path |
|--------|------|
| Implement | `bot/services/llm.py` |
| Modify | `bot/services/response.py`, `bot/services/memory.py`, `bot/main.py` |
| Modify | `bot/config.py`, `.env.example` |
| Create (optional) | `tests/test_llm.py` (mocked HTTP) |

#### Definition of Done

- [x] Bot generates real AI replies in group when triggered
- [x] System prompt reflects stage and user identity correctly
- [x] Recent chat history included in LLM context
- [x] Facts extracted and stored after conversations
- [x] Ollama downtime handled gracefully (logged, no crash)
- [x] Timeouts configurable and respected

---

### Phase 5: Media Understanding (Photos & Videos)

**Goal:** Enable the bot to "see" photos and videos by generating text descriptions via Ollama vision models and incorporating them into replies.

**Depends on:** Phase 4 (LLM pipeline), Phase 3 (media triggers).

#### Tasks

**Vision service**

- [x] Implement `bot/services/vision.py`:
  - [x] Download photo from Telegram (aiogram `bot.download`)
  - [x] Send image to Ollama vision model (`moondream` / `llava`)
  - [x] Return concise text description
- [x] Handle unsupported formats, oversized files, download failures

**Photo handler**

- [x] Implement photo handling in `bot/handlers/media.py`
- [x] On photo in group: describe → pass to response pipeline → reply

**Video handler**

- [x] Download video from Telegram
- [x] Extract key frames via `ffmpeg` (subprocess)
- [x] Describe each frame via vision service
- [x] Combine frame descriptions into single summary for LLM
- [x] Document ffmpeg as system dependency in README

**Integration**

- [x] Inject media description into LLM context in `response.py`
- [x] Ensure media messages trigger reply even when text trigger would not fire

**Infrastructure**

- [x] Add ffmpeg to Dockerfile (Phase 0 image)
- [x] Add temp file cleanup for downloads and extracted frames
- [x] Config: max video duration, max frames to extract, vision model name

#### Files / modules

| Action | Path |
|--------|------|
| Implement | `bot/services/vision.py`, `bot/handlers/media.py` |
| Modify | `bot/services/response.py`, `bot/main.py`, `Dockerfile`, `README.md` |
| Modify | `bot/config.py`, `.env.example`, `requirements.txt` (if needed) |

#### Definition of Done

- [x] Bot describes and reacts to photos in group chat
- [x] Bot describes and reacts to short videos (multi-frame summary)
- [x] Temp files cleaned up after processing (`tempfile.TemporaryDirectory`)
- [x] Vision failures do not crash bot; user sees graceful fallback or silence
- [x] ffmpeg documented and available in Docker image

---

### Phase 6: Polish & Owner Experience

**Goal:** Complete the owner command set, refine anti-spam, improve error UX, and document everything for day-to-day use.

**Depends on:** Phases 1–5 (all core features implemented).

#### Tasks

**Remaining owner commands**

- [x] `/stats` — message counts, replies sent, uptime, per-chat breakdown, muted-chat count, current relationship state (no dedicated stage-history log exists — the state table only tracks current stage/interaction_count, so `/stats` surfaces that rather than a timeline)
- [x] Review and finalize all commands from [Owner Commands Reference](#owner-commands-reference)
- [x] Consistent command help text (`/help` and `/start` share one `HELP_TEXT` constant)
- [x] Owner-only guard on all admin commands with clear error for non-owners (`OwnerFilter` + `cmd_owner_required` fallback, now also covering `/stats`, `/mute`, `/unmute`)

**Anti-spam refinement**

- [ ] Tune default cooldown values based on real group testing — not done; no real-group testing session has run yet
- [x] Smarter random interjection — only when conversation is active (N messages in last M minutes), via `ACTIVE_CHAT_WINDOW_SECONDS`/`ACTIVE_CHAT_MIN_MESSAGES`
- [x] Optional per-chat mute/unmute command for owner

**Error handling & UX**

- [x] User-friendly error messages (command misuse already had usage strings; LLM-down in groups stays a silent, logged skip by design — see Technical Notes "fail gracefully")
- [x] Typing indicator (`send_chat_action`) while LLM is generating
- [x] Split long replies exceeding Telegram message limit

**Documentation**

- [x] Add `COMMANDS.md` listing all owner commands
- [x] Document personality tuning guide (editing prompt files) — in `COMMANDS.md`
- [ ] Add troubleshooting section (Ollama, ffmpeg, permissions, group privacy mode) — not done

**Code quality**

- [x] Type hints on all public service methods (already the case going into this phase; new Phase 6 code follows the same convention)
- [x] Remove debug/echo modes or gate behind env flag (`DEBUG_TRIGGERS`, unchanged)
- [x] Review and resolve all `# TODO` stubs (none remain in production code paths)

#### Files / modules

| Action | Path |
|--------|------|
| Modify | `bot/handlers/commands.py`, `bot/services/response.py`, `bot/services/triggers.py`, `bot/services/relationship.py`, `bot/services/memory.py`, `bot/database/db.py`, `bot/database/models.py`, `bot/config.py`, `bot/main.py` |
| Create | `COMMANDS.md`, `bot/services/stats.py` |
| Modify | `README.md`, `ROADMAP.md` (mark completed phases) |

#### Definition of Done

- [x] All owner commands from spec implemented and documented
- [x] `/stats` returns useful metrics
- [x] Typing indicator shown during generation
- [x] Long messages split correctly
- [ ] Real-group testing completed with acceptable spam level — not done (no live Telegram group available in this environment)
- [x] No remaining placeholder stubs in production code paths

---

### Phase 7: Production & Deployment (Optional)

**Goal:** Production-ready deployment with Ollama in Docker, health monitoring, backups, and VPS guidance.

**Depends on:** Phases 0–6 (feature-complete bot).

#### Tasks

**Docker Compose (full stack)**

- [ ] Add Ollama service to `docker-compose.yml`
- [ ] Configure model pull on first run or document manual `ollama pull`
- [ ] Network: bot container → Ollama container via service name
- [ ] GPU passthrough notes for NVIDIA (optional compose profile)

**Health & monitoring**

- [ ] Bot startup probe: Telegram API + Ollama + DB writable
- [ ] Periodic Ollama health check (optional background task)
- [ ] Docker `HEALTHCHECK` instruction in Dockerfile
- [ ] Structured logs suitable for log aggregation

**Backups**

- [ ] Document SQLite backup procedure (volume snapshot / cron copy)
- [ ] Optional: `/export_memory` command or script for JSON export
- [ ] Restore procedure documented

**VPS deployment guide**

- [ ] Minimum hardware requirements (RAM for 7B model + vision)
- [ ] systemd unit file example (non-Docker deployment)
- [ ] Security: firewall, non-root, token rotation, group privacy settings
- [ ] Webhook mode vs polling (optional, for high-traffic)

**CI (optional)**

- [ ] GitHub Actions: lint, type check, tests on push
- [ ] Docker image build on tag

#### Files / modules

| Action | Path |
|--------|------|
| Modify | `docker-compose.yml`, `Dockerfile`, `README.md` |
| Create | `docs/DEPLOYMENT.md`, `scripts/backup.sh` (optional) |
| Create (optional) | `.github/workflows/ci.yml`, `deploy/systemd/alice-bot.service` |

#### Definition of Done

- [ ] Full stack runs via `docker compose up` (bot + Ollama + persistent data)
- [ ] Healthcheck fails visibly when Ollama is down
- [ ] Backup and restore documented and tested once
- [ ] VPS deployment guide covers a typical Linux server setup

---

### Phase 8: Persona & Proactive Messaging

**Goal:** Make Alice feel like a real group member rather than a reactive assistant — an owner-configurable persona (interests, tone quirks) and the ability to speak up unprompted, including personal, mention-based messages to the special user.

**Depends on:** Phases 0–6 (feature-complete bot).

#### Tasks

- [x] `/set_prompt` guided FSM flow (owner, private chat) to set free-text interests and optional persona/tone notes, stored in `bot_settings`
- [x] Weave interests/persona notes into every assembled system prompt (`{INTERESTS}` placeholder in `base.txt` + `## Personal quirks` block)
- [x] Humanization instructions in `base.txt` (casual imperfect texting, occasional natural typos, less assistant-like phrasing) — prompt-only, no text post-processing
- [x] `ProactiveService` background loop: unprompted topic interjection in active chats, reviving silent chats, and rare stage-scaled personal messages to the special user with an HTML `tg://user?id=` mention
- [x] `PROACTIVE_*` settings (interval, chances, cooldown, silence timeout) — disabled by default via `PROACTIVE_ENABLED`

#### Files / modules

| Action | Path |
|--------|------|
| Modify | `bot/config.py`, `.env.example`, `bot/services/relationship.py`, `bot/services/prompts.py`, `bot/prompts/base.txt`, `bot/handlers/commands.py`, `bot/services/response.py`, `bot/main.py` |
| Create | `bot/services/proactive.py` |

#### Definition of Done

- [x] Owner can set/view interests and persona notes via `/set_prompt` without touching code
- [x] Normal replies reflect configured interests/persona when set
- [ ] Proactive messaging validated against a live Ollama + real Telegram group (no live group available in this environment — logic covered by manual/unit review only)

---

## Recommended Implementation Order

Execute phases **sequentially**. Do not skip ahead — each phase builds on the previous one.

```
Phase 0  →  Infrastructure & DX
    ↓
Phase 1  →  Database & Memory
    ↓
Phase 2  →  Stages & Prompts
    ↓
Phase 3  →  Group Logic & Triggers
    ↓
Phase 4  →  Ollama / LLM
    ↓
Phase 5  →  Media (Photos & Videos)
    ↓
Phase 6  →  Polish & Owner UX
    ↓
Phase 7  →  Production (optional)
```

### Suggested milestones

| Milestone | Phases | User-visible outcome |
|-----------|--------|----------------------|
| **M1: Runnable skeleton** | ✅ Current | `/start`, `/id` in private chat |
| **M2: Dev-ready** | Phase 0 | Docker, logging, config complete |
| **M3: Remembering bot** | Phase 1 | `/memory`, `/clear_memory` work |
| **M4: Personality framework** | Phase 2 | Stages and prompts selectable |
| **M5: Group participant** | Phase 3 | Bot joins groups, triggers, anti-spam |
| **M6: AI companion** | Phase 4 | Real Ollama-powered replies |
| **M7: Sees media** | Phase 5 | Reacts to photos and videos |
| **M8: Production-ready** | Phase 6 + 7 | Full command set, deployable stack |

### Parallel work (advanced)

Once Phase 1 is stable, **prompt writing** (Phase 2 content) can proceed in parallel with Phase 0 Docker work. **Tests** can be added incrementally from Phase 1 onward — do not defer all testing to Phase 6.

---

## Technical Notes

Decisions that should remain consistent across all phases:

### Stack

| Component | Choice | Rationale |
|-----------|--------|-----------|
| Language | Python 3.11+ | Per specification |
| Bot framework | **aiogram 3.x** | Async-native, modern API — do not use aiogram 2.x |
| Database | **SQLite + aiosqlite** | Single-file, local-first, no external DB server |
| LLM | **Ollama** (local HTTP API) | Privacy, offline-capable |
| Vision | Ollama (`moondream` / `llava`) | Same stack as LLM |
| Video | **ffmpeg** (system binary) | Frame extraction |
| HTTP | aiohttp | Already a dependency; use for Ollama client |
| Config | python-dotenv + dataclass/pydantic | 12-factor env vars |

### Architecture principles

1. **Handlers are thin** — business logic lives in `services/`, not in handler functions.
2. **One response pipeline** — `response.py` orchestrates trigger → memory → prompt → LLM → send → persist.
3. **Owner commands in private chat only** — group handlers never expose admin commands.
4. **Fail gracefully** — Ollama/DB/Telegram errors are logged; the bot stays alive.
5. **No secrets in code** — all tokens and URLs from environment variables.
6. **Docker-ready from Phase 0** — `data/` is always a volume mount target for SQLite.
7. **Prompts as files** — edit `bot/prompts/` without code changes where possible.
8. **Modular routers** — `commands`, `group`, `media` registered separately in `main.py`.

### aiogram 3 patterns to follow

```python
# Router per domain
router = Router(name="group")

# Register in main.py
dp.include_router(commands_router)
dp.include_router(group_router)
dp.include_router(media_router)

# Owner filter example
@router.message(Command("memory"), OwnerFilter())
async def cmd_memory(message: Message): ...
```

### Database conventions

- Single SQLite file: `data/bot_memory.db` (configurable via `DATABASE_PATH`)
- Use WAL mode for better concurrent read performance
- Timestamps in UTC (ISO 8601)
- Foreign keys enabled

### Ollama API

- Base URL: `OLLAMA_BASE_URL` (default `http://localhost:11434`)
- Chat endpoint: `POST /api/chat` with `model`, `messages`, `stream: false`
- Vision: same endpoint with image base64 in message
- Always set request timeouts (LLM inference can be slow on CPU)

### Security

- Validate `OWNER_ID` — owner commands rejected for other users
- Never log `BOT_TOKEN` or full prompts containing private data at INFO level
- Group chats: respect Telegram bot privacy mode (may only see mentions/commands)
- Sanitize LLM output before sending (no raw HTML injection beyond intended ParseMode)

---

## Owner Commands Reference

Commands from [alice.md](alice.md) — all owner-only, private chat:

| Command | Phase | Status |
|---------|-------|--------|
| `/start` | Skeleton | ✅ Implemented |
| `/id` | Skeleton | ✅ Implemented |
| `/set_special <user_id>` | Phase 2 | ✅ Implemented |
| `/stage` | Phase 2 | ✅ Implemented |
| `/stage_up` / `/stage_down` | Phase 2 | ✅ Implemented |
| `/set_name Name` | Phase 2 | ✅ Implemented |
| `/memory` | Phase 1 | ✅ Implemented |
| `/clear_memory` | Phase 1 | ✅ Implemented |
| `/stats` | Phase 6 | ✅ Implemented |
| `/mute` / `/unmute` | Phase 6 | ✅ Implemented |
| `/help` | Phase 6 | ✅ Implemented |
| `/set_prompt` | Phase 8 | ✅ Implemented |

---

## Progress Tracking

### How to use this document

1. Pick the **next incomplete phase** in [Recommended Implementation Order](#recommended-implementation-order).
2. Work through tasks top to bottom within that phase.
3. Mark completed tasks: change `- [ ]` to `- [x]`.
4. When all tasks and DoD checkboxes for a phase are done, mark the phase summary below.
5. Update **Last updated** date at the top of this file.

### Phase completion summary

| Phase | Name | Progress |
|-------|------|----------|
| — | Skeleton (pre-Phase 0) | `[x]` Complete |
| 0 | Infrastructure & DX | `[x]` Complete |
| 1 | Database & Memory | `[x]` Complete |
| 2 | Stages & Prompts | `[x]` Complete |
| 3 | Group Logic & Triggers | `[x]` Complete |
| 4 | Ollama / LLM | `[x]` Complete (media description injection deferred to Phase 5) |
| 5 | Media Understanding | `[x]` Complete |
| 6 | Polish & Owner UX | `[x]` Complete (real-group testing and cooldown tuning deferred — no live Telegram group available here) |
| 7 | Production (optional) | `[ ]` Not started |
| 8 | Persona & Proactive Messaging | `[x]` Complete (live proactive-messaging validation against a real group deferred — no live Telegram group available here) |

### Quick stats

- **Total phases:** 9 (including skeleton)
- **Phases complete:** 9 (skeleton + Phases 0–6, 8)
- **Estimated core path:** Phases 0 → 6 → 8 (Phase 7 optional)

---

*This roadmap is a living document. Update it as scope changes or phases are completed.*
