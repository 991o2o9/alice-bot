import logging

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import ChatMemberUpdatedFilter, IS_MEMBER, IS_NOT_MEMBER
from aiogram.types import ChatMemberUpdated, Message

from bot.services.relationship import get_relationship
from bot.services.response import get_response

logger = logging.getLogger(__name__)

router = Router(name="group")


@router.my_chat_member(
    ChatMemberUpdatedFilter(member_status_changed=IS_NOT_MEMBER >> IS_MEMBER)
)
async def on_bot_added_to_group(event: ChatMemberUpdated) -> None:
    if event.chat.type not in (ChatType.GROUP, ChatType.SUPERGROUP):
        return

    bot_name = await get_relationship().get_bot_name()
    await event.bot.send_message(
        event.chat.id,
        f"Hi everyone! I'm {bot_name}. "
        "I'll occasionally join your conversations. I don't bite 🙂",
    )
    logger.info("Sent group greeting in chat %s", event.chat.id)


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.text,
    ~F.text.startswith("/"),
)
async def handle_group_text(message: Message) -> None:
    await get_response().process_message(message)


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.document,
)
async def handle_group_document(message: Message) -> None:
    # No vision support for arbitrary documents — trigger evaluation still
    # applies, but there is no description to feed the LLM.
    await get_response().process_message(message, is_media=True)
