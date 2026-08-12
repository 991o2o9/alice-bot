import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from bot.config import settings
from bot.database.db import close_db, init_db
from bot.handlers.commands import router as commands_router
from bot.logging_config import setup_logging
from bot.middlewares.memory import MemoryMiddleware
from bot.services.memory import init_memory

logger = logging.getLogger(__name__)


async def on_startup(bot: Bot) -> None:
    settings.ensure_data_dir()
    db = await init_db(settings.database_path)
    init_memory(db, settings)

    me = await bot.get_me()
    logger.info("Bot authenticated as @%s (id=%s)", me.username, me.id)
    logger.info("Configuration: %s", settings.log_summary())


async def on_shutdown(bot: Bot) -> None:
    logger.info("Shutting down…")
    await close_db()
    await bot.session.close()


async def main() -> None:
    setup_logging(settings.log_level)

    bot = Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.message.middleware(MemoryMiddleware())
    dp.include_router(commands_router)
    dp.startup.register(on_startup)
    dp.shutdown.register(on_shutdown)

    logger.info("Starting polling…")
    await dp.start_polling(bot, handle_signals=True)


if __name__ == "__main__":
    asyncio.run(main())
