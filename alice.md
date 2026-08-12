# Telegram AI Bot Specification (Romantic Companion)

## 1. General Description

This bot is designed to be added to a group chat with friends.  
It communicates with all participants in a friendly style, while with **one selected person** it gradually develops romantic / flirty relationships.

Core principles:
- Runs on a local model (Ollama) — maximum privacy.
- Has memory (short-term and long-term).
- Romance develops **gradually**, not immediately.
- Can “see” photos and videos through content description.
- Triggers by name (not only by @mention) and on messages that imply a response is expected.

---

## 2. Main Features

### 2.1. Different Behavior Depending on the Interlocutor

| Interlocutor type          | Communication style                                |
|---------------------------|----------------------------------------------------|
| Selected person           | Gradual romantic style (by stages)                |
| All other participants    | Friendly / neutral / light humor                  |

### 2.2. Relationship Stages with the Selected Person

Romance develops slowly and step by step:

| Stage | Name                     | Communication style                                      | Approximate transition threshold |
|-------|--------------------------|----------------------------------------------------------|----------------------------------|
| 0     | Acquaintance             | Polite, neutral, slightly cautious                       | 10–15 messages                   |
| 1     | Friendly interest        | Warm friendly tone + light compliments                   | +20–30 messages                  |
| 2     | Light flirting           | Jokes, light hints, more emojis, interest                | +25–40 messages                  |
| 3     | Romantic                 | More personal, warm, caring tone                         | +30–50 messages                  |
| 4     | Close                    | Almost like a girlfriend (while still appropriate for the group) | Manually or after many interactions |

- Stage transitions can happen automatically (based on message count + time) or manually via owner commands.
- The bot owner can raise or lower the stage at any time.

### 2.3. Response Triggers

The bot replies in the following cases:

1. It is **mentioned by name** (e.g. “Anya, what do you think?” or just “Anya”).
2. It is **tagged** via `@username`.
3. The message clearly expects a response (question, address to the group, request for opinion, etc.).
4. A photo or video was sent (the bot almost always tries to react).
5. With a small probability it may insert a comment into an active conversation (especially if the selected person is writing).

The bot should **not** reply to every single message to avoid spamming.

### 2.4. Behavior When Added to a Group

When the bot is added to a new group, it automatically sends a greeting message, for example:

> Hi everyone! I’m Anya. I’ll occasionally join your conversations. I don’t bite 

After that it gradually starts participating in the chat.

### 2.5. Media Handling

- **Photos** → downloaded → sent to a vision model (Ollama) → text description is obtained → a response is generated based on the description + context.
- **Videos** → downloaded → several key frames are extracted using `ffmpeg` → each frame is described → the combined description is passed to the language model.

Recommended vision models in Ollama:
- `moondream` (lightweight and fast)
- `llava` (higher quality, but heavier)

### 2.6. Memory

The bot stores:

**Short-term memory:**
- Last 15–25 messages in the group (to understand current context).

**Long-term memory:**
- Participant profiles (name, interests, important facts, jokes, events).
- Separate relationship state with the selected person (current stage, interaction count, notes).
- Important moments that the bot extracts from conversations itself.

Storage: **SQLite** (single file `bot_memory.db`).

---

## 3. Technical Stack

| Component              | Technology                          | Comment                                   |
|------------------------|-------------------------------------|-------------------------------------------|
| Language               | Python 3.11+                        |                                           |
| Bot framework          | aiogram 3.x                         | Modern and convenient                     |
| Language model         | Ollama (local)                      | e.g. `qwen2.5:7b`, `llama3.1:8b`         |
| Vision model           | Ollama (`moondream` / `llava`)      | For photo and video frame description     |
| Database               | SQLite + aiosqlite                  | Simple and reliable                       |
| Video processing       | ffmpeg                              | Frame extraction                          |
| Deployment             | Locally on the user’s computer      | Can later be moved to a VPS               |

---

## 4. Recommended Project Structure

```
ai_girlfriend_bot/
├── bot/
│   ├── __init__.py
│   ├── main.py                 # Entry point
│   ├── handlers/               # Message handlers
│   │   ├── group.py
│   │   ├── commands.py
│   │   └── media.py
│   ├── services/
│   │   ├── llm.py              # Ollama interaction
│   │   ├── vision.py           # Photo/video description
│   │   ├── memory.py           # Memory management
│   │   └── relationship.py     # Stage logic
│   ├── database/
│   │   ├── models.py
│   │   └── db.py
│   ├── prompts/                # System prompts
│   │   ├── base.txt
│   │   ├── stages/             # Prompts for each stage
│   │   └── fact_extraction.txt
│   └── config.py
├── data/
│   └── bot_memory.db
├── requirements.txt
├── .env                        # Bot token and settings
└── README.md
```

---

## 5. Owner Commands (in private chat with the bot)

| Command                        | Description                                      |
|--------------------------------|--------------------------------------------------|
| `/set_special <user_id>`       | Set the person for romantic communication        |
| `/stage`                       | Show current stage                               |
| `/stage_up` / `/stage_down`    | Manually raise / lower the stage                 |
| `/set_name Name`               | Set the bot’s name (for name-based trigger)      |
| `/memory`                      | View what the bot remembers about people         |
| `/clear_memory`                | Clear long-term memory                           |
| `/stats`                       | Communication statistics                         |

---

## 6. Response Generation Logic (Simplified)

1. Receive the message.
2. Decide whether a reply is needed (name / tag / question / media / randomness).
3. Determine who wrote the message:
   - If it is the selected person → use the prompt of the current stage.
   - Otherwise → use the regular friendly prompt.
4. Retrieve relevant memory about the person + recent messages.
5. If there is a photo/video — first obtain a description.
6. Build the final prompt and send it to Ollama.
7. Receive the answer, update memory and stage counter if needed.
8. Send the message to the group.

---

## 7. Bot Personality (to be defined)

At the time of writing this specification the personality has not been finalized yet.  
It is recommended to define in advance:

- Name
- Approximate age
- Character (cute / playful / calm / cheeky, etc.)
- Speech style
- Boundaries (what the bot will never do)

These parameters will be embedded in the base system prompt.

---

## 8. Important Limitations and Recommendations

- The bot should stay within the bounds of group appropriateness (especially in early stages).
- It should not write too frequently to avoid annoying participants.
- All heavy processing (vision + LLM) runs locally.
- While the computer is turned off the bot does not work (this can be solved later by moving to a server).
- It is recommended to first test the bot in a small group or with a few friends.

---

## 9. Next Development Steps

1. Finalize the bot’s name and personality.
2. Create the bot via @BotFather and obtain the token.
3. Set up Ollama and download the models.
4. Implement the basic project structure and Telegram connection.
5. Implement the memory system (SQLite).
6. Implement stage logic and different prompts.
7. Add photo and video handling.
8. Add name-based trigger + smart detection of “should I reply”.
9. Testing in a real group.

---

**Document date:** August 12, 2026  
**Status:** Specification agreed, ready for implementation.
