"""Photo and video message handlers."""

from __future__ import annotations

import logging
import tempfile
from pathlib import Path

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.types import Message

from bot.config import settings
from bot.services.response import get_response
from bot.services.vision import VisionError, get_vision

logger = logging.getLogger(__name__)

router = Router(name="media")

# Telegram Bot API caps file downloads at 20MB.
MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.photo,
)
async def handle_group_photo(message: Message) -> None:
    photo = message.photo[-1]
    if photo.file_size and photo.file_size > MAX_DOWNLOAD_BYTES:
        logger.warning(
            "Photo too large in chat %s (%s bytes) — skipping", message.chat.id, photo.file_size
        )
        return

    try:
        buffer = await message.bot.download(photo)
    except Exception:
        logger.exception("Failed to download photo in chat %s", message.chat.id)
        return

    if buffer is None:
        logger.warning("Photo download returned no data in chat %s", message.chat.id)
        return

    try:
        description = await get_vision().describe_image(buffer.read())
    except VisionError:
        logger.exception("Vision description failed in chat %s", message.chat.id)
        return

    if not description:
        logger.warning("Empty vision description in chat %s", message.chat.id)
        return

    await get_response().process_message(message, is_media=True, media_description=description)


@router.message(
    F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP}),
    F.video | F.animation,
)
async def handle_group_video(message: Message) -> None:
    video = message.video or message.animation
    if video.file_size and video.file_size > MAX_DOWNLOAD_BYTES:
        logger.warning(
            "Video too large in chat %s (%s bytes) — skipping", message.chat.id, video.file_size
        )
        return
    if video.duration and video.duration > settings.max_video_duration_seconds:
        logger.info(
            "Video too long in chat %s (%ss > %ss) — skipping",
            message.chat.id,
            video.duration,
            settings.max_video_duration_seconds,
        )
        return

    with tempfile.TemporaryDirectory() as tmp_dir:
        video_path = Path(tmp_dir) / "input.mp4"
        try:
            await message.bot.download(video, destination=video_path)
        except Exception:
            logger.exception("Failed to download video in chat %s", message.chat.id)
            return

        try:
            frames = await get_vision().extract_video_frames(
                video_path, settings.max_video_frames
            )
        except VisionError:
            logger.exception("Frame extraction failed in chat %s", message.chat.id)
            return

        if not frames:
            logger.warning("No frames extracted from video in chat %s", message.chat.id)
            return

        description = await get_vision().describe_video_frames(frames)

    if not description:
        logger.warning("Empty vision description for video in chat %s", message.chat.id)
        return

    await get_response().process_message(message, is_media=True, media_description=description)
