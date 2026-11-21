import io
import json
import urllib.error

import pytest

from flashcard_maker import anki_client
from flashcard_maker.anki_client import AnkiClient, AnkiConnectError, deck_query


def fake_urlopen(responses, sent):
    def urlopen(request, timeout=None):
        sent.append(json.loads(request.data))
        return io.BytesIO(json.dumps(responses.pop(0)).encode())

    return urlopen


def test_invoke_sends_versioned_payload(monkeypatch):
    sent = []
    monkeypatch.setattr(
        anki_client.urllib.request,
        "urlopen",
        fake_urlopen([{"result": ["A"], "error": None}], sent),
    )
    assert AnkiClient().deck_names() == ["A"]
    assert sent == [{"action": "deckNames", "version": 6}]


def test_error_field_raises(monkeypatch):
    monkeypatch.setattr(
        anki_client.urllib.request, "urlopen", fake_urlopen([{"result": None, "error": "boom"}], [])
    )
    with pytest.raises(AnkiConnectError, match="boom"):
        AnkiClient().version()


def test_unreachable_gives_helpful_error(monkeypatch):
    def urlopen(request, timeout=None):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(anki_client.urllib.request, "urlopen", urlopen)
    with pytest.raises(AnkiConnectError, match="Is Anki running"):
        AnkiClient().version()


def test_notes_info_batches_and_skips_missing(monkeypatch):
    sent = []
    responses = [
        {"result": [{"noteId": 1}, {}], "error": None},
        {"result": [{"noteId": 3}], "error": None},
    ]
    monkeypatch.setattr(anki_client.urllib.request, "urlopen", fake_urlopen(responses, sent))
    assert AnkiClient().notes_info([1, 2, 3], batch_size=2) == [{"noteId": 1}, {"noteId": 3}]
    assert [s["params"]["notes"] for s in sent] == [[1, 2], [3]]


def test_deck_query_escapes_quotes():
    assert deck_query('My "deck"') == '"deck:My \\"deck\\""'
