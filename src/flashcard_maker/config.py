"""Runtime configuration read from environment variables.

No value has a default: a missing or invalid variable is a configuration
error, reported all at once so it can be fixed in a single pass. Variables are
normally provided through the project's `.env` file (see `.env.example`).
"""

from collections.abc import Mapping
from typing import Self

import dataclasses
import os
import pathlib

import dotenv

ANKICONNECT_URL = "ANKICONNECT_URL"
ANKICONNECT_TIMEOUT_SECONDS = "ANKICONNECT_TIMEOUT_SECONDS"
DB_PATH = "DB_PATH"
MANAGED_DECKS = "MANAGED_DECKS"


class ConfigError(Exception):
    """The configuration is incomplete or invalid."""


@dataclasses.dataclass(frozen=True)
class Config:
    """A complete, validated configuration.

    Attributes:
      ankiconnect_url: URL of the AnkiConnect HTTP endpoint.
      ankiconnect_timeout_seconds: Per-request timeout for AnkiConnect.
      db_path: Path of the local SQLite database.
      managed_decks: Names of the Anki decks this tool owns and mirrors.
    """

    ankiconnect_url: str
    ankiconnect_timeout_seconds: float
    db_path: pathlib.Path
    managed_decks: tuple[str, ...]

    @classmethod
    def from_mapping(cls, environ: Mapping[str, str]) -> Self:
        """Builds a Config from a mapping such as `os.environ`.

        Args:
          environ: Variable names mapped to their values.

        Returns:
          The validated configuration.

        Raises:
          ConfigError: If any variable is missing, empty or invalid. The message
            lists every problem found.
        """
        problems: list[str] = []

        def get(name: str) -> str | None:
            value = environ.get(name, "").strip()
            if not value:
                problems.append(f"{name} is not set")
                return None
            return value

        url = get(ANKICONNECT_URL)
        timeout_raw = get(ANKICONNECT_TIMEOUT_SECONDS)
        db_path = get(DB_PATH)
        decks_raw = get(MANAGED_DECKS)

        timeout = None
        if timeout_raw is not None:
            try:
                timeout = float(timeout_raw)
                if timeout <= 0:
                    raise ValueError
            except ValueError:
                problems.append(
                    f"{ANKICONNECT_TIMEOUT_SECONDS} must be a positive number, "
                    f"got {timeout_raw!r}"
                )

        decks: tuple[str, ...] = ()
        if decks_raw is not None:
            decks = tuple(d.strip() for d in decks_raw.split(",") if d.strip())
            if not decks:
                problems.append(f"{MANAGED_DECKS} contains no deck names")

        if problems:
            raise ConfigError("; ".join(problems))
        assert url is not None and db_path is not None and timeout is not None
        return cls(
            ankiconnect_url=url,
            ankiconnect_timeout_seconds=timeout,
            db_path=pathlib.Path(db_path),
            managed_decks=decks,
        )

    @classmethod
    def load(cls) -> Self:
        """Loads `.env` (if present) into the environment, then validates it.

        Returns:
          The validated configuration.

        Raises:
          ConfigError: See `from_mapping`.
        """
        dotenv.load_dotenv()
        return cls.from_mapping(os.environ)
