import pytest

from flashcard_maker import cli
from flashcard_maker import config


@pytest.fixture
def env(monkeypatch, tmp_path):
    # Never read the developer's real .env during tests.
    monkeypatch.setattr(config.dotenv, "load_dotenv", lambda *a, **k: False)
    values = {
        "ANKICONNECT_URL": "http://anki.test",
        "ANKICONNECT_TIMEOUT_SECONDS": "5",
        "DB_PATH": str(tmp_path / "db.sqlite"),
        "MANAGED_DECKS": "Zahlen",
    }
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    return values


def test_incomplete_config_is_reported(monkeypatch, env, capsys):
    monkeypatch.delenv("DB_PATH")
    assert cli.main(["status"]) == 1
    assert "DB_PATH is not set" in capsys.readouterr().err


def test_sync_requires_migration_first(env, capsys):
    assert cli.main(["sync"]) == 1
    assert "flashcard-maker migrate" in capsys.readouterr().err


def test_migrate_then_status(env, capsys):
    assert cli.main(["status"]) == 0
    assert "Schema version: 0" in capsys.readouterr().out
    assert cli.main(["migrate"]) == 0
    assert "Migrated schema from version 0 to 1" in capsys.readouterr().out
    assert cli.main(["migrate"]) == 0
    assert "already at version 1" in capsys.readouterr().out
    assert cli.main(["status"]) == 0
    out = capsys.readouterr().out
    assert "Last sync:      never" in out
    assert "Zahlen: 0 notes" in out


class FakeAnkiForCli:
    instances = []

    def __init__(self, url, timeout_seconds):
        self.decks = []
        self.created = []
        FakeAnkiForCli.instances.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return None

    def deck_names(self):
        return list(self.decks)

    def note_type_names(self):
        return []

    def iter_notes(self, query):
        return iter(())

    def create_note_type(self, *args):
        self.created.append("type")

    def create_deck(self, name):
        self.created.append("deck")

    def create_notes(self, new_notes):
        self.created.append(f"{len(new_notes)} notes")
        return list(range(len(new_notes)))


@pytest.fixture
def fake_anki(monkeypatch):
    FakeAnkiForCli.instances = []
    monkeypatch.setattr(cli.anki_client, "AnkiClient", FakeAnkiForCli)
    return FakeAnkiForCli


def test_zahlen_preview_writes_nothing(env, fake_anki, capsys):
    assert cli.main(["migrate"]) == 0
    assert cli.main(["zahlen", "preview"]) == 0
    out = capsys.readouterr().out
    assert "101 to create" in out
    assert fake_anki.instances[-1].created == []


def test_zahlen_push_requires_confirmation_when_not_a_terminal(
    env, fake_anki, capsys
):
    cli.main(["migrate"])
    assert cli.main(["zahlen", "push"]) == 1
    assert "--yes" in capsys.readouterr().err
    assert fake_anki.instances[-1].created == []


def test_zahlen_push_aborts_on_no(env, fake_anki, monkeypatch, capsys):
    cli.main(["migrate"])
    monkeypatch.setattr(cli.sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    assert cli.main(["zahlen", "push"]) == 1
    assert "nothing written" in capsys.readouterr().out
    assert fake_anki.instances[-1].created == []


def test_zahlen_push_yes_creates_everything(env, fake_anki, capsys):
    cli.main(["migrate"])
    assert cli.main(["zahlen", "push", "--yes"]) == 0
    assert fake_anki.instances[-1].created == ["type", "deck", "101 notes"]
    assert "Created 101 notes" in capsys.readouterr().out
