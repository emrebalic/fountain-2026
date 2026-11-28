"""Ortam ayarları. Bugünün tarihi her zaman buradan (DEMO_TODAY) alınır."""

from __future__ import annotations

import os
import warnings
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
CACHE_DIR = DATA_DIR / "cache"
STATE_DIR = DATA_DIR / "state"

load_dotenv(ROOT / ".env")


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


def demo_today() -> date:
    """Demo tarihi. DEMO_TODAY yoksa uyarı verip sistem tarihine düşer."""
    raw = _env("DEMO_TODAY")
    if raw:
        return date.fromisoformat(raw)
    warnings.warn("DEMO_TODAY tanımlı değil; sistem tarihi kullanılıyor.", stacklevel=2)
    return date.today()


def use_cache() -> bool:
    return _env("USE_CACHE", "0").lower() in {"1", "true", "evet", "yes"}


def llm_provider() -> str:
    return _env("LLM_PROVIDER", "eachlabs").lower()


def eachlabs_api_key() -> str:
    return _env("EACHLABS_API_KEY")


def eachlabs_base_url() -> str:
    return _env("EACHLABS_BASE_URL", "https://api.eachlabs.ai/v1")


def model_extract() -> str:
    return _env("LLM_MODEL_EXTRACT")


def model_text() -> str:
    return _env("LLM_MODEL_TEXT")
