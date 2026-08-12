from aiogram.filters import BaseFilter
from aiogram.types import Message

from bot.config import settings


class OwnerFilter(BaseFilter):
    async def __call__(self, message: Message) -> bool:
        if settings.owner_id == 0:
            return False
        user = message.from_user
        return user is not None and user.id == settings.owner_id
