"""Smoke test for the package version."""

from __future__ import annotations

from oura_lab import __version__


def test_version_is_placeholder() -> None:
    """The skeleton version stays at 0.0.0 until a release."""
    assert __version__ == "0.0.0"
