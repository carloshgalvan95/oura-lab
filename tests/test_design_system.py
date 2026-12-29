"""The design folder is the visual contract: tokens, contrast, vectors, and hashes."""

from __future__ import annotations

import hashlib
import json
import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "design"
SVG = "{http://www.w3.org/2000/svg}"


def _walk(node: object) -> list[dict[str, object]]:
    found: list[dict[str, object]] = []
    if isinstance(node, dict):
        if "$type" in node and "$value" in node:
            found.append(node)
        for child in node.values():
            found.extend(_walk(child))
    elif isinstance(node, list):
        for child in node:
            found.extend(_walk(child))
    return found


def test_tokens_match_css_and_compose() -> None:
    """Every color, space, radius, and type size in the outputs comes from design-tokens.json."""
    tokens = json.loads((DESIGN / "tokens" / "design-tokens.json").read_text(encoding="utf-8"))
    css = (DESIGN / "tokens" / "tokens.css").read_text(encoding="utf-8").lower()
    kotlin = (DESIGN / "tokens" / "OuraLabTokens.kt").read_text(encoding="utf-8").lower()
    assert tokens["$description"]
    scoped = {
        "color": tokens["color"],
        "space": tokens["space"],
        "radius": tokens["radius"],
        "stroke": tokens["stroke"],
        "typography": tokens["typography"],
    }
    for item in _walk(scoped):
        kind = item["$type"]
        value = item["$value"]
        if kind == "color" and isinstance(value, dict) and "hex" in value:
            hex_value = str(value["hex"]).lower().removeprefix("#")
            red, green, blue = (int(hex_value[i : i + 2], 16) for i in (0, 2, 4))
            assert f"#{hex_value}" in css or f"{red} {green} {blue}" in css
            alpha = float(value.get("alpha", 1.0))
            prefix = f"{round(alpha * 255):02x}" if alpha < 1.0 else "ff"
            assert f"0x{prefix}{hex_value}" in kotlin or f"alpha = {alpha:g}f" in kotlin
        elif kind == "dimension" and isinstance(value, dict):
            number = value["value"]
            text = str(int(number)) if float(number).is_integer() else str(number)
            assert re.search(rf"(?<![\d.]){re.escape(text)}px", css)
            assert re.search(rf"(?<![\d.]){re.escape(text)}\.dp", kotlin)
        elif kind == "typography" and isinstance(value, dict):
            size = value["fontSize"]
            assert isinstance(size, dict)
            assert f"{size['value']}px" in css


def test_palette_contrast_thresholds() -> None:
    """Ink text on a tile stays at 4.5:1, and graphics marked pass-3:1 stay at 3:1."""
    report = json.loads((DESIGN / "palette" / "contrast.json").read_text(encoding="utf-8"))
    text_on_tile = 0
    graphics = 0
    for theme in report["themes"].values():
        for check in theme["checks"]:
            if (
                check["kind"] == "text"
                and check["bg"] == "tile"
                and check["fg"]
                in {
                    "ink",
                    "ink-2",
                    "ink-3",
                }
            ):
                assert check["ratio"] >= 4.5
                assert check["status"] == "AA"
                text_on_tile += 1
            if check["kind"] == "graphic" and check["status"] == "pass-3:1":
                assert check["ratio"] >= 3.0
                graphics += 1
    assert text_on_tile == 6
    assert graphics > 0


def test_mark_alphas_keep_the_dark_opacity_floor() -> None:
    """Raw points, the early-signal hatch and the no-reading mark stay at 3:1 on tile and well."""
    report = json.loads((DESIGN / "palette" / "contrast.json").read_text(encoding="utf-8"))
    tokens = json.loads((DESIGN / "tokens" / "design-tokens.json").read_text(encoding="utf-8"))
    expected = {
        "light": {"raw-point": 0.85, "early-hatch": 0.82, "no-reading": 0.85},
        "dark": {"raw-point": 0.82, "early-hatch": 0.78, "no-reading": 0.82},
    }
    for theme, marks in expected.items():
        for name, alpha in marks.items():
            assert tokens["color"][theme]["data"][name]["$value"]["alpha"] == alpha
            rows = [
                c
                for c in report["themes"][theme]["checks"]
                if c["fg"] == name and c["kind"] == "graphic"
            ]
            assert {row["bg"] for row in rows} == {"tile", "well"}
            assert all(row["ratio"] >= 3.0 for row in rows)


