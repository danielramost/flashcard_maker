"""Refresh the SQLite mirror from Anki, for the managed decks only."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from .anki_client import AnkiClient, deck_query
from .normalize import normalize
from .store import Store


@dataclass(frozen=True)
class DeckSyncResult:
    deck: str
    upserted: int
    removed: int
    missing: bool = False  # deck does not exist in Anki


def sync_decks(client: AnkiClient, store: Store, decks: Sequence[str]) -> list[DeckSyncResult]:
    existing = set(client.deck_names())
    now = datetime.now(UTC).isoformat(timespec="seconds")
    results: list[DeckSyncResult] = []
    for deck in decks:
        if deck not in existing:
            # A managed deck that doesn't exist yet is normal (e.g. Zahlen before the pilot).
            # Treat it as empty so stale rows are cleared.
            _, removed = store.replace_deck(deck, [], normalize, now)
            results.append(DeckSyncResult(deck, 0, removed, missing=True))
            continue
        ids = client.find_notes(deck_query(deck))
        notes = client.notes_info(ids)
        upserted, removed = store.replace_deck(deck, notes, normalize, now)
        results.append(DeckSyncResult(deck, upserted, removed))
    store.set_meta("last_sync", now)
    return results
