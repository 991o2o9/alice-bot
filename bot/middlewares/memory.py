import logging
from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.types import Message, TelegramObject

from bot.services.memory import get_memory

logger = logging.getLogger(__name__)


class MemoryMiddleware(BaseMiddleware):
    """Persist incoming text messages for short-term and long-term memory."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        if isinstance(event, Message) and event.text and not event.text.startswith("/"):
            user = event.from_user
            if user is not None:
                display_name = user.full_name or user.username or str(user.id)
                try:
                    memory = get_memory()
                    await memory.store_user_message(
                        chat_id=event.chat.id,
                        user_id=user.id,
                        display_name=display_name,
                        content=event.text,
                    )
                except Exception:
                    logger.exception(
                        "Failed to store message from user %s in chat %s",
                        user.id,
                        event.chat.id,
                    )

        return await handler(event, data)
