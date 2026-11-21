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
