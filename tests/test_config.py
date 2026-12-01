"""Settings come from the environment and hide secrets."""

from __future__ import annotations

from pathlib import Path

import pytest
from tests.support import CLIENT_ID, CLIENT_SECRET

from oura_lab.config import DATABASE_FILENAME, ConfigError, load_data_location, load_settings


def _env(tmp_path: Path) -> dict[str, str]:
    return {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": str(tmp_path / "data"),
    }


def test_defaults_and_repr_hide_secrets(tmp_path: Path) -> None:
    """Empty optional variables use defaults, and repr omits secrets."""
    settings = load_settings(_env(tmp_path))
    assert settings.client_id == CLIENT_ID
    assert settings.overlap_days == 3
    assert str(settings.timezone) == "UTC"
    assert settings.user_agent == "oura-lab/0.0.0"
    assert settings.include_personal_info is False
    assert settings.data_dir == tmp_path / "data"
    rendered = repr(settings)
    assert CLIENT_ID not in rendered
    assert CLIENT_SECRET not in rendered


def test_optional_values_are_read() -> None:
    """Timezone, overlap, user agent, and the personal info flag are read."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_TIMEZONE": "Asia/Tokyo",
        "OURA_OVERLAP_DAYS": "4",
        "OURA_USER_AGENT": "synthetic-ua/1",
        "OURA_INCLUDE_PERSONAL_INFO": "yes",
    }
    settings = load_settings(env)
    assert settings.data_dir == Path("relative-data")
    assert str(settings.timezone) == "Asia/Tokyo"
    assert settings.overlap_days == 4
    assert settings.user_agent == "synthetic-ua/1"
    assert settings.include_personal_info is True


def test_missing_secret_names_the_variable_only() -> None:
    """A missing secret fails without echoing the client id."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": "  ",
        "OURA_DATA_DIR": "relative-data",
    }
    with pytest.raises(ConfigError, match="OURA_CLIENT_SECRET is required") as caught:
        load_settings(env)
    assert CLIENT_ID not in str(caught.value)


def test_invalid_timezone_does_not_echo_the_value() -> None:
    """An unknown timezone is rejected without repeating the value."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_TIMEZONE": "Not/AZone",
    }
    with pytest.raises(ConfigError, match="OURA_TIMEZONE is not a valid timezone") as caught:
        load_settings(env)
    assert "Not/AZone" not in str(caught.value)


@pytest.mark.parametrize("raw", ["0", "-1", "3.5", "no"])
def test_overlap_must_be_a_positive_integer(raw: str) -> None:
    """Zero, fractions, and words are rejected."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_OVERLAP_DAYS": raw,
    }
    with pytest.raises(ConfigError, match="OURA_OVERLAP_DAYS must be a positive integer"):
        load_settings(env)


def test_user_agent_must_be_one_line() -> None:
    """A user agent with a newline is rejected."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_USER_AGENT": "bad\nvalue",
    }
    with pytest.raises(ConfigError, match="OURA_USER_AGENT must be a single line"):
        load_settings(env)


@pytest.mark.parametrize("raw", ["true", "TRUE", "on", "1"])
def test_personal_info_flag_accepts_true(raw: str) -> None:
    """Common true spellings enable personal_info."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_INCLUDE_PERSONAL_INFO": raw,
    }
    assert load_settings(env).include_personal_info is True


@pytest.mark.parametrize("raw", ["false", "no", "off", "0"])
def test_personal_info_flag_accepts_false(raw: str) -> None:
    """Common false spellings leave personal_info disabled."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_INCLUDE_PERSONAL_INFO": raw,
    }
    assert load_settings(env).include_personal_info is False


def test_data_location_does_not_read_secrets(tmp_path: Path) -> None:
    """The warehouse path needs the data directory and not the client secret."""
    database, timezone = load_data_location(
        {"OURA_DATA_DIR": str(tmp_path), "OURA_TIMEZONE": "Asia/Tokyo"}
    )
    assert database == tmp_path / DATABASE_FILENAME
    assert str(timezone) == "Asia/Tokyo"
    with pytest.raises(ConfigError, match="OURA_DATA_DIR is required"):
        load_data_location({})


def test_personal_info_flag_rejects_unknown_text() -> None:
    """An unknown flag value fails instead of defaulting to off."""
    env = {
        "OURA_CLIENT_ID": CLIENT_ID,
        "OURA_CLIENT_SECRET": CLIENT_SECRET,
        "OURA_DATA_DIR": "relative-data",
        "OURA_INCLUDE_PERSONAL_INFO": "maybe",
    }
    with pytest.raises(ConfigError, match="OURA_INCLUDE_PERSONAL_INFO must be true or false"):
        load_settings(env)
