from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot.config import settings
from bot.filters.owner import OwnerFilter
from bot.services.memory import get_memory
from bot.services.relationship import get_relationship

router = Router(name="commands")

OWNER_COMMANDS = (
    "memory",
    "clear_memory",
    "set_special",
    "stage",
    "stage_up",
    "stage_down",
    "set_name",
)


@router.message(CommandStart(), lambda m: m.chat.type == ChatType.PRIVATE)
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Hi! I'm still in setup mode.\n\n"
        "Send /id to get your Telegram ID — "
        "you'll need it for further configuration.\n\n"
        "<b>Owner commands:</b>\n"
        "/set_special &lt;user_id&gt; — set romantic target\n"
        "/stage — show relationship stage\n"
        "/stage_up / /stage_down — adjust stage\n"
        "/set_name &lt;name&gt; — bot name for triggers\n"
        "/memory — view stored memory\n"
        "/clear_memory confirm — wipe long-term memory"
    )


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
            "Usage: <code>/set_name Anya</code>"
        )
        return

    try:
        name = await get_relationship().set_bot_name(args[1])
    except ValueError as exc:
        await message.answer(str(exc))
        return

    await message.answer(f"Bot name updated to <b>{name}</b>.")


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
