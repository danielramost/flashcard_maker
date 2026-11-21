"""SQLite schema definition, expressed as an ordered list of migrations.

Migration `i` (1-based) upgrades a database from version `i - 1` to version
`i`. Once a release ships a migration it must never be edited: to change the
schema, append a new migration containing only the statements needed to get
from the previous version to the new one. The current version is stored in
SQLite's built-in `PRAGMA user_version`, which is updated in the same
transaction as the migration itself.
"""

# Each migration is a tuple of SQL statements.
MIGRATIONS: tuple[tuple[str, ...], ...] = (
    # Version 1: initial schema.
    (
        """
        CREATE TABLE meta (
            key   TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE notes (
            note_id   INTEGER PRIMARY KEY,
            model     TEXT NOT NULL,
            tags      TEXT NOT NULL,      -- JSON array
            mod       INTEGER NOT NULL,   -- Anki modification time (epoch s)
            synced_at TEXT NOT NULL
        )
        """,
        """
        CREATE TABLE note_decks (
            note_id   INTEGER NOT NULL
                      REFERENCES notes(note_id) ON DELETE CASCADE,
            deck      TEXT NOT NULL,      -- managed deck holding the note
            last_seen TEXT NOT NULL,      -- id of the sync run that saw it
            PRIMARY KEY (note_id, deck)
        )
        """,
        "CREATE INDEX idx_note_decks_deck ON note_decks(deck)",
        """
        CREATE TABLE note_fields (
            note_id INTEGER NOT NULL
                    REFERENCES notes(note_id) ON DELETE CASCADE,
            name    TEXT NOT NULL,
            value   TEXT NOT NULL,        -- raw field content
            norm    TEXT NOT NULL,        -- normalized text (normalize.py)
            PRIMARY KEY (note_id, name)
        )
        """,
        "CREATE INDEX idx_note_fields_norm ON note_fields(name, norm)",
    ),
)


def latest_version() -> int:
    """Returns the schema version produced by applying all migrations."""
    return len(MIGRATIONS)
