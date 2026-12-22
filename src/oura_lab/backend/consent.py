"""The consent rule shared by the handlers and the sync job."""

from __future__ import annotations

from oura_lab.backend.identity import Sub
from oura_lab.backend.ports import ConsentRecord, UserTable


def current_consent(table: UserTable, sub: Sub, text_version: str) -> ConsentRecord | None:
    """Return the stored consent when it accepts the current text version.

    Args:
        table: The user table.
        sub: The caller's subject.
        text_version: The version of the consent text now in force.

    Returns:
        The record, or None when there is none or it accepted another version.
    """
    record = table.get_consent(sub)
    if record is None or record.text_version != text_version:
        return None
    return record
