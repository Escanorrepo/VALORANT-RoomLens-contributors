# -*- coding: utf-8 -*-
"""更新包下载与校验的单测（不联网）。"""
from __future__ import annotations

import hashlib
import tempfile
import unittest
from pathlib import Path

from roomcode import updater


class UpdaterTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.file = self.dir / "pkg.bin"
        self.file.write_bytes(b"roomlens-test-payload" * 10)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_sha256_matches_hashlib(self) -> None:
        expected = hashlib.sha256(self.file.read_bytes()).hexdigest()
        self.assertEqual(updater.sha256_file(str(self.file)), expected)

    def test_sha256_missing_file(self) -> None:
        self.assertEqual(updater.sha256_file(str(self.dir / "nope.bin")), "")

    def test_verify_ok_without_digest(self) -> None:
        ok, why = updater.verify_package(str(self.file))
        self.assertTrue(ok, why)

    def test_verify_size_mismatch(self) -> None:
        ok, why = updater.verify_package(str(self.file), size=999)
        self.assertFalse(ok)
        self.assertIn("大小不符", why)

    def test_verify_sha_mismatch(self) -> None:
        ok, why = updater.verify_package(str(self.file), sha256="f" * 64)
        self.assertFalse(ok)
        self.assertIn("SHA256", why)

    def test_verify_sha_match(self) -> None:
        digest = hashlib.sha256(self.file.read_bytes()).hexdigest()
        ok, why = updater.verify_package(str(self.file), sha256=digest.upper())
        self.assertTrue(ok, why)

    def test_verify_missing_file(self) -> None:
        ok, why = updater.verify_package(str(self.dir / "absent.exe"))
        self.assertFalse(ok)
        self.assertIn("不存在", why)

    def test_file_version_reads_real_exe(self) -> None:
        exe = Path(r"C:\Windows\System32\notepad.exe")
        if not exe.exists():
            self.skipTest("no notepad")
        version = updater.file_version(str(exe))
        self.assertRegex(version, r"^\d+\.\d+\.\d+\.\d+$")

    def test_file_version_on_plain_file(self) -> None:
        self.assertEqual(updater.file_version(str(self.file)), "")

    def test_human_size(self) -> None:
        self.assertEqual(updater.human_size(0), "0 B")
        self.assertEqual(updater.human_size(2048), "2 KB")
        self.assertEqual(updater.human_size(5 * 1024 * 1024), "5.0 MB")

    def test_download_rejects_empty_url(self) -> None:
        self.assertFalse(updater.download("", str(self.dir / "x.bin")))

    def test_download_from_file_url(self) -> None:
        src = self.dir / "src.bin"
        src.write_bytes(b"Z" * 5000)
        dest = self.dir / "dl" / "out.bin"
        seen: list[tuple[int, int]] = []
        ok = updater.download(
            src.as_uri(), str(dest), 5000,
            lambda done, total: seen.append((done, total)),
            retries=0,
        )
        self.assertTrue(ok)
        self.assertEqual(dest.read_bytes(), b"Z" * 5000)
        self.assertTrue(seen)
        self.assertEqual(seen[-1][0], 5000)

    def test_download_replaces_broken_part(self) -> None:
        src = self.dir / "src2.bin"
        src.write_bytes(b"Q" * 3000)
        dest = self.dir / "dl2" / "out.bin"
        part = Path(str(dest) + ".part")
        part.parent.mkdir(parents=True, exist_ok=True)
        part.write_bytes(b"wrong-prefix")
        ok = updater.download(src.as_uri(), str(dest), 3000, retries=0)
        self.assertTrue(ok)
        self.assertEqual(dest.read_bytes(), b"Q" * 3000)

    def test_cleanup_parts(self) -> None:
        part = self.dir / "a.exe.part"
        part.write_bytes(b"x")
        keep = self.dir / "b.exe"
        keep.write_bytes(b"y")
        updater.cleanup_parts(str(self.dir))
        self.assertFalse(part.exists())
        self.assertTrue(keep.exists())
