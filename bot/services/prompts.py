"""Prompt loading and assembly."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
STAGE_FILES = {
    0: "stages/stage_0.txt",
    1: "stages/stage_1.txt",
    2: "stages/stage_2.txt",
    3: "stages/stage_3.txt",
    4: "stages/stage_4.txt",
}

LANGUAGE_DIRECTIVES = {
    "auto": "Language: match the language the user writes in (Russian or English).",
    "ru": "Language: always respond in Russian, even if the user writes in another language.",
    "en": "Language: always respond in English, even if the user writes in another language.",
}


@dataclass(frozen=True)
class AssembledPrompt:
    system_prompt: str
    mode: str
    stage: int | None


class PromptService:
    def __init__(self, prompts_dir: Path = PROMPTS_DIR) -> None:
        self._prompts_dir = prompts_dir
        self._cache: dict[str, str] = {}

    def load(self, relative_path: str) -> str:
        if relative_path not in self._cache:
            path = self._prompts_dir / relative_path
            if not path.exists():
                raise FileNotFoundError(f"Prompt file not found: {path}")
            self._cache[relative_path] = path.read_text(encoding="utf-8").strip()
        return self._cache[relative_path]

    def reload(self) -> None:
        self._cache.clear()

    def get_base_prompt(self) -> str:
        return self.load("base.txt")

    def get_friendly_prompt(self) -> str:
        return self.load("friendly.txt")

    def get_stage_prompt(self, stage: int) -> str:
        stage = max(0, min(4, stage))
        return self.load(STAGE_FILES[stage])

    def get_fact_extraction_template(self) -> str:
        return self.load("fact_extraction.txt")

    def assemble_system_prompt(
        self,
        *,
        mode: str,
        stage: int | None = None,
        extra_context: str | None = None,
        language: str = "auto",
    ) -> AssembledPrompt:
        language_line = LANGUAGE_DIRECTIVES.get(
            language, LANGUAGE_DIRECTIVES["auto"]
        )
        parts = [self.get_base_prompt().replace("{LANGUAGE}", language_line)]

        if mode == "stage" and stage is not None:
            parts.append(self.get_stage_prompt(stage))
        elif mode == "friendly":
            parts.append(self.get_friendly_prompt())
        else:
            raise ValueError(f"Unknown prompt mode: {mode}")

        if extra_context:
            parts.append(f"\n## Additional context\n{extra_context.strip()}")

        return AssembledPrompt(
            system_prompt="\n\n".join(parts),
            mode=mode,
            stage=stage,
        )


_prompts: PromptService | None = None


def init_prompts(prompts_dir: Path | None = None) -> PromptService:
    global _prompts
    _prompts = PromptService(prompts_dir or PROMPTS_DIR)
    return _prompts


def get_prompts() -> PromptService:
    if _prompts is None:
        raise RuntimeError("Prompt service has not been initialized")
    return _prompts
