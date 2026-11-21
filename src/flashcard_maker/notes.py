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
