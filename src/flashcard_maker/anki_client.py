"""Thin AnkiConnect (API v6) client using only the standard library."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

API_VERSION = 6


class AnkiConnectError(RuntimeError):
    """AnkiConnect returned an error or could not be reached."""


class AnkiClient:
    def __init__(self, url: str = "http://localhost:8765", timeout: float = 30.0) -> None:
        self.url = url
        self.timeout = timeout

    def invoke(self, action: str, **params: Any) -> Any:
        payload = {"action": action, "version": API_VERSION}
        if params:
            payload["params"] = params
        request = urllib.request.Request(
            self.url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                body = json.load(response)
        except (urllib.error.URLError, TimeoutError) as exc:
            raise AnkiConnectError(
                f"Cannot reach AnkiConnect at {self.url}. Is Anki running with the add-on?"
            ) from exc
        if body.get("error") is not None:
            raise AnkiConnectError(f"{action}: {body['error']}")
        return body["result"]

    # --- read helpers -------------------------------------------------

    def version(self) -> int:
        return self.invoke("version")

    def deck_names(self) -> list[str]:
        return self.invoke("deckNames")

    def find_notes(self, query: str) -> list[int]:
        return self.invoke("findNotes", query=query)

    def notes_info(self, note_ids: list[int], batch_size: int = 500) -> list[dict[str, Any]]:
        """Fetch note details in batches. Missing notes come back as empty dicts; skip them."""
        out: list[dict[str, Any]] = []
        for start in range(0, len(note_ids), batch_size):
            chunk = self.invoke("notesInfo", notes=note_ids[start : start + batch_size])
            out.extend(n for n in chunk if n)
        return out


def deck_query(deck: str) -> str:
    """Anki search expression matching a deck (and its subdecks), with quoting escaped."""
    escaped = deck.replace("\\", "\\\\").replace('"', '\\"')
    return f'"deck:{escaped}"'
