"""SQLite mirror of the Anki notes we manage.

Anki is the source of truth; this database is a rebuildable index. The schema
itself lives in `schema.py`; this module only applies it and reads/writes data.
"""

from collections.abc import Callable
from collections.abc import Iterable
from collections.abc import Iterator
import contextlib
import json
import pathlib
import sqlite3
import uuid

from flashcard_maker import notes as notes_lib
from flashcard_maker import schema


class SchemaVersionError(RuntimeError):
    """The database schema version does not match what this code expects."""


class Store:
    """A connection to the local database.

    Opening a store has no side effects on the schema. Call `migrate` to
    create or upgrade it; `ensure_schema_current` verifies it is up to date.
    """

    def __init__(self, path: pathlib.Path | str) -> None:
        """Opens (creating the file if needed) the database at `path`.

        Args:
            path: Database file path, or `:memory:`.
        """
        if str(path) != ":memory:":
            pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Autocommit mode: transactions are managed explicitly (see
        # `_transaction`), which also makes DDL transactional.
        self._conn = sqlite3.connect(str(path), isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")

    def close(self) -> None:
        """Closes the connection."""
        self._conn.close()

    @contextlib.contextmanager
    def _transaction(self) -> Iterator[None]:
        self._conn.execute("BEGIN")
        try:
            yield
        except BaseException:
            self._conn.execute("ROLLBACK")
            raise
        self._conn.execute("COMMIT")

    # --- schema versioning ---------------------------------------------

    def schema_version(self) -> int:
        """Returns the database's current schema version (0 if empty)."""
        return self._conn.execute("PRAGMA user_version").fetchone()[0]

    def migrate(self) -> tuple[int, int]:
        """Applies pending migrations, each in its own transaction.

        Returns:
            A `(from_version, to_version)` pair; equal if already current.

        Raises:
            SchemaVersionError: If the database is newer than this code.
        """
        start = self.schema_version()
        latest = schema.latest_version()
        if start > latest:
            raise SchemaVersionError(
                f"Database schema is version {start} but this code only "
                f"knows up to {latest}. Update the tool."
            )
        for version in range(start + 1, latest + 1):
            with self._transaction():
                for statement in schema.MIGRATIONS[version - 1]:
                    self._conn.execute(statement)
                # PRAGMA does not accept bound parameters; `version` is an int.
                self._conn.execute(f"PRAGMA user_version = {int(version)}")
        return start, latest

    def ensure_schema_current(self) -> None:
        """Raises unless the schema is exactly the latest version.

        Raises:
            SchemaVersionError: If the database needs migrating, or is newer
                than this code.
        """
        current = self.schema_version()
        latest = schema.latest_version()
        if current < latest:
            raise SchemaVersionError(
                f"Database schema is version {current}, expected {latest}. "
                "Run `flashcard-maker migrate`."
            )
        if current > latest:
            raise SchemaVersionError(
                f"Database schema is version {current} but this code only "
                f"knows up to {latest}. Update the tool."
            )

    # --- sync ----------------------------------------------------------

    def replace_deck(
        self,
        deck: str,
        notes: Iterable[notes_lib.Note],
        normalizer: Callable[[str], str],
        synced_at: str,
    ) -> tuple[int, int]:
        """Makes the mirror of `deck` match `notes`, in constant memory.

        `notes` is consumed one note at a time, so it may be a generator over
        an arbitrarily large deck. Staleness is detected without remembering
        ids: every note seen is stamped with a fresh run id, and afterwards
        any link to `deck` carrying a different id is removed. The whole
        operation is one transaction, so a failure leaves the mirror unchanged.

        Args:
            deck: The managed deck being mirrored.
            notes: Every note in the deck.
            normalizer: Function producing the normalized form of a field.
            synced_at: Timestamp recorded on each upserted note.

        Returns:
            A `(upserted, removed)` pair of counts. `removed` counts notes
            that left `deck`.
        """
        run_id = uuid.uuid4().hex
        upserted = 0
        with self._transaction():
            for note in notes:
                self._upsert_note(deck, note, normalizer, synced_at, run_id)
                upserted += 1
            removed = self._conn.execute(
                "DELETE FROM note_decks WHERE deck = ? AND last_seen <> ?",
                (deck, run_id),
            ).rowcount
            self._conn.execute(
                "DELETE FROM notes "
                "WHERE note_id NOT IN (SELECT note_id FROM note_decks)"
            )
        return upserted, removed

    def _upsert_note(
        self,
        deck: str,
        note: notes_lib.Note,
        normalizer: Callable[[str], str],
        synced_at: str,
        run_id: str,
    ) -> None:
        note_id = note.note_id
        self._conn.execute(
            "INSERT INTO notes(note_id, model, tags, mod, synced_at) "
            "VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(note_id) DO UPDATE SET model = excluded.model, "
            "tags = excluded.tags, mod = excluded.mod, "
            "synced_at = excluded.synced_at",
            (
                note_id,
                note.model,
                json.dumps(list(note.tags)),
                note.modified_epoch,
                synced_at,
            ),
        )
        self._conn.execute(
            "INSERT INTO note_decks(note_id, deck, last_seen) "
            "VALUES (?, ?, ?) "
            "ON CONFLICT(note_id, deck) DO UPDATE SET "
            "last_seen = excluded.last_seen",
            (note_id, deck, run_id),
        )
        self._conn.execute(
            "DELETE FROM note_fields WHERE note_id = ?", (note_id,)
        )
        self._conn.executemany(
            "INSERT INTO note_fields(note_id, name, value, norm) "
            "VALUES (?, ?, ?, ?)",
            [
                (note_id, name, value, normalizer(value))
                for name, value in note.fields.items()
            ],
        )

    def set_meta(self, key: str, value: str) -> None:
        """Stores a key/value pair in the `meta` table."""
        with self._transaction():
            self._conn.execute(
                "INSERT INTO meta(key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )

    # --- queries -------------------------------------------------------

    def get_meta(self, key: str) -> str | None:
        """Returns a `meta` value, or None if unset."""
        row = self._conn.execute(
            "SELECT value FROM meta WHERE key = ?", (key,)
        ).fetchone()
        return row["value"] if row else None

    def deck_counts(self) -> dict[str, int]:
        """Returns the number of mirrored notes per deck."""
        rows = self._conn.execute(
            "SELECT deck, COUNT(*) AS n FROM note_decks "
            "GROUP BY deck ORDER BY deck"
        )
        return {row["deck"]: row["n"] for row in rows}

    def normalized_values(self, deck: str, field: str) -> set[str]:
        """Returns the normalized `field` values of every note in `deck`."""
        rows = self._conn.execute(
            "SELECT f.norm FROM note_fields f "
            "JOIN note_decks d ON d.note_id = f.note_id "
            "WHERE d.deck = ? AND f.name = ?",
            (deck, field),
        )
        return {row["norm"] for row in rows}

    def find_by_normalized(self, field: str, norm: str) -> list[int]:
        """Returns ids of notes whose `field` normalizes to `norm`.

        This is the exact-duplicate pre-filter.
        """
        rows = self._conn.execute(
            "SELECT note_id FROM note_fields WHERE name = ? AND norm = ?",
            (field, norm),
        ).fetchall()
        return [row["note_id"] for row in rows]
