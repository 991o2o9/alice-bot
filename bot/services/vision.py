"""Photo and video description via Ollama vision models."""

from __future__ import annotations

import asyncio
import base64
import logging
from pathlib import Path

import aiohttp

from bot.config import Settings

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1.0
FRAME_INTERVAL_SECONDS = 2
IMAGE_PROMPT = (
    "Describe this image concisely in 1-2 sentences, focusing on what's happening."
)


class VisionError(Exception):
    """Raised when Ollama vision inference or frame extraction fails."""


class VisionService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._session: aiohttp.ClientSession | None = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=self._settings.ollama_timeout)
            self._session = aiohttp.ClientSession(
                base_url=self._settings.ollama_base_url,
                timeout=timeout,
            )
        return self._session

    async def close(self) -> None:
        if self._session is not None and not self._session.closed:
            await self._session.close()
        self._session = None

    async def describe_image(self, image_bytes: bytes, *, prompt: str = IMAGE_PROMPT) -> str:
        encoded = base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self._settings.ollama_vision_model,
            "messages": [{"role": "user", "content": prompt, "images": [encoded]}],
            "stream": False,
        }

        last_error: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                session = await self._get_session()
                async with session.post("/api/chat", json=payload) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        raise VisionError(
                            f"Ollama vision returned HTTP {resp.status}: {body[:200]}"
                        )
                    data = await resp.json()
                    return str(data.get("message", {}).get("content", "")).strip()
            except (aiohttp.ClientError, asyncio.TimeoutError, VisionError) as exc:
                last_error = exc
                if attempt < MAX_RETRIES:
                    delay = BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    logger.warning(
                        "Ollama vision request failed (attempt %s/%s): %s — retrying in %.1fs",
                        attempt,
                        MAX_RETRIES,
                        exc,
                        delay,
                    )
                    await asyncio.sleep(delay)

        logger.error("Ollama vision request failed after %s attempts: %s", MAX_RETRIES, last_error)
        raise VisionError(f"Ollama vision request failed after {MAX_RETRIES} attempts") from last_error

    async def describe_video_frames(self, frames: list[bytes]) -> str:
        descriptions: list[str] = []
        for index, frame in enumerate(frames, start=1):
            try:
                description = await self.describe_image(frame)
            except VisionError:
                logger.exception("Failed to describe video frame %s", index)
                continue
            if description:
                descriptions.append(f"Frame {index}: {description}")
        return "\n".join(descriptions)

    async def extract_video_frames(self, video_path: Path, max_frames: int) -> list[bytes]:
        frames_dir = video_path.parent / "frames"
        frames_dir.mkdir(exist_ok=True)
        output_pattern = frames_dir / "frame_%02d.jpg"

        cmd = [
            "ffmpeg",
            "-y",
            "-i", str(video_path),
            "-vf", f"fps=1/{FRAME_INTERVAL_SECONDS}",
            "-frames:v", str(max_frames),
            str(output_pattern),
        ]
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise VisionError(f"ffmpeg failed: {stderr.decode(errors='ignore')[:300]}")

        frame_files = sorted(frames_dir.glob("frame_*.jpg"))[:max_frames]
        return [f.read_bytes() for f in frame_files]


_vision: VisionService | None = None


def init_vision(settings: Settings) -> VisionService:
    global _vision
    _vision = VisionService(settings)
    return _vision


def get_vision() -> VisionService:
    if _vision is None:
        raise RuntimeError("Vision service has not been initialized")
    return _vision
