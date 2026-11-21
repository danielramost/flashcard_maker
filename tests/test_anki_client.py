import json

import httpx
import pytest

from flashcard_maker import anki_client


def make_client(handler):
    return anki_client.AnkiClient(
        "http://anki.test", 5, transport=httpx.MockTransport(handler)
    )


def ok(result):
    return httpx.Response(200, json={"result": result, "error": None})


def test_invoke_sends_versioned_payload():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return ok(["A"])

    with make_client(handler) as client:
        assert client.deck_names() == ["A"]
    assert sent == [{"action": "deckNames", "version": 6}]


def test_params_are_sent():
    sent = []

    def handler(request):
        sent.append(json.loads(request.content))
        return ok([1])

    with make_client(handler) as client:
        client.find_notes("deck:X")
    assert sent[0]["params"] == {"query": "deck:X"}


def test_error_field_raises():
    client = make_client(
        lambda r: httpx.Response(200, json={"result": None, "error": "boom"})
    )
    with pytest.raises(anki_client.AnkiConnectError, match="boom"):
        client.version()


def test_unreachable_gives_helpful_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(anki_client.AnkiConnectError, match="Is Anki running"):
        make_client(handler).version()


def test_timeout_gives_helpful_error():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(anki_client.AnkiConnectError, match="Cannot reach"):
        make_client(handler).version()


def test_http_error_status_raises():
    client = make_client(lambda r: httpx.Response(500))
    with pytest.raises(anki_client.AnkiConnectError):
        client.version()


def test_invalid_json_raises():
    client = make_client(lambda r: httpx.Response(200, content=b"not json"))
    with pytest.raises(anki_client.AnkiConnectError, match="invalid JSON"):
        client.version()


def test_iter_notes_info_is_lazy_batches_and_skips_missing():
    sent = []
    responses = [[{"noteId": 1}, {}], [{"noteId": 3}]]

    def handler(request):
        sent.append(json.loads(request.content)["params"]["notes"])
        return ok(responses.pop(0))

    with make_client(handler) as client:
        it = client.iter_notes_info([1, 2, 3], batch_size=2)
        assert sent == []  # Nothing fetched until iterated.
        assert next(it) == {"noteId": 1}
        assert sent == [[1, 2]]  # Second batch not requested yet.
        assert list(it) == [{"noteId": 3}]
    assert sent == [[1, 2], [3]]


def test_deck_query_escapes_quotes():
    assert anki_client.deck_query('My "deck"') == '"deck:My \\"deck\\""'
