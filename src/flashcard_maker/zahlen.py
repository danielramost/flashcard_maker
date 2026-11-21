"""The Zahlen pilot deck: one note per number, digits only.

Each note has the fields `Digit`, `German` (the number spelled out, units
before tens) and `Sound` (filled in later by HyperTTS), and produces two cards:

* Digit -> Sound: the front shows only the digits. The audio is the target;
  the German text on the back is a secondary review aid.
* Sound -> Digit: the front is only the audio. Anki creates this card by
  itself once `Sound` is filled in, so it never appears without audio.

There is no Spanish text on purpose. Cards are graded by how fast the answer
is recalled.
"""

from collections.abc import Sequence
import dataclasses

from flashcard_maker import anki_client
from flashcard_maker import normalize
from flashcard_maker import notes
from flashcard_maker import numbers
from flashcard_maker import store
from flashcard_maker import sync

DECK_NAME = "Zahlen"
NOTE_TYPE_NAME = "Zahlen"
FIELD_NAMES = ("Digit", "German", "Sound")
FIRST_NUMBER = 0
LAST_NUMBER = numbers.MAX_SUPPORTED

TEMPLATES = (
    notes.CardTemplate(
        name="Digit to Sound",
        question_html='<div class="digit">{{Digit}}</div>',
        answer_html=(
            "{{FrontSide}}<hr id=answer>{{Sound}}"
            '<div class="german">{{German}}</div>'
        ),
    ),
    notes.CardTemplate(
        name="Sound to Digit",
        question_html="{{Sound}}",
        answer_html=(
            '<div class="digit">{{Digit}}</div>'
            '<div class="german">{{German}}</div>'
        ),
    ),
)

CSS = """\
.card {
    font-family: arial;
    font-size: 24px;
    text-align: center;
}
.digit {
    font-size: 72px;
}
.german {
    font-size: 20px;
    color: gray;
    margin-top: 12px;
}
"""


class ZahlenError(RuntimeError):
    """The Zahlen deck cannot be built as requested."""


@dataclasses.dataclass(frozen=True)
class Candidate:
    """A number to turn into a note.

    Attributes:
        digit: The number.
        german: The number spelled out in German.
    """

    digit: int
    german: str


@dataclasses.dataclass(frozen=True)
class Plan:
    """What pushing the Zahlen deck would do.

    Attributes:
        deck: Target deck name.
        deck_exists: Whether the deck is already in Anki.
        note_type_exists: Whether the `Zahlen` note type is already in Anki.
        to_create: Candidates with no note in the deck yet.
        existing_count: Numbers that already have a note in the deck.
    """

    deck: str
    deck_exists: bool
    note_type_exists: bool
    to_create: tuple[Candidate, ...]
    existing_count: int


def build_candidates(
    first: int = FIRST_NUMBER, last: int = LAST_NUMBER
) -> list[Candidate]:
    """Returns one candidate per number from `first` to `last` inclusive."""
    return [Candidate(n, numbers.to_german(n)) for n in range(first, last + 1)]


def make_plan(
    client: anki_client.AnkiClient, db: store.Store, deck: str = DECK_NAME
) -> Plan:
    """Syncs `deck` into the mirror and works out what is missing.

    Duplicates are decided by the digit value, so running this again after a
    push finds nothing left to create.

    Args:
        client: AnkiConnect client.
        db: Database with an up-to-date schema.
        deck: Target deck name.

    Returns:
        The plan.
    """
    deck_exists = deck in client.deck_names()
    sync.sync_decks(client, db, [deck])
    present = db.normalized_values(deck, "Digit")
    candidates = build_candidates()
    missing = tuple(
        c
        for c in candidates
        if normalize.normalize(str(c.digit)) not in present
    )
    return Plan(
        deck=deck,
        deck_exists=deck_exists,
        note_type_exists=NOTE_TYPE_NAME in client.note_type_names(),
        to_create=missing,
        existing_count=len(candidates) - len(missing),
    )


def format_plan(plan: Plan) -> str:
    """Renders a plan as text for review before anything is written."""
    lines = [
        f"Deck:       {plan.deck} "
        f"({'exists' if plan.deck_exists else 'will be created'})",
        f"Note type:  {NOTE_TYPE_NAME} "
        f"({'exists' if plan.note_type_exists else 'will be created'}; "
        f"fields {', '.join(FIELD_NAMES)}; "
        f"cards: {', '.join(t.name for t in TEMPLATES)})",
        f"Notes:      {len(plan.to_create)} to create, "
        f"{plan.existing_count} already present",
    ]
    if plan.to_create:
        lines.append("")
        lines.extend(
            _columns([f"{c.digit:>3}  {c.german}" for c in plan.to_create])
        )
    return "\n".join(lines)


def push(client: anki_client.AnkiClient, plan: Plan) -> list[int]:
    """Creates whatever the plan says is missing, then returns new note ids.

    The note type is created if absent; an existing one must have exactly the
    expected fields. The deck is created if absent. Notes go in atomic batches
    with an empty `Sound` field, to be filled by HyperTTS.

    Args:
        client: AnkiConnect client.
        plan: A plan from `make_plan`.

    Returns:
        Ids of the notes created (empty if there was nothing to do).

    Raises:
        ZahlenError: If an existing note type has different fields.
    """
    if not plan.to_create:
        return []
    if plan.note_type_exists:
        actual = tuple(client.note_type_field_names(NOTE_TYPE_NAME))
        if actual != FIELD_NAMES:
            raise ZahlenError(
                f"Note type {NOTE_TYPE_NAME!r} exists with fields {actual}, "
                f"expected {FIELD_NAMES}. Rename or fix it first."
            )
    else:
        client.create_note_type(NOTE_TYPE_NAME, FIELD_NAMES, TEMPLATES, CSS)
    client.create_deck(plan.deck)
    new_notes = [
        notes.NewNote(
            note_type=NOTE_TYPE_NAME,
            deck=plan.deck,
            fields={
                "Digit": str(c.digit),
                "German": c.german,
                "Sound": "",
            },
        )
        for c in plan.to_create
    ]
    return client.create_notes(new_notes)


def _columns(
    items: Sequence[str], count: int = 3, width: int = 28
) -> list[str]:
    rows = []
    for start in range(0, len(items), count):
        rows.append(
            "".join(
                item.ljust(width) for item in items[start : start + count]
            ).rstrip()
        )
    return rows
