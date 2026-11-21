import json

import httpx
import pytest

from flashcard_maker import anki_client
from flashcard_maker import notes


def rpc_ok(request, result):
    return httpx.Response(
        200,
        json={
            "jsonrpc": "2.0",
            "id": json.loads(request.content)["id"],
            "result": result,
        },
    )


def rpc_error(request, code, message, error_type):
    return httpx.Response(
        200,
        json={
            "jsonrpc": "2.0",
            "id": json.loads(request.content)["id"],
            "error": {
                "code": code,
                "message": message,
                "data": {"type": error_type},
            },
        },
    )


def make_client(handler):
    return anki_client.AnkiClient(
        "http://anki.test/", 5, transport=httpx.MockTransport(handler)
    )


def raw_note(
    note_id, german="eins", name="Zahlen", modified="2026-10-26T20:10:00.000Z"
):
    return {
        "id": str(note_id),
        "noteType": {"id": "7", "name": name},
        "fields": {"Digit": "1", "German": german},
        "tags": ["a", "b"],
        "cardIds": [str(note_id)],
        "modifiedAt": modified,
    }


def test_call_sends_json_rpc_to_v1_endpoint():
    seen = []

    def handler(request):
        seen.append((str(request.url), json.loads(request.content)))
        return rpc_ok(request, "pong")

    with make_client(handler) as client:
        assert client.call("some.method", a=1) == "pong"
        client.call("other.method")
    (url, first), (_, second) = seen
    assert url == "http://anki.test/api/v1"  # Trailing slash handled.
    assert first == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "some.method",
        "params": {"a": 1},
    }
    assert second["id"] == 2 and second["params"] == {}


def test_error_object_raises_with_message_and_type():
    client = make_client(
        lambda r: rpc_error(r, 1013, "Invalid search: oops", "invalidSearch")
    )
    with pytest.raises(anki_client.AnkiConnectError) as exc:
        client.call("notes.search", query="x")
    assert "Invalid search: oops" in str(exc.value)
    assert "[invalidSearch]" in str(exc.value)
    assert "notes.search" in str(exc.value)


