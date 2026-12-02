"""Write SHA-256 hashes for the visual contract files.

The manifest covers mocks, marks, icons, fonts, and the generated Compose token file.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

DESIGN = Path(__file__).resolve().parents[1] / "design"
FOLDERS = ("mocks", "mark", "icons", "fonts")
GENERATED = (
    DESIGN.parent
    / "android"
    / "app"
    / "src"
    / "main"
    / "java"
    / "lab"
    / "oura"
    / "design"
    / "OuraLabTokens.kt",
)
OUT = DESIGN / "MANIFEST.sha256"


def rows() -> list[str]:
    """Return sorted `hash  path` lines for the visual contract."""
    lines: list[str] = []
    for folder in FOLDERS:
        for path in sorted((DESIGN / folder).rglob("*")):
            if not path.is_file():
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            lines.append(f"{digest}  {path.relative_to(DESIGN).as_posix()}")
    for path in GENERATED:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {Path(os.path.relpath(path, DESIGN)).as_posix()}")
    return lines


def main() -> None:
    """Write design/MANIFEST.sha256."""
    OUT.write_text("\n".join(rows()) + "\n", encoding="utf-8")
    print(f"wrote {OUT.name} ({len(rows())} files)")


if __name__ == "__main__":
    main()
