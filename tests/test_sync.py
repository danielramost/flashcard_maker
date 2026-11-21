from conftest import make_note

from flashcard_maker.sync import sync_decks


class FakeClient:
    def __init__(self, decks):
        self.decks = decks  # deck name -> list of notesInfo dicts
        self.queries = []

    def deck_names(self):
        return list(self.decks)

    def find_notes(self, query):
        self.queries.append(query)
        deck = query.removeprefix('"deck:').removesuffix('"')
        return [n["noteId"] for n in self.decks[deck]]

    def notes_info(self, ids):
        by_id = {n["noteId"]: n for notes in self.decks.values() for n in notes}
        return [by_id[i] for i in ids]


def test_sync_only_touches_requested_decks(store):
    client = FakeClient(
        {"Zahlen": [make_note(1, "eins")], "German Active Recall": [make_note(2, "alt")]}
    )
    results = sync_decks(client, store, ["Zahlen"])
    assert [(r.deck, r.upserted, r.missing) for r in results] == [("Zahlen", 1, False)]
    assert store.deck_counts() == {"Zahlen": 1}
    assert client.queries == ['"deck:Zahlen"']
    assert store.get_meta("last_sync")


def test_missing_deck_is_treated_as_empty(store):
    client = FakeClient({"Zahlen": [make_note(1, "eins")]})
    sync_decks(client, store, ["Zahlen"])
    client.decks.pop("Zahlen")
    (result,) = sync_decks(client, store, ["Zahlen"])
    assert result.missing and result.removed == 1
    assert store.deck_counts() == {}


def test_sync_is_idempotent(store):
    client = FakeClient({"Zahlen": [make_note(1, "eins"), make_note(2, "zwei")]})
    sync_decks(client, store, ["Zahlen"])
    (result,) = sync_decks(client, store, ["Zahlen"])
    assert (result.upserted, result.removed) == (2, 0)
    assert store.conn.execute("SELECT COUNT(*) FROM note_fields").fetchone()[0] == 4
