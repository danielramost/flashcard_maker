import sqlite3
import tracemalloc

import factories
import pytest

from flashcard_maker import normalize
from flashcard_maker import schema
from flashcard_maker import store as store_lib


def replace(store, deck, notes, stamp="t"):
    return store.replace_deck(deck, notes, normalize.normalize, stamp)


def test_replace_deck_inserts_and_finds(store):
    notes = [
        factories.make_note(1, "Einundzwanzig", "21"),
        factories.make_note(2, "dreißig", "30"),
    ]
    assert replace(store, "Zahlen", notes) == (2, 0)
    assert store.find_by_normalized("German", "einundzwanzig") == [1]
    assert store.find_by_normalized("German", "dreissig") == [2]
    assert store.deck_counts() == {"Zahlen": 2}


def test_resync_updates_changed_fields(store):
    replace(store, "Zahlen", [factories.make_note(1, "ainz", "1")])
    replace(store, "Zahlen", [factories.make_note(1, "eins", "1", mod=2)])
    assert store.find_by_normalized("German", "ainz") == []
    assert store.find_by_normalized("German", "eins") == [1]


def test_resync_in_same_second_still_detects_removals(store):
    # Staleness must not depend on timestamp resolution.
    notes = [factories.make_note(1, "eins"), factories.make_note(2, "zwei")]
    replace(store, "Zahlen", notes, stamp="same")
    assert replace(store, "Zahlen", notes[:1], stamp="same") == (1, 1)
    assert store.find_by_normalized("German", "zwei") == []


def test_removed_notes_are_dropped_with_their_fields(store):
    replace(
        store,
        "Zahlen",
        [factories.make_note(1, "eins"), factories.make_note(2, "zwei")],
    )
    replace(store, "Zahlen", [factories.make_note(1, "eins")])
    assert store.find_by_normalized("German", "zwei") == []
    assert store._conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 1
    assert (
        store._conn.execute("SELECT COUNT(*) FROM note_fields").fetchone()[0]
        == 2
    )


def test_note_in_two_decks_survives_removal_from_one(store):
    replace(store, "A", [factories.make_note(1, "eins")])
    replace(store, "B", [factories.make_note(1, "eins")])
    replace(store, "A", [])
    assert store.deck_counts() == {"B": 1}
    assert store.find_by_normalized("German", "eins") == [1]


def test_failure_mid_stream_rolls_back_everything(store):
    replace(store, "Zahlen", [factories.make_note(1, "eins")])

    def exploding():
        yield factories.make_note(2, "zwei")
        raise RuntimeError("connection lost")

    with pytest.raises(RuntimeError):
        replace(store, "Zahlen", exploding())
    # Mirror is exactly as before: note 1 kept, note 2 never committed.
    assert store.find_by_normalized("German", "eins") == [1]
    assert store.find_by_normalized("German", "zwei") == []
    assert store.deck_counts() == {"Zahlen": 1}


def test_meta_roundtrip(store):
    assert store.get_meta("last_sync") is None
    store.set_meta("last_sync", "x")
    store.set_meta("last_sync", "y")
    assert store.get_meta("last_sync") == "y"


def peak_bytes(count):
    store = store_lib.Store(":memory:")
    store.migrate()
    notes = (factories.make_note(i, f"Nummer {i} " * 20) for i in range(count))
    tracemalloc.start()
    try:
        replace(store, "D", notes)
        return tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
        store.close()


def test_replace_deck_memory_does_not_grow_with_deck_size():
    small, large = peak_bytes(1_000), peak_bytes(10_000)
    assert large < small * 2, (small, large)


# --- schema versioning ------------------------------------------------------


def test_fresh_database_is_version_zero_with_no_tables():
    db = store_lib.Store(":memory:")
    assert db.schema_version() == 0
    tables = db._conn.execute("SELECT name FROM sqlite_master").fetchall()
    assert tables == []
    with pytest.raises(store_lib.SchemaVersionError, match="migrate"):
        db.ensure_schema_current()


def test_migrate_creates_schema_then_is_a_noop(store):
    assert store.schema_version() == schema.latest_version()
    store.ensure_schema_current()
    assert store.migrate() == (schema.latest_version(),) * 2


def test_opening_store_does_not_touch_an_existing_schema(tmp_path):
    path = tmp_path / "db.sqlite"
    db = store_lib.Store(path)
    db.migrate()
    replace(db, "Zahlen", [factories.make_note(1, "eins")])
    db.close()
    db = store_lib.Store(path)
    assert db.find_by_normalized("German", "eins") == [1]
    db.close()


def test_incremental_migration_preserves_data(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    db = store_lib.Store(path)
    db.migrate()
    replace(db, "Zahlen", [factories.make_note(1, "eins")])
    db.close()

    v2 = ("ALTER TABLE notes ADD COLUMN flag INTEGER NOT NULL DEFAULT 0",)
    monkeypatch.setattr(schema, "MIGRATIONS", schema.MIGRATIONS + (v2,))
    db = store_lib.Store(path)
    with pytest.raises(store_lib.SchemaVersionError, match="migrate"):
        db.ensure_schema_current()
    assert db.migrate() == (1, 2)
    db.ensure_schema_current()
    assert db.find_by_normalized("German", "eins") == [1]
    row = db._conn.execute("SELECT flag FROM notes").fetchone()
    assert row["flag"] == 0
    db.close()


def test_failed_migration_rolls_back_and_keeps_old_version(monkeypatch):
    db = store_lib.Store(":memory:")
    db.migrate()
    bad = ("CREATE TABLE t (x)", "THIS IS NOT SQL")
    monkeypatch.setattr(schema, "MIGRATIONS", schema.MIGRATIONS + (bad,))
    with pytest.raises(sqlite3.OperationalError):
        db.migrate()
    assert db.schema_version() == 1
    names = {
        r["name"] for r in db._conn.execute("SELECT name FROM sqlite_master")
    }
    assert "t" not in names


def test_database_newer_than_code_is_rejected(tmp_path, monkeypatch):
    path = tmp_path / "db.sqlite"
    db = store_lib.Store(path)
    db.migrate()
    db.close()
    monkeypatch.setattr(schema, "MIGRATIONS", ())
    db = store_lib.Store(path)
    with pytest.raises(store_lib.SchemaVersionError, match="Update the tool"):
        db.ensure_schema_current()
    with pytest.raises(store_lib.SchemaVersionError, match="Update the tool"):
        db.migrate()
