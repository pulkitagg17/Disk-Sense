"""Command-line entry point for DiskSense."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable
from pathlib import Path
from typing import TextIO

from disksense.models.models import FileEntry, FolderEntry, ScanError
from disksense.scanner.scanner import DiskScanner


def main(argv: list[str] | None = None, stdout: TextIO | None = None) -> int:
    """Run a scan and write a short terminal summary."""

    output = stdout or sys.stdout
    parser = argparse.ArgumentParser(
        prog="disksense",
        description="Scan a folder and show what is using disk space.",
    )
    parser.add_argument(
        "path",
        nargs="?",
        default=str(Path.cwd()),
        help="Folder or drive to scan. Defaults to the current directory.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=5,
        help="Maximum number of largest files and folders to show.",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        metavar="NAME",
        help="Folder name to skip. Can be used more than once.",
    )
    parser.add_argument(
        "--ext",
        action="append",
        default=[],
        metavar="EXT",
        help="Only include files with this extension, such as .log. Can be used more than once.",
    )
    parser.add_argument(
        "--mode",
        choices=("folder", "drive"),
        default="folder",
        help="Choose how the target should be interpreted: folder scan or full drive scan.",
    )
    args = parser.parse_args(argv)

    scan_path = Path(args.path).expanduser()
    result_limit = max(args.limit, 1)
    output.write(f"Scanning: {scan_path}\n")
    output.write(f"Scan mode: {args.mode}\n")
    result = DiskScanner().scan(
        scan_path,
        largest_limit=result_limit,
        progress_callback=_make_progress_callback(output),
        ignored_folder_names=args.ignore,
        file_extensions=args.ext,
    )
    output.write(f"Finished scan in {result.metrics.duration_seconds:.2f}s.\n\n")

    output.write(f"Scanned path: {scan_path}\n")
    output.write(f"Files scanned: {result.metrics.files_scanned}\n")
    output.write(f"Folders scanned: {result.metrics.folders_scanned}\n")
    output.write(f"Total size: {format_size(result.root.size_bytes)}\n")
    if result.errors:
        _write_warnings(output, result.errors)
    output.write("\nLargest files:\n")
    _write_file_entries(output, result.largest_files[:result_limit])
    output.write("\nLargest folders:\n")
    _write_folder_entries(output, result.largest_folders[:result_limit])
    return 0


def format_size(size_bytes: int) -> str:
    """Format bytes as a human-friendly size."""

    if size_bytes < 1024:
        unit = "byte" if size_bytes == 1 else "bytes"
        return f"{size_bytes} {unit}"

    size = float(size_bytes)
    for unit in ("KB", "MB", "GB", "TB"):
        size /= 1024
        if size < 1024 or unit == "TB":
            return f"{size:.1f} {unit}"

    return f"{size_bytes} bytes"


def _make_progress_callback(output: TextIO) -> Callable[[int, int], None]:
    last_reported = 0

    def progress(files_scanned: int, folders_scanned: int) -> None:
        nonlocal last_reported
        entries_scanned = files_scanned + folders_scanned
        if entries_scanned - last_reported < 500:
            return
        last_reported = entries_scanned
        output.write(
            f"  Scanned {files_scanned} files and {folders_scanned} folders...\n"
        )

    return progress


def _write_warnings(output: TextIO, errors: list[ScanError]) -> None:
    count = len(errors)
    label = "path" if count == 1 else "paths"
    output.write(f"Warning: skipped {count} inaccessible {label}.\n")
    for error in errors[:3]:
        output.write(f"  {error.path}: {error.message}\n")
    if count > 3:
        output.write(f"  ...and {count - 3} more.\n")


def _write_file_entries(output: TextIO, files: list[FileEntry]) -> None:
    if not files:
        output.write("  No files found.\n")
        return

    for index, file in enumerate(files, start=1):
        output.write(f"  {index}. {format_size(file.size_bytes):>10}  {file.path}\n")


def _write_folder_entries(output: TextIO, folders: list[FolderEntry]) -> None:
    if not folders:
        output.write("  No folders found.\n")
        return

    for index, folder in enumerate(folders, start=1):
        output.write(f"  {index}. {format_size(folder.size_bytes):>10}  {folder.path}\n")