"""Load local .env early so Alpaca / runtime config is available process-wide."""

from __future__ import annotations

from pathlib import Path


def load_env(override: bool = False) -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    root = Path(__file__).resolve().parents[1]
    env_path = root / ".env"
    if env_path.exists():
        load_dotenv(env_path, override=override)
    else:
        load_dotenv(override=override)
