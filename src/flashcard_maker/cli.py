"""Command line interface: `flashcard-maker sync | status`."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence

from .anki_client import AnkiClient, AnkiConnectError
from .config import load_config
from .store import Store
from .sync import sync_decks


def _cmd_sync(args: argparse.Namespace) -> int:
    cfg = load_config()
    decks = tuple(args.deck) or cfg.managed_decks
    store = Store(cfg.db_path)
    try:
        results = sync_decks(AnkiClient(cfg.ankiconnect_url), store, decks)
    finally:
        store.close()
    for r in results:
        note = " (deck not found in Anki; treated as empty)" if r.missing else ""
        print(f"{r.deck}: {r.upserted} notes synced, {r.removed} removed{note}")
    return 0


def _cmd_status(_: argparse.Namespace) -> int:
    cfg = load_config()
    store = Store(cfg.db_path)
    try:
        print(f"Database:      {cfg.db_path}")
        print(f"Managed decks: {', '.join(cfg.managed_decks)}")
        print(f"Last sync:     {store.get_meta('last_sync') or 'never'}")
        counts = store.deck_counts()
        for deck in cfg.managed_decks:
            print(f"  {deck}: {counts.get(deck, 0)} notes")
    finally:
        store.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="flashcard-maker", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    p_sync = sub.add_parser("sync", help="Refresh the local mirror from Anki")
    p_sync.add_argument("--deck", action="append", default=[], help="Deck to sync (repeatable)")
    p_sync.set_defaults(func=_cmd_sync)
    p_status = sub.add_parser("status", help="Show mirror status")
    p_status.set_defaults(func=_cmd_status)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except AnkiConnectError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
