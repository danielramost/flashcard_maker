"""Plain data types for Anki notes, independent of the wire format."""

from collections.abc import Mapping
import dataclasses


@dataclasses.dataclass(frozen=True)
class Note:
    """An Anki note as seen by this tool.

    Attributes:
        note_id: Anki's note id.
        model: Name of the note type.
        tags: The note's tags.
        modified_epoch: Last modification time, in epoch seconds.
        fields: Field name mapped to its raw (HTML) content.
    """

    note_id: int
    model: str
    tags: tuple[str, ...]
    modified_epoch: int
    fields: Mapping[str, str]


@dataclasses.dataclass(frozen=True)
class NewNote:
    """A note to be created in Anki.

    Attributes:
        note_type: Name of the note type.
        deck: Name of the deck that will hold the note's cards.
        fields: Field name mapped to its content.
        tags: Tags to attach.
    """

    note_type: str
    deck: str
    fields: Mapping[str, str]
    tags: tuple[str, ...] = ()


@dataclasses.dataclass(frozen=True)
class CardTemplate:
    """One card template of a note type.

    Attributes:
        name: Template name shown in Anki.
        question_html: Front template.
        answer_html: Back template.
    """

    name: str
    question_html: str
    answer_html: str
