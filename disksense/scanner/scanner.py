"""Filesystem scanner for DiskSense."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from time import perf_counter

from disksense.models.models import (
    FileEntry,
    FolderEntry,
    FolderNode,
    ScanError,
    ScanMetrics,
    ScanResult,
)
from disksense.scanner.filesystem import file_size, list_directory


ProgressCallback = Callable[[int, int], None]


class DiskScanner:
    """Scan a drive or folder and aggregate disk usage."""

    def scan(
        self,
        root_path: Path | str | None = None,
        *,
        largest_limit: int = 50,
        progress_callback: ProgressCallback | None = None,
        ignored_folder_names: Iterable[str] | None = None,
        file_extensions: Iterable[str] | None = None,
    ) -> ScanResult:
        """Scan a filesystem root and return tree, rankings, errors, and metrics."""

        root = Path.cwd() if root_path is None else Path(root_path)
        ignored_names = self._normalize_folder_names(ignored_folder_names)
        allowed_extensions = self._normalize_extensions(file_extensions)
        start_time = perf_counter()
        errors: list[ScanError] = []
        largest_files: list[FileEntry] = []
        all_folders: list[FolderEntry] = []
        files_scanned = 0

        root_node, files_scanned = self._scan_folder(
            root,
            errors=errors,
            largest_files=largest_files,
            all_folders=all_folders,
            files_scanned=files_scanned,
            largest_limit=largest_limit,
            progress_callback=progress_callback,
            ignored_folder_names=ignored_names,
            file_extensions=allowed_extensions,
        )

        largest_folders = sorted(
            all_folders,
            key=lambda folder: folder.size_bytes,
            reverse=True,
        )[:largest_limit]
        largest_file = largest_files[0] if largest_files else None
        largest_folder = largest_folders[0] if largest_folders else None
        duration_seconds = perf_counter() - start_time

        metrics = ScanMetrics(
            duration_seconds=duration_seconds,
            files_scanned=files_scanned,
            folders_scanned=len(all_folders),
            largest_folder=largest_folder,
            largest_file=largest_file,
        )

        return ScanResult(
            root=root_node,
            largest_files=largest_files,
            largest_folders=largest_folders,
            errors=errors,
            metrics=metrics,
        )

    def _scan_folder(
        self,
        path: Path,
        *,
        errors: list[ScanError],
        largest_files: list[FileEntry],
        all_folders: list[FolderEntry],
        files_scanned: int,
        largest_limit: int,
        progress_callback: ProgressCallback | None,
        ignored_folder_names: set[str],
        file_extensions: set[str],
    ) -> tuple[FolderNode, int]:
        node = FolderNode(path=path)

        for entry in list_directory(path, errors):
            try:
                if entry.is_symlink():
                    continue
                if entry.is_dir():
                    if entry.name.lower() in ignored_folder_names:
                        continue
                    child, files_scanned = self._scan_folder(
                        entry,
                        errors=errors,
                        largest_files=largest_files,
                        all_folders=all_folders,
                        files_scanned=files_scanned,
                        largest_limit=largest_limit,
                        progress_callback=progress_callback,
                        ignored_folder_names=ignored_folder_names,
                        file_extensions=file_extensions,
                    )
                    node.children.append(child)
                    node.size_bytes += child.size_bytes
                    node.files_count += child.files_count
                    node.folders_count += child.folders_count + 1
                elif entry.is_file():
                    if file_extensions and entry.suffix.lower() not in file_extensions:
                        continue
                    size_bytes = file_size(entry, errors)
                    file_entry = FileEntry(path=entry, size_bytes=size_bytes)
                    node.files.append(file_entry)
                    node.size_bytes += size_bytes
                    node.files_count += 1
                    files_scanned += 1
                    self._remember_large_file(
                        largest_files,
                        file_entry,
                        largest_limit=largest_limit,
                    )
                    if progress_callback is not None:
                        progress_callback(files_scanned, len(all_folders))
            except (PermissionError, OSError) as exc:
                errors.append(ScanError(path=entry, message=str(exc)))

        node.children.sort(key=lambda child: child.size_bytes, reverse=True)
        node.files.sort(key=lambda file: file.size_bytes, reverse=True)

        all_folders.append(
            FolderEntry(
                path=path,
                size_bytes=node.size_bytes,
                files_count=node.files_count,
                folders_count=node.folders_count,
            )
        )
        if progress_callback is not None:
            progress_callback(files_scanned, len(all_folders))

        return node, files_scanned

    def _remember_large_file(
        self,
        largest_files: list[FileEntry],
        file_entry: FileEntry,
        *,
        largest_limit: int,
    ) -> None:
        largest_files.append(file_entry)
        largest_files.sort(key=lambda file: file.size_bytes, reverse=True)
        del largest_files[largest_limit:]

    def _normalize_folder_names(self, names: Iterable[str] | None) -> set[str]:
        return {name.strip().lower() for name in names or [] if name.strip()}

    def _normalize_extensions(self, extensions: Iterable[str] | None) -> set[str]:
        normalized: set[str] = set()
        for extension in extensions or []:
            value = extension.strip().lower()
            if not value:
                continue
            if not value.startswith("."):
                value = f".{value}"
            normalized.add(value)
        return normalized