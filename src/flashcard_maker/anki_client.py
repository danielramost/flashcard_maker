"""Synchronous AnkiConnect (API v6) client built on httpx."""

from collections.abc import Iterator
from typing import Any, Self

import httpx

API_VERSION = 6
DEFAULT_NOTES_BATCH_SIZE = 500


class AnkiConnectError(RuntimeError):
    """AnkiConnect returned an error or could not be reached."""


class AnkiClient:
    """Talks to the AnkiConnect add-on over HTTP.

    Use as a context manager (or call `close`) to release the connection.
    """

    def __init__(
        self,
        url: str,
        timeout_seconds: float,
        *,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        """Initializes the client.

        Args:
            url: AnkiConnect endpoint, e.g. `http://localhost:8765`.
            timeout_seconds: Timeout applied to each request.
            transport: Optional httpx transport, used to stub HTTP in tests.
        """
        self._url = url
        self._http = httpx.Client(timeout=timeout_seconds, transport=transport)

    def __enter__(self) -> Self:
        """Returns self for use in a `with` block."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Closes the client on leaving the `with` block."""
        self.close()

    def close(self) -> None:
        """Closes the underlying HTTP connection."""
        self._http.close()

    def invoke(self, action: str, **params: Any) -> Any:
        """Calls one AnkiConnect action.

        Args:
            action: The AnkiConnect action name, e.g. `deckNames`.
            **params: The action's parameters.

        Returns:
            The `result` field of the response.

        Raises:
            AnkiConnectError: If AnkiConnect is unreachable, answers with an
                HTTP error or malformed JSON, or reports an `error`.
        """
        payload: dict[str, Any] = {"action": action, "version": API_VERSION}
        if params:
            payload["params"] = params
        try:
            response = self._http.post(self._url, json=payload)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPError as exc:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self._url} ({exc!r}). "
                "Is Anki running with the AnkiConnect add-on?"
            ) from exc
        except ValueError as exc:
            raise AnkiConnectError(
                f"{action}: AnkiConnect sent invalid JSON"
            ) from exc
        if body.get("error") is not None:
            raise AnkiConnectError(f"{action}: {body['error']}")
        return body["result"]

    def version(self) -> int:
        """Returns the AnkiConnect API version."""
        return self.invoke("version")

    def deck_names(self) -> list[str]:
        """Returns the names of all decks."""
        return self.invoke("deckNames")

    def find_notes(self, query: str) -> list[int]:
        """Returns the ids of notes matching an Anki search query."""
        return self.invoke("findNotes", query=query)

    def iter_notes_info(
        self,
        note_ids: list[int],
        batch_size: int = DEFAULT_NOTES_BATCH_SIZE,
    ) -> Iterator[dict[str, Any]]:
        """Lazily yields note details, fetching `batch_size` notes per request.

        Only one batch is held in memory at a time. Notes that no longer exist
        (AnkiConnect returns an empty dict for them) are skipped.

        Args:
            note_ids: Ids of the notes to fetch.
            batch_size: Number of notes requested per AnkiConnect call.

        Yields:
            One `notesInfo` dict per existing note.
        """
        for start in range(0, len(note_ids), batch_size):
            batch = self.invoke(
                "notesInfo", notes=note_ids[start : start + batch_size]
            )
            for note in batch:
                if note:
                    yield note


def deck_query(deck: str) -> str:
    """Returns an Anki search expression matching a deck and its subdecks."""
    escaped = deck.replace("\\", "\\\\").replace('"', '\\"')
    return f'"deck:{escaped}"'
