"""Application configuration loaded from environment variables via python-dotenv."""

from dataclasses import dataclass
import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(dotenv_path=BASE_DIR / ".env")


def _parse_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return int(raw)
    except ValueError:
        return default


def _parse_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    try:
        return float(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    """Runtime settings for the JD Analyzer application."""

    groq_api_key: str
    groq_model: str
    groq_temperature: float
    groq_max_tokens: int
    groq_timeout_seconds: float
    app_host: str
    app_port: int
    max_history_items: int
    min_jd_length: int
    max_jd_length: int

    @property
    def is_api_key_configured(self) -> bool:
        key = self.groq_api_key.strip()
        if not key:
            return False
        placeholder_values = {
            "your_groq_api_key_here",
            "replace_with_your_groq_api_key",
            "changeme",
        }
        return key.lower() not in placeholder_values


def get_settings() -> Settings:
    """Read current configuration from environment variables."""
    load_dotenv(dotenv_path=BASE_DIR / ".env", override=False)
    return Settings(
        groq_api_key=os.getenv("GROQ_API_KEY", "").strip(),
        groq_model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile").strip()
        or "llama-3.3-70b-versatile",
        groq_temperature=_parse_float("GROQ_TEMPERATURE", 0.2),
        groq_max_tokens=_parse_int("GROQ_MAX_TOKENS", 2048),
        groq_timeout_seconds=_parse_float("GROQ_TIMEOUT_SECONDS", 30.0),
        app_host=os.getenv("APP_HOST", "127.0.0.1").strip() or "127.0.0.1",
        app_port=_parse_int("APP_PORT", 8000),
        max_history_items=max(1, _parse_int("MAX_HISTORY_ITEMS", 20)),
        min_jd_length=max(20, _parse_int("MIN_JD_LENGTH", 50)),
        max_jd_length=max(500, _parse_int("MAX_JD_LENGTH", 25000)),
    )
