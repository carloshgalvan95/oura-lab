"""The real snapshot producer for the sync job.

``WarehouseSnapshotBuilder`` reads the DuckDB warehouse that ``run_sync`` just
updated and builds the v1 snapshot with the brief engine. It runs the snapshot
validator before it returns, so a document that breaks a product rule is never
written to the store. This module imports DuckDB through the brief package, so
only the sync image may import it.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from oura_lab.backend.identity import Sub
from oura_lab.backend.ports import Clock
from oura_lab.brief.config import AnalyticsConfig
from oura_lab.brief.snapshot import build_snapshot
from oura_lab.config import DEFAULT_TIMEZONE
from oura_lab.validate import validate_snapshot

_MAX_REPORTED_ISSUES = 3


class SnapshotBuildError(Exception):
    """Raised when the built snapshot breaks a validator rule."""


class WarehouseSnapshotBuilder:
    """Builds the snapshot of one user from the synced warehouse.

    The snapshot carries no user id, so ``sub`` is accepted for the port and
    never read.
    """

    def __init__(
        self,
        clock: Clock,
        *,
        timezone: ZoneInfo | None = None,
        analytics: AnalyticsConfig | None = None,
    ) -> None:
        """Create a builder.

        Args:
            clock: Source of ``generated_at`` and of the brief slot.
            timezone: Zone for the slot and for day completeness. Defaults to
                the sync default.
            analytics: Neutral settings. None uses the generic defaults.
        """
        self._clock = clock
        self._timezone = ZoneInfo(DEFAULT_TIMEZONE) if timezone is None else timezone
        self._analytics = analytics

    def build(self, sub: Sub, warehouse: Path) -> dict[str, object]:
        """Return a validated v1 snapshot for the warehouse.

        Raises:
            SnapshotBuildError: When the document fails the snapshot validator.
            BriefError: When the warehouse cannot be read.
            SchemaError: When a required table or column is missing.
        """
        now = datetime.fromtimestamp(self._clock.now(), tz=UTC)
        document = build_snapshot(warehouse, self._timezone, now=now, analytics=self._analytics)
        result = validate_snapshot(document)
        if not result.ok:
            shown = "; ".join(issue.message for issue in result.issues[:_MAX_REPORTED_ISSUES])
            raise SnapshotBuildError(f"snapshot failed validation: {shown}")
        return document
