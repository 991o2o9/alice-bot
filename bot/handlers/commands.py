from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from bot.config import settings
from bot.filters.owner import OwnerFilter
from bot.services.memory import get_memory
from bot.services.relationship import get_relationship
from bot.services.stats import format_uptime, get_uptime_seconds

router = Router(name="commands")

OWNER_COMMANDS = (
    "memory",
    "clear_memory",
    "set_special",
    "stage",
    "stage_up",
    "stage_down",
    "set_name",
    "set_language",
    "set_prompt",
    "stats",
    "mute",
    "unmute",
)

HELP_TEXT = (
    "<b>Owner commands</b> (private chat only):\n"
    "/set_special &lt;user_id&gt; — set romantic target\n"
    "/stage — show relationship stage\n"
    "/stage_up / /stage_down — adjust stage\n"
    "/set_name &lt;name&gt; — bot name for triggers\n"
    "/set_language &lt;auto|ru|en&gt; — bot reply language\n"
    "/set_prompt — configure bot interests &amp; persona quirks (guided)\n"
    "/memory — view stored memory\n"
    "/clear_memory confirm — wipe long-term memory\n"
    "/mute &lt;chat_id&gt; / /unmute &lt;chat_id&gt; — silence the bot in a group\n"
    "/stats — usage statistics\n"
    "/id — show your Telegram ID\n"
    "/help — show this message"
)


class SetPromptStates(StatesGroup):
    waiting_interests = State()
    waiting_persona_notes = State()


@router.message(CommandStart(), lambda m: m.chat.type == ChatType.PRIVATE)
async def cmd_start(message: Message) -> None:
    await message.answer(f"Hi! I'm still in setup mode.\n\n{HELP_TEXT}")


@router.message(Command("help"), lambda m: m.chat.type == ChatType.PRIVATE)
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("id"), lambda m: m.chat.type == ChatType.PRIVATE)
async def cmd_id(message: Message) -> None:
    user = message.from_user
    await message.answer(f"Your Telegram ID: <code>{user.id}</code>")


