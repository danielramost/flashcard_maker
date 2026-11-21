import pytest

from flashcard_maker.store import Store


def make_note(note_id, german, digit="", model="Zahlen", tags=(), mod=1):
    return {
        "noteId": note_id,
        "modelName": model,
        "tags": list(tags),
        "mod": mod,
        "fields": {
            "Digit": {"value": digit, "order": 0},
            "German": {"value": german, "order": 1},
        },
    }


@pytest.fixture
def store():
    s = Store(":memory:")
    yield s
    s.close()
