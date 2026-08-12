# Alice Bot — Owner Commands

All commands are sent in a **private chat** with the bot. Group chats never expose these — Alice only converses there, she doesn't take admin commands from the group.

Commands other than `/start` and `/id` require `OWNER_ID` to be set in `.env` and only work for that Telegram user.

| Command | Description |
|---------|-------------|
| `/start` | Welcome message + command list |
| `/help` | Show the command list |
| `/id` | Show your Telegram ID (needed to set `OWNER_ID`) |
| `/set_special <user_id>` | Set the romantic-interest target user; resets stage to 0 |
| `/stage` | Show current relationship stage, interaction count, and bot name |
| `/stage_up` / `/stage_down` | Manually adjust the relationship stage (clamped 0–4) |
| `/set_name <name>` | Set the bot's display name used for name-based group triggers |
| `/set_prompt` | Guided flow to set the bot's interests and extra persona/tone notes (used in normal replies and proactive messages) |
| `/memory` | View stored participant profiles and extracted facts |
| `/clear_memory confirm` | Wipe long-term memory (participant facts, extracted facts). Relationship state and short-term chat history are preserved |
| `/mute <chat_id>` | Silence the bot in a specific group (it stops replying, but keeps logging) |
| `/unmute <chat_id>` | Re-enable replies in a previously muted group |
| `/stats` | Uptime, messages seen, replies sent, participants tracked, muted chats, and a per-chat breakdown |

## Notes

- `<chat_id>` for `/mute`/`/unmute` is the numeric group chat ID (negative for groups/supergroups) — it currently appears in bot logs when the bot replies in that chat, or via `/stats`' per-chat breakdown once the bot has seen a message there.
- `DEBUG_TRIGGERS=true` in `.env` makes the bot reply in groups with trigger/stage debug info instead of a real LLM reply — useful for tuning trigger behavior without burning Ollama calls.
- Tuning personality: edit the files under `bot/prompts/` directly (`base.txt` for core identity/boundaries, `friendly.txt` for non-special users, `stages/stage_0.txt`…`stage_4.txt` for the romantic progression). No code changes needed; the bot reloads them on restart.
- `/set_prompt` interests/notes are runtime data (stored in `bot_settings`, like `/set_name`), separate from the static prompt files — they get woven into every assembled system prompt via `{INTERESTS}` and a `## Personal quirks` block.
- `PROACTIVE_ENABLED=true` in `.env` lets the bot speak up unprompted: interject with a topic in an active chat, revive a chat that's gone quiet, or send the special user a personal message — tune frequency via the `PROACTIVE_*` variables in `.env.example`. Off by default.
