# Deutsch Flashcard Maker

A command line tool to bulk-create German Anki cards without duplicates, through
AnkiConnect. Anki is the source of truth; a local SQLite database is a
rebuildable mirror of the decks the tool manages.

The project is at an early stage. It can currently build a deck for the German
numbers 0–100 (**Zahlen**). Bulk import, semantic duplicate detection for phrases
and LLM generation are planned; see [docs/PLAN.md](docs/PLAN.md).

## Dependencies

- Python 3.14
- [uv](https://docs.astral.sh/uv/) to manage the environment
- [Anki](https://apps.ankiweb.net/) with an AnkiConnect add-on that supports the
  **v1 JSON-RPC API** (`/api/v1`). The legacy `version: 6` action API is not used.
- Optional: the HyperTTS add-on for Anki, to generate audio

Python package dependencies are listed in [pyproject.toml](pyproject.toml).

## Setup

```sh
uv sync
cp .env.example .env              # adjust the values if needed
uv run flashcard-maker migrate    # create or upgrade the local database
```

All settings in `.env.example` are required, except `ANTHROPIC_API_KEY`, which is
not used yet.

## Usage

Anki must be running for every command except `migrate` and `status`.

```sh
# Show the database version, managed decks and last sync
uv run flashcard-maker status

# Refresh the local mirror of the managed decks (or only the given ones)
uv run flashcard-maker sync
uv run flashcard-maker sync --deck Zahlen

# Show what would be created, without writing to Anki
uv run flashcard-maker zahlen preview

# Create the missing notes (asks for confirmation; --yes skips it)
uv run flashcard-maker zahlen push

# Use a different target deck
uv run flashcard-maker zahlen preview --deck "Zahlen Test"
```

### Adding audio

Notes are created with an empty `Sound` field. To fill it, search
`"deck:Zahlen" Sound:` in Anki's browser, select all the notes and run a HyperTTS
batch. Anki then creates the Sound → Digit cards.

## Development

```sh
uv run pytest
uv run ruff check
uv run ruff format --check
```
