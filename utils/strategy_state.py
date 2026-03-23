import json
import os
from typing import Dict

STRATEGY_STATE_FILE = os.path.join("config", "strategy_state.json")


def load_strategy_state() -> Dict[str, bool]:
    if not os.path.exists(STRATEGY_STATE_FILE):
        return {}
    try:
        with open(STRATEGY_STATE_FILE, "r", encoding="utf-8") as f:
            payload = json.load(f)
        return {str(key): bool(value) for key, value in payload.items()}
    except Exception:
        return {}


def save_strategy_state(states: Dict[str, bool]) -> None:
    os.makedirs(os.path.dirname(STRATEGY_STATE_FILE), exist_ok=True)
    with open(STRATEGY_STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(states, f, indent=2)

