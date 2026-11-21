import factories
import pytest

from flashcard_maker import notes
from flashcard_maker import zahlen


class FakeAnki:
    """Records writes and behaves like a tiny Anki."""

    def __init__(self, decks=(), note_types=(), fields=None):
        self.decks = list(decks)
        self.note_types = list(note_types)
        self.fields = fields or {}
        self.deck_notes = {}  # deck -> list of Note
        self.created_note_types = []
        self.created_decks = []
        self.created_notes = []

    def deck_names(self):
        return list(self.decks)

    def note_type_names(self):
        return list(self.note_types)

    def note_type_field_names(self, name):
        return list(self.fields[name])

    def iter_notes(self, query):
        deck = query.removeprefix('"deck:').removesuffix('"')
        return iter(self.deck_notes.get(deck, []))

    def create_note_type(self, name, field_names, templates, css):
        self.created_note_types.append(
            (name, tuple(field_names), templates, css)
        )
        self.note_types.append(name)
        self.fields[name] = list(field_names)

    def create_deck(self, name):
        self.created_decks.append(name)
        if name not in self.decks:
            self.decks.append(name)

    def create_notes(self, new_notes):
        self.created_notes.extend(new_notes)
        stored = self.deck_notes.setdefault(new_notes[0].deck, [])
        for n in new_notes:
            stored.append(
                notes.Note(
                    note_id=1000 + len(stored),
                    model=n.note_type,
                    tags=n.tags,
                    modified_epoch=1,
                    fields=dict(n.fields),
                )
            )
        return list(range(len(new_notes)))


def test_candidates_cover_0_to_100():
    candidates = zahlen.build_candidates()
    assert [c.digit for c in candidates] == list(range(101))
    assert candidates[21].german == "einundzwanzig"
    assert candidates[100].german == "einhundert"


def test_plan_on_empty_anki_creates_everything(store):
    anki = FakeAnki()
    plan = zahlen.make_plan(anki, store)
    assert (plan.deck, plan.deck_exists, plan.note_type_exists) == (
        "Zahlen",
        False,
        False,
    )
    assert len(plan.to_create) == 101 and plan.existing_count == 0


def test_make_plan_writes_nothing(store):
    anki = FakeAnki()
    zahlen.make_plan(anki, store)
    assert not (
        anki.created_notes or anki.created_decks or anki.created_note_types
    )


def test_push_creates_type_deck_and_notes_with_empty_sound(store):
    anki = FakeAnki()
    created = zahlen.push(anki, zahlen.make_plan(anki, store))
    assert len(created) == 101
    ((name, fields, templates, css),) = anki.created_note_types
    assert (name, fields) == ("Zahlen", ("Digit", "German", "Sound"))
    assert [t.name for t in templates] == ["Digit to Sound", "Sound to Digit"]
    assert templates[1].question_html == "{{Sound}}"  # Audio-only front.
    assert anki.created_decks == ["Zahlen"]
    first, last = anki.created_notes[0], anki.created_notes[-1]
    assert dict(first.fields) == {"Digit": "0", "German": "null", "Sound": ""}
    assert dict(last.fields) == {
        "Digit": "100",
        "German": "einhundert",
        "Sound": "",
    }
    assert {n.deck for n in anki.created_notes} == {"Zahlen"}


def test_push_is_idempotent(store):
    anki = FakeAnki()
    zahlen.push(anki, zahlen.make_plan(anki, store))
    plan = zahlen.make_plan(anki, store)
    assert plan.to_create == () and plan.existing_count == 101
    assert plan.deck_exists and plan.note_type_exists
    assert zahlen.push(anki, plan) == []
    assert len(anki.created_notes) == 101  # Nothing new written.
    assert len(anki.created_note_types) == 1


def test_only_missing_numbers_are_created(store):
    anki = FakeAnki(
        decks=["Zahlen"],
        note_types=["Zahlen"],
        fields={"Zahlen": zahlen.FIELD_NAMES},
    )
    anki.deck_notes["Zahlen"] = [
        factories.make_note(i, f"x{i}", str(i)) for i in range(0, 101, 2)
    ]
    plan = zahlen.make_plan(anki, store)
    assert plan.existing_count == 51
    assert [c.digit for c in plan.to_create] == list(range(1, 100, 2))
    assert zahlen.push(anki, plan) and not anki.created_note_types


def test_existing_note_type_with_wrong_fields_is_rejected(store):
    anki = FakeAnki(note_types=["Zahlen"], fields={"Zahlen": ["Front", "Back"]})
    plan = zahlen.make_plan(anki, store)
    with pytest.raises(zahlen.ZahlenError, match="Front"):
        zahlen.push(anki, plan)
    assert not anki.created_notes


def test_custom_deck_name_is_used(store):
    anki = FakeAnki()
    zahlen.push(anki, zahlen.make_plan(anki, store, deck="Sandbox"))
    assert anki.created_decks == ["Sandbox"]
    assert {n.deck for n in anki.created_notes} == {"Sandbox"}


def test_format_plan_mentions_counts_and_numbers(store):
    text = zahlen.format_plan(zahlen.make_plan(FakeAnki(), store))
    assert "will be created" in text
    assert "101 to create, 0 already present" in text
    assert "einundzwanzig" in text and "einhundert" in text
