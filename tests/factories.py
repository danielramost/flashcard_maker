from flashcard_maker import notes


def make_note(note_id, german, digit="", model="Zahlen", tags=(), mod=1):
    return notes.Note(
        note_id=note_id,
        model=model,
        tags=tuple(tags),
        modified_epoch=mod,
        fields={"Digit": digit, "German": german},
    )
