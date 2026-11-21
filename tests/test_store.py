from conftest import make_note

from flashcard_maker.normalize import normalize


def test_replace_deck_inserts_and_finds(store):
    notes = [make_note(1, "Einundzwanzig", "21"), make_note(2, "dreißig", "30")]
    assert store.replace_deck("Zahlen", notes, normalize, "t0") == (2, 0)
    assert store.find_by_normalized("German", "einundzwanzig") == [1]
    assert store.find_by_normalized("German", "dreissig") == [2]
    assert store.deck_counts() == {"Zahlen": 2}


def test_resync_updates_changed_fields(store):
    store.replace_deck("Zahlen", [make_note(1, "ainz", "1")], normalize, "t0")
    store.replace_deck("Zahlen", [make_note(1, "eins", "1", mod=2)], normalize, "t1")
    assert store.find_by_normalized("German", "ainz") == []
    assert store.find_by_normalized("German", "eins") == [1]


def test_notes_removed_from_anki_are_dropped(store):
    store.replace_deck("Zahlen", [make_note(1, "eins"), make_note(2, "zwei")], normalize, "t0")
    assert store.replace_deck("Zahlen", [make_note(1, "eins")], normalize, "t1") == (1, 1)
    assert store.find_by_normalized("German", "zwei") == []
    assert store.conn.execute("SELECT COUNT(*) FROM notes").fetchone()[0] == 1


def test_note_in_two_decks_survives_removal_from_one(store):
    store.replace_deck("A", [make_note(1, "eins")], normalize, "t0")
    store.replace_deck("B", [make_note(1, "eins")], normalize, "t0")
    store.replace_deck("A", [], normalize, "t1")
    assert store.deck_counts() == {"B": 1}
    assert store.find_by_normalized("German", "eins") == [1]


def test_meta_roundtrip(store):
    assert store.get_meta("last_sync") is None
    store.set_meta("last_sync", "x")
    store.set_meta("last_sync", "y")
    assert store.get_meta("last_sync") == "y"
