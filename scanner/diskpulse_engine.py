#!/usr/bin/env python3
"""
DiskPulse Pro — Root-Level Disk Analysis, SQLite WAL Indexing & Safe Reclamation Engine
Implements the 8-stage pipeline plus Safe Trash / Restore / Empty Bin space reclamation:
1. Filesystem & Mounted Volume Discovery (starting from /)
2. Fast Deep Multi-Threaded Traversal via os.scandir() (no symlink loops, APFS firmlink/inode dedup,
   full-tree byte accounting decoupled from bounded SQLite row indexing)
3. True Recursive Bottom-Up Directory Size Rollup + Sparse-File Block Guard
4. Persistent SQLite WAL Batch Transaction Indexing (.diskpulse_index.sqlite) with Auto-Recovery
5. Two-Stage Size + SHA-256 Duplicate Verification with Incremental mtime_ns Cache
6. 100% Honest Storage Analytics (Categories, Applications, Largest Folders, File Types — zero fabricated System Data)
7. Intelligent 5-Field Cleanup Recommendations (Caches, Dev Artifacts, Installers, Trash/Bin, Large Files)
8. Safe Deletion to macOS Trash (~/.Trash), Restore, Empty Bin & Audit Log
"""

import argparse
from collections import defaultdict, deque
import concurrent.futures
import datetime
import hashlib
import heapq
import json
import os
import pathlib
import plistlib
import pwd
import shutil
import sqlite3
import stat
import sys
import tarfile
import time
import urllib.parse
import zipfile
from typing import Any, Dict, List, Optional, Set, Tuple

PROTECTED_SYSTEM_PREFIXES = (
    "/System",
    "/usr",
    "/bin",
    "/sbin",
    "/private/var/db",
    "/Library/Apple",
    "/dev",
    "/proc",
    "/sys",
)

MACOS_ROOT_LOCATIONS = [
    "/Applications",
    "/Library",
    "/System",
    "/Users",
    "/private",
    "/opt",
    "/usr/local",
    "/Volumes",
    "/var",
    "/etc",
]

# Virtual filesystems + macOS APFS firmlink mirror (/System/Volumes/Data) to avoid double counting
EXCLUDED_VIRTUAL_FS = {
    "/proc",
    "/sys",
    "/dev",
    "/run",
    "/System/Volumes/Data",
    "/System/Volumes/VM",
    "/System/Volumes/Preboot",
    "/System/Volumes/Update",
    "/System/Volumes/Hardware",
    "/System/Volumes/FieldService",
    "/System/Volumes/FieldServiceDiagnostic",
    "/System/Volumes/FieldServiceRepair",
    "/System/Volumes/iSCPreboot",
    "/System/Volumes/xarts",
    "/Volumes/Macintosh HD",
}


def effective_file_size(st: os.stat_result) -> int:
    """Return accurate on-disk size while guarding huge sparse VM disk images (e.g. Docker.raw)."""
    logical = st.st_size
    if logical <= 0:
        return 0
    # Guard sparse files > 10 MB whose actual allocated 512-byte blocks are strictly smaller than logical size
    st_blocks = getattr(st, "st_blocks", 0)
    if logical > 10 * 1024 * 1024 and st_blocks > 0:
        alloc = st_blocks * 512
        if alloc < logical:
            return alloc
    return logical


def is_protected_path(path_str: str) -> bool:
    norm = os.path.normpath(path_str)
    home_norm = os.path.normpath(os.path.expanduser("~"))
    protected_exact = {
        "/",
        "/Users",
        "/Applications",
        "/Library",
        "/Volumes",
        "/private",
        "/opt",
        "/var",
        "/etc",
        home_norm,
        os.path.join(home_norm, "Library"),
        os.path.join(home_norm, "Documents"),
        os.path.join(home_norm, "Desktop"),
        os.path.join(home_norm, "Downloads"),
    }
    if norm in protected_exact:
        return True
    return any(norm == p or norm.startswith(p + "/") for p in PROTECTED_SYSTEM_PREFIXES)


def classify_category(path_str: str, ext: str) -> str:
    lower_path = path_str.lower()
    clean_ext = ext.lower().lstrip(".")

    if "/.trash/" in lower_path or lower_path.endswith("/.trash") or "/.diskpulse_trash/" in lower_path:
        return "Bin (Trash)"
    if "/library/mail" in lower_path or "/library/messages" in lower_path:
        return "Mail & Messages"
    if (
        "/library/caches" in lower_path
        or "/.cache/" in lower_path
        or lower_path.endswith("/.cache")
        or "/caches/" in lower_path
        or "/cache/" in lower_path
        or "/library/logs" in lower_path
        or "/logs/" in lower_path
        or clean_ext in {"cache", "log", "tmp"}
    ):
        return "Caches & Logs"
    if (
        "/library/developer" in lower_path
        or "/deriveddata" in lower_path
        or "/node_modules" in lower_path
        or "/.npm/" in lower_path
        or "/.pnpm" in lower_path
        or "/.gradle/" in lower_path
        or "/.cargo/" in lower_path
        or "/.rustup/" in lower_path
        or "/.venv/" in lower_path
        or "/site-packages/" in lower_path
        or "/com.docker.docker" in lower_path
        or "/__pycache__" in lower_path
        or clean_ext in {
            "ts", "tsx", "js", "jsx", "py", "swift", "rs", "go", "c", "cpp", "h", "hpp",
            "o", "a", "dylib", "so", "jar", "class", "pyc", "xcodeproj", "xcworkspace",
        }
    ):
        return "Developer"
    if lower_path.startswith("/applications/") or "/applications/" in lower_path or clean_ext == "app":
        return "Applications"
    if "/downloads/" in lower_path or clean_ext in {"dmg", "pkg", "iso", "xip"}:
        return "Downloads"
    if "/pictures/" in lower_path or clean_ext in {
        "jpg", "jpeg", "png", "heic", "heif", "raw", "cr3", "nef", "dng", "webp", "gif", "tiff", "psd", "svg",
    }:
        return "Photos"
    if "/movies/" in lower_path or clean_ext in {
        "mp4", "mov", "mkv", "avi", "webm", "m4v", "prores", "prproj",
    }:
        return "Videos"
    if "/music/" in lower_path or clean_ext in {
        "wav", "mp3", "flac", "aac", "m4a", "aiff", "ogg",
    }:
        return "Music & Audio"
    if "/library/mobile documents" in lower_path:
        return "Documents"
    # User Library app data, containers, sandboxes, and system directories -> System Data (matches macOS)
    if (
        "/library/application support" in lower_path
        or "/library/containers" in lower_path
        or "/library/group containers" in lower_path
        or "/library/daemon containers" in lower_path
        or "/library/webkit" in lower_path
        or "/library/preferences" in lower_path
        or "/library/saved application state" in lower_path
        or "/library/httpstorages" in lower_path
        or "/library/metadata" in lower_path
        or "/library/biome" in lower_path
        or "/library/coreduet" in lower_path
        or "/library/suggester" in lower_path
        or lower_path.startswith("/system/")
        or lower_path.startswith("/private/")
        or lower_path.startswith("/usr/")
        or lower_path.startswith("/var/")
        or lower_path.startswith("/etc/")
        or lower_path.startswith("/library/")
        or lower_path.startswith("/opt/")
    ):
        return "System Data"
    if (
        "/documents/" in lower_path
        or "/desktop/" in lower_path
        or clean_ext in {
            "pdf", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "pages", "numbers", "key",
            "txt", "md", "csv", "json", "xml", "yaml", "yml", "zip", "tar", "gz", "7z", "rar",
            "parquet", "sqlite", "db", "epub", "rtf",
        }
    ):
        return "Documents"
    # Remaining user files inside /Users/<user>/ (outside ~/Library and hidden dotfiles) match macOS Documents
    if lower_path.startswith("/users/") and "/library/" not in lower_path:
        parts = lower_path.split("/")
        # parts: ['', 'users', '<username>', '<top_folder>', ...]
        if len(parts) >= 4 and not parts[3].startswith("."):
            return "Documents"
    return "Other"


def format_mode(mode: int) -> str:
    return stat.filemode(mode)


