import pathlib

import pytest

from flashcard_maker import config

VALID = {
    "ANKICONNECT_URL": "http://localhost:8765",
    "ANKICONNECT_TIMEOUT_SECONDS": "12.5",
    "DB_PATH": "data/x.sqlite",
    "MANAGED_DECKS": "Zahlen, German Playlist ,",
}


def test_valid_config():
    cfg = config.Config.from_mapping(VALID)
    assert cfg.ankiconnect_url == "http://localhost:8765"
    assert cfg.ankiconnect_timeout_seconds == 12.5
    assert cfg.db_path == pathlib.Path("data/x.sqlite")
    assert cfg.managed_decks == ("Zahlen", "German Playlist")


@pytest.mark.parametrize("missing", sorted(VALID))
def test_each_variable_is_required(missing):
    env = {k: v for k, v in VALID.items() if k != missing}
    with pytest.raises(config.ConfigError, match=f"{missing} is not set"):
        config.Config.from_mapping(env)


def test_blank_value_counts_as_missing():
    with pytest.raises(config.ConfigError, match="DB_PATH is not set"):
        config.Config.from_mapping({**VALID, "DB_PATH": "   "})


def test_all_problems_reported_together():
    with pytest.raises(config.ConfigError) as exc:
        config.Config.from_mapping({})
    for name in VALID:
        assert name in str(exc.value)


@pytest.mark.parametrize("bad", ["abc", "0", "-3"])
def test_timeout_must_be_positive_number(bad):
    with pytest.raises(config.ConfigError, match="positive number"):
        config.Config.from_mapping(
            {**VALID, "ANKICONNECT_TIMEOUT_SECONDS": bad}
        )


def test_decks_must_not_be_only_separators():
    with pytest.raises(config.ConfigError, match="no deck names"):
        config.Config.from_mapping({**VALID, "MANAGED_DECKS": " , ,"})
