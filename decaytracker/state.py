"""JSON-backed persistence for per-account decay tracking state."""

import json
import re
from pathlib import Path

STATE_DIR = Path(__file__).resolve().parent.parent / ".state"


def _slug(game_name: str, tag_line: str) -> str:
    raw = f"{game_name}_{tag_line}".lower()
    return re.sub(r"[^a-z0-9_-]+", "-", raw)


def state_path(game_name: str, tag_line: str) -> Path:
    return STATE_DIR / f"{_slug(game_name, tag_line)}.json"


def load_state(game_name: str, tag_line: str) -> dict:
    path = state_path(game_name, tag_line)
    if not path.exists():
        return {"puuid": None, "queues": {}}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_state(game_name: str, tag_line: str, state: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = state_path(game_name, tag_line)
    with path.open("w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)
