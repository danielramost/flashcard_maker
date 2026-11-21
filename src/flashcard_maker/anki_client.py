"""Synchronous client for the AnkiConnect v1 JSON-RPC API, built on httpx."""

from collections.abc import Iterator
from collections.abc import Sequence
import datetime
import itertools
from typing import Any
from typing import Self

import httpx

from flashcard_maker import notes

API_PATH = "/api/v1"
# `notes.getMany` and transport batches are capped at 100 items per request
# (`limits.maxBatchItems` in `api.describe`); one search page feeds one fetch.
DEFAULT_PAGE_SIZE = 100
MAX_BATCH = 100
_NOT_FOUND_CODE = 1001


class AnkiConnectError(RuntimeError):
    """AnkiConnect returned an error or could not be reached."""


class AnkiClient:
    """Talks to the AnkiConnect add-on's v1 API over HTTP.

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
            url: AnkiConnect base URL, e.g. `http://localhost:8765`. The v1
                path (`/api/v1`) is appended automatically.
            timeout_seconds: Timeout applied to each request.
            transport: Optional httpx transport, used to stub HTTP in tests.
        """
        self._endpoint = url.rstrip("/") + API_PATH
        self._http = httpx.Client(timeout=timeout_seconds, transport=transport)
        self._ids = itertools.count(1)

    def __enter__(self) -> Self:
        """Returns self for use in a `with` block."""
        return self

    def __exit__(self, *exc_info: object) -> None:
        """Closes the client on leaving the `with` block."""
        self.close()

    def close(self) -> None:
        """Closes the underlying HTTP connection."""
        self._http.close()

    def call(self, method: str, **params: Any) -> Any:
        """Calls one v1 JSON-RPC method.

        Args:
            method: The method name, e.g. `decks.list`.
            **params: The method's parameters.

        Returns:
            The `result` member of the response.

        Raises:
            AnkiConnectError: If AnkiConnect is unreachable, answers with an
                HTTP error or a malformed or mismatched response, or reports
                a JSON-RPC error.
        """
        request_id = next(self._ids)
        payload = {
            "jsonrpc": "2.0",
            "id": request_id,
            "method": method,
            "params": params,
        }
        try:
            response = self._http.post(self._endpoint, json=payload)
            response.raise_for_status()
            body = response.json()
        except httpx.HTTPError as exc:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self._endpoint} ({exc!r}). "
                "Is Anki running with an AnkiConnect version that supports "
                "API v1?"
            ) from exc
        except ValueError as exc:
            raise AnkiConnectError(
                f"{method}: AnkiConnect sent invalid JSON"
            ) from exc
        if not isinstance(body, dict):
            raise AnkiConnectError(f"{method}: unexpected response {body!r}")
        if "error" in body:
            raise AnkiConnectError(_format_error(method, body["error"]))
        if body.get("id") != request_id or "result" not in body:
            raise AnkiConnectError(f"{method}: malformed response {body!r}")
        return body["result"]

    def api_major(self) -> int:
        """Returns the API major version the add-on reports (1 for v1)."""
        return self.call("api.describe")["apiMajor"]

    def deck_names(self) -> list[str]:
        """Returns the names of all decks."""
        return [deck["name"] for deck in self.call("decks.list")]

    def note_type_names(self) -> list[str]:
        """Returns the names of all note types."""
        return [nt["name"] for nt in self.call("noteTypes.list")]

    def note_type_field_names(self, name: str) -> list[str]:
        """Returns the ordered field names of a note type."""
        note_type = self.call("noteTypes.get", noteType={"name": name})
        return [field["name"] for field in note_type["fields"]]

    def create_note_type(
        self,
        name: str,
        field_names: Sequence[str],
        templates: Sequence[notes.CardTemplate],
        css: str,
    ) -> None:
        """Creates a normal note type.

        Args:
            name: Name of the new note type.
            field_names: Ordered field names; the first is the sort field.
            templates: Card templates, in order.
            css: Stylesheet shared by all templates.
        """
        self.call(
            "noteTypes.create",
            name=name,
            fields=[{"name": field} for field in field_names],
            templates=[
                {
                    "name": t.name,
                    "questionHtml": t.question_html,
                    "answerHtml": t.answer_html,
                }
                for t in templates
            ],
            css=css,
        )

    def create_deck(self, name: str) -> None:
        """Creates a deck; a no-op if a deck with this exact name exists."""
        self.call("decks.create", name=name)

    def create_notes(
        self, new_notes: Sequence[notes.NewNote], batch_size: int = MAX_BATCH
    ) -> list[int]:
        """Creates notes in atomic batches.

        Each batch of at most `batch_size` notes is all-or-nothing: if any note
        in it is rejected (for example as a duplicate), none of that batch is
        created and an error is raised. Earlier batches stay created, so a
        re-run after fixing the problem continues where this one stopped.
        Anki's own duplicate check applies (same note type, first field).

        Args:
            new_notes: The notes to create.
            batch_size: Notes per request; at most 100.

        Returns:
            The ids of the created notes, in order.

        Raises:
            AnkiConnectError: If a batch is rejected.
        """
        created: list[int] = []
        for start in range(0, len(new_notes), batch_size):
            batch = new_notes[start : start + batch_size]
            result = self.call(
                "notes.createMany",
                atomic=True,
                notes=[
                    {
                        "noteType": {"name": n.note_type},
                        "deck": {"name": n.deck},
                        "fields": dict(n.fields),
                        "tags": list(n.tags),
                    }
                    for n in batch
                ],
            )
            for item in result["items"]:
                if "error" in item:
                    raise AnkiConnectError(
                        _format_error("notes.createMany", item["error"])
                    )
                created.append(int(item["result"]["noteId"]))
        return created

    def iter_notes(
        self, query: str, page_size: int = DEFAULT_PAGE_SIZE
    ) -> Iterator[notes.Note]:
        """Lazily yields every note matching an Anki search query.

        Results are paged: each iteration fetches one page of ids with
        `notes.search`, then that page's notes with `notes.getMany`, so only
        one page is held in memory however large the result is. Notes deleted
        between the search and the fetch are skipped.

        Args:
            query: Anki search syntax, e.g. `"deck:Zahlen"`.
            page_size: Notes per request; at most 100 for `notes.getMany`.

        Yields:
            One `Note` per matching note.

        Raises:
            AnkiConnectError: On any failure, including the collection
                changing mid-iteration (`staleCursor`); callers should retry.
        """
        cursor: str | None = None
        while True:
            params: dict[str, Any] = {"query": query, "limit": page_size}
            if cursor is not None:
                params["cursor"] = cursor
            page = self.call("notes.search", **params)
            if page["ids"]:
                yield from self._get_notes(page["ids"])
            cursor = page["nextCursor"]
            if cursor is None:
                return

    def _get_notes(self, ids: list[str]) -> Iterator[notes.Note]:
        for item in self.call("notes.getMany", ids=ids)["items"]:
            if "error" in item:
                if item["error"].get("code") == _NOT_FOUND_CODE:
                    continue  # Deleted since the search.
                raise AnkiConnectError(
                    _format_error("notes.getMany", item["error"])
                )
            yield _to_note(item["result"])


