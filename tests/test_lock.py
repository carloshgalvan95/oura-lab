"""The process lock fails while it is held and can be taken again after release."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from tests.support import CLIENT_ID, CLIENT_SECRET

from oura_lab.lock import LockError, ProcessLock


def _child(data_dir: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["OURA_CLIENT_ID"] = CLIENT_ID
    env["OURA_CLIENT_SECRET"] = CLIENT_SECRET
    env["OURA_DATA_DIR"] = str(data_dir)
    return subprocess.run(
        [sys.executable, "-m", "oura_lab", "sync"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        timeout=20,
    )


def test_second_acquire_fails_until_release(tmp_path: Path) -> None:
    """A second process cannot take the lock, and it can after release."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    lock = ProcessLock(data_dir / "sync.lock")
    lock.acquire()
    try:
        held = _child(data_dir)
        assert held.returncode == 1
        assert "another sync is already running" in held.stderr
        assert CLIENT_SECRET not in held.stderr
    finally:
        lock.release()
    released = _child(data_dir)
    assert released.returncode == 3
    assert "token file is missing" in released.stderr
    assert "another sync is already running" not in released.stderr
    assert CLIENT_SECRET not in released.stderr


def test_flock_failure_closes_the_descriptor(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An OS error from the lock call becomes a lock error."""
    import fcntl

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("busy")

    monkeypatch.setattr(fcntl, "flock", fail)
    lock = ProcessLock(tmp_path / "sync.lock")
    with pytest.raises(LockError, match="another sync is already running"):
        lock.acquire()
    assert lock._fd is None


def test_same_object_cannot_acquire_twice(tmp_path: Path) -> None:
    """Acquiring an already held lock on the same object fails."""
    lock = ProcessLock(tmp_path / "sync.lock")
    lock.acquire()
    with pytest.raises(LockError, match="lock is already held"):
        lock.acquire()
    lock.release()
    lock.release()
    lock.acquire()
    lock.release()


def test_context_manager_releases(tmp_path: Path) -> None:
    """Leaving the context manager releases the lock."""
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    with ProcessLock(data_dir / "sync.lock"):
        held = _child(data_dir)
        assert held.returncode == 1
    released = _child(data_dir)
    assert released.returncode == 3
    assert "token file is missing" in released.stderr
