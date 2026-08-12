import logging
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Telegram
    bot_token: str = Field(alias="BOT_TOKEN")
    owner_id: int = Field(default=0, alias="OWNER_ID")

    # Bot identity — comma-separated aliases allowed (e.g. "Alice,Алиса");
    # the first one is the display name, all are used for trigger matching.
    bot_name: str = Field(default="Alice,Алиса", alias="BOT_NAME")
    # Bot reply language: "auto" (match writer's language), "ru", or "en".
    bot_language: str = Field(default="auto", alias="BOT_LANGUAGE")

    # Ollama
    ollama_base_url: str = Field(
        default="http://localhost:11434", alias="OLLAMA_BASE_URL"
    )
    ollama_model: str = Field(default="qwen2.5:7b", alias="OLLAMA_MODEL")
    ollama_vision_model: str = Field(default="moondream", alias="OLLAMA_VISION_MODEL")
    ollama_timeout: float = Field(default=120.0, alias="OLLAMA_TIMEOUT")
    ollama_max_tokens: int = Field(default=300, alias="OLLAMA_MAX_TOKENS")

    # Media (Phase 5+)
    max_video_duration_seconds: int = Field(
        default=60, alias="MAX_VIDEO_DURATION_SECONDS"
    )
    max_video_frames: int = Field(default=3, alias="MAX_VIDEO_FRAMES")

    # Database
    database_path: Path = Field(
        default=BASE_DIR / "data" / "bot_memory.db", alias="DATABASE_PATH"
    )

    # Logging
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")

    # Memory (used in Phase 1+)
    short_term_memory_size: int = Field(default=20, alias="SHORT_TERM_MEMORY_SIZE")

    # Anti-spam / triggers (used in Phase 3+)
    reply_cooldown_seconds: float = Field(default=30.0, alias="REPLY_COOLDOWN_SECONDS")
    random_reply_probability: float = Field(
        default=0.05, alias="RANDOM_REPLY_PROBABILITY"
    )
    debug_triggers: bool = Field(default=False, alias="DEBUG_TRIGGERS")

    # Active-chat gating for random interjections (Phase 6+)
    active_chat_window_seconds: int = Field(
        default=300, alias="ACTIVE_CHAT_WINDOW_SECONDS"
    )
    active_chat_min_messages: int = Field(default=3, alias="ACTIVE_CHAT_MIN_MESSAGES")

    @field_validator("bot_token")
    @classmethod
    def validate_bot_token(cls, value: str) -> str:
        value = value.strip()
        if not value or value == "your_bot_token_here":
            raise ValueError(
                "BOT_TOKEN is missing or still set to the placeholder value"
            )
        return value

    @field_validator("owner_id", mode="before")
    @classmethod
    def parse_owner_id(cls, value: object) -> int:
        if value in (None, ""):
            return 0
        return int(value)

    @field_validator("log_level")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in logging.getLevelNamesMapping():
            valid = ", ".join(sorted(logging.getLevelNamesMapping()))
            raise ValueError(f"LOG_LEVEL must be one of: {valid}")
        return normalized

    @field_validator("ollama_timeout")
    @classmethod
    def validate_ollama_timeout(cls, value: float) -> float:
        if value <= 0:
            raise ValueError("OLLAMA_TIMEOUT must be greater than 0")
        return value

    @field_validator("ollama_max_tokens")
    @classmethod
    def validate_ollama_max_tokens(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("OLLAMA_MAX_TOKENS must be greater than 0")
        return value

    @field_validator("max_video_duration_seconds")
    @classmethod
    def validate_max_video_duration(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("MAX_VIDEO_DURATION_SECONDS must be greater than 0")
        return value

    @field_validator("max_video_frames")
    @classmethod
    def validate_max_video_frames(cls, value: int) -> int:
        if not 1 <= value <= 10:
            raise ValueError("MAX_VIDEO_FRAMES must be between 1 and 10")
        return value

    @field_validator("short_term_memory_size")
    @classmethod
    def validate_short_term_memory_size(cls, value: int) -> int:
        if not 5 <= value <= 100:
            raise ValueError("SHORT_TERM_MEMORY_SIZE must be between 5 and 100")
        return value

    @field_validator("reply_cooldown_seconds")
    @classmethod
    def validate_reply_cooldown(cls, value: float) -> float:
        if value < 0:
            raise ValueError("REPLY_COOLDOWN_SECONDS must be >= 0")
        return value

    @field_validator("random_reply_probability")
    @classmethod
    def validate_random_reply_probability(cls, value: float) -> float:
        if not 0.0 <= value <= 1.0:
            raise ValueError("RANDOM_REPLY_PROBABILITY must be between 0.0 and 1.0")
        return value

    @field_validator("active_chat_window_seconds")
    @classmethod
    def validate_active_chat_window(cls, value: int) -> int:
        if value <= 0:
            raise ValueError("ACTIVE_CHAT_WINDOW_SECONDS must be greater than 0")
        return value

    @field_validator("active_chat_min_messages")
    @classmethod
    def validate_active_chat_min_messages(cls, value: int) -> int:
        if value < 0:
            raise ValueError("ACTIVE_CHAT_MIN_MESSAGES must be >= 0")
        return value

    @field_validator("bot_language")
    @classmethod
    def validate_bot_language(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"auto", "ru", "en"}:
            raise ValueError("BOT_LANGUAGE must be one of: auto, ru, en")
        return normalized

    @field_validator("debug_triggers", mode="before")
    @classmethod
    def parse_debug_triggers(cls, value: object) -> bool:
        if isinstance(value, bool):
            return value
        if value in (None, ""):
            return False
        return str(value).strip().lower() in {"1", "true", "yes", "on"}

    @field_validator("database_path", mode="before")
    @classmethod
    def resolve_database_path(cls, value: object) -> Path:
        path = Path(value) if not isinstance(value, Path) else value
        if not path.is_absolute():
            path = BASE_DIR / path
        return path

    def ensure_data_dir(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    def log_summary(self) -> dict[str, object]:
        return {
            "owner_id": self.owner_id,
            "bot_name": self.bot_name,
            "bot_language": self.bot_language,
            "database_path": str(self.database_path),
            "ollama_base_url": self.ollama_base_url,
            "ollama_model": self.ollama_model,
            "ollama_vision_model": self.ollama_vision_model,
            "ollama_timeout": self.ollama_timeout,
            "ollama_max_tokens": self.ollama_max_tokens,
            "max_video_duration_seconds": self.max_video_duration_seconds,
            "max_video_frames": self.max_video_frames,
            "log_level": self.log_level,
            "short_term_memory_size": self.short_term_memory_size,
            "reply_cooldown_seconds": self.reply_cooldown_seconds,
            "random_reply_probability": self.random_reply_probability,
            "debug_triggers": self.debug_triggers,
            "active_chat_window_seconds": self.active_chat_window_seconds,
            "active_chat_min_messages": self.active_chat_min_messages,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