def deck_query(deck: str) -> str:
    """Returns an Anki search expression matching a deck and its subdecks."""
    escaped = deck.replace("\\", "\\\\").replace('"', '\\"')
    return f'"deck:{escaped}"'


def _to_note(raw: dict[str, Any]) -> notes.Note:
    modified = datetime.datetime.fromisoformat(raw["modifiedAt"])
    return notes.Note(
        note_id=int(raw["id"]),
        model=raw["noteType"]["name"],
        tags=tuple(raw["tags"]),
        modified_epoch=int(modified.timestamp()),
        fields=raw["fields"],
    )


def _format_error(method: str, error: dict[str, Any]) -> str:
    data = error.get("data", {})
    error_type = data.get("type")
    suffix = f" [{error_type}]" if error_type else ""
    problems = _batch_problems(data.get("details", {}))
    if problems:
        suffix += " " + "; ".join(problems)
    return f"{method}: {error.get('message', 'unknown error')}{suffix}"


def _batch_problems(details: dict[str, Any]) -> list[str]:
    """Summarizes the per-note issues of a failed batch."""
    problems = []
    for item in details.get("items", []):
        issues = item.get("error", {}).get("data", {}).get("details", {})
        for issue in issues.get("issues", []):
            problems.append(
                f"note {item.get('index')}: {issue.get('type')} "
                f"({issue.get('message')})"
            )
    return problems