def test_unreachable_gives_helpful_error():
    def handler(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(anki_client.AnkiConnectError, match="Is Anki running"):
        make_client(handler).call("x")


def test_timeout_gives_helpful_error():
    def handler(request):
        raise httpx.ReadTimeout("slow")

    with pytest.raises(anki_client.AnkiConnectError, match="Cannot reach"):
        make_client(handler).call("x")


def test_http_error_status_raises():
    client = make_client(lambda r: httpx.Response(500))
    with pytest.raises(anki_client.AnkiConnectError):
        client.call("x")


def test_invalid_json_raises():
    client = make_client(lambda r: httpx.Response(200, content=b"not json"))
    with pytest.raises(anki_client.AnkiConnectError, match="invalid JSON"):
        client.call("x")


def test_non_object_response_raises():
    client = make_client(lambda r: httpx.Response(200, json=["nope"]))
    with pytest.raises(anki_client.AnkiConnectError, match="unexpected"):
        client.call("x")


def test_mismatched_id_raises():
    client = make_client(
        lambda r: httpx.Response(
            200, json={"jsonrpc": "2.0", "id": 999, "result": 1}
        )
    )
    with pytest.raises(anki_client.AnkiConnectError, match="malformed"):
        client.call("x")


def test_api_major_and_deck_names():
    def handler(request):
        method = json.loads(request.content)["method"]
        if method == "api.describe":
            return rpc_ok(request, {"apiMajor": 1})
        assert method == "decks.list"
        return rpc_ok(
            request,
            [
                {
                    "id": "1",
                    "name": "Default",
                    "kind": "normal",
                    "presetId": "1",
                },
                {
                    "id": "2",
                    "name": "Zahlen",
                    "kind": "normal",
                    "presetId": "1",
                },
            ],
        )

    with make_client(handler) as client:
        assert client.api_major() == 1
        assert client.deck_names() == ["Default", "Zahlen"]


def test_iter_notes_pages_lazily_and_converts():
    calls = []
    pages = {
        None: {"ids": ["1", "2"], "nextCursor": "c1"},
        "c1": {"ids": ["3"], "nextCursor": None},
    }

    def handler(request):
        body = json.loads(request.content)
        calls.append((body["method"], body["params"]))
        if body["method"] == "notes.search":
            return rpc_ok(request, pages[body["params"].get("cursor")])
        items = [
            {"index": i, "result": raw_note(note_id)}
            for i, note_id in enumerate(body["params"]["ids"])
        ]
        return rpc_ok(request, {"items": items})

    with make_client(handler) as client:
        it = client.iter_notes('"deck:Zahlen"', page_size=2)
        assert calls == []  # Lazy: nothing requested yet.
        first = next(it)
        assert [m for m, _ in calls] == ["notes.search", "notes.getMany"]
        rest = list(it)
    assert [n.note_id for n in [first, *rest]] == [1, 2, 3]
    assert calls[0] == ("notes.search", {"query": '"deck:Zahlen"', "limit": 2})
    assert calls[2] == (
        "notes.search",
        {"query": '"deck:Zahlen"', "limit": 2, "cursor": "c1"},
    )
    assert first.model == "Zahlen"
    assert first.tags == ("a", "b")
    assert first.fields == {"Digit": "1", "German": "eins"}
    assert first.modified_epoch == 1793045400


def test_iter_notes_with_no_results_makes_one_request():
    calls = []

    def handler(request):
        calls.append(json.loads(request.content)["method"])
        return rpc_ok(request, {"ids": [], "nextCursor": None})

    with make_client(handler) as client:
        assert list(client.iter_notes("x")) == []
    assert calls == ["notes.search"]


def get_many_handler(items_for):
    def handler(request):
        body = json.loads(request.content)
        if body["method"] == "notes.search":
            return rpc_ok(request, {"ids": ["1", "2"], "nextCursor": None})
        return rpc_ok(request, {"items": items_for()})

    return handler


def test_iter_notes_skips_notes_deleted_since_search():
    missing = {
        "index": 0,
        "error": {
            "code": 1001,
            "message": "gone",
            "data": {"type": "notFound"},
        },
    }
    handler = get_many_handler(
        lambda: [missing, {"index": 1, "result": raw_note(2)}]
    )
    with make_client(handler) as client:
        assert [n.note_id for n in client.iter_notes("x")] == [2]


def test_iter_notes_raises_on_other_per_item_errors():
    broken = {
        "index": 0,
        "error": {"code": 1012, "message": "disk", "data": {"type": "ioError"}},
    }
    handler = get_many_handler(lambda: [broken])
    with (
        make_client(handler) as client,
        pytest.raises(anki_client.AnkiConnectError, match=r"disk.*ioError"),
    ):
        list(client.iter_notes("x"))


def test_stale_cursor_mid_iteration_surfaces_as_error():
    def handler(request):
        body = json.loads(request.content)
        if body["method"] == "notes.getMany":
            return rpc_ok(
                request, {"items": [{"index": 0, "result": raw_note(1)}]}
            )
        if "cursor" in body["params"]:
            return rpc_error(request, 1014, "cursor is stale", "staleCursor")
        return rpc_ok(request, {"ids": ["1"], "nextCursor": "c"})

    with make_client(handler) as client:
        it = client.iter_notes("x")
        assert next(it).note_id == 1
        with pytest.raises(anki_client.AnkiConnectError, match="staleCursor"):
            next(it)


def test_deck_query_escapes_quotes():
    assert anki_client.deck_query('My "deck"') == '"deck:My \\"deck\\""'


def test_create_note_type_payload():
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return rpc_ok(request, {"id": "1"})

    templates = [notes.CardTemplate("T1", "{{A}}", "{{B}}")]
    with make_client(handler) as client:
        client.create_note_type("NT", ["A", "B"], templates, "css!")
    assert seen[0]["method"] == "noteTypes.create"
    assert seen[0]["params"] == {
        "name": "NT",
        "fields": [{"name": "A"}, {"name": "B"}],
        "templates": [
            {"name": "T1", "questionHtml": "{{A}}", "answerHtml": "{{B}}"}
        ],
        "css": "css!",
    }


def test_note_type_names_and_fields():
    def handler(request):
        body = json.loads(request.content)
        if body["method"] == "noteTypes.list":
            return rpc_ok(request, [{"id": "1", "name": "Basic"}])
        assert body["params"] == {"noteType": {"name": "Basic"}}
        return rpc_ok(
            request, {"fields": [{"name": "Front"}, {"name": "Back"}]}
        )

    with make_client(handler) as client:
        assert client.note_type_names() == ["Basic"]
        assert client.note_type_field_names("Basic") == ["Front", "Back"]


def test_create_notes_batches_atomically_and_returns_ids():
    batches = []

    def handler(request):
        body = json.loads(request.content)
        batches.append(body["params"])
        items = [
            {"index": i, "result": {"noteId": str(100 + len(batches) * 10 + i)}}
            for i, _ in enumerate(body["params"]["notes"])
        ]
        return rpc_ok(request, {"items": items})

    new = [notes.NewNote("NT", "D", {"F": str(i)}, ("t",)) for i in range(5)]
    with make_client(handler) as client:
        ids = client.create_notes(new, batch_size=2)
    assert [len(b["notes"]) for b in batches] == [2, 2, 1]
    assert all(b["atomic"] is True for b in batches)
    assert batches[0]["notes"][0] == {
        "noteType": {"name": "NT"},
        "deck": {"name": "D"},
        "fields": {"F": "0"},
        "tags": ["t"],
    }
    assert len(ids) == 5 and all(isinstance(i, int) for i in ids)


def test_create_notes_raises_on_rejected_note():
    def handler(request):
        return rpc_error(request, 1002, "duplicate: 7", "validationFailed")

    new = [notes.NewNote("NT", "D", {"F": "7"})]
    with (
        make_client(handler) as client,
        pytest.raises(anki_client.AnkiConnectError, match="duplicate: 7"),
    ):
        client.create_notes(new)


def test_create_notes_raises_on_item_error():
    def handler(request):
        item = {
            "index": 0,
            "error": {
                "code": 1002,
                "message": "empty",
                "data": {"type": "validationFailed"},
            },
        }
        return rpc_ok(request, {"items": [item]})

    with (
        make_client(handler) as client,
        pytest.raises(anki_client.AnkiConnectError, match="empty"),
    ):
        client.create_notes([notes.NewNote("NT", "D", {"F": ""})])


def batch_failure(request):
    issue = {"type": "duplicate", "message": "dup in batch"}
    note_error = {
        "code": 1002,
        "message": "Invalid note.",
        "data": {
            "type": "validationFailed",
            "details": {"valid": False, "issues": [issue]},
        },
    }
    details = {"items": [{"index": 1, "error": note_error}]}
    return rpc_error_with_details(request, details)


def rpc_error_with_details(request, details):
    return httpx.Response(
        200,
        json={
            "jsonrpc": "2.0",
            "id": json.loads(request.content)["id"],
            "error": {
                "code": 1002,
                "message": "Atomic batch validation failed.",
                "data": {"type": "validationFailed", "details": details},
            },
        },
    )


def test_batch_failure_message_names_the_offending_note():
    with (
        make_client(batch_failure) as client,
        pytest.raises(
            anki_client.AnkiConnectError,
            match=r"note 1: duplicate \(dup in batch\)",
        ),
    ):
        client.create_notes([notes.NewNote("NT", "D", {"F": "x"})] * 2)
