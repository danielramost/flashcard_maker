# Deutsch Flashcard Maker — Plan (v3)

## Goal
CLI tool to bulk-create German Anki cards without (semantic) duplicates, and later
to suggest new cards at the learner's level. Anki (via AnkiConnect, `localhost:8765`,
v1 JSON-RPC API) is the source of truth; a local SQLite DB is a rebuildable index + staging area.

## Findings about the current collection
- Decks: `Default`, `German Active Recall`, `German Playlist`.
- Note types in use: `Spanish to German` (Spanish, German, Sound),
  `German Playlist` (Spanish, German, Sound, SpSound). Audio came from HyperTTS
  (free trial expired -> we need our own audio pipeline).
- Same sentence can exist in several note types -> Anki's built-in duplicate
  check (first field, same note type only) is insufficient.
- Learner's native language: Spanish.

## Requirements
1. Bulk-create cards from a list (CSV/text) AND from LLM generation (Claude API,
   cheap model for bulk), both feeding one shared dedup pipeline.
2. **Semantic** duplicate detection for phrases (see below), not string comparison.
3. Single-word/number decks (pilot: **Zahlen**) and, later, phrase decks.
4. Generate our own audio (TTS provider TBD after research).
5. Suggest next cards at the learner's level: unseen combinations of known words (later).
6. Update existing cards (audio, fields, tags, suspend) (later).
7. CLI with mandatory dry-run/review before anything is written to Anki.

## Zahlen pilot (0–100) — design
- One note per number, 101 notes. **No Spanish text**; digits only.
- New note type `Zahlen`, fields: `Digit` (e.g. `27`), `German` (`siebenundzwanzig`,
  units before tens), `Sound`.
- Two card templates (both directions from the same note):
  1. **Digit -> Sound**: front = digit only; back = audio + German text
     (text is a secondary review aid; audio is the primary target).
  2. **Sound -> Digit**: front = audio only; back = digit (+ German text).
- Grading for both types of card: self-graded by recall speed (Again/Hard/Good/Easy).
- Dedup key = the integer value. Rerunning must add nothing (idempotent).
- Number-to-German conversion is deterministic (no LLM), with unit tests for the
  irregulars: 0–20, 21 `einundzwanzig`, 30 `dreißig`, 16 `sechzehn`, 17 `siebzehn`,
  100 `hundert`/`einhundert` (pick one and be consistent).

## Semantic duplicates for phrases — design
Each phrase is parsed into a structured **frame**, stored in SQLite:

| Slot | Example | In uniqueness key? |
|---|---|---|
| subject (lemma / pronoun) | `ich`, `der Mann` | yes |
| main verb (lemma) | `lesen` | yes |
| object/noun (lemma) | `Buch` | yes |
| tense / mood (Tempus/Modus) | Präsens, Präteritum, Konjunktiv II | **yes** (decided) |
| modal verb | `müssen` | **yes** (decided) |
| negation | `nicht`/`kein` | **yes** (decided) |
| adjectives / adverbs | `rotes`, `gestern` | stored, not in key by default |
| prepositional phrase / other | `in der Bibliothek` | stored, not in key by default |

- Default key = (subject, verb, object, tense/mood, modal, negation).
  So `ich lese das Buch` != `ich las das Buch` != `ich muss das Buch lesen`.
- Key is a **configurable tuple** over the slots, so we can tighten/loosen the
  definition later without re-parsing (all slots are stored; the key is derived).
- Parsing: LLM (Claude, structured JSON output) at generation/import time,
  optionally cross-checked with spaCy `de_core_news` lemmatization. Parsed frames
  for existing Anki notes are cached in SQLite so each note is parsed once.
- Similarity beyond exact key match (near-duplicates) = warnings, not blocks:
  same verb+noun with different subject, same sentence with different adverb, etc.
- Exact normalized-text match is a cheap first filter before the semantic key.

