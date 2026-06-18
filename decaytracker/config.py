"""Minimal .env/config.json loading.

Avoids adding python-dotenv as a dependency for one job: read KEY=VALUE
lines from a .env file (if present) into os.environ without overwriting
variables the user already set in their shell.
"""

import json
import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
CONFIG_PATH = Path(__file__).resolve().parent.parent / "config.json"


def load_dotenv(path: Path = ENV_PATH) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        os.environ.setdefault(key, value)


def get_api_key() -> str:
    load_dotenv()
    api_key = os.environ.get("RIOT_API_KEY")
    if not api_key:
        raise SystemExit(
            "RIOT_API_KEY is not set. Put it in a .env file (see .env.example) "
            "or export it in your shell."
        )
    return api_key


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Load player/region defaults from config.json, if present."""
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)
