import os
import pathlib
import tempfile
import unittest

from scanner.diskpulse_engine import (
    classify_category,
    is_protected_path,
    run_root_scan_pipeline,
)


class DiskPulsePythonEngineTests(unittest.TestCase):
    def test_protected_sip_paths(self) -> None:
        self.assertTrue(is_protected_path("/System/Library/CoreServices"))
        self.assertTrue(is_protected_path("/usr/bin/python3"))
        self.assertFalse(is_protected_path("/Users/utkarsh/Downloads/test.dmg"))

    def test_category_classification(self) -> None:
        self.assertEqual(classify_category("/Users/u/Library/Caches/foo.cache", "cache"), "Caches")
        self.assertEqual(classify_category("/Users/u/Library/Developer/Xcode/DerivedData/a.o", "o"), "Developer Files")
        self.assertEqual(classify_category("/Applications/Xcode.app", "app"), "Applications")
        self.assertEqual(classify_category("/Users/u/Downloads/installer.dmg", "dmg"), "Downloads")

    def test_sqlite_wal_scan_duplicates_hardlinks_symlinks_and_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = str(root / "test_index.sqlite")

            # Create two identical files (exact SHA-256 duplicates)
            payload = b"DiskPulsePro-Duplicate-Verification-Payload-" * 64
            f1 = root / "copy_alpha.bin"
            f2 = root / "copy_beta.bin"
            f1.write_bytes(payload)
            f2.write_bytes(payload)

            # Create a hardlink to f1 (must be deduplicated by st_dev, st_ino)
            hl = root / "hardlink_alpha.bin"
            os.link(f1, hl)

            # Create a cache file to verify 5-field cleanup recommendations
            cache_dir = root / "Caches"
            cache_dir.mkdir()
            (cache_dir / "render.cache").write_bytes(b"x" * 4096)

            # Create a recursive symlink pointing back to root (must not loop)
            loop_link = root / "loop_to_root"
            os.symlink(str(root), str(loop_link))

            # Cold scan
            res_cold = run_root_scan_pipeline(
                root_path=str(root),
                db_path=db_path,
                max_files=500,
                max_depth=4,
                workers=2,
                use_incremental_cache=False,
            )

            self.assertEqual(res_cold["sqliteTelemetry"]["journalMode"].lower(), "wal")
            self.assertEqual(len(res_cold["pipelineStages"]), 8)

            # Duplicate group should detect copy_alpha.bin & copy_beta.bin,
            # while ignoring hardlink_alpha.bin via (st_dev, st_ino) dedup
            dup_groups = res_cold["duplicateGroups"]
            self.assertEqual(len(dup_groups), 1)
            self.assertEqual(len(dup_groups[0]["files"]), 2)
            self.assertEqual(dup_groups[0]["reclaimableBytes"], len(payload))

            # Verify 5-field cleanup recommendation generated for Caches
            recs = res_cold["recommendations"]
            self.assertTrue(len(recs) >= 1)
            for rec in recs:
                self.assertIn("whatItContains", rec)
                self.assertIn("whySafeToDelete", rec)
                self.assertIn("deletionImpact", rec)
                self.assertIn("regeneratesAutomatically", rec)
                self.assertIn("reclaimableBytes", rec)

            # Warm incremental scan should hit SQLite hash_cache
            res_warm = run_root_scan_pipeline(
                root_path=str(root),
                db_path=db_path,
                max_files=500,
                max_depth=4,
                workers=2,
                use_incremental_cache=True,
            )
            self.assertGreaterEqual(res_warm["cachedHits"], 2)

    def test_malformed_sqlite_database_auto_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = root / "corrupted.sqlite"
            (root / "sample.txt").write_text("hello diskpulse", encoding="utf-8")

            # Simulate corrupted database + stale WAL/SHM files copied from another machine
            db_path.write_bytes(b"NOT A VALID SQLITE DATABASE HEADER" * 100)
            pathlib.Path(str(db_path) + "-wal").write_bytes(b"corrupt wal bytes")
            pathlib.Path(str(db_path) + "-shm").write_bytes(b"corrupt shm bytes")

            res = run_root_scan_pipeline(
                root_path=str(root),
                db_path=str(db_path),
                max_files=100,
                max_depth=3,
                workers=2,
                use_incremental_cache=True,
            )
            self.assertEqual(res["sqliteTelemetry"]["journalMode"].lower(), "wal")
            self.assertGreaterEqual(res["indexedFilesCount"], 1)


if __name__ == "__main__":
    unittest.main()