## TTS (new research step)
Goal: pick a provider for German audio for words/numbers and sentences.
Candidates to evaluate: Azure Neural TTS, Google Cloud TTS, Amazon Polly,
OpenAI TTS, ElevenLabs, Piper (offline/local), edge-tts (unofficial), HyperTTS and other
alternatives inside Anki, Google Translate. (Anthropic has no TTS, so it's a separate vendor.)
Criteria: naturalness of German pronunciation (esp. numbers, `ß`, `ch`, final
devoicing), speaking-rate control, per-character cost / free tier, licensing for
personal-use flashcards (caching/storing audio), voice consistency across
decks, API simplicity, offline option.
Method: generate the same sample set (numbers 0–100 subset + a few sentences) from
2–3 shortlisted providers, listen blind, pick. Pricing/quota must be checked
on the providers' current docs at that time, not assumed.
Audio is stored via AnkiConnect `storeMediaFile`; filenames derived from a hash of
(text, voice, provider) so regenerating never duplicates media.

## Architecture
- `anki_client`: AnkiConnect wrapper (findNotes, notesInfo, addNotes with
  `allowDuplicate=false`, createModel, storeMediaFile, updateNoteFields, ...).
- `normalize`: text normalization + tokenization (German-aware).
- `frames`: phrase parsing -> semantic frame + key derivation.
- `store`: SQLite — notes mirror, frames, token index (FTS5), staging table,
  combination history.
- `sync`: Anki -> SQLite refresh (by note id / mod time). Anki always wins.
- `sources`: `csv`/`text` loader; `llm` generator (Claude API).
- `tts`: provider interface + chosen implementation + media cache.
- `pipeline`: candidates -> normalize -> parse -> dedup (vs. mirror and vs. batch) -> staged.
- `cli`: `sync`, `import`, `generate`, `review`, `push`, `status`.
- Python 3.14, uv, pytest; AnkiConnect stubbed in unit tests (httpx `MockTransport`).
- `schema`: ordered list of migrations (v1 = initial schema); version kept in
  SQLite `PRAGMA user_version`. New schema = append a migration with only the
  delta. Opening a `Store` never touches the schema; `flashcard-maker migrate`
  applies pending migrations, and other commands refuse to run on an outdated DB.
- `config`: no defaults anywhere; every variable in `.env.example` is required and
  all problems are reported together.
- Conventions: Google Python Style Guide (import modules via full package path,
  never relative imports or individual names; Google docstrings; 80 columns),
  enforced by ruff. httpx for HTTP (sync for AnkiConnect).

## Phases
0. **Scaffold** (DONE, verified live against Anki) — uv project (Python 3.14, src layout),
   stdlib AnkiConnect client, SQLite mirror of managed decks (`MANAGED_DECKS` env var),
   `flashcard-maker migrate|sync|status` CLI, constant-memory streaming sync, pytest + ruff.
0b. **TTS decision** (DONE) — research in `docs/tts-research.md`; decided to use HyperTTS
   (manual batch generation inside Anki) to keep the project simple. Revisit a
   programmatic provider (Azure first) only if the manual step becomes a burden.
1. **Zahlen pilot** (BUILT, verified live in a sandbox deck; real push awaits the user's
   go-ahead) — number->German converter, `Zahlen` note type + 2 templates, preview/push,
   idempotence. Audio is added afterwards with HyperTTS (manual).
2. **Generic bulk import** — CSV/text + dedup report + push, any deck/note type.
3. **Phrase frames + semantic dedup** — schema, parser, key config, near-dup warnings.
4. **LLM generation** — prompt -> candidates -> same pipeline (cheap model, batch).
5. **Level-aware suggestions** — known-word inventory from review stats;
   unseen subject x verb x noun x mode combinations.
6. **Updating existing cards.**

## Decisions
- AnkiConnect: use the **v1 JSON-RPC API** (`POST {base}/api/v1`; string ids; paged
  `notes.search` + `notes.getMany`, batch limit 100; `notes.createMany`, `noteTypes.create`,
  `media.store`). The legacy action API (`version: 6`) is not used. `ANKICONNECT_URL` is the
  base URL; the client appends `/api/v1`. Methods/limits are discoverable via `api.describe`.
- Audio: **HyperTTS, run manually in Anki's browser** on selected notes. HyperTTS keeps no
  per-note state: a note "has audio" only if its target field contains a `[sound:hypertts-<sha224>.mp3]`
  tag (hash of text + voice + options, doubling as a file cache in the add-on's user_files).
  Its batch always processes exactly the notes selected and, by default, replaces existing sound
  tags. So this tool creates notes with an **empty `Sound` field**; the user searches
  `"deck:Zahlen" Sound:` (empty field) in Anki's browser, selects all, and runs the HyperTTS
  batch. No tag is needed. Verified live: with an empty `Sound`, Anki creates only the
  Digit->Sound card; when `Sound` is filled, the Sound->Digit card is generated automatically
  in the same deck.
- Zahlen notes are created through v1 `notes.createMany` in atomic batches of <=100. Anki's own
  duplicate check (same note type, first field = `Digit`) is a second safety net behind our
  digit-based dedup, and its per-note failure details are surfaced in the error message.
- Pushing is always `zahlen preview` (writes nothing), then `zahlen push` (confirmation prompt,
  or `--yes`). The tool creates the `Zahlen` deck and note type itself.
- Tense/mood, modal and negation are part of the uniqueness key.
- Existing notes in `German Active Recall` (and the other test decks) are **ignored**
  by the tool; we start fresh with new decks. The user may delete them. Existing note
  types (`Spanish to German`, `German Playlist`) are reused only if useful.
- Zahlen: new deck `Zahlen`; 100 = `einhundert`.
- Secrets: `ANTHROPIC_API_KEY` lives in a project-local `.env` (gitignored; template in
  `.env.example`), loaded by the tool. Not `.bashrc`: it is only read by interactive
  shells, so tools launched elsewhere would not see it.
- Cheap model (Haiku-class) for bulk generation/parsing.

## Open questions
- Phrase cards: which note type/direction(s) going forward, and deck names?
- Mirror scope: sync only the decks we manage (configurable list) rather than the
  whole collection.
- Parse multi-sentence inputs per sentence (for new content)?
