"""Tests for filesystem scanning."""

from __future__ import annotations

import os
import unittest
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from disksense.main import format_size, main
from disksense.scanner.scanner import DiskScanner
#remember to test

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]


class DiskScannerTests(unittest.TestCase):
    def test_scan_builds_tree_and_metrics(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            documents = root / "documents"
            cache = root / "cache"
            documents.mkdir()
            cache.mkdir()
            (documents / "report.pdf").write_bytes(b"a" * 120)
            (cache / "preview.bin").write_bytes(b"b" * 45)
            (root / "notes.txt").write_bytes(b"c" * 15)

            result = DiskScanner().scan(root, largest_limit=10)

        self.assertEqual(result.root.size_bytes, 180)
        self.assertEqual(result.metrics.files_scanned, 3)
        self.assertEqual(result.metrics.folders_scanned, 3)
        self.assertEqual(result.metrics.largest_file.name, "report.pdf")
        self.assertEqual(result.metrics.largest_folder.path, root)
        self.assertGreater(result.metrics.entries_per_second, 0)
        self.assertEqual([child.name for child in result.root.children], ["documents", "cache"])
        self.assertEqual(result.errors, [])

    def test_largest_limit_is_respected(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            for index in range(5):
                (root / f"file-{index}.bin").write_bytes(b"x" * (index + 1))

            result = DiskScanner().scan(root, largest_limit=2)

        self.assertEqual(len(result.largest_files), 2)
        self.assertEqual([file.size_bytes for file in result.largest_files], [5, 4])

    def test_scan_can_ignore_folder_names(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            cache = root / "cache"
            cache.mkdir()
            (cache / "preview.bin").write_bytes(b"x" * 100)
            (root / "keep.txt").write_bytes(b"y" * 10)

            result = DiskScanner().scan(root, ignored_folder_names={"cache"})

        self.assertEqual(result.root.size_bytes, 10)
        self.assertEqual(result.metrics.files_scanned, 1)
        self.assertEqual(result.root.children, [])

    def test_scan_can_filter_by_file_extension(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            (root / "keep.log").write_bytes(b"x" * 10)
            (root / "skip.tmp").write_bytes(b"y" * 100)

            result = DiskScanner().scan(root, file_extensions={".log"})

        self.assertEqual(result.root.size_bytes, 10)
        self.assertEqual(result.metrics.files_scanned, 1)
        self.assertEqual(result.largest_files[0].name, "keep.log")

    def test_scanner_default_path_is_current_directory(self) -> None:
        original_cwd = Path.cwd()
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            (root / "local.txt").write_bytes(b"a" * 12)
            os.chdir(root)
            try:
                result = DiskScanner().scan()
            finally:
                os.chdir(original_cwd)

        self.assertEqual(result.root.path, root)
        self.assertEqual(result.metrics.files_scanned, 1)

    def test_cli_prints_useful_summary_for_path(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            (root / "small.txt").write_bytes(b"a" * 10)
            (root / "large.bin").write_bytes(b"b" * 2048)
            output = StringIO()

            exit_code = main([str(root)], stdout=output)

        summary = output.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn(f"Scanning: {root}", summary)
        self.assertIn("Finished scan", summary)
        self.assertIn(f"Scanned path: {root}", summary)
        self.assertIn("Files scanned: 2", summary)
        self.assertIn("Folders scanned: 1", summary)
        self.assertIn("Total size: 2.0 KB", summary)
        self.assertIn("Largest files:", summary)
        self.assertIn("Largest folders:", summary)
        self.assertIn("large.bin", summary)

    def test_cli_warns_when_paths_are_skipped(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            missing_path = Path(temp_dir) / "missing"
            output = StringIO()

            exit_code = main([str(missing_path)], stdout=output)

        summary = output.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("Warning: skipped 1 inaccessible path", summary)
        self.assertIn(str(missing_path), summary)

    def test_cli_supports_small_practical_filters(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            cache = root / "cache"
            cache.mkdir()
            (cache / "cached.log").write_bytes(b"x" * 4096)
            (root / "report.txt").write_bytes(b"y" * 2048)
            (root / "notes.log").write_bytes(b"z" * 1024)
            output = StringIO()

            exit_code = main(
                [str(root), "--limit", "1", "--ignore", "cache", "--ext", ".txt"],
                stdout=output,
            )

        summary = output.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("report.txt", summary)
        self.assertNotIn("notes.log", summary)
        self.assertNotIn("cached.log", summary)
        self.assertIn("Files scanned: 1", summary)

    def test_cli_supports_explicit_scan_modes(self) -> None:
        with TemporaryDirectory(dir=WORKSPACE_ROOT) as temp_dir:
            root = Path(temp_dir)
            output = StringIO()

            exit_code = main([str(root), "--mode", "folder"], stdout=output)

        summary = output.getvalue()
        self.assertEqual(exit_code, 0)
        self.assertIn("Scan mode: folder", summary)

    def test_packaging_exposes_console_command(self) -> None:
        import tomllib

        pyproject_path = WORKSPACE_ROOT / "pyproject.toml"
        metadata = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))

        self.assertEqual(metadata["project"]["name"], "disksense")
        self.assertEqual(metadata["project"]["scripts"]["disksense"], "disksense.main:main")

    def test_readme_explains_install_and_usage(self) -> None:
        readme_path = WORKSPACE_ROOT / "README.md"
        readme = readme_path.read_text(encoding="utf-8")

        self.assertIn("pip install -e .", readme)
        self.assertIn("python -m disksense", readme)
        self.assertIn("disksense", readme)
    def test_format_size_uses_friendly_units(self) -> None:
        self.assertEqual(format_size(512), "512 bytes")
        self.assertEqual(format_size(1024), "1.0 KB")
        self.assertEqual(format_size(1024 * 1024), "1.0 MB")


if __name__ == "__main__":
    unittest.main()