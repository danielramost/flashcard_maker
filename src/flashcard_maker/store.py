"""SQLite mirror of the Anki notes we manage. Anki is the source of truth; this is rebuildable."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable
from contextlib import closing
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1

SCHEMA = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);

CREATE TABLE IF NOT EXISTS notes (
    note_id   INTEGER PRIMARY KEY,
    model     TEXT NOT NULL,
    tags      TEXT NOT NULL,          -- JSON array
    mod       INTEGER NOT NULL,       -- Anki modification time (epoch seconds)
    synced_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS note_decks (
    note_id INTEGER NOT NULL REFERENCES notes(note_id) ON DELETE CASCADE,
    deck    TEXT NOT NULL,            -- the managed deck this note was found in
    PRIMARY KEY (note_id, deck)
);

CREATE TABLE IF NOT EXISTS note_fields (
    note_id INTEGER NOT NULL REFERENCES notes(note_id) ON DELETE CASCADE,
    name    TEXT NOT NULL,
    value   TEXT NOT NULL,            -- raw field content
    norm    TEXT NOT NULL,            -- normalized text (see normalize.py)
    PRIMARY KEY (note_id, name)
);
CREATE INDEX IF NOT EXISTS idx_note_fields_norm ON note_fields(name, norm);
CREATE INDEX IF NOT EXISTS idx_note_decks_deck ON note_decks(deck);
"""


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        if str(path) != ":memory:":
            self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self.conn.executescript(SCHEMA)
        self.conn.execute(
            "INSERT OR IGNORE INTO meta(key, value) VALUES ('schema_version', ?)",
            (str(SCHEMA_VERSION),),
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()

    # --- sync ---------------------------------------------------------

    def replace_deck(
        self,
        deck: str,
        notes: Iterable[dict[str, Any]],
        normalize,
        synced_at: str,
    ) -> tuple[int, int]:
        """Make the mirror of `deck` match `notes` (AnkiConnect notesInfo dicts).

        Returns (upserted, removed). Notes that left the deck are unlinked from it, and
        deleted entirely once no managed deck contains them.
        """
        notes = list(notes)
        seen = {n["noteId"] for n in notes}
        with self.conn:
            for n in notes:
                self.conn.execute(
                    "INSERT INTO notes(note_id, model, tags, mod, synced_at) VALUES (?,?,?,?,?) "
                    "ON CONFLICT(note_id) DO UPDATE SET model=excluded.model, tags=excluded.tags, "
                    "mod=excluded.mod, synced_at=excluded.synced_at",
                    (n["noteId"], n["modelName"], json.dumps(n["tags"]), n["mod"], synced_at),
                )
                self.conn.execute(
                    "INSERT OR IGNORE INTO note_decks(note_id, deck) VALUES (?,?)",
                    (n["noteId"], deck),
                )
                self.conn.execute("DELETE FROM note_fields WHERE note_id = ?", (n["noteId"],))
                self.conn.executemany(
                    "INSERT INTO note_fields(note_id, name, value, norm) VALUES (?,?,?,?)",
                    [
                        (n["noteId"], name, f["value"], normalize(f["value"]))
                        for name, f in n["fields"].items()
                    ],
                )
            stale = [
                r["note_id"]
                for r in self.conn.execute("SELECT note_id FROM note_decks WHERE deck = ?", (deck,))
                if r["note_id"] not in seen
            ]
            self.conn.executemany(
                "DELETE FROM note_decks WHERE note_id = ? AND deck = ?", [(i, deck) for i in stale]
            )
            self.conn.execute(
                "DELETE FROM notes WHERE note_id NOT IN (SELECT note_id FROM note_decks)"
            )
        return len(notes), len(stale)

    def set_meta(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO meta(key, value) VALUES (?,?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    # --- queries ------------------------------------------------------

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else None

    def deck_counts(self) -> dict[str, int]:
        rows = self.conn.execute(
            "SELECT deck, COUNT(*) AS n FROM note_decks GROUP BY deck ORDER BY deck"
        )
        return {r["deck"]: r["n"] for r in rows}

    def find_by_normalized(self, field: str, norm: str) -> list[int]:
        """Note ids whose `field` normalizes to `norm` (exact-duplicate pre-filter)."""
        with closing(
            self.conn.execute(
                "SELECT note_id FROM note_fields WHERE name = ? AND norm = ?", (field, norm)
            )
        ) as cur:
            return [r["note_id"] for r in cur]
