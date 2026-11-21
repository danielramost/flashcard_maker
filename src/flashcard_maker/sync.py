"""Refresh the SQLite mirror from Anki, for the managed decks only."""

from collections.abc import Sequence
import dataclasses
import datetime

from flashcard_maker import anki_client
from flashcard_maker import normalize
from flashcard_maker import store


@dataclasses.dataclass(frozen=True)
class DeckSyncResult:
    """Outcome of syncing one deck.

    Attributes:
        deck: The deck name.
        upserted: Notes written to the mirror.
        removed: Notes that left the deck since the previous sync.
        missing: True if the deck does not exist in Anki.
    """

    deck: str
    upserted: int
    removed: int
    missing: bool = False


def sync_decks(
    client: anki_client.AnkiClient,
    db: store.Store,
    decks: Sequence[str],
) -> list[DeckSyncResult]:
    """Mirrors each deck from Anki into the database.

    Notes are streamed from AnkiConnect batch by batch straight into SQLite, so
    memory use does not grow with deck size (only the list of note ids, a few
    bytes each, is held).

    Args:
        client: AnkiConnect client.
        db: Database with an up-to-date schema.
        decks: Names of the decks to sync.

    Returns:
        One result per deck, in order.
    """
    existing = set(client.deck_names())
    now = datetime.datetime.now(datetime.UTC).isoformat(timespec="seconds")
    results: list[DeckSyncResult] = []
    for deck in decks:
        if deck not in existing:
            # A managed deck that does not exist yet is normal (e.g. Zahlen
            # before the pilot). Treat it as empty so stale rows are cleared.
            _, removed = db.replace_deck(deck, (), normalize.normalize, now)
            results.append(DeckSyncResult(deck, 0, removed, missing=True))
            continue
        note_ids = client.find_notes(anki_client.deck_query(deck))
        notes = client.iter_notes_info(note_ids)
        upserted, removed = db.replace_deck(
            deck, notes, normalize.normalize, now
        )
        results.append(DeckSyncResult(deck, upserted, removed))
    db.set_meta("last_sync", now)
    return results
