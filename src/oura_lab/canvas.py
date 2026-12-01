"""Stamp a validated brief into the chart template.

The template keeps one empty DATA line. Stamping replaces that line with
``serialized_data_line`` and refuses to return text when the brief fails
validation or the result fails the canvas lint.
"""

from __future__ import annotations

import re

from oura_lab.validate import (
    DATA_PREFIX,
    Rules,
    lint_canvas,
    serialized_data_line,
    validate_document,
)

# Primary chart type for each registry id the brief engine emits.
# ``experiment`` is columns (night hours by adherence), not a scatter.
# ``stacked`` is a contract type with no registry class yet.
CHART_SPEC: dict[str, str] = {
    "fatigue": "line",
    "zlines": "line",
    "stress_balance": "columns",
    "sleep_goal": "columns",
    "regularity": "scatter",
    "forecast": "line",
    "forest": "bars",
    "lagmap": "heatmap",
    "dose": "line",
    "weight": "scatter",
    "experiment": "columns",
}
CHART_CLASS: dict[str, str] = {
    "fatigue": "trend",
    "zlines": "trend",
    "stress_balance": "derived",
    "sleep_goal": "balance",
    "regularity": "derived",
    "forecast": "forecast",
    "forest": "effect",
    "lagmap": "correlation",
    "dose": "dose_phase",
    "weight": "trend",
    "experiment": "experiment",
}
_DATA_LINE = re.compile(r"^const DATA = .+ as unknown as Brief;\s*$")


class StampError(Exception):
    """Raised when a brief or a stamped canvas fails a check.

    ``messages`` are safe to print. Callers leave the destination untouched.
    """

    def __init__(self, messages: tuple[str, ...]) -> None:
        self.messages = messages
        super().__init__(messages[0])


def stamp_canvas(
    document: object,
    template: str,
    *,
    rules: Rules | None = None,
) -> str:
    """Return template text with ``document`` written into the DATA line.

    Args:
        document: A brief object.
        template: Canvas source whose DATA line is still the empty placeholder,
            or any single DATA line.
        rules: Validator patterns. Defaults to the neutral rules.

    Returns:
        The stamped canvas source.

    Raises:
        StampError: When ``document`` fails validation, the template does not
            have exactly one DATA line, or the stamped text fails the lint.
    """
    result = validate_document(document, rules=rules)
    if not result.ok:
        raise StampError(tuple(issue.message for issue in result.issues))
    stamped = _replace_data_line(template, document)
    lint = lint_canvas(stamped)
    if not lint.ok:
        raise StampError(tuple(issue.message for issue in lint.issues))
    return stamped


def _replace_data_line(template: str, document: object) -> str:
    pieces = template.splitlines(keepends=True)
    indexes = [index for index, line in enumerate(pieces) if _DATA_LINE.match(line)]
    if template.count(DATA_PREFIX) != 1 or len(indexes) != 1:
        raise StampError(
            ("canvas must contain exactly one line shaped const DATA = ... as unknown as Brief;",)
        )
    piece = pieces[indexes[0]]
    ending = "\n" if piece.endswith("\n") else ""
    pieces[indexes[0]] = serialized_data_line(document) + ending
    return "".join(pieces)
