"""Single-process lock for a sync run.

POSIX uses ``fcntl.flock``. Windows uses ``msvcrt.locking``. A second acquire
while the lock is held fails immediately with a clear error.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path
from types import TracebackType
from typing import Protocol, cast

from oura_lab.storage import prepare_data_dir


class LockError(Exception):
    """Raised when the sync lock cannot be acquired."""


class ProcessLock:
    """A non-blocking exclusive lock backed by a file in the data directory."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._fd: int | None = None

    def acquire(self) -> None:
        """Acquire the lock.

        Raises:
            LockError: When this object already holds the lock, or another
                process holds it.
        """
        if self._fd is not None:
            raise LockError("lock is already held")
        prepare_data_dir(self.path.parent)
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        try:
            if os.name == "posix":
                os.chmod(self.path, 0o600)
            _acquire_fd(fd)
        except Exception:
            os.close(fd)
            raise
        self._fd = fd

    def release(self) -> None:
        """Release the lock. Does nothing when the lock is not held."""
        fd = self._fd
        if fd is None:
            return
        self._fd = None
        try:
            _release_fd(fd)
        finally:
            os.close(fd)

    def __enter__(self) -> ProcessLock:
        self.acquire()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.release()


def _acquire_fd(fd: int) -> None:
    if sys.platform == "win32":  # pragma: no cover
        _acquire_windows(fd)  # pragma: no cover
        return  # pragma: no cover
    _acquire_posix(fd)


def _release_fd(fd: int) -> None:
    if sys.platform == "win32":  # pragma: no cover
        _release_windows(fd)  # pragma: no cover
        return  # pragma: no cover
    _release_posix(fd)


def _acquire_posix(fd: int) -> None:
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise LockError("another sync is already running") from None


def _release_posix(fd: int) -> None:
    import fcntl

    fcntl.flock(fd, fcntl.LOCK_UN)


class _WindowsLocks(Protocol):
    """The slice of ``msvcrt`` this lock uses."""

    LK_NBLCK: int
    LK_UNLCK: int

    def locking(self, fd: int, mode: int, nbytes: int) -> None:
        """Lock or unlock bytes in a file."""


def _windows_locks() -> _WindowsLocks:  # pragma: no cover
    import msvcrt

    return cast(_WindowsLocks, msvcrt)


def _acquire_windows(fd: int) -> None:  # pragma: no cover
    if os.lseek(fd, 0, os.SEEK_END) == 0:
        os.write(fd, b"\0")
    os.lseek(fd, 0, os.SEEK_SET)
    locks = _windows_locks()
    try:
        locks.locking(fd, locks.LK_NBLCK, 1)
    except OSError:
        raise LockError("another sync is already running") from None


def _release_windows(fd: int) -> None:  # pragma: no cover
    os.lseek(fd, 0, os.SEEK_SET)
    locks = _windows_locks()
    try:
        locks.locking(fd, locks.LK_UNLCK, 1)
    except OSError:
        return