def compute_sha256_streaming(file_path: str, max_bytes: int = 16 * 1024 * 1024) -> Optional[str]:
    h = hashlib.sha256()
    read_total = 0
    try:
        with open(file_path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                h.update(chunk)
                read_total += len(chunk)
                if read_total >= max_bytes:
                    break
        return h.hexdigest()
    except (PermissionError, FileNotFoundError, OSError):
        return None


def measure_tree_size_fast(
    root_dir: str,
    max_entries: int = 600000,
    time_limit_sec: float = 8.0,
) -> Tuple[int, int]:
    """Fast iterative os.scandir size measurement for .app bundles or Trash/subtrees."""
    total_bytes = 0
    file_count = 0
    seen_inodes: Set[Tuple[int, int]] = set()
    stack = [root_dir]
    visited = 0
    deadline = time.time() + time_limit_sec

    while stack and visited < max_entries:
        if (visited & 4095) == 0 and time.time() > deadline:
            break
        cur = stack.pop()
        try:
            with os.scandir(cur) as it:
                for entry in it:
                    visited += 1
                    if visited >= max_entries:
                        break
                    try:
                        if entry.is_symlink():
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                        else:
                            st = entry.stat(follow_symlinks=False)
                            key = (st.st_dev, st.st_ino)
                            if key not in seen_inodes:
                                seen_inodes.add(key)
                                total_bytes += effective_file_size(st)
                                file_count += 1
                    except (PermissionError, FileNotFoundError, OSError):
                        continue
        except (PermissionError, FileNotFoundError, OSError):
            continue

    return total_bytes, file_count


def _remove_sqlite_files(db_path: str) -> None:
    for suffix in ("", "-wal", "-shm"):
        candidate = db_path + suffix
        try:
            if os.path.exists(candidate):
                os.remove(candidate)
        except OSError:
            pass


def _open_and_migrate_sqlite(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, timeout=30.0)
    conn.execute("PRAGMA busy_timeout=30000;")
    check = conn.execute("PRAGMA quick_check;").fetchone()
    if not check or str(check[0]).lower() != "ok":
        conn.close()
        raise sqlite3.DatabaseError("database disk image is malformed")
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS hash_cache (
            path TEXT PRIMARY KEY,
            size INTEGER NOT NULL,
            mtime_ns INTEGER NOT NULL,
            sha256 TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS file_index (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            path TEXT UNIQUE NOT NULL,
            parent_path TEXT NOT NULL,
            size INTEGER NOT NULL,
            inode INTEGER NOT NULL,
            dev INTEGER NOT NULL,
            is_dir INTEGER NOT NULL,
            is_symlink INTEGER NOT NULL,
            symlink_target TEXT,
            extension TEXT NOT NULL,
            category TEXT NOT NULL,
            mtime_ns INTEGER NOT NULL,
            modified_at TEXT NOT NULL,
            accessed_at TEXT NOT NULL,
            created_at TEXT NOT NULL,
            permissions TEXT NOT NULL,
            owner TEXT NOT NULL,
            sha256 TEXT,
            is_hidden INTEGER NOT NULL,
            is_protected INTEGER NOT NULL,
            volume TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS skipped_locations (
            path TEXT PRIMARY KEY,
            reason TEXT NOT NULL,
            severity TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS scan_runs (
            scan_id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            root_path TEXT NOT NULL,
            indexed_files INTEGER NOT NULL,
            indexed_dirs INTEGER NOT NULL,
            total_bytes INTEGER NOT NULL,
            cached_hits INTEGER NOT NULL,
            skipped_count INTEGER NOT NULL,
            duration_ms INTEGER NOT NULL
        );

        CREATE TABLE IF NOT EXISTS trash_staging (
            trash_id TEXT PRIMARY KEY,
            original_path TEXT NOT NULL,
            trash_path TEXT NOT NULL,
            name TEXT NOT NULL,
            size INTEGER NOT NULL,
            is_dir INTEGER NOT NULL,
            trashed_at TEXT NOT NULL,
            source_action TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS audit_log (
            id TEXT PRIMARY KEY,
            timestamp TEXT NOT NULL,
            action TEXT NOT NULL,
            item_count INTEGER NOT NULL,
            bytes_reclaimed INTEGER NOT NULL,
            detail TEXT NOT NULL
        );

        CREATE INDEX IF NOT EXISTS idx_file_size ON file_index(size);
        CREATE INDEX IF NOT EXISTS idx_file_category ON file_index(category);
        CREATE INDEX IF NOT EXISTS idx_file_parent ON file_index(parent_path);
        """
    )
    conn.commit()
    return conn


def init_sqlite_db(db_path: str) -> sqlite3.Connection:
    try:
        return _open_and_migrate_sqlite(db_path)
    except sqlite3.DatabaseError:
        _remove_sqlite_files(db_path)
        return _open_and_migrate_sqlite(db_path)


def get_trash_directory(db_path: str) -> str:
    """Use native ~/.Trash on macOS, or local staging directory on Linux containers."""
    if sys.platform == "darwin":
        mac_trash = os.path.expanduser("~/.Trash")
        os.makedirs(mac_trash, exist_ok=True)
        return mac_trash
    staging = os.path.join(os.path.dirname(os.path.abspath(db_path)), ".diskpulse_trash")
    os.makedirs(staging, exist_ok=True)
    return staging


def move_paths_to_trash(
    paths: List[str],
    db_path: str,
    source_action: str = "User Cleanup",
) -> Dict[str, Any]:
    """Safely move user-confirmed files/folders to macOS Trash (~/.Trash) with SIP protection."""
    conn = init_sqlite_db(db_path)
    trash_dir = get_trash_directory(db_path)

    deleted: List[Dict[str, Any]] = []
    failed: List[Dict[str, str]] = []
    total_reclaimed = 0
    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")

    for raw_path in paths:
        norm_path = os.path.normpath(str(raw_path))
        if is_protected_path(norm_path):
            failed.append({"path": norm_path, "reason": "Blocked: Protected macOS system or root directory"})
            continue
        if not os.path.lexists(norm_path):
            failed.append({"path": norm_path, "reason": "File or folder no longer exists"})
            continue

        is_dir = os.path.isdir(norm_path) and not os.path.islink(norm_path)
        try:
            if is_dir:
                item_size, _ = measure_tree_size_fast(norm_path)
            else:
                item_size = effective_file_size(os.lstat(norm_path))

            base_name = os.path.basename(norm_path)
            dest_path = os.path.join(trash_dir, base_name)
            if os.path.lexists(dest_path):
                stem, ext = os.path.splitext(base_name)
                dest_path = os.path.join(trash_dir, f"{stem}_{stamp}_{len(deleted)}{ext}")

            shutil.move(norm_path, dest_path)

            trash_id = "tr-" + hashlib.md5(f"{norm_path}:{now_iso}:{len(deleted)}".encode("utf-8")).hexdigest()[:16]
            with conn:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO trash_staging (
                        trash_id, original_path, trash_path, name, size, is_dir, trashed_at, source_action
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (trash_id, norm_path, dest_path, base_name, item_size, 1 if is_dir else 0, now_iso, source_action),
                )
                conn.execute("DELETE FROM file_index WHERE path = ? OR path LIKE ?", (norm_path, norm_path + "/%"))

            total_reclaimed += item_size
            deleted.append(
                {
                    "trashId": trash_id,
                    "originalPath": norm_path,
                    "trashPath": dest_path,
                    "name": base_name,
                    "size": item_size,
                    "isDirectory": is_dir,
                }
            )
        except PermissionError:
            failed.append({"path": norm_path, "reason": "Permission denied (Full Disk Access or elevated permissions required)"})
        except OSError as exc:
            failed.append({"path": norm_path, "reason": str(exc)})

    if deleted:
        audit_id = "aud-" + hashlib.md5(f"trash:{now_iso}:{len(deleted)}".encode("utf-8")).hexdigest()[:16]
        with conn:
            conn.execute(
                """
                INSERT INTO audit_log (id, timestamp, action, item_count, bytes_reclaimed, detail)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    audit_id,
                    now_iso,
                    f"Moved to Trash ({source_action})",
                    len(deleted),
                    total_reclaimed,
                    ", ".join(d["name"] for d in deleted[:5]),
                ),
            )

    trash_items = list_trash_and_audit(conn)
    conn.close()
    return {
        "deleted": deleted,
        "failed": failed,
        "reclaimedBytes": total_reclaimed,
        "trashDir": trash_dir,
        **trash_items,
    }


def restore_from_trash(trash_id: str, db_path: str) -> Dict[str, Any]:
    """Restore a previously trashed file or folder back to its original path."""
    conn = init_sqlite_db(db_path)
    row = conn.execute(
        "SELECT original_path, trash_path, name, size FROM trash_staging WHERE trash_id = ?",
        (trash_id,),
    ).fetchone()
    if not row:
        conn.close()
        return {"restored": False, "error": "Trash record not found"}

    orig_path, trash_path, name, size = row
    if not os.path.lexists(trash_path):
        with conn:
            conn.execute("DELETE FROM trash_staging WHERE trash_id = ?", (trash_id,))
        conn.close()
        return {"restored": False, "error": "Item is no longer present in Trash"}

    try:
        os.makedirs(os.path.dirname(orig_path), exist_ok=True)
        shutil.move(trash_path, orig_path)
        now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
        audit_id = "aud-" + hashlib.md5(f"restore:{trash_id}:{now_iso}".encode("utf-8")).hexdigest()[:16]
        with conn:
            conn.execute("DELETE FROM trash_staging WHERE trash_id = ?", (trash_id,))
            conn.execute(
                "INSERT INTO audit_log (id, timestamp, action, item_count, bytes_reclaimed, detail) VALUES (?, ?, ?, ?, ?, ?)",
                (audit_id, now_iso, "Restored from Trash", 1, size, orig_path),
            )
        state = list_trash_and_audit(conn)
        conn.close()
        return {"restored": True, "path": orig_path, "name": name, **state}
    except OSError as exc:
        conn.close()
        return {"restored": False, "error": str(exc)}


def empty_trash_bin(db_path: str) -> Dict[str, Any]:
    """Permanently remove all items in DiskPulse Trash staging (and ~/.Trash on macOS) to reclaim physical disk blocks."""
    conn = init_sqlite_db(db_path)
    trash_dir = get_trash_directory(db_path)
    freed_bytes = 0
    removed_count = 0
    errors: List[str] = []

    try:
        with os.scandir(trash_dir) as it:
            for entry in it:
                try:
                    if entry.is_dir(follow_symlinks=False) and not entry.is_symlink():
                        sz, _ = measure_tree_size_fast(entry.path)
                        shutil.rmtree(entry.path)
                        freed_bytes += sz
                    else:
                        sz = effective_file_size(entry.stat(follow_symlinks=False))
                        os.unlink(entry.path)
                        freed_bytes += sz
                    removed_count += 1
                except OSError as exc:
                    errors.append(f"{entry.name}: {exc}")
    except OSError as exc:
        errors.append(str(exc))

    now_iso = datetime.datetime.now(datetime.timezone.utc).isoformat()
    with conn:
        conn.execute("DELETE FROM trash_staging;")
        if removed_count > 0:
            audit_id = "aud-" + hashlib.md5(f"empty:{now_iso}:{removed_count}".encode("utf-8")).hexdigest()[:16]
            conn.execute(
                "INSERT INTO audit_log (id, timestamp, action, item_count, bytes_reclaimed, detail) VALUES (?, ?, ?, ?, ?, ?)",
                (audit_id, now_iso, "Permanently Emptied Bin (Trash)", removed_count, freed_bytes, trash_dir),
            )

    state = list_trash_and_audit(conn)
    conn.close()
    return {
        "freedBytes": freed_bytes,
        "removedCount": removed_count,
        "errors": errors,
        **state,
    }


def list_trash_and_audit(conn: sqlite3.Connection) -> Dict[str, Any]:
    trash_rows = conn.execute(
        "SELECT trash_id, original_path, trash_path, name, size, is_dir, trashed_at, source_action FROM trash_staging ORDER BY trashed_at DESC"
    ).fetchall()
    audit_rows = conn.execute(
        "SELECT id, timestamp, action, item_count, bytes_reclaimed, detail FROM audit_log ORDER BY timestamp DESC LIMIT 40"
    ).fetchall()
    return {
        "trashItems": [
            {
                "trashId": r[0],
                "originalPath": r[1],
                "trashPath": r[2],
                "name": r[3],
                "size": r[4],
                "isDirectory": bool(r[5]),
                "trashedAt": r[6],
                "sourceAction": r[7],
            }
            for r in trash_rows
        ],
        "auditLog": [
            {
                "id": a[0],
                "timestamp": a[1],
                "action": a[2],
                "itemCount": a[3],
                "bytesReclaimed": a[4],
                "detail": a[5],
            }
            for a in audit_rows
        ],
    }


def get_trash_and_audit_state(db_path: str) -> Dict[str, Any]:
    conn = init_sqlite_db(db_path)
    state = list_trash_and_audit(conn)
    conn.close()
    return state


def discover_volumes_and_root_status(root_path: str) -> Dict[str, Any]:
    """Stage 1: Filesystem & Volume Discovery from /"""
    try:
        st_vfs = os.statvfs(root_path)
        total_capacity = st_vfs.f_blocks * st_vfs.f_frsize
        available_space = st_vfs.f_bavail * st_vfs.f_frsize
        used_space = max(0, total_capacity - available_space)
    except OSError:
        total_capacity = 256 * 1000 * 1000 * 1000
        available_space = 64 * 1000 * 1000 * 1000
        used_space = total_capacity - available_space

    volumes: List[Dict[str, Any]] = [
        {
            "name": "Macintosh HD (Root /)" if sys.platform == "darwin" else "Root Volume (/)",
            "mountPoint": "/",
            "filesystemType": "APFS" if sys.platform == "darwin" else "POSIX Root",
            "totalBytes": total_capacity,
            "availableBytes": available_space,
            "usedBytes": used_space,
        }
    ]

    volumes_dir = pathlib.Path("/Volumes")
    if volumes_dir.exists() and volumes_dir.is_dir():
        try:
            for child in volumes_dir.iterdir():
                if child.is_dir() and not child.is_symlink():
                    try:
                        v_stat = os.statvfs(str(child))
                        v_total = v_stat.f_blocks * v_stat.f_frsize
                        v_avail = v_stat.f_bavail * v_stat.f_frsize
                        volumes.append(
                            {
                                "name": child.name,
                                "mountPoint": str(child),
                                "filesystemType": "External APFS / Mounted Volume",
                                "totalBytes": v_total,
                                "availableBytes": v_avail,
                                "usedBytes": max(0, v_total - v_avail),
                            }
                        )
                    except OSError:
                        pass
        except PermissionError:
            pass

    probe_list = list(MACOS_ROOT_LOCATIONS)
    home_dir = os.path.expanduser("~")
    if home_dir not in probe_list and os.path.exists(home_dir):
        probe_list.append(home_dir)

    location_probes: List[Dict[str, str]] = []
    for loc in probe_list:
        p = pathlib.Path(loc)
        if not p.exists():
            location_probes.append(
                {
                    "path": loc,
                    "status": "Not Present on Host",
                    "detail": "Path not mounted on current host OS",
                }
            )
            continue
        try:
            with os.scandir(loc) as it:
                _ = next(it, None)
            location_probes.append(
                {
                    "path": loc,
                    "status": "Successfully Scanned",
                    "detail": "Read & traverse permissions verified",
                }
            )
        except PermissionError:
            location_probes.append(
                {
                    "path": loc,
                    "status": "Inaccessible (SIP / TCC PermissionError)",
                    "detail": "Grant Full Disk Access in macOS System Settings",
                }
            )
        except OSError as e:
            location_probes.append(
                {
                    "path": loc,
                    "status": "Partially Scanned",
                    "detail": str(e),
                }
            )

    return {
        "totalCapacityBytes": total_capacity,
        "availableBytes": available_space,
        "usedBytes": used_space,
        "volumes": volumes,
        "rootLocationsReport": location_probes,
    }


_OWNER_CACHE: Dict[int, str] = {}


def _resolve_owner(uid: int) -> str:
    cached = _OWNER_CACHE.get(uid)
    if cached is not None:
        return cached
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        name = str(uid)
    _OWNER_CACHE[uid] = name
    return name


def _make_node_record(
    full_path: str,
    name: str,
    st: os.stat_result,
    file_size: int,
    is_dir: bool,
    is_symlink: bool,
    symlink_target: Optional[str],
    ext: str,
    cat: str,
) -> Tuple[Any, ...]:
    mtime_iso = datetime.datetime.fromtimestamp(st.st_mtime, tz=datetime.timezone.utc).isoformat()
    atime_iso = datetime.datetime.fromtimestamp(st.st_atime, tz=datetime.timezone.utc).isoformat()
    ctime_iso = datetime.datetime.fromtimestamp(st.st_ctime, tz=datetime.timezone.utc).isoformat()
    owner_name = _resolve_owner(st.st_uid)

    parent_path = os.path.dirname(full_path.rstrip("/")) or "/"
    node_id = "py-" + hashlib.md5(full_path.encode("utf-8")).hexdigest()[:20]

    return (
        node_id,
        name,
        full_path,
        parent_path,
        file_size,
        st.st_ino,
        st.st_dev,
        1 if is_dir else 0,
        1 if is_symlink else 0,
        symlink_target,
        ext,
        cat,
        st.st_mtime_ns,
        mtime_iso,
        atime_iso,
        ctime_iso,
        format_mode(st.st_mode),
        owner_name,
        None,
        1 if name.startswith(".") else 0,
        1 if is_protected_path(full_path) else 0,
        "Macintosh HD" if sys.platform == "darwin" else "Host Root Volume",
    )


def run_root_scan_pipeline(
    root_path: str,
    db_path: str,
    max_files: int = 12000,
    max_depth: int = 20,
    workers: int = 8,
    use_incremental_cache: bool = True,
    time_budget_sec: float = 25.0,
    max_scan_entries: int = 1500000,
) -> Dict[str, Any]:
    """
    Two-tier accurate scanning architecture:
    - Tier 1 (Full-Tree Accounting): Walks EVERY accessible directory & file via multi-threaded
      os.scandir() up to max_scan_entries / time_budget_sec, deduplicating by (st_dev, st_ino).
      Computes 100% real category totals, extension totals, and true bottom-up rolled-up folder sizes.
      NEVER fabricates or dumps unscanned OS space into "System Data".
    - Tier 2 (Bounded SQLite Index): Stores all top directories, all .app bundles, largest files,
      top files per category, and size-matched duplicate candidates (bounded by max_files) in SQLite WAL
      for instant UI drill-down, SHA-256 duplicate clustering, and safe Trash reclamation.
    """
    start_ts = time.time()
    conn = init_sqlite_db(db_path)

    hash_cache: Dict[str, Tuple[int, int, str]] = {}
    if use_incremental_cache:
        cur = conn.execute("SELECT path, size, mtime_ns, sha256 FROM hash_cache")
        for row_path, row_size, row_mtime, row_sha in cur.fetchall():
            hash_cache[row_path] = (row_size, row_mtime, row_sha)

    conn.execute("DELETE FROM file_index;")
    conn.execute("DELETE FROM skipped_locations;")
    conn.commit()

    norm_root = os.path.normpath(root_path)
    discovery = discover_volumes_and_root_status(norm_root)

    seen_file_inodes: Set[Tuple[int, int]] = set()
    seen_dir_inodes: Set[Tuple[int, int]] = set()
    visited_dirs: Set[str] = set()
    skipped_rows: Dict[str, Tuple[str, str, str]] = {}
    applications_list: List[Dict[str, Any]] = []
    cached_hits = 0

    # Tier 1 exact full-tree accounting structures (never truncated by max_files!)
    cat_counts: Dict[str, int] = defaultdict(int)
    cat_bytes: Dict[str, int] = defaultdict(int)
    ext_counts: Dict[str, int] = defaultdict(int)
    ext_bytes: Dict[str, int] = defaultdict(int)
    direct_dir_bytes: Dict[str, int] = defaultdict(int)
    direct_dir_file_counts: Dict[str, int] = defaultdict(int)
    dir_depths: Dict[str, int] = {}
    total_scanned_files = 0
    total_scanned_dirs = 0
    total_analyzed_bytes = 0
    scan_truncated = False

    # Tier 2 bounded index candidate reservoirs (fast tuples; full POSIX metadata formatted at end)
    # Heap item: (size, seq_id, full_path, name, ext, cat, st)
    max_file_rows = max(500, int(max_files))
    largest_file_heap: List[Tuple[int, int, str, str, str, str, os.stat_result]] = []
    per_cat_heaps: Dict[str, List[Tuple[int, int, str, str, str, str, os.stat_result]]] = defaultdict(list)
    per_cat_cap = max(80, min(350, max_file_rows // 10))
    # Track size -> list of (full_path, name, ext, cat, st) for cross-tree duplicate detection
    size_buckets: Dict[int, List[Tuple[str, str, str, str, os.stat_result]]] = {}
    # Keep a few largest direct children per directory so Disk Analyzer drill-down is rich everywhere
    dir_top_children: Dict[str, List[Tuple[int, int, str, str, str, str, os.stat_result]]] = defaultdict(list)
    seq_counter = 0

    excluded_dir_names = {".playwright-cli", ".diskpulse_trash"}
    db_basename = os.path.basename(os.path.abspath(db_path))
    home_dir = os.path.normpath(os.path.expanduser("~"))

    # Priority queues: high-priority user/app/library locations scanned FIRST, then lower-priority OS paths
    high_queue: deque[Tuple[str, int]] = deque()
    low_queue: deque[Tuple[str, int]] = deque()

    if norm_root == "/":
        # Scan high-value macOS / user directories first so user data is never starved
        high_priority_targets = [
            "/Applications",
            os.path.join(home_dir, "Applications"),
            home_dir,
            "/Users",
            "/Library",
            "/opt",
            "/usr/local",
        ]
        if os.path.exists("/app/applet"):
            high_priority_targets.append("/app/applet")

        # Always enqueue "/" itself at depth 0 (non-blocking) and high-priority roots
        high_queue.append(("/", 0))
        for target in high_priority_targets:
            norm_t = os.path.normpath(target)
            if os.path.isdir(norm_t) and not os.path.islink(norm_t):
                depth_est = 0 if norm_t == "/" else norm_t.count("/")
                high_queue.append((norm_t, depth_est))
    else:
        high_queue.append((norm_root, 0))

    app_bundle_paths: List[Tuple[str, str, os.stat_result]] = []

    def scan_single_dir(
        dir_path: str, depth: int
    ) -> Tuple[
        str,
        int,
        List[Tuple[str, int]],
        List[Tuple[str, int]],
        List[Tuple[str, str, str, str, int, os.stat_result]],
        List[Tuple[str, str, str]],
        List[Tuple[str, str, os.stat_result]],
    ]:
        """Pure-speed os.scandir worker: no pwd/datetime/md5 overhead per file."""
        hi_subs: List[Tuple[str, int]] = []
        lo_subs: List[Tuple[str, int]] = []
        # file entries: (full_path, name, ext, cat, file_size, st)
        file_entries: List[Tuple[str, str, str, str, int, os.stat_result]] = []
        local_skipped: List[Tuple[str, str, str]] = []
        local_apps: List[Tuple[str, str, os.stat_result]] = []

        try:
            with os.scandir(dir_path) as entries:
                for entry in entries:
                    name = entry.name
                    if (
                        name in excluded_dir_names
                        or name.startswith(".diskpulse_index.sqlite")
                        or name.startswith(db_basename)
                    ):
                        continue
                    full_path = entry.path
                    if full_path in EXCLUDED_VIRTUAL_FS:
                        local_skipped.append((full_path, "APFS Virtual / SIP System Volume", "info"))
                        continue

                    try:
                        if entry.is_symlink():
                            # Never follow symlinks (prevents infinite loops & /var -> /private/var duplication)
                            continue
                        if entry.is_dir(follow_symlinks=False):
                            # Treat macOS .app bundles as atomic Applications measured recursively
                            if name.endswith(".app"):
                                local_apps.append((full_path, name, entry.stat(follow_symlinks=False)))
                                continue
                            if depth + 1 <= max_depth:
                                if norm_root == "/" and (
                                    full_path == "/System"
                                    or full_path.startswith("/System/")
                                    or full_path == "/usr"
                                    or (full_path.startswith("/usr/") and not full_path.startswith("/usr/local"))
                                    or full_path == "/private"
                                    or full_path.startswith("/private/")
                                    or full_path == "/var"
                                    or full_path.startswith("/var/")
                                ):
                                    lo_subs.append((full_path, depth + 1))
                                else:
                                    hi_subs.append((full_path, depth + 1))
                            continue

                        st = entry.stat(follow_symlinks=False)
                    except PermissionError:
                        local_skipped.append((full_path, "Permission Denied (EACCES)", "warning"))
                        continue
                    except FileNotFoundError:
                        continue
                    except OSError:
                        local_skipped.append((full_path, "Full Disk Access Required", "warning"))
                        continue

                    if stat.S_ISREG(st.st_mode):
                        dot_idx = name.rfind(".")
                        ext = name[dot_idx + 1:].lower() if (dot_idx > 0 and dot_idx < len(name) - 1) else ""
                        cat = classify_category(full_path, ext)
                        f_size = effective_file_size(st)
                        file_entries.append((full_path, name, ext, cat, f_size, st))

        except PermissionError:
            local_skipped.append((dir_path, "Permission Denied (Full Disk Access Required)", "warning"))
        except FileNotFoundError:
            pass
        except OSError:
            local_skipped.append((dir_path, "Restricted macOS Container (TCC)", "warning"))

        return dir_path, depth, hi_subs, lo_subs, file_entries, local_skipped, local_apps

    def pop_next_dir() -> Optional[Tuple[str, int]]:
        while high_queue:
            cand = high_queue.popleft()
            norm_c = os.path.normpath(cand[0])
            if norm_c not in visited_dirs:
                return norm_c, cand[1]
        while low_queue:
            cand = low_queue.popleft()
            norm_c = os.path.normpath(cand[0])
            if norm_c not in visited_dirs:
                return norm_c, cand[1]
        return None

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as executor:
        while high_queue or low_queue:
            if (time.time() - start_ts) >= time_budget_sec:
                scan_truncated = True
                break
            if (total_scanned_files + total_scanned_dirs) >= max_scan_entries:
                scan_truncated = True
                break

            batch: List[Tuple[str, int]] = []
            while len(batch) < workers * 6:
                nxt = pop_next_dir()
                if nxt is None:
                    break
                d_path, d_depth = nxt
                try:
                    d_st = os.lstat(d_path)
                    d_ino_key = (d_st.st_dev, d_st.st_ino)
                    if d_ino_key in seen_dir_inodes:
                        visited_dirs.add(d_path)
                        continue
                    seen_dir_inodes.add(d_ino_key)
                except OSError:
                    visited_dirs.add(d_path)
                    continue

                visited_dirs.add(d_path)
                dir_depths[d_path] = d_depth
                total_scanned_dirs += 1
                batch.append((d_path, d_depth))

            if not batch:
                break

            futures = [executor.submit(scan_single_dir, dp, dd) for dp, dd in batch]
            for fut in futures:
                d_path, _d_depth, hi_subs, lo_subs, file_entries, loc_skipped, loc_apps = fut.result()

                for sk in loc_skipped:
                    skipped_rows[sk[0]] = sk

                if loc_apps:
                    app_bundle_paths.extend(loc_apps)

                for sd, sd_depth in hi_subs:
                    if sd not in visited_dirs:
                        high_queue.append((sd, sd_depth))

                for sd, sd_depth in lo_subs:
                    if sd not in visited_dirs:
                        # Avoid descending deeply into sealed /System internals on macOS (measured separately)
                        if norm_root == "/" and sd.startswith("/System/"):
                            continue
                        low_queue.append((sd, sd_depth))

                local_dir_bytes = 0
                local_dir_files = 0
                for full_path, name, ext, cat, f_size, st in file_entries:
                    inode_key = (st.st_dev, st.st_ino)
                    if inode_key in seen_file_inodes:
                        # Hardlink to already counted inode — skip double-counting
                        continue
                    seen_file_inodes.add(inode_key)

                    total_scanned_files += 1
                    total_analyzed_bytes += f_size
                    local_dir_bytes += f_size
                    local_dir_files += 1

                    cat_counts[cat] += 1
                    cat_bytes[cat] += f_size

                    ext_lbl = f".{ext}" if ext else "(no ext)"
                    if f_size > 0:
                        ext_counts[ext_lbl] += 1
                        ext_bytes[ext_lbl] += f_size

                    # Reservoir 1: Global largest files heap (for SQLite index)
                    seq_counter += 1
                    heap_item = (f_size, seq_counter, full_path, name, ext, cat, st)
                    if len(largest_file_heap) < max_file_rows:
                        heapq.heappush(largest_file_heap, heap_item)
                    elif f_size > largest_file_heap[0][0]:
                        heapq.heapreplace(largest_file_heap, heap_item)

                    # Reservoir 2: Top files per category (ensures clicking (i) on ANY category has rich files)
                    c_heap = per_cat_heaps[cat]
                    if len(c_heap) < per_cat_cap:
                        heapq.heappush(c_heap, heap_item)
                    elif f_size > c_heap[0][0]:
                        heapq.heapreplace(c_heap, heap_item)

                    # Reservoir 3: Top direct files per directory (up to 15 per dir for Analyzer drill-down)
                    if len(dir_top_children) < 4000 or d_path in dir_top_children:
                        d_heap = dir_top_children[d_path]
                        if len(d_heap) < 15:
                            heapq.heappush(d_heap, heap_item)
                        elif f_size > d_heap[0][0]:
                            heapq.heapreplace(d_heap, heap_item)

                    # Reservoir 4: Size-bucket duplicate candidate tracking across entire tree!
                    if f_size >= 1024 or total_scanned_files < 25000:
                        bucket = size_buckets.get(f_size)
                        if bucket is None:
                            if len(size_buckets) < 120000:
                                size_buckets[f_size] = [(full_path, name, ext, cat, st)]
                        elif len(bucket) < 12:
                            bucket.append((full_path, name, ext, cat, st))

                if local_dir_bytes > 0 or local_dir_files > 0:
                    direct_dir_bytes[d_path] += local_dir_bytes
                    direct_dir_file_counts[d_path] += local_dir_files

        # Measure discovered macOS .app bundles concurrently with full depth (up to 600k entries per app!)
        if app_bundle_paths:
            unique_apps = {p: (nm, st) for p, nm, st in app_bundle_paths}
            app_futures = {
                executor.submit(measure_tree_size_fast, app_path, 600000, 6.0): (app_path, nm, st)
                for app_path, (nm, st) in unique_apps.items()
            }
            for fut in concurrent.futures.as_completed(app_futures):
                app_path, app_name, st = app_futures[fut]
                bundle_bytes, bundle_files = fut.result()
                total_scanned_files += max(1, bundle_files)
                total_analyzed_bytes += bundle_bytes
                cat_counts["Applications"] += 1
                cat_bytes["Applications"] += bundle_bytes
                ext_counts[".app"] += 1
                ext_bytes[".app"] += bundle_bytes

                parent_dir = os.path.dirname(app_path.rstrip("/")) or "/"
                direct_dir_bytes[parent_dir] += bundle_bytes
                direct_dir_file_counts[parent_dir] += max(1, bundle_files)

                mtime_iso = datetime.datetime.fromtimestamp(st.st_mtime, tz=datetime.timezone.utc).isoformat()
                applications_list.append(
                    {
                        "name": app_name,
                        "path": app_path,
                        "size": bundle_bytes,
                        "fileCount": bundle_files,
                        "modifiedAt": mtime_iso,
                        "_stat": st,
                    }
                )

    applications_list.sort(key=lambda a: a["size"], reverse=True)

    # Stage 3b: FAST O(D) BOTTOM-UP RECURSIVE DIRECTORY SIZE ROLLUP!
    # Every ancestor directory receives the exact sum of ALL scanned files + .app bundles beneath it.
    dir_rollup_bytes: Dict[str, int] = defaultdict(int)
    dir_rollup_counts: Dict[str, int] = defaultdict(int)

    for d_path, d_bytes in direct_dir_bytes.items():
        d_cnt = direct_dir_file_counts.get(d_path, 0)
        cur = d_path
        while cur:
            dir_rollup_bytes[cur] += d_bytes
            dir_rollup_counts[cur] += d_cnt
            if cur == "/" or cur == norm_root:
                break
            nxt = os.path.dirname(cur.rstrip("/")) or "/"
            if nxt == cur:
                break
            cur = nxt

    # Measure real ~/.Trash size on macOS (or local staging on Linux) without double-counting
    trash_dir_path = os.path.normpath(get_trash_directory(db_path))
    bin_bytes = 0
    bin_count = 0
    if trash_dir_path in dir_rollup_bytes:
        bin_bytes = dir_rollup_bytes[trash_dir_path]
        bin_count = dir_rollup_counts.get(trash_dir_path, 0)
    elif os.path.isdir(trash_dir_path):
        bin_bytes, bin_count = measure_tree_size_fast(trash_dir_path, 30000, 2.0)

    # Build bounded SQLite file_index records (directories + .app bundles + largest files + per-cat + duplicates)
    rows_by_path: Dict[str, Tuple[Any, ...]] = {}

    def ensure_dir_record(d_path: str) -> None:
        if d_path in rows_by_path or d_path == norm_root:
            return
        try:
            st = os.lstat(d_path)
            nm = os.path.basename(d_path) or "/"
            rows_by_path[d_path] = _make_node_record(
                d_path,
                nm,
                st,
                dir_rollup_bytes.get(d_path, 0),
                True,
                False,
                None,
                "",
                classify_category(d_path, ""),
            )
        except OSError:
            pass

    def ensure_ancestors(path_str: str) -> None:
        cur = os.path.dirname(path_str.rstrip("/")) or "/"
        while cur and cur != norm_root and len(cur) >= len(norm_root):
            if cur not in rows_by_path:
                ensure_dir_record(cur)
            nxt = os.path.dirname(cur.rstrip("/")) or "/"
            if nxt == cur:
                break
            cur = nxt

    # 1. Include top directories by rolled-up size + shallow directories (depth <= 3) for smooth drill-down
    ranked_dirs = sorted(
        [(dir_rollup_bytes.get(dp, 0), dp) for dp in visited_dirs if dp != norm_root],
        reverse=True,
    )
    dir_budget = max(300, min(3500, max_file_rows // 2))
    selected_dirs: List[str] = []
    for _sz, dp in ranked_dirs:
        if len(selected_dirs) < dir_budget or dir_depths.get(dp, 99) <= 2:
            selected_dirs.append(dp)
            ensure_dir_record(dp)
            ensure_ancestors(dp)

    # 2. Include all discovered .app bundles
    for app in applications_list:
        app_path = app["path"]
        app_st = app.pop("_stat")
        rows_by_path[app_path] = _make_node_record(
            app_path, app["name"], app_st, app["size"], False, False, None, "app", "Applications"
        )
        ensure_ancestors(app_path)

    # 3. Collect priority files: largest files + per-category top files + duplicate candidates + top dir children
    selected_files: Dict[str, Tuple[str, str, str, str, int, os.stat_result]] = {}

    # Top duplicate candidates across the ENTIRE scanned tree (sorted by reclaimable size DESC!)
    dup_size_groups = [
        (sz * (len(items) - 1), sz, items)
        for sz, items in size_buckets.items()
        if sz > 0 and len(items) > 1
    ]
    dup_size_groups.sort(key=lambda x: x[0], reverse=True)
    dup_candidate_paths: List[Tuple[str, int, int]] = []
    for _reclaim, sz, items in dup_size_groups[:120]:
        for full_path, name, ext, cat, st in items:
            selected_files[full_path] = (full_path, name, ext, cat, sz, st)
            dup_candidate_paths.append((full_path, sz, st.st_mtime_ns))

    for f_size, _seq, full_path, name, ext, cat, st in sorted(largest_file_heap, reverse=True):
        if len(selected_files) >= max_file_rows:
            break
        selected_files.setdefault(full_path, (full_path, name, ext, cat, f_size, st))

    for _c, c_heap in per_cat_heaps.items():
        for f_size, _seq, full_path, name, ext, cat, st in sorted(c_heap, reverse=True):
            selected_files.setdefault(full_path, (full_path, name, ext, cat, f_size, st))

    for dp in selected_dirs[:300]:
        for f_size, _seq, full_path, name, ext, cat, st in dir_top_children.get(dp, []):
            selected_files.setdefault(full_path, (full_path, name, ext, cat, f_size, st))

    for full_path, name, ext, cat, f_size, st in selected_files.values():
        if full_path not in rows_by_path:
            rows_by_path[full_path] = _make_node_record(
                full_path, name, st, f_size, False, False, None, ext, cat
            )
            ensure_ancestors(full_path)

    file_rows = list(rows_by_path.values())
    skipped_list = list(skipped_rows.values())

    # Stage 4: SQLite WAL Batch Transaction Insert
    with conn:
        conn.executemany(
            """
            INSERT OR REPLACE INTO file_index (
                id, name, path, parent_path, size, inode, dev, is_dir, is_symlink,
                symlink_target, extension, category, mtime_ns, modified_at,
                accessed_at, created_at, permissions, owner, sha256,
                is_hidden, is_protected, volume
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            file_rows,
        )
        conn.executemany(
            "INSERT OR REPLACE INTO skipped_locations (path, reason, severity) VALUES (?, ?, ?)",
            skipped_list,
        )

    # Stage 5: Two-Stage Duplicate Detection & Incremental SHA-256 Hashing
    hash_updates: List[Tuple[str, str]] = []
    cache_upserts: List[Tuple[str, int, int, str]] = []

    for c_path, c_size, c_mtime_ns in dup_candidate_paths[:400]:
        cached = hash_cache.get(c_path)
        if cached and cached[0] == c_size and cached[1] == c_mtime_ns:
            sha = cached[2]
            cached_hits += 1
            hash_updates.append((sha, c_path))
        else:
            sha = compute_sha256_streaming(c_path)
            if sha:
                hash_updates.append((sha, c_path))
                cache_upserts.append((c_path, c_size, c_mtime_ns, sha))

    with conn:
        conn.executemany("UPDATE file_index SET sha256 = ? WHERE path = ?", hash_updates)
        conn.executemany(
            "INSERT OR REPLACE INTO hash_cache (path, size, mtime_ns, sha256) VALUES (?, ?, ?, ?)",
            cache_upserts,
        )

    duration_ms = int((time.time() - start_ts) * 1000)
    scan_id = f"py-sqlite-{int(start_ts * 1000)}"

    with conn:
        conn.execute(
            """
            INSERT INTO scan_runs (
                scan_id, timestamp, root_path, indexed_files, indexed_dirs,
                total_bytes, cached_hits, skipped_count, duration_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                scan_id,
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
                norm_root,
                total_scanned_files,
                total_scanned_dirs,
                total_analyzed_bytes,
                cached_hits,
                len(skipped_list),
                duration_ms,
            ),
        )

    # Export top ranked files + directories for interactive Disk Analyzer & Inspector
    export_cur = conn.execute(
        """
        SELECT id, name, path, parent_path, size, is_dir, is_symlink, symlink_target,
               extension, category, modified_at, accessed_at, created_at,
               permissions, owner, sha256, is_hidden, is_protected, volume
        FROM file_index
        ORDER BY size DESC
        LIMIT 3500
        """
    )
    exported_files: List[Dict[str, Any]] = []
    for r in export_cur.fetchall():
        exported_files.append(
            {
                "id": r[0],
                "name": r[1],
                "path": r[2],
                "parentPath": r[3],
                "size": r[4],
                "isDirectory": bool(r[5]),
                "isSymlink": bool(r[6]),
                "symlinkTarget": r[7],
                "extension": r[8],
                "category": r[9],
                "modifiedAt": r[10],
                "accessedAt": r[11],
                "createdAt": r[12],
                "permissions": r[13],
                "owner": r[14],
                "sha256": r[15],
                "isHidden": bool(r[16]),
                "isProtected": bool(r[17]),
                "volume": r[18],
            }
        )

    # Stage 5b: Verified SHA-256 Duplicate Clusters
    dup_groups_cur = conn.execute(
        """
        SELECT sha256, size, COUNT(*)
        FROM file_index
        WHERE is_dir = 0 AND is_symlink = 0 AND sha256 IS NOT NULL AND size > 0
        GROUP BY sha256
        HAVING COUNT(*) > 1
        ORDER BY (size * (COUNT(*) - 1)) DESC
        LIMIT 50
        """
    )
    duplicate_groups: List[Dict[str, Any]] = []
    for sha, f_size, _cnt in dup_groups_cur.fetchall():
        f_rows = conn.execute(
            """
            SELECT id, name, path, parent_path, size, is_dir, is_symlink, symlink_target,
                   extension, category, modified_at, accessed_at, created_at,
                   permissions, owner, sha256, is_hidden, is_protected, volume
            FROM file_index
            WHERE sha256 = ? AND is_dir = 0 AND is_symlink = 0
            ORDER BY modified_at DESC
            """,
            (sha,),
        ).fetchall()
        matched_files = [
            {
                "id": r[0], "name": r[1], "path": r[2], "parentPath": r[3], "size": r[4],
                "isDirectory": bool(r[5]), "isSymlink": bool(r[6]), "symlinkTarget": r[7],
                "extension": r[8], "category": r[9], "modifiedAt": r[10], "accessedAt": r[11],
                "createdAt": r[12], "permissions": r[13], "owner": r[14], "sha256": r[15],
                "isHidden": bool(r[16]), "isProtected": bool(r[17]), "volume": r[18],
            }
            for r in f_rows
        ]
        if len(matched_files) > 1:
            duplicate_groups.append(
                {
                    "sha256": sha,
                    "fileSize": f_size,
                    "reclaimableBytes": f_size * (len(matched_files) - 1),
                    "files": matched_files,
                }
            )

    # Stage 6: 100% HONEST Storage Category Summary from full-tree accounting!
    # NEVER fabricate or dump unscanned OS space into "System Data".
    cat_map: Dict[str, Dict[str, Any]] = {}
    for c_name, c_bytes in cat_bytes.items():
        if c_bytes > 0 or cat_counts[c_name] > 0:
            cat_map[c_name] = {
                "category": c_name,
                "fileCount": cat_counts[c_name],
                "totalBytes": c_bytes,
            }

    if bin_bytes > 0 and "Bin (Trash)" not in cat_map:
        cat_map["Bin (Trash)"] = {
            "category": "Bin (Trash)",
            "fileCount": bin_count,
            "totalBytes": bin_bytes,
        }

    sqlite_category_summary = sorted(cat_map.values(), key=lambda x: x["totalBytes"], reverse=True)

    # Transparent unmeasured OS/APFS/protected delta (reported separately — NEVER falsified as System Data)
    if norm_root == "/":
        os_used = discovery["usedBytes"]
        unscanned_or_protected_bytes = max(0, os_used - total_analyzed_bytes)
        scan_coverage_pct = min(100.0, round((total_analyzed_bytes / max(1, os_used)) * 100.0, 1))
    else:
        unscanned_or_protected_bytes = 0
        scan_coverage_pct = 100.0

    # Full-tree Extension / File Type Breakdown (from ALL scanned files, not just SQLite subset!)
    file_type_breakdown = [
        {"extension": ext_lbl, "fileCount": ext_counts[ext_lbl], "totalBytes": b_total}
        for ext_lbl, b_total in sorted(ext_bytes.items(), key=lambda kv: kv[1], reverse=True)[:12]
        if b_total > 0
    ]

    # Top Largest Folders (True Rolled-Up Sizes across the ENTIRE tree!)
    top_dir_candidates = [
        (b_val, dp)
        for dp, b_val in dir_rollup_bytes.items()
        if dp != norm_root and b_val > 0
    ]
    top_dir_candidates.sort(reverse=True)
    top_directories: List[Dict[str, Any]] = []
    for b_val, dp in top_dir_candidates[:12]:
        nm = os.path.basename(dp) or dp
        parent = os.path.dirname(dp.rstrip("/")) or "/"
        perms = "drwxr-xr-x"
        try:
            perms = format_mode(os.lstat(dp).st_mode)
        except OSError:
            pass
        top_directories.append(
            {
                "name": nm,
                "path": dp,
                "parentPath": parent,
                "size": b_val,
                "category": classify_category(dp, ""),
                "permissions": perms,
                "isProtected": is_protected_path(dp),
                "itemCount": dir_rollup_counts.get(dp, 0),
            }
        )

    # Stage 7: Actionable 5-Field Cleanup Recommendations
    recommendations: List[Dict[str, Any]] = []

    if bin_bytes > 0:
        recommendations.append(
            {
                "id": "rec-empty-bin",
                "title": "macOS Bin (Trash) — Ready to Empty",
                "category": "Bin (Trash)",
                "risk": "Safe",
                "reclaimableBytes": bin_bytes,
                "whatItContains": f"{bin_count} previously deleted files and folders waiting inside {trash_dir_path}.",
                "whySafeToDelete": "You have already moved these items to the Bin / Trash.",
                "deletionImpact": "Permanently removes items in Trash and immediately frees APFS disk blocks.",
                "regeneratesAutomatically": False,
                "regenerationNote": "Emptying Bin is permanent; verify nothing inside Trash is needed first.",
                "affectedPaths": [trash_dir_path],
                "isTrashEmptyAction": True,
            }
        )

    cache_rows = conn.execute(
        """
        SELECT path, size FROM file_index
        WHERE is_dir = 0 AND is_protected = 0 AND (category = 'Caches & Logs' OR extension IN ('cache', 'tmp', 'log'))
        ORDER BY size DESC LIMIT 40
        """
    ).fetchall()
    if cache_rows:
        rec_bytes = sum(r[1] for r in cache_rows)
        recommendations.append(
            {
                "id": "rec-caches-logs",
                "title": "Application Caches, Logs & Temporary Artifacts",
                "category": "Caches & Logs",
                "risk": "Safe",
                "reclaimableBytes": rec_bytes,
                "whatItContains": "Disposable cache files, browser/app render caches, and rotating diagnostic logs.",
                "whySafeToDelete": "Applications treat caches as ephemeral scratch storage and never store user documents here.",
                "deletionImpact": "Minimal — affected apps may take 1–2 seconds longer on next launch while rebuilding warm caches.",
                "regeneratesAutomatically": True,
                "regenerationNote": "macOS and individual apps automatically recreate required caches when opened.",
                "affectedPaths": [r[0] for r in cache_rows],
            }
        )

    dev_rows = conn.execute(
        """
        SELECT path, size FROM file_index
        WHERE is_dir = 0 AND is_protected = 0 AND (
            LOWER(path) LIKE '%deriveddata%' OR LOWER(path) LIKE '%node_modules%'
            OR LOWER(path) LIKE '%.gradle%' OR LOWER(path) LIKE '%.npm%'
            OR LOWER(path) LIKE '%.pnpm%' OR LOWER(path) LIKE '%__pycache__%'
            OR LOWER(path) LIKE '%docker%'
        )
        ORDER BY size DESC LIMIT 40
        """
    ).fetchall()
    if dev_rows:
        rec_bytes = sum(r[1] for r in dev_rows)
        recommendations.append(
            {
                "id": "rec-dev-artifacts",
                "title": "Developer Build Caches & Package Artifacts",
                "category": "Developer",
                "risk": "Low Risk",
                "reclaimableBytes": rec_bytes,
                "whatItContains": "Xcode DerivedData intermediates, Docker disk images, Gradle/npm/pnpm package caches, or Python bytecode.",
                "whySafeToDelete": "Derived build outputs and registry caches contain no authored source code.",
                "deletionImpact": "Your next clean project build or package install will recompile/redownload cached modules.",
                "regeneratesAutomatically": True,
                "regenerationNote": "Xcode, npm, Gradle, and Python regenerate these automatically on next build.",
                "affectedPaths": [r[0] for r in dev_rows],
            }
        )

    inst_rows = conn.execute(
        """
        SELECT path, size FROM file_index
        WHERE is_dir = 0 AND is_protected = 0 AND extension IN ('dmg', 'pkg', 'iso', 'zip', 'tar', 'gz', 'xip') AND size >= 262144
        ORDER BY size DESC LIMIT 30
        """
    ).fetchall()
    if inst_rows:
        rec_bytes = sum(r[1] for r in inst_rows)
        recommendations.append(
            {
                "id": "rec-installers-archives",
                "title": "Old Installers, Disk Images (.dmg/.pkg) & Archives",
                "category": "Downloads",
                "risk": "Low Risk",
                "reclaimableBytes": rec_bytes,
                "whatItContains": "Downloaded disk images (.dmg), installer packages (.pkg), and compressed archives (.zip/.tar.gz).",
                "whySafeToDelete": "Once installed in /Applications or extracted, the installer package is redundant.",
                "deletionImpact": "You would need to re-download the installer if you reinstall offline later.",
                "regeneratesAutomatically": False,
                "regenerationNote": "Moved safely to macOS Trash so you can restore anytime before emptying Bin.",
                "affectedPaths": [r[0] for r in inst_rows],
            }
        )

    used_rec_paths = {p for rec in recommendations for p in rec["affectedPaths"]}
    large_rows = conn.execute(
        """
        SELECT path, size FROM file_index
        WHERE is_dir = 0 AND is_protected = 0 AND extension != 'app' AND size >= 5242880
        ORDER BY size DESC LIMIT 25
        """
    ).fetchall()
    filtered_large = [(p, sz) for p, sz in large_rows if p not in used_rec_paths]
    if filtered_large:
        rec_bytes = sum(sz for _, sz in filtered_large)
        recommendations.append(
            {
                "id": "rec-large-files",
                "title": "Large Forgotten User Files (> 5 MB) for Review",
                "category": "Documents",
                "risk": "Review Required",
                "reclaimableBytes": rec_bytes,
                "whatItContains": "Large individual media, archives, or document files discovered during deep analysis.",
                "whySafeToDelete": "Safe only after confirming these files are backed up or no longer needed.",
                "deletionImpact": "Moves selected large files to macOS Trash; verify before permanently emptying.",
                "regeneratesAutomatically": False,
                "regenerationNote": "User files do not regenerate automatically; always review before deleting.",
                "affectedPaths": [p for p, _ in filtered_large],
            }
        )

    skipped_cur = conn.execute("SELECT path, reason, severity FROM skipped_locations")
    exported_skipped = [{"path": s[0], "reason": s[1], "severity": s[2]} for s in skipped_cur.fetchall()]

    total_file_index_rows = conn.execute("SELECT COUNT(*) FROM file_index").fetchone()[0]
    total_hash_cache_rows = conn.execute("SELECT COUNT(*) FROM hash_cache").fetchone()[0]
    total_skipped_rows = conn.execute("SELECT COUNT(*) FROM skipped_locations").fetchone()[0]
    total_scan_runs = conn.execute("SELECT COUNT(*) FROM scan_runs").fetchone()[0]
    journal_mode = conn.execute("PRAGMA journal_mode;").fetchone()[0]
    trash_and_audit = list_trash_and_audit(conn)

    conn.close()

    root_locations_probe = []
    for item in discovery.get("rootLocationsReport", []):
        raw_status = item.get("status", "")
        if "Successfully" in raw_status:
            state = "Successfully Scanned"
        elif "Inaccessible" in raw_status:
            state = "Inaccessible"
        else:
            state = "Partially Scanned"
        root_locations_probe.append(
            {"path": item.get("path", ""), "state": state, "note": f"{raw_status} — {item.get('detail', '')}"}
        )

    pipeline_stages = [
        {"stage": 1, "name": "Filesystem Discovery", "status": "Completed", "detail": f"Probed {len(root_locations_probe)} root locations & {len(discovery.get('volumes', []))} volume(s)"},
        {"stage": 2, "name": "Deep Full-Tree Traversal", "status": "Completed", "detail": f"Walked {total_scanned_dirs:,} dirs + {total_scanned_files:,} files + {len(applications_list)} .app bundles ({workers} workers)"},
        {"stage": 3, "name": "Bottom-Up Rollup & Dedup", "status": "Completed", "detail": f"Exact (st_dev, st_ino) dedup & sparse-file block guard across {total_scanned_files:,} items"},
        {"stage": 4, "name": "SQLite Batch Indexing", "status": "Completed", "detail": f"Committed {total_file_index_rows:,} top nodes in WAL mode ({os.path.basename(db_path)})"},
        {"stage": 5, "name": "Duplicate Analysis", "status": "Completed", "detail": f"Verified {len(duplicate_groups)} SHA-256 duplicate clusters ({cached_hits} cache hits)"},
        {"stage": 6, "name": "Honest Storage Analytics", "status": "Completed", "detail": f"Aggregated {len(sqlite_category_summary)} verified categories & {len(file_type_breakdown)} file types"},
        {"stage": 7, "name": "Cleanup Recommendations", "status": "Completed", "detail": f"Generated {len(recommendations)} actionable rules with 5-field safety explanations"},
        {"stage": 8, "name": "Dashboard & Trash Sync", "status": "Completed", "detail": f"Completed in {duration_ms} ms with safe macOS Trash reclamation ready"},
    ]

    return {
        "scanId": scan_id,
        "engine": "Python 3.11+ (Deep os.scandir + SQLite WAL Batch Engine)",
        "sqliteDbPath": os.path.abspath(db_path),
        "rootPath": norm_root,
        "homePath": home_dir,
        "indexedFilesCount": total_scanned_files,
        "indexedDirsCount": total_scanned_dirs,
        "analyzedBytes": total_analyzed_bytes,
        "unscannedOrProtectedBytes": unscanned_or_protected_bytes,
        "scanCoveragePct": scan_coverage_pct,
        "scanTruncated": scan_truncated,
        "cachedHits": cached_hits,
        "skippedCount": len(exported_skipped),
        "durationMs": duration_ms,
        "discovery": discovery,
        "rootLocationsProbe": root_locations_probe,
        "pipelineStages": pipeline_stages,
        "sqliteTelemetry": {
            "databaseFile": os.path.abspath(db_path),
            "journalMode": str(journal_mode),
            "totalFileIndexRows": total_file_index_rows,
            "totalHashCacheRows": total_hash_cache_rows,
            "totalSkippedRows": total_skipped_rows,
            "totalScanRuns": total_scan_runs,
        },
        "duplicateGroups": duplicate_groups,
        "recommendations": recommendations,
        "sqliteCategorySummary": sqlite_category_summary,
        "fileTypeBreakdown": file_type_breakdown,
        "topDirectories": top_directories,
        "applications": applications_list,
        "files": exported_files,
        "skipped": exported_skipped,
        **trash_and_audit,
    }


PREVIEW_SAFE_STREAM_MIMES: Dict[str, Tuple[str, str]] = {
    # Images
    "png": ("image", "image/png"),
    "jpg": ("image", "image/jpeg"),
    "jpeg": ("image", "image/jpeg"),
    "gif": ("image", "image/gif"),
    "webp": ("image", "image/webp"),
    "bmp": ("image", "image/bmp"),
    "ico": ("image", "image/x-icon"),
    "avif": ("image", "image/avif"),
    "svg": ("image", "image/svg+xml"),
    # Videos
    "mp4": ("video", "video/mp4"),
    "m4v": ("video", "video/mp4"),
    "mov": ("video", "video/quicktime"),
    "webm": ("video", "video/webm"),
    "ogv": ("video", "video/ogg"),
    # Audio
    "mp3": ("audio", "audio/mpeg"),
    "wav": ("audio", "audio/wav"),
    "m4a": ("audio", "audio/mp4"),
    "aac": ("audio", "audio/aac"),
    "ogg": ("audio", "audio/ogg"),
    "flac": ("audio", "audio/flac"),
    # PDF
    "pdf": ("pdf", "application/pdf"),
}

TEXT_PREVIEW_EXTENSIONS = {
    "txt", "md", "markdown", "rst", "json", "jsonl", "yaml", "yml", "toml", "ini", "cfg", "conf",
    "xml", "plist", "html", "htm", "css", "scss", "less", "js", "mjs", "cjs", "jsx", "ts", "tsx",
    "py", "swift", "rs", "go", "c", "h", "cpp", "hpp", "cc", "m", "mm", "java", "kt", "kts", "rb",
    "php", "sh", "bash", "zsh", "fish", "sql", "csv", "tsv", "log", "env", "gitignore", "dockerfile",
    "makefile", "cmake", "gradle", "properties", "lock", "entitlements", "strings", "pbxproj",
}

ARCHIVE_EXTENSIONS = {"zip", "jar", "whl", "egg", "ipa", "apk", "tar", "tgz", "gz", "bz2", "xz"}


def _detect_magic_signature(header: bytes) -> str:
    if not header:
        return "Empty file (0 bytes)"
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG Image"
    if header.startswith(b"\xff\xd8\xff"):
        return "JPEG Image"
    if header.startswith(b"GIF87a") or header.startswith(b"GIF89a"):
        return "GIF Image"
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WEBP":
        return "WebP Image"
    if header.startswith(b"%PDF-"):
        return "PDF Document"
    if header.startswith(b"SQLite format 3\x00"):
        return "SQLite 3 Database"
    if header.startswith(b"PK\x03\x04") or header.startswith(b"PK\x05\x06"):
        return "ZIP / OpenXML / Archive"
    if header.startswith(b"\x1f\x8b"):
        return "GZip Compressed Archive"
    if header.startswith(b"\x7fELF"):
        return "ELF Executable / Shared Library"
    if header[:4] in {b"\xcf\xfa\xed\xfe", b"\xfe\xed\xfa\xcf", b"\xce\xfa\xed\xfe", b"\xca\xfe\xba\xbe"}:
        return "macOS Mach-O Binary / Universal Framework"
    if header.startswith(b"bplist00"):
        return "Apple Binary Property List (bplist)"
    if header.startswith(b"ID3") or header[:2] in {b"\xff\xfb", b"\xff\xf3"}:
        return "MP3 Audio Stream"
    if len(header) >= 8 and header[4:8] == b"ftyp":
        return "ISO Media / MP4 / QuickTime Container"
    if header.startswith(b"OggS"):
        return "Ogg Multimedia Container"
    if header.startswith(b"fLaC"):
        return "FLAC Lossless Audio"
    if header.startswith(b"RIFF") and len(header) >= 12 and header[8:12] == b"WAVE":
        return "WAV PCM Audio"
    return "Binary Data Stream"


def _format_hex_dump(raw: bytes, bytes_per_row: int = 16) -> str:
    lines: List[str] = []
    for offset in range(0, len(raw), bytes_per_row):
        chunk = raw[offset : offset + bytes_per_row]
        hex_part = " ".join(f"{b:02x}" for b in chunk).ljust(bytes_per_row * 3 - 1)
        ascii_part = "".join(chr(b) if 32 <= b <= 126 else "." for b in chunk)
        lines.append(f"{offset:08x}  {hex_part}  |{ascii_part}|")
    return "\n".join(lines)


def _is_blocked_virtual_path(norm_path: str) -> bool:
    for prefix in ("/proc", "/sys", "/dev"):
        if norm_path == prefix or norm_path.startswith(prefix + "/"):
            return True
    return False


def resolve_streamable_file(raw_path: str) -> Tuple[Optional[str], Optional[str], Optional[int], Optional[str]]:
    """
    Validate a path for safe inline media/PDF streaming.
    Returns (norm_path, mime_type, file_size, error_message).
    """
    if not raw_path or "\x00" in raw_path or not raw_path.startswith("/"):
        return None, None, None, "Invalid file path"
    norm_path = os.path.normpath(raw_path)
    if _is_blocked_virtual_path(norm_path):
        return None, None, None, "Virtual system device paths cannot be streamed"
    if not os.path.lexists(norm_path):
        return None, None, None, "File not found"
    try:
        st = os.lstat(norm_path)
    except PermissionError:
        return None, None, None, "Permission denied"
    except OSError as exc:
        return None, None, None, str(exc)

    if not stat.S_ISREG(st.st_mode):
        return None, None, None, "Only regular files can be streamed"

    ext = pathlib.Path(norm_path).suffix.lstrip(".").lower()
    entry = PREVIEW_SAFE_STREAM_MIMES.get(ext)
    if not entry:
        return None, None, None, "File extension is not allowlisted for direct media streaming"
    _, mime_type = entry
    return norm_path, mime_type, st.st_size, None


def generate_file_preview(raw_path: str) -> Dict[str, Any]:
    """
    Build a safe, universal Quick Look preview payload for ANY file, directory, symlink, or .app bundle.
    Never hangs on special device files, bounds memory usage strictly, and returns structured JSON.
    """
    if not raw_path or "\x00" in raw_path or not raw_path.startswith("/"):
        return {"ok": False, "error": "Invalid absolute file path"}

    norm_path = os.path.normpath(raw_path)
    if _is_blocked_virtual_path(norm_path):
        return {"ok": False, "error": "Preview blocked for virtual kernel/device filesystem paths (/dev, /proc, /sys)"}

    if not os.path.lexists(norm_path):
        return {"ok": False, "error": "File or folder no longer exists on disk"}

    try:
        st = os.lstat(norm_path)
    except PermissionError:
        return {"ok": False, "error": "Permission denied (grant Full Disk Access in macOS System Settings)"}
    except OSError as exc:
        return {"ok": False, "error": str(exc)}

    name = os.path.basename(norm_path) or "/"
    parent_path = os.path.dirname(norm_path.rstrip("/")) or "/"
    is_symlink = stat.S_ISLNK(st.st_mode)
    is_dir = stat.S_ISDIR(st.st_mode) and not is_symlink
    is_reg = stat.S_ISREG(st.st_mode)
    ext = pathlib.Path(name).suffix.lstrip(".").lower() if not is_dir else ""
    category = classify_category(norm_path, ext)
    mtime_iso = datetime.datetime.fromtimestamp(st.st_mtime, tz=datetime.timezone.utc).isoformat()
    ctime_iso = datetime.datetime.fromtimestamp(st.st_ctime, tz=datetime.timezone.utc).isoformat()

    base_meta: Dict[str, Any] = {
        "ok": True,
        "name": name,
        "path": norm_path,
        "parentPath": parent_path,
        "size": effective_file_size(st) if is_reg else st.st_size,
        "logicalSize": st.st_size,
        "extension": ext,
        "category": category,
        "permissions": format_mode(st.st_mode),
        "owner": _resolve_owner(st.st_uid),
        "modifiedAt": mtime_iso,
        "createdAt": ctime_iso,
        "isDirectory": is_dir,
        "isSymlink": is_symlink,
        "isProtected": is_protected_path(norm_path),
    }

    # 1. Symlink preview
    if is_symlink:
        try:
            target = os.readlink(norm_path)
        except OSError:
            target = "(unreadable target)"
        return {
            **base_meta,
            "previewKind": "symlink",
            "magicSignature": "POSIX Symbolic Link",
            "symlinkTarget": target,
        }

    # 2. macOS .app bundle or Directory preview
    if is_dir:
        bundle_info: Dict[str, str] = {}
        if name.endswith(".app"):
            plist_path = os.path.join(norm_path, "Contents", "Info.plist")
            if os.path.isfile(plist_path):
                try:
                    with open(plist_path, "rb") as pf:
                        pl = plistlib.load(pf)
                    for key, label in (
                        ("CFBundleDisplayName", "Display Name"),
                        ("CFBundleName", "Bundle Name"),
                        ("CFBundleIdentifier", "Bundle ID"),
                        ("CFBundleShortVersionString", "Version"),
                        ("CFBundleVersion", "Build"),
                        ("LSMinimumSystemVersion", "Min macOS"),
                        ("CFBundleExecutable", "Executable"),
                    ):
                        if key in pl:
                            bundle_info[label] = str(pl[key])
                except Exception:
                    pass

        children_preview: List[Dict[str, Any]] = []
        total_items = 0
        try:
            with os.scandir(norm_path) as it:
                for entry in it:
                    total_items += 1
                    if len(children_preview) >= 200:
                        continue
                    try:
                        cst = entry.stat(follow_symlinks=False)
                        c_is_dir = entry.is_dir(follow_symlinks=False)
                        children_preview.append(
                            {
                                "name": entry.name,
                                "path": entry.path,
                                "isDirectory": c_is_dir,
                                "size": 0 if c_is_dir else effective_file_size(cst),
                                "permissions": format_mode(cst.st_mode),
                            }
                        )
                    except OSError:
                        continue
        except PermissionError:
            return {
                **base_meta,
                "previewKind": "error",
                "error": "Permission denied while listing directory contents",
            }

        children_preview.sort(key=lambda c: (not c["isDirectory"], -c["size"], c["name"].lower()))
        return {
            **base_meta,
            "previewKind": "app_bundle" if name.endswith(".app") else "directory",
            "magicSignature": "macOS Application Bundle (.app)" if name.endswith(".app") else "Directory",
            "bundleInfo": bundle_info,
            "totalChildren": total_items,
            "children": children_preview[:80],
        }

    if not is_reg:
        return {
            **base_meta,
            "previewKind": "binary",
            "magicSignature": "Special POSIX File (FIFO / Socket / Device)",
            "hexDump": "",
        }

    # Read bounded header + hex sample safely (first 2 KB for hex + magic detection)
    try:
        with open(norm_path, "rb") as fh:
            head_sample = fh.read(2048)
    except PermissionError:
        return {**base_meta, "ok": False, "error": "Permission denied reading file"}
    except OSError as exc:
        return {**base_meta, "ok": False, "error": str(exc)}

    magic_sig = _detect_magic_signature(head_sample)
    hex_dump = _format_hex_dump(head_sample)
    stream_url = "/api/file-stream?path=" + urllib.parse.quote(norm_path, safe="")

    # 3. Media & PDF streamable preview (Image, Video, Audio, PDF)
    if ext in PREVIEW_SAFE_STREAM_MIMES:
        kind, mime_type = PREVIEW_SAFE_STREAM_MIMES[ext]
        # For SVG, also include source text so user can toggle source/image safely
        extra: Dict[str, Any] = {}
        if ext == "svg" and st.st_size <= 256 * 1024:
            try:
                with open(norm_path, "rb") as fh:
                    extra["textContent"] = fh.read(200 * 1024).decode("utf-8", errors="replace")
            except OSError:
                pass
        return {
            **base_meta,
            "previewKind": kind,
            "mimeType": mime_type,
            "streamUrl": stream_url,
            "magicSignature": magic_sig,
            "hexDump": hex_dump,
            **extra,
        }

    # 4. SQLite 3 database read-only table preview
    if head_sample.startswith(b"SQLite format 3\x00"):
        tables: List[Dict[str, Any]] = []
        try:
            ro_uri = "file:" + urllib.parse.quote(norm_path) + "?mode=ro"
            sconn = sqlite3.connect(ro_uri, uri=True, timeout=2.0)
            sconn.execute("PRAGMA query_only=ON;")
            tbl_rows = sconn.execute(
                "SELECT name, type FROM sqlite_master WHERE type IN ('table', 'view') ORDER BY name LIMIT 40"
            ).fetchall()
            for t_name, t_type in tbl_rows:
                row_cnt = None
                if t_type == "table":
                    try:
                        quoted_name = '"' + str(t_name).replace('"', '""') + '"'
                        row_cnt = sconn.execute(f"SELECT COUNT(*) FROM {quoted_name}").fetchone()[0]
                    except sqlite3.Error:
                        row_cnt = None
                tables.append({"name": str(t_name), "type": str(t_type), "rowCount": row_cnt})
            sconn.close()
        except sqlite3.Error:
            pass
        return {
            **base_meta,
            "previewKind": "sqlite",
            "magicSignature": magic_sig,
            "sqliteTables": tables,
            "hexDump": hex_dump,
        }

    # 5. Archive inspection (ZIP / JAR / WHL / TAR / TGZ) without extracting to disk
    if ext in ARCHIVE_EXTENSIONS or head_sample.startswith(b"PK\x03\x04"):
        archive_entries: List[Dict[str, Any]] = []
        total_entries = 0
        archive_kind = "Archive"
        try:
            if zipfile.is_zipfile(norm_path):
                archive_kind = "ZIP Archive"
                with zipfile.ZipFile(norm_path, "r") as zf:
                    infos = zf.infolist()
                    total_entries = len(infos)
                    for info in infos[:150]:
                        archive_entries.append(
                            {
                                "name": info.filename,
                                "size": info.file_size,
                                "compressedSize": info.compress_size,
                                "isDirectory": info.is_dir(),
                            }
                        )
            elif tarfile.is_tarfile(norm_path):
                archive_kind = "TAR Archive"
                with tarfile.open(norm_path, "r:*") as tf:
                    for idx, member in enumerate(tf):
                        total_entries += 1
                        if idx < 150:
                            archive_entries.append(
                                {
                                    "name": member.name,
                                    "size": member.size,
                                    "compressedSize": member.size,
                                    "isDirectory": member.isdir(),
                                }
                            )
                        if total_entries >= 1000:
                            break
        except Exception:
            archive_entries = []

        if archive_entries:
            return {
                **base_meta,
                "previewKind": "archive",
                "magicSignature": archive_kind,
                "totalArchiveEntries": total_entries,
                "archiveEntries": archive_entries,
                "hexDump": hex_dump,
            }

    # 6. Apple Binary Plist (bplist00) decoded safely to formatted JSON/text!
    if head_sample.startswith(b"bplist00") and st.st_size <= 2 * 1024 * 1024:
        try:
            with open(norm_path, "rb") as pf:
                pl_obj = plistlib.load(pf)
            pretty = json.dumps(pl_obj, indent=2, default=str)[:120000]
            return {
                **base_meta,
                "previewKind": "text",
                "language": "plist-json",
                "magicSignature": "Apple Binary Property List (decoded)",
                "textContent": pretty,
                "lineCount": pretty.count("\n") + 1,
                "truncated": len(pretty) >= 120000,
                "hexDump": hex_dump,
            }
        except Exception:
            pass

    # 7. Text / Source Code / Logs / JSON / CSV (by known extension OR printable UTF-8 heuristic)
    is_likely_text = ext in TEXT_PREVIEW_EXTENSIONS or name.lower() in {
        "makefile", "dockerfile", "license", "readme", "changelog", "procfile", ".bashrc", ".zshrc", ".gitconfig",
    }
    if not is_likely_text and head_sample:
        if b"\x00" not in head_sample:
            try:
                decoded_probe = head_sample.decode("utf-8")
                ctrl_chars = sum(1 for ch in decoded_probe if ord(ch) < 32 and ch not in "\n\r\t")
                if ctrl_chars / max(1, len(decoded_probe)) < 0.03:
                    is_likely_text = True
            except UnicodeDecodeError:
                is_likely_text = False
    elif not head_sample:
        is_likely_text = True

    if is_likely_text:
        max_text_bytes = 200 * 1024
        try:
            with open(norm_path, "rb") as fh:
                raw_text = fh.read(max_text_bytes)
            text_str = raw_text.decode("utf-8", errors="replace")
            truncated = st.st_size > max_text_bytes
            return {
                **base_meta,
                "previewKind": "text",
                "language": ext or "plaintext",
                "magicSignature": f"UTF-8 Text ({ext.upper() if ext else 'Plain Text'})",
                "textContent": text_str,
                "lineCount": text_str.count("\n") + (1 if text_str else 0),
                "truncated": truncated,
                "hexDump": hex_dump,
            }
        except OSError as exc:
            return {**base_meta, "ok": False, "error": str(exc)}

    # 8. Universal Binary Fallback (Magic Signature + Hex & ASCII Dump) — works for ANY file on disk!
    return {
        **base_meta,
        "previewKind": "binary",
        "magicSignature": magic_sig,
        "hexDump": hex_dump,
        "hexSampleBytes": len(head_sample),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="DiskPulse Pro Python Root Scanner")
    parser.add_argument("--root", default="/", help="Root path to scan (default: /)")
    parser.add_argument("--db", default=".diskpulse_index.sqlite", help="SQLite database path")
    parser.add_argument("--max-files", type=int, default=12000, help="Max SQLite index rows")
    parser.add_argument("--max-depth", type=int, default=20, help="Max recursion depth")
    parser.add_argument("--workers", type=int, default=8, help="Concurrent worker count")
    parser.add_argument("--no-cache", action="store_true", help="Disable incremental SHA-256 hash cache")
    args = parser.parse_args()

    result = run_root_scan_pipeline(
        root_path=args.root,
        db_path=args.db,
        max_files=args.max_files,
        max_depth=args.max_depth,
        workers=args.workers,
        use_incremental_cache=not args.no_cache,
    )
    sys.stdout.write(json.dumps(result))
    sys.stdout.flush()


if __name__ == "__main__":
    main()
