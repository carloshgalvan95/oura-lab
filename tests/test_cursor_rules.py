"""Project rules must have frontmatter and must not carry forbidden strings."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / ".cursor" / "rules"

EXPECTED = {
    "00-project-context.mdc",
    "01-privacy-and-secrets.mdc",
    "02-git-and-prs.mdc",
    "03-python-style.mdc",
    "04-testing.mdc",
    "05-analytics-and-claims.mdc",
    "06-docs-and-adrs.mdc",
    "07-agent-workflow.mdc",
}

ALWAYS = {
    "00-project-context.mdc",
    "01-privacy-and-secrets.mdc",
    "02-git-and-prs.mdc",
    "07-agent-workflow.mdc",
}


def forbidden_substrings() -> tuple[str, ...]:
    """Return strings that a rule file must not contain.

    Returns:
        Host-path and long-dash needles, built at runtime.
    """
    return (
        "/" + "home" + "/" + "box",
        "/" + "workspace",
        "\u2014",
        "\u2013",
    )


def parse_frontmatter(text: str) -> dict[str, str]:
    """Parse a flat YAML frontmatter block.

    Args:
        text: Full text of a rule file.

    Returns:
        A mapping of frontmatter keys to raw values, quotes removed.

    Raises:
        ValueError: When the frontmatter is missing or a line has no key.
    """
    if not text.startswith("---\n"):
        raise ValueError("opening frontmatter is missing")
    end = text.find("\n---\n", 4)
    if end < 0:
        raise ValueError("closing frontmatter is missing")
    parsed: dict[str, str] = {}
    for raw in text[4:end].splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            raise ValueError(f"frontmatter line has no key: {raw}")
        key, value = line.split(":", 1)
        parsed[key.strip()] = value.strip().strip("\"'")
    return parsed


def test_every_rule_has_valid_frontmatter() -> None:
    """Each rule has a description, and either alwaysApply or globs is set."""
    paths = sorted(RULES.glob("*.mdc"))
    assert {path.name for path in paths} == EXPECTED
    for path in paths:
        text = path.read_text(encoding="utf-8")
        meta = parse_frontmatter(text)
        description = meta.get("description", "").strip()
        assert description, path.name
        always_set = bool(meta.get("alwaysApply", "").strip())
        globs_set = bool(meta.get("globs", "").strip())
        assert always_set or globs_set, path.name
        if path.name in ALWAYS:
            assert meta.get("alwaysApply", "").lower() == "true"
        else:
            assert globs_set
        for needle in forbidden_substrings():
            assert needle not in text, path.name
