"""Small filesystem helpers for scanning."""

from __future__ import annotations

from pathlib import Path

from disksense.models.models import ScanError


def list_directory(path: Path, errors: list[ScanError]) -> list[Path]:
    """Return directory entries, recording inaccessible paths as scan errors."""

    try:
        return list(path.iterdir())
    except (PermissionError, OSError) as exc:
        errors.append(ScanError(path=path, message=str(exc)))
        return []


def file_size(path: Path, errors: list[ScanError]) -> int:
    """Return a file size in bytes, recording files that cannot be inspected."""

    try:
        return path.stat().st_size
    except (PermissionError, OSError) as exc:
        errors.append(ScanError(path=path, message=str(exc)))
        return 0
