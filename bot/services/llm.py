"""Ollama LLM interaction."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass

import aiohttp

from bot.config import Settings

logger = logging.getLogger(__name__)

MAX_RETRIES = 3
BACKOFF_BASE_SECONDS = 1.0

_QUOTE_PAIRS = {'"': '"', "'": "'", "«": "»", "“": "”", "„": "“"}


def _strip_wrapping_quotes(text: str) -> str:
    """Drop a stray quote mark models sometimes wrap a whole reply in.

    Real chat messages aren't self-quoted; this only fires when the very
    first character is a quote character, since that's never legitimate
    mid-sentence.
    """
    opening = text[:1]
    closing = _QUOTE_PAIRS.get(opening)
    if closing is None:
        return text
    if text[-1:] == closing and len(text) > 1:
        inner = text[1:-1].strip()
        return inner or text
    return text[1:].lstrip()


@dataclass(frozen=True)
class ChatMessage:
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMError(Exception):
    """Raised when Ollama cannot produce a response after retries."""


class LLMService:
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

    async def health_check(self) -> bool:
        try:
            session = await self._get_session()
            async with session.get("/api/tags") as resp:
                return resp.status == 200
        except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
            logger.warning("Ollama health check failed: %s", exc)
            return False

    async def chat(self, messages: list[ChatMessage], *, model: str | None = None) -> str:
        payload = {
            "model": model or self._settings.ollama_model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "stream": False,
            "think": False,
            "options": {"num_predict": self._settings.ollama_max_tokens},
        }

        last_error: Exception | None = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                session = await self._get_session()
                async with session.post("/api/chat", json=payload) as resp:
                    if resp.status != 200:
                        body = await resp.text()
                        raise LLMError(f"Ollama returned HTTP {resp.status}: {body[:200]}")
                    data = await resp.json()
                    content = str(data.get("message", {}).get("content", "")).strip()
                    return _strip_wrapping_quotes(content) if content else content
            except (aiohttp.ClientError, asyncio.TimeoutError, LLMError) as exc:
                last_error = exc
                if attempt < MAX_RETRIES:
                    delay = BACKOFF_BASE_SECONDS * (2 ** (attempt - 1))
                    logger.warning(
                        "Ollama request failed (attempt %s/%s): %s — retrying in %.1fs",
                        attempt,
                        MAX_RETRIES,
                        exc,
                        delay,
                    )
                    await asyncio.sleep(delay)

        logger.error("Ollama request failed after %s attempts: %s", MAX_RETRIES, last_error)
        raise LLMError(f"Ollama request failed after {MAX_RETRIES} attempts") from last_error

    async def generate_reply(
        self,
        system_prompt: str,
        history: list[ChatMessage],
        user_message: str,
    ) -> str:
        messages = [
            ChatMessage("system", system_prompt),
            *history,
            ChatMessage("user", user_message),
        ]
        return await self.chat(messages)

    async def extract_facts(self, prompt: str) -> str:
        return await self.chat([ChatMessage("user", prompt)])


_llm: LLMService | None = None


def init_llm(settings: Settings) -> LLMService:
    global _llm
    _llm = LLMService(settings)
    return _llm


def get_llm() -> LLMService:
    if _llm is None:
        raise RuntimeError("LLM service has not been initialized")
    return _llm
