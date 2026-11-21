"""Runtime configuration, read from environment variables (and a project `.env`)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Config:
    ankiconnect_url: str
    db_path: Path
    managed_decks: tuple[str, ...]


def load_config() -> Config:
    """Load config. `MANAGED_DECKS` is a comma-separated list of decks the tool owns."""
    load_dotenv()
    decks = tuple(
        d.strip() for d in os.environ.get("MANAGED_DECKS", "Zahlen").split(",") if d.strip()
    )
    return Config(
        ankiconnect_url=os.environ.get("ANKICONNECT_URL", "http://localhost:8765"),
        db_path=Path(os.environ.get("DB_PATH", "data/flashcards.sqlite")),
        managed_decks=decks,
    )
