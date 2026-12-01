"""Context rows stay null when a day has no input, and bad files are rejected."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import duckdb
import pytest

from oura_lab.cli import main
from oura_lab.context import ContextError, build_context_view, load_context
from oura_lab.storage import connect

DAY = date(2024, 6, 3)
OTHER = date(2024, 6, 4)


def _write(directory: Path, name: str, payload: object) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    (directory / name).write_text(json.dumps(payload), encoding="utf-8")


def _database(tmp_path: Path) -> Path:
    path = tmp_path / "oura.duckdb"
    connection = connect(path)
    connection.execute("CREATE TABLE sample_day (day DATE)")
    connection.execute("INSERT INTO sample_day VALUES (?), (?)", [DAY, OTHER])
    connection.close()
    return path


def test_a_day_without_context_stays_null(tmp_path: Path) -> None:
    """A left join does not turn a missing context day into zero."""
    directory = tmp_path / "context"
    _write(
        directory,
        "calendar.json",
        {"days": [{"day": "2024-06-03", "events": 2, "minutes": 90}]},
    )
    _write(directory, "tags.json", {"days": [{"day": "2024-06-03", "tags": ["Habit A"]}]})
    _write(directory, "weight.json", {"days": [{"day": "2024-06-03", "kg": 70.4}]})
    _write(directory, "dose.json", {"days": [{"day": "2024-06-03", "label": "Cycle A"}]})
    _write(directory, "experiment.json", {"days": [{"day": "2024-06-03", "code": "window-a"}]})
    path = _database(tmp_path)
    assert build_context_view(path, directory) == (1, 0)
    connection = connect(path)
    rows = connection.execute(
        """
        SELECT sample_day.day, v_context.calendar_events, v_context.calendar_minutes,
               v_context.tags, v_context.weight_kg, v_context.dose_label,
               v_context.experiment_code
        FROM sample_day
        LEFT JOIN v_context ON v_context.day = sample_day.day
        ORDER BY sample_day.day
        """
    ).fetchall()
    connection.close()
    assert rows[0][0] == DAY
    assert rows[0][1:] == (2, 90, '["Habit A"]', 70.4, "Cycle A", "window-a")
    assert rows[1][0] == OTHER
    assert rows[1][1:] == (None, None, None, None, None, None)


def test_a_source_can_be_absent_and_the_other_day_stays_null(tmp_path: Path) -> None:
    """Only the files that exist contribute columns. The rest stay null."""
    directory = tmp_path / "context"
    _write(directory, "weight.json", {"days": [{"day": "2024-06-04", "kg": 70}]})
    loaded = load_context(directory)
    rows = loaded.days
    assert loaded.unnamed_tags == 0
    assert len(rows) == 1
    assert rows[0].day == OTHER
    assert rows[0].weight_kg == 70.0
    assert rows[0].calendar_events is None
    assert rows[0].tags is None
    assert rows[0].dose_label is None
    path = _database(tmp_path)
    assert build_context_view(path, directory) == (1, 0)


@pytest.mark.parametrize(
    ("name", "payload", "match"),
    [
        ("calendar.json", [], "must be a JSON object"),
        ("calendar.json", {"title": []}, "unknown key 'title'"),
        ("calendar.json", {"days": [{"day": "2024-06-03", "events": 1}]}, "minutes"),
        ("calendar.json", {"days": [{"day": "2024-06-03", "events": 1, "minutes": -1}]}, "minutes"),
        (
            "calendar.json",
            {"days": [{"day": "2024-06-03", "events": True, "minutes": 1}]},
            "events",
        ),
        ("calendar.json", {"days": [{"day": "nope", "events": 1, "minutes": 1}]}, "date"),
        ("calendar.json", {"days": [{"day": 1, "events": 1, "minutes": 1}]}, "date"),
        ("weight.json", {"days": [{"day": "2024-06-03", "kg": True}]}, "positive"),
        (
            "calendar.json",
            {
                "days": [
                    {"day": "2024-06-03", "events": 1, "minutes": 1},
                    {"day": "2024-06-03", "events": 1, "minutes": 1},
                ]
            },
            "repeated day",
        ),
        (
            "dose.json",
            {"days": [{"day": "2024-06-03", "label": "A", "amount": 1}]},
            "unknown key 'amount'",
        ),
        ("weight.json", {"days": [{"day": "2024-06-03", "kg": 0}]}, "positive"),
        ("experiment.json", {"days": [{"day": "2024-06-03", "code": "a note"}]}, "invalid code"),
        ("calendar.json", {"days": "nope"}, "days must be a list"),
        ("tags.json", {"days": "nope"}, "days must be a list"),
        ("tags.json", {"days": ["nope"]}, "must be an object"),
        ("tag_labels.json", [], "must be a JSON object"),
        ("tag_labels.json", {"extra": {}}, "unknown key 'extra'"),
        ("dose.json", {"days": [{"day": "2024-06-03", "label": "bad!"}]}, "invalid label"),
        ("tag_labels.json", {"labels": {"code": "bad!"}}, "invalid label"),
        ("tag_labels.json", {"labels": {"": "Habit A"}}, "invalid code"),
        ("tag_labels.json", {"labels": {"code": 1}}, "invalid label"),
        ("tag_labels.json", {"labels": []}, "labels must be an object"),
    ],
)
def test_bad_context_shapes_are_rejected(
    tmp_path: Path,
    name: str,
    payload: object,
    match: str,
) -> None:
    """A wrong key or a wrong value names the problem and does not build the view."""
    directory = tmp_path / "context"
    _write(directory, name, payload)
    with pytest.raises(ContextError, match=match):
        load_context(directory)


def test_invalid_json_and_a_missing_database_fail(tmp_path: Path) -> None:
    """Broken JSON is an input error. A missing warehouse is a database error."""
    directory = tmp_path / "context"
    directory.mkdir()
    (directory / "calendar.json").write_text("{", encoding="utf-8")
    with pytest.raises(ContextError, match="not valid JSON"):
        load_context(directory)
    with pytest.raises(ContextError, match="context directory is missing"):
        load_context(tmp_path / "missing")
    broken = tmp_path / "not-a-dir"
    broken.write_text("x", encoding="utf-8")
    (tmp_path / "file-context").mkdir()
    nested = tmp_path / "file-context" / "calendar.json"
    nested.mkdir()
    with pytest.raises(ContextError, match="cannot be read"):
        load_context(tmp_path / "file-context")
    path = tmp_path / "no-database.duckdb"
    with pytest.raises(ContextError, match="missing") as caught:
        build_context_view(path, directory)
    assert caught.value.exit_code == 3


def test_tag_labels_accents_uuid_aliases_and_unnamed(tmp_path: Path) -> None:
    """Tags keep a stable short form. Invalid values become unnamed."""
    directory = tmp_path / "context"
    uuid_a = "11111111-2222-3333-4444-555555555555"
    uuid_b = "1111aaaa-2222-3333-4444-666666666666"
    mapped = "22222222-3333-4444-5555-666666666666"
    long_label = "A" * 32
    too_long = "B" * 33
    _write(
        directory,
        "tag_labels.json",
        {"labels": {"tag_generic_walk": "Habit A", mapped: "Habit B"}},
    )
    _write(
        directory,
        "tags.json",
        {
            "days": [
                {
                    "day": "2024-06-03",
                    "tags": [
                        "Niño",
                        long_label,
                        too_long,
                        uuid_a,
                        uuid_a,
                        "bad!",
                        1,
                        "tag_generic_walk",
                        mapped,
                    ],
                },
                {"day": "2024-06-04", "tags": [uuid_b, "habit-a"]},
            ]
        },
    )
    loaded = load_context(directory)
    assert loaded.unnamed_tags == 3
    by_day = {item.day: item.tags for item in loaded.days}
    assert by_day[date(2024, 6, 3)] == (
        "Niño",
        long_label,
        "unnamed",
        "custom-11111111",
        "custom-11111111",
        "unnamed",
        "unnamed",
        "Habit A",
        "Habit B",
    )
    assert by_day[date(2024, 6, 4)] == ("custom-1111aaaa", "habit-a")
    path = _database(tmp_path)
    assert build_context_view(path, directory) == (2, 3)
    connection = connect(path)
    stored = connection.execute("SELECT tags FROM v_context ORDER BY day").fetchall()
    connection.close()
    assert too_long not in stored[0][0]
    assert "bad!" not in stored[0][0]


def test_uuid_alias_is_the_same_in_either_order(tmp_path: Path) -> None:
    """The same UUID keeps one alias. A shared 8 hex prefix uses the full form."""
    uuid_a = "11111111-2222-3333-4444-555555555555"
    uuid_b = "11111111-aaaa-3333-4444-666666666666"
    uuid_c = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee"
    full_a = "custom-11111111222233334444555555555555"
    full_b = "custom-11111111aaaa33334444666666666666"
    short_c = "custom-aaaaaaaa"

    def tags_for(order: list[str]) -> tuple[str, ...]:
        directory = tmp_path / order[0][:8]
        _write(directory, "tags.json", {"days": [{"day": "2024-06-03", "tags": order}]})
        loaded = load_context(directory)
        assert loaded.days[0].tags is not None
        return loaded.days[0].tags

    forward = [uuid_a, uuid_b, uuid_c, uuid_a.upper(), uuid_c.lower()]
    backward = [uuid_c.upper(), uuid_b, uuid_a.lower(), uuid_a, uuid_c]
    assert tags_for(forward) == (full_a, full_b, short_c, full_a, short_c)
    assert tags_for(backward) == (short_c, full_b, full_a, full_a, short_c)


def test_an_unreadable_context_file_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A file that cannot be read is an input error."""
    directory = tmp_path / "context"
    _write(directory, "calendar.json", {"days": []})

    def boom(self: Path, encoding: str = "utf-8") -> str:
        raise OSError("nope")

    monkeypatch.setattr(Path, "read_text", boom)
    with pytest.raises(ContextError, match="cannot be read"):
        load_context(directory)


