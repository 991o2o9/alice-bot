import asyncio
import logging

from aiogram import Bot, Dispatcher, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatType, ParseMode
from aiogram.types import Message

from bot.config import settings
from bot.database.db import close_db, init_db
from bot.handlers.commands import router as commands_router
from bot.handlers.group import router as group_router
from bot.handlers.media import router as media_router
from bot.logging_config import setup_logging
from bot.middlewares.memory import MemoryMiddleware
from bot.services.cooldown import init_cooldown
from bot.services.llm import get_llm, init_llm
from bot.services.memory import init_memory
from bot.services.proactive import get_proactive, init_proactive
from bot.services.prompts import init_prompts
from bot.services.relationship import init_relationship
from bot.services.response import init_response
from bot.services.stats import mark_start
from bot.services.vision import get_vision, init_vision

logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    mark_start()
    settings.ensure_data_dir()
    db = await init_db(settings.database_path)
    prompts = init_prompts()
    memory = init_memory(db, settings)
    relationship = init_relationship(db, settings, prompts)
    cooldown = init_cooldown(settings.reply_cooldown_seconds)
    llm = init_llm(settings)
    init_vision(settings)
    response = init_response(settings, memory, relationship, cooldown, llm)
    proactive = init_proactive(settings, memory, relationship, llm)

    me = await bot.get_me()
    await response.bind_bot_identity(me.id, me.username)
    proactive.bind_bot_id(me.id)
    proactive.start(bot)

    stored_name = await relationship.get_bot_name()
    logger.info("Bot authenticated as @%s (id=%s)", me.username, me.id)
    logger.info("Bot display name for triggers: %s", stored_name)
    logger.info("Configuration: %s", settings.log_summary())

    if await llm.health_check():
        logger.info("Ollama reachable at %s", settings.ollama_base_url)
    else:
        logger.warning(
            "Ollama not reachable at %s — replies will fail until it is up",
            settings.ollama_base_url,
        )


async def on_shutdown(bot: Bot) -> None:
    logger.info("Shutting down…")
    await get_proactive().stop()
    await get_llm().close()
    await get_vision().close()
    await close_db()
    await bot.session.close()


def _register_private_fallback(dp: Dispatcher) -> None:
    private_router = Router(name="private_fallback")

    @private_router.message(
        lambda m: m.chat.type == ChatType.PRIVATE,
        lambda m: bool(m.text) and not m.text.startswith("/"),
    )
    async def ignore_private_non_commands(message: Message) -> None:
        if (
            settings.owner_id
            and message.from_user
            and message.from_user.id == settings.owner_id
        ):
            await message.answer(
                "Owner chat is for commands only. "
                "Add me to a group to chat — see /help for the command list."
            )
        logger.debug(
            "Ignored private non-command message from user %s",
            message.from_user.id if message.from_user else None,
        )

    dp.include_router(private_router)


async def main() -> None:
    setup_logging(settings.log_level)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.message.middleware(MemoryMiddleware())
    dp.include_router(commands_router)
    dp.include_router(media_router)
    dp.include_router(group_router)
    _register_private_fallback(dp)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    logger.info("Starting polling…")
    await dp.start_polling(bot, handle_signals=True)


if __name__ == "__main__":
    asyncio.run(main())
