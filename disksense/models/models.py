"""Dataclasses shared across DiskSense modules."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(slots=True)
class ScanError:
    """A filesystem path that could not be scanned."""

    path: Path
    message: str


@dataclass(slots=True)
class FileEntry:
    """A scanned file and its size."""

    path: Path
    size_bytes: int

    @property
    def name(self) -> str:
        """Return the display name for the file."""

        return self.path.name


@dataclass(slots=True)
class FolderNode:
    """A folder in the scan tree."""

    path: Path
    size_bytes: int = 0
    files_count: int = 0
    folders_count: int = 0
    files: list[FileEntry] = field(default_factory=list)
    children: list["FolderNode"] = field(default_factory=list)

    @property
    def name(self) -> str:
        """Return a stable display name for drives and ordinary folders."""

        return self.path.name or str(self.path)


@dataclass(slots=True)
class FolderEntry:
    """Flattened folder summary used for largest-folder lists."""

    path: Path
    size_bytes: int
    files_count: int
    folders_count: int

    @property
    def name(self) -> str:
        """Return the display name for the folder."""

        return self.path.name or str(self.path)


@dataclass(slots=True)
class ScanMetrics:
    """Measured scanner statistics."""

    duration_seconds: float
    files_scanned: int
    folders_scanned: int
    largest_folder: FolderEntry | None
    largest_file: FileEntry | None

    @property
    def entries_scanned(self) -> int:
        """Return total filesystem entries scanned."""

        return self.files_scanned + self.folders_scanned

    @property
    def entries_per_second(self) -> float:
        """Return scan throughput."""

        if self.duration_seconds <= 0:
            return 0.0
        return self.entries_scanned / self.duration_seconds


@dataclass(slots=True)
class ScanResult:
    """Complete output from a filesystem scan."""

    root: FolderNode
    largest_files: list[FileEntry]
    largest_folders: list[FolderEntry]
    errors: list[ScanError]
    metrics: ScanMetrics
