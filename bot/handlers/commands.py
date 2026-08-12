from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from bot.config import settings
from bot.filters.owner import OwnerFilter
from bot.services.memory import get_memory

router = Router(name="commands")


@router.message(CommandStart(), lambda m: m.chat.type == ChatType.PRIVATE)
async def cmd_start(message: Message) -> None:
    await message.answer(
        "Hi! I'm still in setup mode.\n\n"
        "Send /id to get your Telegram ID — "
        "you'll need it for further configuration."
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
    Command("memory", "clear_memory"),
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
