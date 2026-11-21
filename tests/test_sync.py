import factories

from flashcard_maker import sync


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

    def iter_notes_info(self, ids):
        by_id = {n["noteId"]: n for ns in self.decks.values() for n in ns}
        return (by_id[i] for i in ids)


def test_sync_only_touches_requested_decks(store):
    client = FakeClient(
        {
            "Zahlen": [factories.make_note(1, "eins")],
            "German Active Recall": [factories.make_note(2, "alt")],
        }
    )
    results = sync.sync_decks(client, store, ["Zahlen"])
    assert [(r.deck, r.upserted, r.missing) for r in results] == [
        ("Zahlen", 1, False)
    ]
    assert store.deck_counts() == {"Zahlen": 1}
    assert client.queries == ['"deck:Zahlen"']
    assert store.get_meta("last_sync")


def test_missing_deck_is_treated_as_empty(store):
    client = FakeClient({"Zahlen": [factories.make_note(1, "eins")]})
    sync.sync_decks(client, store, ["Zahlen"])
    client.decks.pop("Zahlen")
    (result,) = sync.sync_decks(client, store, ["Zahlen"])
    assert result.missing and result.removed == 1
    assert store.deck_counts() == {}


def test_sync_is_idempotent(store):
    client = FakeClient(
        {
            "Zahlen": [
                factories.make_note(1, "eins"),
                factories.make_note(2, "zwei"),
            ]
        }
    )
    sync.sync_decks(client, store, ["Zahlen"])
    (result,) = sync.sync_decks(client, store, ["Zahlen"])
    assert (result.upserted, result.removed) == (2, 0)
    count = store._conn.execute("SELECT COUNT(*) FROM note_fields").fetchone()
    assert count[0] == 4
