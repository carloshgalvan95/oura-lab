"""The chart template stamps a synthetic brief and draws every registry class."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from oura_lab.canvas import CHART_CLASS, CHART_SPEC, StampError, stamp_canvas
from oura_lab.cli import main
from oura_lab.validate import lint_canvas, serialized_data_line

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "canvas" / "brief.tsx"
SPEC = ROOT / "docs" / "chart_spec.md"
FULL = Path(__file__).parent / "fixtures" / "synthetic_brief_charts.json"
QUIET = Path(__file__).parent / "fixtures" / "synthetic_brief_quiet.json"
_ATTR = re.compile(r'chart="([a-z_]+)"\s+type="([a-z]+)"\s+cls="([a-z_]+)"')
_CLASSES = {
    "trend",
    "derived",
    "balance",
    "forecast",
    "effect",
    "correlation",
    "dose_phase",
    "experiment",
}


def _load(path: Path) -> dict[str, object]:
    loaded: object = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(loaded, dict)
    return loaded


def test_chart_spec_matches_the_template_and_the_doc() -> None:
    """Every registry id maps to the type the template draws and the doc lists."""
    text = TEMPLATE.read_text(encoding="utf-8")
    found = {match.groups() for match in _ATTR.finditer(text)}
    expected = {(chart_id, CHART_SPEC[chart_id], CHART_CLASS[chart_id]) for chart_id in CHART_SPEC}
    assert found == expected
    assert set(CHART_CLASS.values()) == _CLASSES
    assert "stacked" not in CHART_SPEC.values()
    doc = SPEC.read_text(encoding="utf-8")
    assert "stacked" in doc
    for chart_id, chart_type in CHART_SPEC.items():
        assert f"| `{chart_id}` | `{CHART_CLASS[chart_id]}` | `{chart_type}` |" in doc
    assert "Quiet day" in text
    assert "early signal" in text
    assert "Bedtime" in text
    assert "Wake" in text
    assert "Resting heart rate z" in text


def test_fixtures_cover_every_class_and_the_template_lints() -> None:
    """Both fixtures validate, and the empty template lints."""
    from oura_lab.validate import validate_document

    full = _load(FULL)
    quiet = _load(QUIET)
    assert validate_document(full).ok
    assert validate_document(quiet).ok
    registry = full["registry"]
    assert isinstance(registry, list)
    classes = {item["cls"] for item in registry if isinstance(item, dict)}
    assert classes == _CLASSES
    assert lint_canvas(TEMPLATE.read_text(encoding="utf-8")).ok
    dashed = TEMPLATE.read_text(encoding="utf-8").replace("Method", "Method\u2013", 1)
    assert any("long dash" in issue.message for issue in lint_canvas(dashed).issues)
    table = TEMPLATE.read_text(encoding="utf-8").replace("import {", "import { Table, ", 1)
    assert any("Table" in issue.message for issue in lint_canvas(table).issues)


def test_stamp_canvas_replaces_one_data_line() -> None:
    """A valid brief replaces the DATA line and keeps the surrounding newline."""
    document = _load(QUIET)
    template = "const DATA = {} as unknown as Brief;\n"
    stamped = stamp_canvas(document, template)
    assert stamped.endswith("\n")
    assert lint_canvas(stamped).ok
    assert serialized_data_line(document) in stamped
    bare = stamp_canvas(document, "const DATA = {} as unknown as Brief;")
    assert bare == serialized_data_line(document)
    assert not bare.endswith("\n")


def test_stamp_canvas_refuses_a_bad_brief_or_template() -> None:
    """Validation, a missing DATA line, and a lint failure raise StampError."""
    document = _load(QUIET)
    with pytest.raises(StampError, match="JSON object"):
        stamp_canvas([], "const DATA = {} as unknown as Brief;\n")
    with pytest.raises(StampError, match="exactly one"):
        stamp_canvas(document, "const DATA = {} as unknown as Brief;\n" * 2)
    with pytest.raises(StampError, match="exactly one"):
        stamp_canvas(document, "const DATA = {};\n")
    dashed = "const DATA = {} as unknown as Brief;\nconst label = 'a\u2013b';\n"
    with pytest.raises(StampError, match="long dash"):
        stamp_canvas(document, dashed)


def test_canvas_command_stamps_both_fixtures(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The command writes a file that lint-canvas accepts, and refuses a bad brief."""
    for fixture in (FULL, QUIET):
        destination = tmp_path / f"{fixture.stem}.tsx"
        code = main(
            [
                "canvas",
                "--from",
                str(fixture),
                "--out",
                str(destination),
                "--template",
                str(TEMPLATE),
            ]
        )
        assert code == 0
        assert capsys.readouterr().out.strip() == "ok"
        assert main(["lint-canvas", str(destination)]) == 0
        assert capsys.readouterr().out.strip() == "ok"
        assert serialized_data_line(_load(fixture)) in destination.read_text(encoding="utf-8")
    broken = tmp_path / "broken.json"
    document = _load(FULL)
    verdict = document["verdict"]
    assert isinstance(verdict, dict)
    verdict["line"] = "This causes a flat line."
    broken.write_text(json.dumps(document), encoding="utf-8")
    kept = tmp_path / "kept.tsx"
    kept.write_text("keep\n", encoding="utf-8")
    refused = main(
        ["canvas", "--from", str(broken), "--out", str(kept), "--template", str(TEMPLATE)]
    )
    assert refused == 1
    assert "causal language" in capsys.readouterr().err
    assert kept.read_text(encoding="utf-8") == "keep\n"


