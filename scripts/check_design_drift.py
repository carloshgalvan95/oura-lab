"""Regenerate tokens, Android colors, marks, and icon vectors, and fail if they changed.

This does not launch Chrome and does not rewrite PNG mocks. Run it from the
repository root:

    uv run python scripts/check_design_drift.py
"""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "design"
TOOLS = DESIGN / "tools"


def outputs() -> list[Path]:
    """Return the generated files the drift check owns."""
    paths = [
        DESIGN / "tokens" / "design-tokens.json",
        DESIGN / "tokens" / "tokens.css",
        DESIGN / "tokens" / "OuraLabTokens.kt",
        ROOT
        / "android"
        / "app"
        / "src"
        / "main"
        / "java"
        / "lab"
        / "oura"
        / "design"
        / "OuraLabTokens.kt",
        ROOT / "android" / "app" / "src" / "main" / "res" / "values" / "colors.xml",
        ROOT / "android" / "app" / "src" / "main" / "res" / "values-night" / "colors.xml",
        DESIGN / "palette" / "contrast.json",
        DESIGN / "palette" / "contrast_report.md",
    ]
    paths.extend(sorted((DESIGN / "mark").glob("*.svg")))
    paths.extend(sorted((DESIGN / "mark" / "concepts").glob("*.svg")))
    paths.extend(sorted((DESIGN / "icons").rglob("*.svg")))
    paths.extend(sorted((DESIGN / "icons").rglob("*.xml")))
    return paths


def digest(path: Path) -> str:
    """Return the SHA-256 hex digest of one file."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    """Regenerate the vector contract and compare it with the tree."""
    before = {path: digest(path) for path in outputs()}
    python = sys.executable
    steps = [
        [python, str(TOOLS / "palette.py")],
        [python, str(TOOLS / "build_tokens.py")],
        [python, str(TOOLS / "build_marks.py")],
        [python, str(TOOLS / "build_icons.py"), "--svg-only"],
    ]
    for step in steps:
        subprocess.run(step, check=True, cwd=TOOLS)
    changed = [path for path in outputs() if digest(path) != before[path]]
    if changed:
        print("design drift: regenerated files differ from the commit", file=sys.stderr)
        for path in changed:
            print(path.relative_to(ROOT), file=sys.stderr)
        return 1
    print(f"design drift: {len(before)} files match")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