@router.message(
    Command("memory"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_memory(message: Message) -> None:
    memory = get_memory()
    overview = await memory.get_memory_overview()
    await message.answer(memory.format_memory_overview(overview))


@router.message(
    Command("clear_memory"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_clear_memory(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2 or args[1].lower() != "confirm":
        await message.answer(
            "This will clear all long-term memory:\n"
            "• participant facts\n"
            "• extracted facts\n\n"
            "Relationship state (stage, special user) will be <b>preserved</b>.\n"
            "Short-term message history is <b>not</b> cleared.\n\n"
            "Run <code>/clear_memory confirm</code> to proceed."
        )
        return

    memory = get_memory()
    stats = await memory.clear_long_term_memory()
    await message.answer(
        "Long-term memory cleared.\n"
        f"Participants reset: {stats['participants_reset']}\n"
        f"Extracted facts deleted: {stats['extracted_facts_deleted']}"
    )


@router.message(
    Command("set_special"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_set_special(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Usage: <code>/set_special &lt;user_id&gt;</code>")
        return

    try:
        user_id = int(args[1].strip())
    except ValueError:
        await message.answer("Invalid user ID. Example: <code>/set_special 123456789</code>")
        return

    relationship = get_relationship()
    state = await relationship.set_special_user(user_id)
    await message.answer(
        f"Special user set to <code>{user_id}</code>.\n"
        f"Stage reset to 0 — {relationship.format_stage_summary(state)}"
    )


@router.message(
    Command("stage"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_stage(message: Message) -> None:
    relationship = get_relationship()
    state = await relationship.get_state()
    bot_name = await relationship.get_bot_name()
    await message.answer(
        f"{relationship.format_stage_summary(state)}\n"
        f"Bot name: <b>{bot_name}</b>"
    )


@router.message(
    Command("stage_up"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_stage_up(message: Message) -> None:
    relationship = get_relationship()
    before = await relationship.get_state()
    after = await relationship.stage_up()
    if after.stage == before.stage:
        await message.answer("Already at maximum stage (4).")
        return
    await message.answer(
        f"Stage increased.\n{relationship.format_stage_summary(after)}"
    )


@router.message(
    Command("stage_down"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_stage_down(message: Message) -> None:
    relationship = get_relationship()
    before = await relationship.get_state()
    after = await relationship.stage_down()
    if after.stage == before.stage:
        await message.answer("Already at minimum stage (0).")
        return
    await message.answer(
        f"Stage decreased.\n{relationship.format_stage_summary(after)}"
    )


@router.message(
    Command("set_name"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_set_name(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2:
        current = await get_relationship().get_bot_name()
        await message.answer(
            f"Current bot name: <b>{current}</b>\n"
            "Usage: <code>/set_name Alice</code> — comma-separate for aliases, "
            "e.g. <code>Alice,Алиса</code>"
        )
        return

    try:
        name = await get_relationship().set_bot_name(args[1])
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await message.answer(f"Bot name updated to <b>{name}</b>.")


@router.message(
    Command("set_language"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_set_language(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2:
        current = await get_relationship().get_language()
        await message.answer(
            f"Current bot language: <b>{current}</b>\n"
            "Usage: <code>/set_language auto</code> — <code>auto</code> matches "
            "the writer's language, <code>ru</code>/<code>en</code> forces one."
        )
        return

    try:
        language = await get_relationship().set_language(args[1])
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await message.answer(f"Bot language set to <b>{language}</b>.")


@router.message(
    Command("set_prompt"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_set_prompt(message: Message, state: FSMContext) -> None:
    relationship = get_relationship()
    current_interests = await relationship.get_bot_interests()
    current_line = (
        f"Current interests: <b>{current_interests}</b>\n\n"
        if current_interests
        else ""
    )
    await state.set_state(SetPromptStates.waiting_interests)
    await message.answer(
        f"{current_line}"
        "Send the bot's interests — free text, comma-separated is fine "
        "(e.g. <code>покемоны, аниме, музыка инди</code>).\n"
        "She'll bring these up naturally in chat and can ask about them herself.\n\n"
        "Send /skip to keep the current value, or /cancel to abort."
    )


@router.message(
    Command("cancel"),
    StateFilter(SetPromptStates.waiting_interests, SetPromptStates.waiting_persona_notes),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_set_prompt_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer("Cancelled — no changes made.")


@router.message(
    SetPromptStates.waiting_interests,
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def set_prompt_interests(message: Message, state: FSMContext) -> None:
    relationship = get_relationship()
    text = (message.text or "").strip()
    lowered = text.lower()

    if lowered == "/skip":
        pass
    elif text.startswith("/"):
        await message.answer(
            "Finish this step first — send interests text, /skip, or /cancel."
        )
        return
    elif not text:
        await message.answer("Interests can't be empty. Send some text, /skip, or /cancel.")
        return
    else:
        await relationship.set_bot_interests(text)

    current_notes = await relationship.get_bot_persona_notes()
    notes_line = (
        f"Current notes: <b>{current_notes}</b>\n\n" if current_notes else ""
    )
    await state.set_state(SetPromptStates.waiting_persona_notes)
    await message.answer(
        f"{notes_line}"
        "Now, optionally, send extra persona notes — tone quirks, habits, pet peeves, "
        "how she reacts to certain topics.\n\n"
        "Send /skip to leave this as-is, or /cancel to abort."
    )


@router.message(
    SetPromptStates.waiting_persona_notes,
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def set_prompt_persona_notes(message: Message, state: FSMContext) -> None:
    relationship = get_relationship()
    text = (message.text or "").strip()
    lowered = text.lower()

    if lowered == "/skip":
        pass
    elif text.startswith("/"):
        await message.answer(
            "Finish this step first — send persona notes, /skip, or /cancel."
        )
        return
    else:
        await relationship.set_bot_persona_notes(text)

    await state.clear()
    interests = await relationship.get_bot_interests()
    notes = await relationship.get_bot_persona_notes()
    await message.answer(
        "Persona updated.\n"
        f"Interests: <b>{interests or '(none)'}</b>\n"
        f"Persona notes: <b>{notes or '(none)'}</b>"
    )


@router.message(
    Command("mute"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_mute(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Usage: <code>/mute &lt;chat_id&gt;</code>")
        return

    try:
        chat_id = int(args[1].strip())
    except ValueError:
        await message.answer("Invalid chat ID. Example: <code>/mute -1001234567890</code>")
        return

    await get_relationship().mute_chat(chat_id)
    await message.answer(f"Muted in chat <code>{chat_id}</code>.")


@router.message(
    Command("unmute"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_unmute(message: Message) -> None:
    args = (message.text or "").split(maxsplit=1)
    if len(args) < 2:
        await message.answer("Usage: <code>/unmute &lt;chat_id&gt;</code>")
        return

    try:
        chat_id = int(args[1].strip())
    except ValueError:
        await message.answer("Invalid chat ID. Example: <code>/unmute -1001234567890</code>")
        return

    await get_relationship().unmute_chat(chat_id)
    await message.answer(f"Unmuted in chat <code>{chat_id}</code>.")


@router.message(
    Command("stats"),
    OwnerFilter(),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_stats(message: Message) -> None:
    memory = get_memory()
    relationship = get_relationship()

    overview = await memory.get_memory_overview()
    chat_stats = await memory.get_all_chat_stats()
    muted_chats = await relationship.get_muted_chats()

    total_messages = sum(c.message_count for c in chat_stats)
    total_replies = sum(c.reply_count for c in chat_stats)

    lines = [
        "<b>Bot statistics</b>",
        f"Uptime: {format_uptime(get_uptime_seconds())}",
        f"Chats seen: {len(chat_stats)}",
        f"Messages seen: {total_messages}",
        f"Replies sent: {total_replies}",
        f"Participants tracked: {len(overview['participants'])}",
        f"Extracted facts: {len(overview['extracted_facts'])}",
        f"Muted chats: {len(muted_chats)}",
        "",
        relationship.format_stage_summary(overview["relationship"]),
    ]

    if chat_stats:
        lines.append("")
        lines.append("<b>Per-chat breakdown</b> (top 10)")
        for c in chat_stats[:10]:
            muted_tag = " (muted)" if c.chat_id in muted_chats else ""
            lines.append(
                f"• <code>{c.chat_id}</code>{muted_tag}: "
                f"{c.message_count} msgs / {c.reply_count} replies"
            )

    await message.answer("\n".join(lines))


@router.message(
    Command(*OWNER_COMMANDS),
    lambda m: m.chat.type == ChatType.PRIVATE,
)
async def cmd_owner_required(message: Message) -> None:
    if settings.owner_id == 0:
        await message.answer(
            "Owner is not configured. Set <code>OWNER_ID</code> in your .env file.\n"
            "Use /id to find your Telegram ID."
        )
        return

    await message.answer("This command is available to the bot owner only.")