def test_canvas_command_exit_codes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Unreadable input, a bad template, and a blocked write use the documented codes."""
    missing = tmp_path / "missing.json"
    assert main(["canvas", "--from", str(missing), "--out", str(tmp_path / "out.tsx")]) == 2
    assert "cannot read the brief file" in capsys.readouterr().err
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    invalid = main(
        [
            "canvas",
            "--from",
            str(broken),
            "--out",
            str(tmp_path / "out.tsx"),
            "--template",
            str(TEMPLATE),
        ]
    )
    assert invalid == 2
    assert "not valid JSON" in capsys.readouterr().err
    assert (
        main(
            [
                "canvas",
                "--from",
                str(QUIET),
                "--out",
                str(tmp_path / "out.tsx"),
                "--template",
                str(tmp_path / "missing.tsx"),
            ]
        )
        == 2
    )
    assert "cannot read the canvas template" in capsys.readouterr().err
    rules = tmp_path / "rules.json"
    rules.write_text("{", encoding="utf-8")
    monkeypatch.setenv("OURA_LAB_RULES_FILE", str(rules))
    bad_rules = main(
        [
            "canvas",
            "--from",
            str(QUIET),
            "--out",
            str(tmp_path / "out.tsx"),
            "--template",
            str(TEMPLATE),
        ]
    )
    assert bad_rules == 2
    assert "not valid JSON" in capsys.readouterr().err
    monkeypatch.delenv("OURA_LAB_RULES_FILE")
    dashed = tmp_path / "dashed.tsx"
    source = TEMPLATE.read_text(encoding="utf-8").replace("Method", "Method\u2013", 1)
    dashed.write_text(source, encoding="utf-8")
    refused_path = tmp_path / "refused.tsx"
    dashed_code = main(
        ["canvas", "--from", str(QUIET), "--out", str(refused_path), "--template", str(dashed)]
    )
    assert dashed_code == 1
    assert "long dash" in capsys.readouterr().err
    assert not refused_path.exists()
    folder = tmp_path / "folder"
    folder.mkdir()
    blocked = main(
        ["canvas", "--from", str(QUIET), "--out", str(folder), "--template", str(TEMPLATE)]
    )
    assert blocked == 2
    assert "cannot write the canvas file" in capsys.readouterr().err


def test_sections_use_heading_instead_of_title() -> None:
    """The kit Section prop is heading. A title prop fails the host check."""
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "<Section title=" not in text
    assert text.count("<Section heading=") == 15


def test_every_page_tag_has_a_title() -> None:
    """Page requires a title. A tag without one fails the host check."""
    text = TEMPLATE.read_text(encoding="utf-8")
    pages = re.findall(r"<Page\b[^>]*>", text)
    assert len(pages) == 2
    assert all("title=" in page for page in pages)
