import os
import pathlib
import tempfile
import unittest

from scanner.diskpulse_engine import (
    classify_category,
    empty_trash_bin,
    is_protected_path,
    move_paths_to_trash,
    restore_from_trash,
    run_root_scan_pipeline,
)


class DiskPulsePythonEngineTests(unittest.TestCase):
    def test_protected_sip_paths(self) -> None:
        self.assertTrue(is_protected_path("/System/Library/CoreServices"))
        self.assertTrue(is_protected_path("/usr/bin/python3"))
        self.assertTrue(is_protected_path("/"))
        self.assertTrue(is_protected_path("/Applications"))
        self.assertFalse(is_protected_path("/Users/utkarsh/Downloads/test.dmg"))

    def test_category_classification(self) -> None:
        self.assertEqual(classify_category("/Users/u/Library/Caches/foo.cache", "cache"), "Caches & Logs")
        self.assertEqual(classify_category("/Users/u/Library/Developer/Xcode/DerivedData/a.o", "o"), "Developer")
        self.assertEqual(classify_category("/Applications/Xcode.app", "app"), "Applications")
        self.assertEqual(classify_category("/Users/u/Downloads/installer.dmg", "dmg"), "Downloads")
        self.assertEqual(classify_category("/Users/u/.Trash/old.zip", "zip"), "Bin (Trash)")

    def test_sqlite_wal_scan_rollup_duplicates_hardlinks_symlinks_and_cache(self) -> None:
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

            # Create nested cache directory to verify recursive folder rollup & 5-field recommendations
            cache_dir = root / "Caches"
            nested_dir = cache_dir / "RenderTiles"
            nested_dir.mkdir(parents=True)
            (nested_dir / "render.cache").write_bytes(b"x" * 8192)
            (cache_dir / "trace.log").write_bytes(b"y" * 2048)

            # Create a recursive symlink pointing back to root (must not loop)
            loop_link = root / "loop_to_root"
            os.symlink(str(root), str(loop_link))

            # Cold scan
            res_cold = run_root_scan_pipeline(
                root_path=str(root),
                db_path=db_path,
                max_files=500,
                max_depth=5,
                workers=2,
                use_incremental_cache=False,
            )

            self.assertEqual(res_cold["sqliteTelemetry"]["journalMode"].lower(), "wal")
            self.assertEqual(len(res_cold["pipelineStages"]), 8)

            # Verify TRUE RECURSIVE DIRECTORY SIZE ROLLUP (never 0 B for non-empty folders!)
            top_dirs = {d["path"]: d for d in res_cold["topDirectories"]}
            self.assertIn(str(cache_dir), top_dirs)
            self.assertEqual(top_dirs[str(cache_dir)]["size"], 8192 + 2048)
            self.assertIn(str(nested_dir), top_dirs)
            self.assertEqual(top_dirs[str(nested_dir)]["size"], 8192)

            # Verify File Type / Extension Breakdown is populated
            exts = {e["extension"]: e for e in res_cold["fileTypeBreakdown"]}
            self.assertIn(".cache", exts)
            self.assertEqual(exts[".cache"]["totalBytes"], 8192)

            # Duplicate group should detect copy_alpha.bin & copy_beta.bin,
            # while ignoring hardlink_alpha.bin via (st_dev, st_ino) dedup
            dup_groups = res_cold["duplicateGroups"]
            self.assertEqual(len(dup_groups), 1)
            self.assertEqual(len(dup_groups[0]["files"]), 2)
            self.assertEqual(dup_groups[0]["reclaimableBytes"], len(payload))

            # Verify 5-field cleanup recommendation generated for Caches & Logs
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
                max_depth=5,
                workers=2,
                use_incremental_cache=True,
            )
            self.assertGreaterEqual(res_warm["cachedHits"], 2)

    def test_safe_trash_restore_sip_block_and_empty_bin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = str(root / "trash_test.sqlite")
            victim_file = root / "old_installer.dmg"
            victim_file.write_bytes(b"D" * 16384)

            # 1. Move user file to Trash + attempt SIP path (must be blocked)
            trash_res = move_paths_to_trash(
                [str(victim_file), "/System/Library/CoreServices"],
                db_path=db_path,
                source_action="Unit Test Cleanup",
            )
            self.assertEqual(len(trash_res["deleted"]), 1)
            self.assertEqual(len(trash_res["failed"]), 1)
            self.assertIn("Blocked", trash_res["failed"][0]["reason"])
            self.assertEqual(trash_res["reclaimedBytes"], 16384)
            self.assertFalse(victim_file.exists())
            self.assertEqual(len(trash_res["trashItems"]), 1)
            self.assertGreaterEqual(len(trash_res["auditLog"]), 1)

            # 2. Restore file back to original path
            trash_id = trash_res["deleted"][0]["trashId"]
            rest_res = restore_from_trash(trash_id, db_path=db_path)
            self.assertTrue(rest_res["restored"])
            self.assertTrue(victim_file.exists())
            self.assertEqual(victim_file.stat().st_size, 16384)
            self.assertEqual(len(rest_res["trashItems"]), 0)

            # 3. Trash again and permanently empty Bin
            move_paths_to_trash([str(victim_file)], db_path=db_path, source_action="Second Cleanup")
            empty_res = empty_trash_bin(db_path=db_path)
            self.assertGreaterEqual(empty_res["freedBytes"], 16384)
            self.assertGreaterEqual(empty_res["removedCount"], 1)
            self.assertEqual(len(empty_res["trashItems"]), 0)
            self.assertFalse(victim_file.exists())

    def test_malformed_sqlite_database_auto_recovery(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = root / "corrupted.sqlite"
            (root / "sample.txt").write_text("hello diskpulse", encoding="utf-8")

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

    def test_deep_accounting_never_fabricates_system_data(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            db_path = str(root / "deep_acc.sqlite")

            # Create 60 files across Documents and Caches while capping SQLite index rows to 15
            docs_dir = root / "Documents" / "Archive" / "Deep"
            docs_dir.mkdir(parents=True)
            caches_dir = root / "Caches"
            caches_dir.mkdir(parents=True)

            expected_docs = 0
            for i in range(40):
                sz = 4096 + i * 64
                (docs_dir / f"doc_{i}.pdf").write_bytes(b"A" * sz)
                expected_docs += sz

            expected_caches = 0
            for i in range(20):
                sz = 2048
                (caches_dir / f"item_{i}.cache").write_bytes(b"B" * sz)
                expected_caches += sz

            res = run_root_scan_pipeline(
                root_path=str(root),
                db_path=db_path,
                max_files=15,
                max_depth=10,
                workers=2,
                use_incremental_cache=False,
            )

            # Deep accounting MUST count all 60 files (never truncated at max_files=15!)
            self.assertEqual(res["indexedFilesCount"], 60)
            self.assertEqual(res["analyzedBytes"], expected_docs + expected_caches)

            cat_totals = {c["category"]: c["totalBytes"] for c in res["sqliteCategorySummary"]}
            self.assertEqual(cat_totals.get("Documents", 0), expected_docs)
            self.assertEqual(cat_totals.get("Caches & Logs", 0), expected_caches)
            # System Data must NEVER be fabricated from statvfs remainder!
            self.assertEqual(cat_totals.get("System Data", 0), 0)

            # Deep bottom-up folder rollup must match exact descendant sum
            top_dirs = {d["path"]: d["size"] for d in res["topDirectories"]}
            self.assertEqual(top_dirs.get(str(root / "Documents")), expected_docs)
            self.assertEqual(top_dirs.get(str(caches_dir)), expected_caches)


if __name__ == "__main__":
    unittest.main()