def test_svg_marks_and_icons_are_well_formed() -> None:
    """Every mark and icon SVG parses, and the shipped mark is the enso."""
    paths = list((DESIGN / "mark").rglob("*.svg")) + list((DESIGN / "icons").rglob("*.svg"))
    assert paths
    for path in paths:
        root = ET.fromstring(path.read_text(encoding="utf-8"))
        assert root.tag == f"{SVG}svg"
    mark = (DESIGN / "mark" / "oura-lab-mark-color-light.svg").read_text(encoding="utf-8")
    assert "M34.2 45.4" not in mark
    concept = (DESIGN / "mark" / "concepts" / "A_enso_signal.svg").read_text(encoding="utf-8")
    assert concept.split("<path", 1)[1].split("/>", 1)[0] in mark


def test_visual_manifest_matches_files() -> None:
    """SHA-256 lines for mocks, marks, icons, and fonts match the tree."""
    manifest = (DESIGN / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
    expected: list[str] = []
    for folder in ("mocks", "mark", "icons", "fonts"):
        for path in sorted((DESIGN / folder).rglob("*")):
            if path.is_file():
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                expected.append(f"{digest}  {path.relative_to(DESIGN).as_posix()}")
    generated = (
        ROOT
        / "android"
        / "app"
        / "src"
        / "main"
        / "java"
        / "lab"
        / "oura"
        / "design"
        / "OuraLabTokens.kt"
    )
    digest = hashlib.sha256(generated.read_bytes()).hexdigest()
    expected.append(f"{digest}  {Path(os.path.relpath(generated, DESIGN)).as_posix()}")
    assert manifest == expected


def test_chips_and_destructive_button_keep_text_at_aa() -> None:
    """Zone chips, the trend pill and the clay button carry words, so each pair reaches 4.5:1."""
    report = json.loads((DESIGN / "palette" / "contrast.json").read_text(encoding="utf-8"))
    wanted = {"chip-recover", "chip-hold", "chip-push", "chip-trend", "clay"}
    for name, theme in report["themes"].items():
        rows = [c for c in theme["checks"] if c["bg"] in wanted and c["kind"] == "text"]
        assert {row["bg"] for row in rows} == wanted, name
        assert all(row["ratio"] >= 4.5 for row in rows), name


def test_dark_well_is_recessed_below_its_card() -> None:
    """In dark the plot well is darker than the tile it sits in, so charts read as pressed in."""
    tokens = json.loads((DESIGN / "tokens" / "design-tokens.json").read_text(encoding="utf-8"))
    dark = tokens["color"]["dark"]
    light = tokens["color"]["light"]
    assert dark["well"]["$value"]["hex"] < dark["tile"]["$value"]["hex"]
    assert light["well"]["$value"]["hex"] < light["tile"]["$value"]["hex"]
    assert dark["card-rim"]["$value"]["alpha"] > 0
    assert light["card-rim"]["$value"].get("alpha", 1.0) == 0


def test_bundled_fraunces_is_static_so_no_optical_axes_are_set() -> None:
    """The app packages static Fraunces instances. A variable font would need FontVariation axes."""
    for name in ("Fraunces-Medium-latin.ttf", "Fraunces-SemiBold-latin.ttf"):
        data = (DESIGN / "fonts" / name).read_bytes()
        table_count = int.from_bytes(data[4:6], "big")
        tags = {data[12 + 16 * i : 16 + 16 * i] for i in range(table_count)}
        assert b"fvar" not in tags, f"{name} became variable: set opsz, SOFT and WONK in the app"