def test_numeric_and_database_edges(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A non-number weight, a failed open, and a failed write are errors."""
    from oura_lab.context import _kg
    from oura_lab.storage import StorageError

    with pytest.raises(ContextError, match="positive"):
        _kg(True)
    with pytest.raises(ContextError, match="positive"):
        _kg(float("nan"))
    directory = tmp_path / "context"
    _write(directory, "tags.json", {"days": [{"day": "2024-06-03", "tags": "Habit A"}]})
    with pytest.raises(ContextError, match="tags must be a list"):
        load_context(directory)
    _write(directory, "tags.json", {"days": [{"day": "2024-06-03", "tags": []}]})
    path = _database(tmp_path)

    def explode(database: Path) -> object:
        raise StorageError("data directory cannot be created")

    monkeypatch.setattr("oura_lab.context.connect", explode)
    with pytest.raises(ContextError, match="cannot be opened") as opened:
        build_context_view(path, directory)
    assert opened.value.exit_code == 3

    def broken_view(connection: object, rows: object) -> None:
        raise duckdb.Error("nope")

    monkeypatch.setattr("oura_lab.context.connect", connect)
    monkeypatch.setattr("oura_lab.context._replace_view", broken_view)
    with pytest.raises(ContextError, match="cannot be written") as written:
        build_context_view(path, directory)
    assert written.value.exit_code == 3


def test_context_command_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command writes the view and reports configuration and database failures."""
    monkeypatch.delenv("OURA_DATA_DIR", raising=False)
    monkeypatch.delenv("OURA_LAB_CONTEXT_DIR", raising=False)
    assert main(["context"]) == 2
    assert "OURA_DATA_DIR is required" in capsys.readouterr().err
    data = tmp_path / "data"
    data.mkdir()
    monkeypatch.setenv("OURA_DATA_DIR", str(data))
    assert main(["context"]) == 2
    assert "OURA_LAB_CONTEXT_DIR is required" in capsys.readouterr().err
    directory = tmp_path / "context"
    _write(directory, "tags.json", {"days": [{"day": "2024-06-03", "tags": []}]})
    assert main(["context", "--dir", str(directory)]) == 3
    assert "missing" in capsys.readouterr().err
    path = _database(tmp_path)
    path.rename(data / "oura.duckdb")
    monkeypatch.setenv("OURA_LAB_CONTEXT_DIR", str(directory))
    assert main(["context"]) == 0
    assert capsys.readouterr().out.strip() == "context days 1\nunnamed tags 0"
    assert main(["context", "--dir", str(tmp_path / "nope")]) == 2
    assert "context directory is missing" in capsys.readouterr().err
