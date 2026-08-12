# Alice Bot

Telegram companion bot for group chats, powered by a local LLM (Ollama).  
See [alice.md](alice.md) for the full specification and [ROADMAP.md](ROADMAP.md) for the development plan.

## Requirements

- Python 3.11+
- Bot token from [@BotFather](https://t.me/BotFather)
- [Ollama](https://ollama.com/) running locally, with a chat model and a vision model pulled (e.g. `ollama pull qwen2.5:7b`, `ollama pull moondream`)
- `ffmpeg` installed and on `PATH` (Phase 5+, for video frame extraction) — already included in the Docker image

## Quick Start (Local)

1. Clone the repository and enter the project directory.

2. Create a virtual environment and install dependencies:

```bash
python -m venv .venv
source .venv/bin/activate   # Linux / macOS
pip install -r requirements.txt
```

3. Create your environment file:

```bash
cp .env.example .env
```

Edit `.env` and set `BOT_TOKEN` to your bot token. Optionally set `OWNER_ID` (use `/id` in private chat to find your Telegram ID).

4. Run the bot:

```bash
python -m bot.main
```

Or use the Makefile:

```bash
make run
```

5. Message the bot in private chat (owner commands):

| Command | Description |
|---------|-------------|
| `/start` | Welcome + command list |
| `/id` | Show your Telegram ID |
| `/set_special <user_id>` | Set romantic target user |
| `/stage` | Show relationship stage |
| `/stage_up` / `/stage_down` | Adjust stage manually |
| `/set_name <name>` | Bot name for group triggers |
| `/memory` | View stored memory |
| `/clear_memory confirm` | Wipe long-term memory |

6. Add the bot to a group. It will greet members on join.  
   Set `DEBUG_TRIGGERS=true` in `.env` to see trigger debug replies in groups.

## Testing

```bash
python -m unittest discover -s tests -v
```

## Docker

1. Create and configure `.env` as described above.

2. Build and start:

```bash
docker compose up -d --build
```

Or with Make:

```bash
make docker-build
make docker-up
```

3. View logs:

```bash
docker compose logs -f bot
# or: make docker-logs
```

4. Stop:

```bash
docker compose down
# or: make docker-down
```

### Ollama from Docker

When the bot runs inside Docker but Ollama runs on the host machine, set in `.env`:

```
OLLAMA_BASE_URL=http://host.docker.internal:11434
```

The `docker-compose.yml` already maps `host.docker.internal` to the host gateway.

### Data persistence

The `./data` directory is mounted as a volume — the SQLite database survives container restarts.

## Configuration

All settings are read from environment variables. See [.env.example](.env.example) for the full list with descriptions.

| Variable | Default | Description |
|----------|---------|-------------|
| `BOT_TOKEN` | — | Telegram bot token (required) |
| `OWNER_ID` | `0` | Owner's Telegram user ID |
| `BOT_NAME` | `Anya` | Bot name for group triggers |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API URL |
| `OLLAMA_MODEL` | `qwen2.5:7b` | Chat model |
| `OLLAMA_VISION_MODEL` | `moondream` | Vision model |
| `OLLAMA_TIMEOUT` | `120` | Ollama request timeout (seconds) |
| `OLLAMA_MAX_TOKENS` | `300` | Max tokens generated per reply |
| `DATABASE_PATH` | `data/bot_memory.db` | SQLite database path |
| `LOG_LEVEL` | `INFO` | Logging level |
| `SHORT_TERM_MEMORY_SIZE` | `20` | Short-term memory window |
| `REPLY_COOLDOWN_SECONDS` | `30` | Min seconds between replies |
| `RANDOM_REPLY_PROBABILITY` | `0.05` | Random interjection probability |
| `DEBUG_TRIGGERS` | `false` | Reply with trigger debug info in groups |
| `MAX_VIDEO_DURATION_SECONDS` | `60` | Videos longer than this are skipped |
| `MAX_VIDEO_FRAMES` | `3` | Max key frames extracted per video for vision description |

## Project Structure

```
bot/
├── main.py           # Entry point
├── config.py         # Settings from .env
├── logging_config.py # Logging setup
├── handlers/         # commands (private), group (groups)
├── services/         # memory, prompts, relationship, triggers, response
├── database/         # SQLite layer
├── filters/          # owner filter
├── middlewares/      # memory persistence
└── prompts/          # System prompts
tests/                # Unit tests
data/                 # SQLite database (created at runtime)
```

## What's Next

Development follows [ROADMAP.md](ROADMAP.md). Phases 0–5 are complete. Next up: **Phase 6 — Polish & Owner Experience**.
