"""Command line interface for the flashcard maker."""

import argparse
from collections.abc import Sequence
import sys

from flashcard_maker import anki_client
from flashcard_maker import config
from flashcard_maker import schema
from flashcard_maker import store
from flashcard_maker import sync
from flashcard_maker import zahlen


def _open_current_store(cfg: config.Config) -> store.Store:
    db = store.Store(cfg.db_path)
    try:
        db.ensure_schema_current()
    except store.SchemaVersionError:
        db.close()
        raise
    return db


def _cmd_migrate(args: argparse.Namespace) -> int:
    del args  # Unused.
    cfg = config.Config.load()
    db = store.Store(cfg.db_path)
    try:
        start, end = db.migrate()
    finally:
        db.close()
    if start == end:
        print(f"Schema already at version {end}.")
    else:
        print(f"Migrated schema from version {start} to {end}.")
    return 0


def _cmd_sync(args: argparse.Namespace) -> int:
    cfg = config.Config.load()
    decks = tuple(args.deck) or cfg.managed_decks
    db = _open_current_store(cfg)
    try:
        with anki_client.AnkiClient(
            cfg.ankiconnect_url, cfg.ankiconnect_timeout_seconds
        ) as client:
            results = sync.sync_decks(client, db, decks)
    finally:
        db.close()
    for r in results:
        note = (
            " (deck not found in Anki; treated as empty)" if r.missing else ""
        )
        print(f"{r.deck}: {r.upserted} notes synced, {r.removed} removed{note}")
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    del args  # Unused.
    cfg = config.Config.load()
    db = store.Store(cfg.db_path)
    try:
        version = db.schema_version()
        latest = schema.latest_version()
        print(f"Database:       {cfg.db_path}")
        print(f"Schema version: {version} (latest {latest})")
        print(f"Managed decks:  {', '.join(cfg.managed_decks)}")
        if version != latest:
            print(
                "Run `flashcard-maker migrate` to bring the schema up to date."
            )
            return 0
        print(f"Last sync:      {db.get_meta('last_sync') or 'never'}")
        counts = db.deck_counts()
        for deck in cfg.managed_decks:
            print(f"  {deck}: {counts.get(deck, 0)} notes")
    finally:
        db.close()
    return 0


def _cmd_zahlen_preview(args: argparse.Namespace) -> int:
    cfg = config.Config.load()
    db = _open_current_store(cfg)
    try:
        with anki_client.AnkiClient(
            cfg.ankiconnect_url, cfg.ankiconnect_timeout_seconds
        ) as client:
            print(zahlen.format_plan(zahlen.make_plan(client, db, args.deck)))
    finally:
        db.close()
    return 0


def _cmd_zahlen_push(args: argparse.Namespace) -> int:
    cfg = config.Config.load()
    db = _open_current_store(cfg)
    try:
        with anki_client.AnkiClient(
            cfg.ankiconnect_url, cfg.ankiconnect_timeout_seconds
        ) as client:
            plan = zahlen.make_plan(client, db, args.deck)
            print(zahlen.format_plan(plan))
            if not plan.to_create:
                print("\nNothing to do.")
                return 0
            if not args.yes:
                if not sys.stdin.isatty():
                    print(
                        "error: not a terminal; pass --yes to confirm.",
                        file=sys.stderr,
                    )
                    return 1
                if input("\nWrite this to Anki? [y/N] ").strip().lower() != "y":
                    print("Aborted; nothing written.")
                    return 1
            created = zahlen.push(client, plan)
            sync.sync_decks(client, db, [plan.deck])
            print(f"Created {len(created)} notes in deck {plan.deck!r}.")
            print(
                "Next: in Anki's browser search "
                f'"deck:{plan.deck}" Sound: , select all, run the HyperTTS '
                "batch, and the Sound to Digit cards will appear."
            )
    finally:
        db.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    """Builds the argument parser."""
    parser = argparse.ArgumentParser(
        prog="flashcard-maker", description=__doc__
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_migrate = sub.add_parser(
        "migrate", help="Create or upgrade the local database schema"
    )
    p_migrate.set_defaults(func=_cmd_migrate)
    p_sync = sub.add_parser("sync", help="Refresh the local mirror from Anki")
    p_sync.add_argument(
        "--deck", action="append", default=[], help="Deck to sync (repeatable)"
    )
    p_sync.set_defaults(func=_cmd_sync)
    p_status = sub.add_parser("status", help="Show mirror status")
    p_status.set_defaults(func=_cmd_status)
    p_zahlen = sub.add_parser("zahlen", help="Build the Zahlen (0-100) deck")
    zahlen_sub = p_zahlen.add_subparsers(dest="zahlen_command", required=True)
    for name, func, help_text in (
        ("preview", _cmd_zahlen_preview, "Show what would be created"),
        ("push", _cmd_zahlen_push, "Create the missing notes in Anki"),
    ):
        p = zahlen_sub.add_parser(name, help=help_text)
        p.add_argument(
            "--deck", default=zahlen.DECK_NAME, help="Target deck name"
        )
        if name == "push":
            p.add_argument(
                "--yes", action="store_true", help="Skip the confirmation"
            )
        p.set_defaults(func=func)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. Returns the process exit code."""
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (
        anki_client.AnkiConnectError,
        config.ConfigError,
        store.SchemaVersionError,
        zahlen.ZahlenError,
    ) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
