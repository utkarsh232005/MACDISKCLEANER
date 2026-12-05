#!/usr/bin/env python3
"""
DiskPulse Pro — Pure Python 3.11+ Companion Server & Native Swift 6 Project Hub
Designed with macos-design-skill (https://github.com/ceorkm/macos-design-skill):
- Independent Light & Dark mode palettes (Apple HIG colors, never inverted)
- Authentic macOS window chrome, 10px radius, layered 0.5px shadows, traffic lights
- Translucent vibrancy sidebar & top bar (backdrop-filter: saturate(180%) blur(20px))
- Detailed macOS System Settings-grade storage analytics (Categories, Apps, Largest Folders, File Types)
- Real safe deletion to macOS Trash (~/.Trash), Restore, Empty Bin & SQLite Audit Log
- Slide-out right File Inspector panel with Floating Action Bar, ⌘K Command Palette, ⌘/ Shortcuts
Zero React · Zero Node.js · Zero Vite · 100% Hybrid Swift 6 + Python 3.11+
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import pathlib
import threading
import zipfile
from typing import Any, Dict, List

from scanner.diskpulse_engine import (
    empty_trash_bin,
    get_trash_and_audit_state,
    move_paths_to_trash,
    restore_from_trash,
    run_root_scan_pipeline,
)

ROOT_DIR = pathlib.Path(__file__).resolve().parent
SQLITE_DB_PATH = str(ROOT_DIR / ".diskpulse_index.sqlite")
SCAN_LOCK = threading.Lock()


def list_hybrid_source_files() -> List[Dict[str, Any]]:
    """Collect all Swift 6 and Python source files in the Hybrid codebase."""
    entries: List[Dict[str, Any]] = []
    search_roots = [
        ROOT_DIR / "macos-swift",
        ROOT_DIR / "scanner",
        ROOT_DIR / "tests",
        ROOT_DIR / "scripts",
    ]
    allowed_exts = {".swift", ".py", ".plist", ".entitlements"}

    for base in search_roots:
        if not base.exists():
            continue
        for file_path in sorted(base.rglob("*")):
            if file_path.is_file() and file_path.suffix in allowed_exts:
                rel = file_path.relative_to(ROOT_DIR).as_posix()
                lang = "Swift 6" if file_path.suffix == ".swift" else (
                    "Python 3.11" if file_path.suffix == ".py" else "macOS Config"
                )
                content = file_path.read_text(encoding="utf-8", errors="replace")
                entries.append(
                    {
                        "path": rel,
                        "language": lang,
                        "lines": content.count("\n") + 1,
                        "bytes": file_path.stat().st_size,
                        "content": content,
                    }
                )

    server_py = ROOT_DIR / "app_server.py"
    if server_py.exists():
        content = server_py.read_text(encoding="utf-8", errors="replace")
        entries.append(
            {
                "path": "app_server.py",
                "language": "Python 3.11",
                "lines": content.count("\n") + 1,
                "bytes": server_py.stat().st_size,
                "content": content,
            }
        )
    return entries


def build_zip_bundle() -> bytes:
    """Create an in-memory ZIP archive of the complete Swift 6 + Python Hybrid macOS project."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for item in list_hybrid_source_files():
            zf.writestr(f"DiskPulsePro/{item['path']}", item["content"])
    return buf.getvalue()


def resolve_target_root(req_root: str) -> str:
    if req_root == "workspace":
        return str(ROOT_DIR)
    if req_root == "home":
        return os.path.expanduser("~")
    if req_root == "/":
        return "/"
    candidate = os.path.normpath(os.path.expanduser(req_root))
    if os.path.isdir(candidate):
        return candidate
    return "/"


HTML_PAGE = r"""<!doctype html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DiskPulse Pro — Hybrid Swift 6 + Python macOS Disk Analyzer</title>
  <meta name="description" content="Native macOS-designed Hybrid Swift 6 + Python 3.11+ root-level disk analyzer with detailed storage analytics, SHA-256 duplicate detection, and safe Trash space reclamation." />
  <meta property="og:title" content="DiskPulse Pro — Hybrid Swift 6 + Python macOS Disk Analyzer" />
  <meta property="og:description" content="Native macOS-designed Hybrid Swift 6 + Python 3.11+ root-level disk analyzer with detailed storage analytics, SHA-256 duplicate detection, and safe Trash space reclamation." />
  <style>
    /* =====================================================================
       macOS Native Design System (from macos-design-skill)
       Independent Light & Dark Palettes — Never directly inverted
       ===================================================================== */
    :root, [data-theme="light"] {
      --desktop-bg: radial-gradient(circle at 20% 20%, #e4eaf5 0%, #d8e1f0 45%, #cfd8ea 100%);
      --bg-primary: #FFFFFF;
      --bg-secondary: #F5F5F7;
      --bg-tertiary: #E8E8ED;
      --bg-elevated: #FFFFFF;

      --sidebar-bg: rgba(246, 246, 246, 0.78);
      --topbar-bg: rgba(255, 255, 255, 0.82);
      --panel-bg: rgba(255, 255, 255, 0.90);
      --floating-bg: rgba(255, 255, 255, 0.86);

      --text-primary: #1D1D1F;
      --text-secondary: #6E6E73;
      --text-tertiary: #AEAEB2;

      --border: rgba(0, 0, 0, 0.08);
      --border-strong: rgba(0, 0, 0, 0.14);

      --accent: #007AFF;
      --accent-hover: #0066D6;
      --accent-soft: rgba(0, 122, 255, 0.12);

      --sys-green: #34C759;
      --sys-red: #FF3B30;
      --sys-red-soft: rgba(255, 59, 48, 0.12);
      --sys-orange: #FF9500;
      --sys-yellow: #FFCC00;
      --sys-purple: #AF52DE;
      --sys-pink: #FF2D55;
      --sys-teal: #5AC8FA;

      --surface-hover: rgba(0, 0, 0, 0.045);
      --surface-active: rgba(0, 0, 0, 0.08);

      --shadow-card: 0 0 0 0.5px rgba(0, 0, 0, 0.06), 0 1px 2px rgba(0, 0, 0, 0.05);
      --shadow-popover: 0 0 0 0.5px rgba(0, 0, 0, 0.08), 0 4px 16px rgba(0, 0, 0, 0.10);
      --shadow-modal: 0 0 0 0.5px rgba(0, 0, 0, 0.10), 0 2px 8px rgba(0, 0, 0, 0.08), 0 8px 30px rgba(0, 0, 0, 0.14), 0 24px 60px rgba(0, 0, 0, 0.08);
      --shadow-window: 0 0 0 0.5px rgba(0, 0, 0, 0.12), 0 12px 40px rgba(0, 0, 0, 0.16), 0 40px 80px rgba(0, 0, 0, 0.10);
      --code-bg: #F5F5F7;
      --code-text: #1D1D1F;
    }

    [data-theme="dark"] {
      --desktop-bg: radial-gradient(circle at 18% 15%, #1c2436 0%, #12151f 52%, #0c0e14 100%);
      --bg-primary: #1C1C1E;
      --bg-secondary: #2C2C2E;
      --bg-tertiary: #3A3A3C;
      --bg-elevated: #262629;

      --sidebar-bg: rgba(30, 30, 32, 0.78);
      --topbar-bg: rgba(28, 28, 30, 0.82);
      --panel-bg: rgba(38, 38, 41, 0.92);
      --floating-bg: rgba(44, 44, 46, 0.86);

      --text-primary: #F5F5F7;
      --text-secondary: #98989D;
      --text-tertiary: #636366;

      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.16);

      --accent: #0A84FF;
      --accent-hover: #409CFF;
      --accent-soft: rgba(10, 132, 255, 0.18);

      --sys-green: #30D158;
      --sys-red: #FF453A;
      --sys-red-soft: rgba(255, 69, 58, 0.18);
      --sys-orange: #FF9F0A;
      --sys-yellow: #FFD60A;
      --sys-purple: #BF5AF2;
      --sys-pink: #FF375F;
      --sys-teal: #64D2FF;

      --surface-hover: rgba(255, 255, 255, 0.06);
      --surface-active: rgba(255, 255, 255, 0.10);

      --shadow-card: 0 0 0 0.5px rgba(255, 255, 255, 0.08), 0 1px 3px rgba(0, 0, 0, 0.28);
      --shadow-popover: 0 0 0 0.5px rgba(255, 255, 255, 0.10), 0 6px 20px rgba(0, 0, 0, 0.40);
      --shadow-modal: 0 0 0 0.5px rgba(255, 255, 255, 0.14), 0 8px 32px rgba(0, 0, 0, 0.55), 0 24px 60px rgba(0, 0, 0, 0.45);
      --shadow-window: 0 0 0 0.5px rgba(255, 255, 255, 0.14), 0 16px 48px rgba(0, 0, 0, 0.52), 0 40px 80px rgba(0, 0, 0, 0.36);
      --code-bg: #161618;
      --code-text: #E5E5EA;
    }

    :root {
      --ease-out: cubic-bezier(0.25, 0.46, 0.45, 0.94);
      --ease-spring: cubic-bezier(0.34, 1.56, 0.64, 1);
      --duration-fast: 150ms;
      --duration-normal: 250ms;
    }

    * { box-sizing: border-box; margin: 0; padding: 0; }

    body {
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display", "Helvetica Neue", Helvetica, Arial, sans-serif;
      font-size: 13px;
      line-height: 18px;
      background: var(--desktop-bg);
      color: var(--text-primary);
      min-height: 100vh;
      padding: 14px;
      display: flex;
      -webkit-font-smoothing: antialiased;
      transition: background var(--duration-normal) var(--ease-out), color var(--duration-fast) var(--ease-out);
    }

    .mono {
      font-family: "SF Mono", "Menlo", "Monaco", ui-monospace, monospace;
      font-variant-numeric: tabular-nums;
    }

    /* Native macOS Window Container */
    .macos-window {
      width: 100%;
      min-height: calc(100vh - 28px);
      border-radius: 10px;
      box-shadow: var(--shadow-window);
      background: var(--bg-primary);
      display: flex;
      overflow: hidden;
      position: relative;
      transition: background var(--duration-normal) var(--ease-out);
    }

    /* Translucent Vibrancy Sidebar (232px) */
    aside.sidebar {
      width: 232px;
      flex-shrink: 0;
      background: var(--sidebar-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      border-right: 0.5px solid var(--border);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      transition: width var(--duration-normal) var(--ease-out), opacity var(--duration-fast) var(--ease-out);
      user-select: none;
    }
    aside.sidebar.collapsed {
      width: 0;
      overflow: hidden;
      border-right: none;
      opacity: 0;
    }

    .traffic-zone {
      height: 50px;
      padding: 0 14px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-shrink: 0;
    }
    .traffic-lights {
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .tl-dot {
      width: 12px;
      height: 12px;
      border-radius: 50%;
      border: 0.5px solid rgba(0,0,0,0.12);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      font-size: 9px;
      font-weight: 700;
      color: transparent;
      cursor: default;
      transition: color var(--duration-fast) var(--ease-out);
    }
    .tl-dot.close { background: #FF5F57; }
    .tl-dot.min { background: #FEBC2E; }
    .tl-dot.max { background: #28C840; }
    .traffic-lights:hover .tl-dot { color: rgba(0, 0, 0, 0.58); }

    .sidebar-scroll {
      flex: 1;
      overflow-y: auto;
      padding: 4px 10px 12px;
    }
    .nav-section-label {
      font-size: 10.5px;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: var(--text-tertiary);
      padding: 12px 10px 5px;
    }
    .nav-btn {
      width: 100%;
      height: 30px;
      background: transparent;
      border: none;
      border-radius: 6px;
      padding: 0 10px;
      color: var(--text-primary);
      font: 400 13px -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
      display: flex;
      align-items: center;
      justify-content: space-between;
      cursor: pointer;
      transition: background var(--duration-fast) var(--ease-out);
      margin-bottom: 2px;
    }
    .nav-btn:hover { background: var(--surface-hover); }
    .nav-btn.active {
      background: var(--surface-active);
      font-weight: 500;
    }
    .nav-btn-left {
      display: flex;
      align-items: center;
      gap: 8px;
      min-width: 0;
    }
    .nav-btn svg {
      width: 16px;
      height: 16px;
      stroke: var(--text-secondary);
      fill: none;
      stroke-width: 1.6;
      stroke-linecap: round;
      stroke-linejoin: round;
      flex-shrink: 0;
    }
    .nav-btn.active svg { stroke: var(--accent); }
    .nav-count {
      font-size: 11px;
      color: var(--text-secondary);
    }

    .sidebar-foot {
      padding: 12px 14px;
      border-top: 0.5px solid var(--border);
      font-size: 11.5px;
    }
    .cap-track {
      height: 5px;
      border-radius: 99px;
      background: var(--bg-tertiary);
      overflow: hidden;
      margin: 7px 0;
    }
    .cap-fill {
      height: 100%;
      background: var(--accent);
      border-radius: 99px;
      width: 0%;
      transition: width 350ms var(--ease-out);
    }

    /* Main Column */
    .main-column {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      background: var(--bg-primary);
      position: relative;
    }

    /* Top Bar (~50px, translucent vibrancy) */
    header.topbar {
      height: 50px;
      padding: 0 18px;
      background: var(--topbar-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      border-bottom: 0.5px solid var(--border);
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-shrink: 0;
      z-index: 10;
    }
    .topbar-left {
      display: flex;
      align-items: center;
      gap: 10px;
      min-width: 0;
    }
    .topbar-title {
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.015em;
      white-space: nowrap;
    }
    .topbar-subtitle {
      font-size: 11.5px;
      color: var(--text-secondary);
      white-space: nowrap;
      overflow: hidden;
      text-overflow: ellipsis;
    }
    .topbar-right {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
    }

    .mac-search {
      display: flex;
      align-items: center;
      gap: 6px;
      height: 28px;
      width: 210px;
      padding: 0 9px;
      border-radius: 6px;
      background: var(--bg-secondary);
      box-shadow: inset 0 0 0 0.5px var(--border-strong);
      transition: width var(--duration-normal) var(--ease-out), box-shadow var(--duration-fast) var(--ease-out);
    }
    .mac-search:focus-within {
      width: 256px;
      box-shadow: 0 0 0 2.5px var(--accent-soft), inset 0 0 0 0.5px var(--accent);
    }
    .mac-search svg {
      width: 13px;
      height: 13px;
      stroke: var(--text-secondary);
      fill: none;
      stroke-width: 1.8;
      flex-shrink: 0;
    }
    .mac-search input {
      border: none;
      outline: none;
      background: transparent;
      color: var(--text-primary);
      font-size: 12px;
      width: 100%;
      font-family: inherit;
    }
    .mac-search input::placeholder { color: var(--text-tertiary); }

    /* macOS Buttons */
    .btn {
      height: 28px;
      padding: 0 11px;
      border-radius: 6px;
      border: none;
      background: var(--bg-secondary);
      color: var(--text-primary);
      box-shadow: var(--shadow-card);
      font: 500 12px -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      cursor: pointer;
      white-space: nowrap;
      text-decoration: none;
      transition: background var(--duration-fast) var(--ease-out), transform 100ms ease, opacity var(--duration-fast);
    }
    .btn:hover { background: var(--bg-tertiary); }
    .btn:active { transform: scale(0.98); }
    .btn.primary {
      background: var(--accent);
      color: #FFFFFF;
      box-shadow: 0 0 0 0.5px rgba(0, 0, 0, 0.12), 0 1px 2px rgba(0, 122, 255, 0.25);
    }
    .btn.primary:hover { background: var(--accent-hover); }
    .btn.danger {
      background: var(--sys-red);
      color: #FFFFFF;
      box-shadow: 0 0 0 0.5px rgba(0, 0, 0, 0.14), 0 1px 2px rgba(255, 59, 48, 0.25);
    }
    .btn.danger:hover { filter: brightness(1.08); }
    .btn.danger-soft {
      background: var(--sys-red-soft);
      color: var(--sys-red);
      box-shadow: inset 0 0 0 0.5px rgba(255, 69, 58, 0.28);
    }
    .btn.danger-soft:hover { background: rgba(255, 69, 58, 0.24); }
    .btn.sm { height: 24px; padding: 0 8px; font-size: 11.5px; }
    .btn:disabled { opacity: 0.45; cursor: not-allowed; pointer-events: none; }

    .icon-btn {
      width: 28px;
      height: 28px;
      border-radius: 6px;
      border: none;
      background: transparent;
      color: var(--text-secondary);
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      text-decoration: none;
      transition: background var(--duration-fast) var(--ease-out), color var(--duration-fast) var(--ease-out);
    }
    .icon-btn:hover { background: var(--surface-hover); color: var(--text-primary); }
    .icon-btn.danger:hover { background: var(--sys-red-soft); color: var(--sys-red); }
    .icon-btn:disabled { opacity: 0.35; cursor: not-allowed; }
    .icon-btn svg {
      width: 15px;
      height: 15px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.65;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* macOS System Settings Info (i) Button */
    .info-circle-btn {
      width: 22px;
      height: 22px;
      border-radius: 50%;
      border: 1px solid var(--border-strong);
      background: transparent;
      color: var(--text-secondary);
      font-size: 11px;
      font-weight: 600;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      cursor: pointer;
      transition: all var(--duration-fast);
    }
    .info-circle-btn:hover {
      border-color: var(--accent);
      color: var(--accent);
      background: var(--accent-soft);
    }

    .kbd {
      display: inline-flex;
      align-items: center;
      padding: 1px 5px;
      font-size: 10.5px;
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
      background: rgba(128, 128, 128, 0.14);
      border-radius: 4px;
      border: 0.5px solid rgba(128, 128, 128, 0.22);
      color: inherit;
      opacity: 0.78;
      line-height: 15px;
    }
    .btn.primary .kbd {
      background: rgba(255, 255, 255, 0.20);
      border-color: rgba(255, 255, 255, 0.28);
      opacity: 0.92;
    }

    /* Workspace Scroll Canvas */
    .workspace-body {
      flex: 1;
      display: flex;
      min-height: 0;
      position: relative;
      overflow: hidden;
    }
    main.content {
      flex: 1;
      overflow-y: auto;
      padding: 20px 24px 32px;
      display: flex;
      flex-direction: column;
      gap: 18px;
    }

    /* Cards & Surface Hierarchy */
    .card {
      background: var(--bg-elevated);
      border-radius: 8px;
      box-shadow: var(--shadow-card);
      padding: 16px 18px;
      transition: background var(--duration-normal) var(--ease-out);
    }
    .section-title {
      font-size: 15px;
      font-weight: 600;
      letter-spacing: -0.015em;
    }
    .headline {
      font-size: 22px;
      font-weight: 700;
      letter-spacing: -0.025em;
      line-height: 28px;
      margin-top: 4px;
    }
    .meta-strip {
      font-size: 11.5px;
      color: var(--text-secondary);
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .caption { font-size: 11.5px; color: var(--text-secondary); margin-top: 2px; }

    /* KPI Grid */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-top: 14px;
      padding-top: 14px;
      border-top: 0.5px solid var(--border);
    }
    .kpi-num {
      font-size: 17px;
      font-weight: 600;
      letter-spacing: -0.01em;
      margin-top: 3px;
    }

    /* macOS Storage Segmented Bar + Legend */
    .seg-bar {
      height: 16px;
      border-radius: 6px;
      background: var(--bg-secondary);
      box-shadow: inset 0 0 0 0.5px var(--border);
      padding: 2px;
      display: flex;
      gap: 2px;
      margin-top: 12px;
      overflow: hidden;
    }
    .seg { height: 100%; border-radius: 3px; transition: opacity var(--duration-fast); }
    .seg:hover { opacity: 0.84; }
    .seg-legend {
      display: flex;
      flex-wrap: wrap;
      gap: 10px 14px;
      margin-top: 10px;
      font-size: 11.5px;
      color: var(--text-secondary);
    }
    .legend-item {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      cursor: pointer;
    }
    .legend-item:hover { color: var(--text-primary); }
    .legend-dot {
      width: 8px;
      height: 8px;
      border-radius: 50%;
      flex-shrink: 0;
    }

    .two-col { display: grid; grid-template-columns: 7fr 5fr; gap: 16px; }
    .two-col-even { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }

    /* Mini Bar for File Type / Folder Share */
    .mini-track {
      height: 5px;
      width: 80px;
      background: var(--bg-tertiary);
      border-radius: 99px;
      overflow: hidden;
      display: inline-block;
      vertical-align: middle;
    }
    .mini-fill {
      height: 100%;
      background: var(--accent);
      border-radius: 99px;
    }

    /* Tables */
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 12px; }
    th {
      text-align: left;
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      padding: 7px 8px;
      border-bottom: 0.5px solid var(--border-strong);
    }
    td {
      padding: 8px 8px;
      border-bottom: 0.5px solid var(--border);
      vertical-align: middle;
    }
    tr:last-child td { border-bottom: none; }
    tbody tr.clickable { cursor: pointer; transition: background var(--duration-fast) var(--ease-out); }
    tbody tr.clickable:hover { background: var(--surface-hover); }
    tbody tr.selected { background: var(--accent-soft); }
    .text-right { text-align: right; white-space: nowrap; }

    .ok { color: var(--sys-green); }
    .warn { color: var(--sys-orange); }
    .err { color: var(--sys-red); }

    .controls-row {
      margin-top: 14px;
      padding-top: 14px;
      border-top: 0.5px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      align-items: center;
      font-size: 12px;
    }
    select, input[type="text"].mac-input {
      height: 28px;
      padding: 0 9px;
      border-radius: 6px;
      border: none;
      background: var(--bg-secondary);
      color: var(--text-primary);
      box-shadow: inset 0 0 0 0.5px var(--border-strong);
      font-size: 12px;
      font-family: inherit;
    }

    /* Filter Chip inside Disk Analyzer */
    .filter-banner {
      display: none;
      align-items: center;
      justify-content: space-between;
      padding: 8px 12px;
      margin-top: 10px;
      border-radius: 6px;
      background: var(--accent-soft);
      font-size: 12px;
    }
    .filter-banner.show { display: flex; }

    /* Interactive Treemap */
    .treemap {
      display: flex;
      gap: 6px;
      height: 108px;
      margin-top: 14px;
    }
    .tm-block {
      background: var(--accent-soft);
      border: 0.5px solid rgba(10, 132, 255, 0.35);
      border-radius: 8px;
      padding: 10px 12px;
      cursor: pointer;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      min-width: 78px;
      color: var(--text-primary);
      text-align: left;
      transition: transform var(--duration-fast) var(--ease-out), background var(--duration-fast);
    }
    .tm-block:hover { background: rgba(10, 132, 255, 0.25); transform: translateY(-1px); }

    /* Slide-Out Right File Inspector Panel */
    aside.inspector {
      width: 312px;
      flex-shrink: 0;
      background: var(--panel-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      border-left: 0.5px solid var(--border);
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      padding: 16px;
      transform: translateX(0);
      transition: transform 280ms var(--ease-out), width 280ms var(--ease-out), opacity 200ms ease;
      position: relative;
      overflow-y: auto;
    }
    aside.inspector.hidden {
      width: 0;
      padding: 0;
      border-left: none;
      opacity: 0;
      transform: translateX(100%);
      overflow: hidden;
    }
    .insp-row {
      display: flex;
      justify-content: space-between;
      gap: 10px;
      padding: 7px 0;
      border-bottom: 0.5px solid var(--border);
      font-size: 12px;
    }
    .insp-key { color: var(--text-secondary); flex-shrink: 0; }
    .insp-val { text-align: right; word-break: break-all; }

    .floating-action-bar {
      position: sticky;
      bottom: 4px;
      margin: 16px auto 0;
      display: inline-flex;
      gap: 6px;
      padding: 6px 8px;
      background: var(--floating-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      border-radius: 10px;
      box-shadow: var(--shadow-popover);
    }

    /* Codebase Explorer */
    .code-shell { display: grid; grid-template-columns: 270px 1fr; gap: 14px; margin-top: 14px; }
    .file-list {
      border-radius: 8px;
      background: var(--bg-secondary);
      box-shadow: inset 0 0 0 0.5px var(--border);
      max-height: 500px;
      overflow-y: auto;
    }
    .file-list button {
      width: 100%;
      background: transparent;
      border: none;
      border-bottom: 0.5px solid var(--border);
      padding: 8px 11px;
      text-align: left;
      color: var(--text-secondary);
      cursor: pointer;
      font: 400 11.5px "SF Mono", Menlo, monospace;
      display: flex;
      flex-direction: column;
      gap: 2px;
      transition: background var(--duration-fast);
    }
    .file-list button:hover { background: var(--surface-hover); color: var(--text-primary); }
    .file-list button.active { background: var(--accent-soft); color: var(--text-primary); font-weight: 500; }
    pre.code-view {
      background: var(--code-bg);
      color: var(--code-text);
      border-radius: 8px;
      box-shadow: inset 0 0 0 0.5px var(--border);
      padding: 16px;
      max-height: 500px;
      overflow: auto;
      font: 400 11.5px/1.6 "SF Mono", Menlo, Monaco, monospace;
    }

    /* Modals: Command Palette, Shortcuts, Confirm Deletion */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.42);
      display: none;
      align-items: flex-start;
      justify-content: center;
      padding-top: 11vh;
      z-index: 120;
    }
    .modal-backdrop.open { display: flex; }
    .palette-modal {
      width: 540px;
      max-width: calc(100vw - 32px);
      background: var(--panel-bg);
      backdrop-filter: saturate(180%) blur(24px);
      -webkit-backdrop-filter: saturate(180%) blur(24px);
      border-radius: 12px;
      box-shadow: var(--shadow-modal);
      overflow: hidden;
      animation: popIn 160ms var(--ease-out);
    }
    @keyframes popIn {
      from { opacity: 0; transform: scale(0.97) translateY(-6px); }
      to { opacity: 1; transform: scale(1) translateY(0); }
    }
    .palette-head {
      padding: 14px 16px;
      border-bottom: 0.5px solid var(--border);
      display: flex;
      align-items: center;
      gap: 10px;
    }
    .palette-head input {
      flex: 1;
      border: none;
      outline: none;
      background: transparent;
      color: var(--text-primary);
      font-size: 15px;
      font-family: inherit;
    }
    .palette-results { max-height: 320px; overflow-y: auto; padding: 6px; }
    .palette-item {
      width: 100%;
      border: none;
      background: transparent;
      color: var(--text-primary);
      padding: 9px 12px;
      border-radius: 6px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 13px;
      cursor: pointer;
      text-align: left;
    }
    .palette-item:hover, .palette-item.selected { background: var(--accent-soft); }

    .confirm-path-list {
      max-height: 180px;
      overflow-y: auto;
      background: var(--bg-secondary);
      border-radius: 6px;
      box-shadow: inset 0 0 0 0.5px var(--border);
      padding: 8px 10px;
      margin: 12px 0;
      font-size: 11.5px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }

    /* Toast */
    .toast {
      position: fixed;
      right: 28px;
      bottom: 26px;
      background: var(--floating-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      box-shadow: var(--shadow-popover);
      border-radius: 10px;
      padding: 9px 14px;
      font-size: 12.5px;
      font-weight: 500;
      display: flex;
      align-items: center;
      gap: 8px;
      opacity: 0;
      transform: translateY(12px);
      pointer-events: none;
      transition: opacity 200ms var(--ease-out), transform 240ms var(--ease-spring);
      z-index: 200;
    }
    .toast.show { opacity: 1; transform: translateY(0); }

    /* Drag-and-Drop Overlay */
    .drop-overlay {
      position: absolute;
      inset: 12px;
      border-radius: 10px;
      border: 2px dashed var(--accent);
      background: var(--accent-soft);
      backdrop-filter: blur(8px);
      display: none;
      align-items: center;
      justify-content: center;
      flex-direction: column;
      gap: 8px;
      z-index: 80;
      pointer-events: none;
    }
    .drop-overlay.active { display: flex; }

    .view { display: none; flex-direction: column; gap: 18px; }
    .view.active { display: flex; }

    footer.bottom-bar {
      height: 28px;
      padding: 0 18px;
      border-top: 0.5px solid var(--border);
      background: var(--bg-secondary);
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 11px;
      color: var(--text-secondary);
      flex-shrink: 0;
    }

    @media (max-width: 1020px) {
      body { padding: 0; }
      .macos-window { border-radius: 0; min-height: 100vh; }
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
      .two-col, .two-col-even, .code-shell { grid-template-columns: 1fr; }
      .mac-search { width: 148px; }
    }
  </style>
</head>
<body>
  <div class="macos-window" id="macos-window">
    <div class="drop-overlay" id="drop-overlay">
      <div class="section-title" style="color:var(--accent);">Drop Files or Folders to Inspect</div>
      <div class="caption">Calculates sizes and SHA-256 digests locally inside DiskPulse Pro</div>
    </div>

    <!-- Vibrancy Sidebar -->
    <aside class="sidebar" id="sidebar">
      <div>
        <div class="traffic-zone">
          <div class="traffic-lights" aria-label="Window controls">
            <span class="tl-dot close" title="Close">×</span>
            <span class="tl-dot min" title="Minimize">−</span>
            <span class="tl-dot max" title="Zoom">+</span>
          </div>
          <button type="button" class="icon-btn" id="btn-toggle-sidebar" title="Toggle Sidebar (⌘\)">
            <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/></svg>
          </button>
        </div>

        <div class="sidebar-scroll">
          <div class="nav-section-label">Storage</div>
          <button class="nav-btn active" data-view="dashboard" data-title="Storage Overview">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></svg>
              <span>Dashboard</span>
            </span>
          </button>
          <button class="nav-btn" data-view="analyzer" data-title="Disk Analyzer">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><path d="M3 7a2 2 0 0 1 2-2h5l2 2h7a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/></svg>
              <span>Disk Analyzer</span>
            </span>
          </button>
          <button class="nav-btn" data-view="duplicates" data-title="Duplicate Finder">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/></svg>
              <span>Duplicate Finder</span>
            </span>
            <span id="nav-dup-count" class="nav-count mono">0</span>
          </button>
          <button class="nav-btn" data-view="cleanup" data-title="Smart Cleanup">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/></svg>
              <span>Smart Cleanup</span>
            </span>
            <span id="nav-rec-count" class="nav-count mono">0</span>
          </button>
          <button class="nav-btn" data-view="trash" data-title="Trash & Reclaimed">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/><path d="M10 11v6M14 11v6"/><path d="M9 6V4a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v2"/></svg>
              <span>Trash &amp; Reclaimed</span>
            </span>
            <span id="nav-trash-count" class="nav-count mono">0</span>
          </button>

          <div class="nav-section-label">Hybrid Engine</div>
          <button class="nav-btn" data-view="root-engine" data-title="Root Engine">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>
              <span>Root Engine (Swift + Py)</span>
            </span>
          </button>
          <button class="nav-btn" data-view="codebase" data-title="Swift 6 + Python Code">
            <span class="nav-btn-left">
              <svg viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
              <span>Swift 6 + Python Code</span>
            </span>
            <span id="nav-file-count" class="nav-count mono">0</span>
          </button>
        </div>
      </div>

      <div class="sidebar-foot">
        <div style="display:flex;justify-content:space-between;align-items:center;">
          <span style="font-weight:600;">Macintosh HD (/)</span>
          <span id="side-used" class="mono" style="color:var(--text-secondary);">--</span>
        </div>
        <div class="cap-track"><div id="side-bar" class="cap-fill"></div></div>
        <div style="display:flex;justify-content:space-between;color:var(--text-secondary);font-size:11px;" class="mono">
          <span id="side-free">Free: --</span>
          <span id="side-pct">--%</span>
        </div>
      </div>
    </aside>

    <!-- Main Column -->
    <div class="main-column">
      <header class="topbar">
        <div class="topbar-left">
          <button type="button" class="icon-btn" id="btn-show-sidebar" style="display:none;" title="Show Sidebar (⌘\)">
            <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/></svg>
          </button>
          <div class="topbar-title" id="crumb-title">Storage Overview</div>
          <span class="topbar-subtitle mono" id="topbar-root-crumb">/</span>
        </div>

        <div class="topbar-right">
          <div class="mac-search" title="Search files or press ⌘K for Command Palette">
            <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input id="global-search" type="text" placeholder="Search files..." />
            <span class="kbd">⌘K</span>
          </div>

          <button type="button" class="icon-btn" id="btn-theme-toggle" title="Switch Light / Dark Appearance">
            <svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
          </button>

          <button type="button" class="icon-btn" id="btn-shortcuts" title="Keyboard Shortcuts (⌘/)">
            <svg viewBox="0 0 24 24"><rect x="2" y="6" width="20" height="12" rx="2"/><line x1="6" y1="10" x2="6.01" y2="10"/><line x1="10" y1="10" x2="10.01" y2="10"/><line x1="14" y1="10" x2="14.01" y2="10"/><line x1="18" y1="10" x2="18.01" y2="10"/><line x1="8" y1="14" x2="16" y2="14"/></svg>
          </button>

          <a class="icon-btn" href="/api/download-bundle" title="Export Native Swift 6 + Python Project (.zip)">
            <svg viewBox="0 0 24 24"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><polyline points="16 6 12 2 8 6"/><line x1="12" y1="2" x2="12" y2="15"/></svg>
          </a>

          <button id="btn-run-scan" class="btn primary" type="button">
            <span>Scan Disk</span>
            <span class="kbd">⌘⇧R</span>
          </button>
        </div>
      </header>

      <div class="workspace-body">
        <main class="content">
          <!-- DASHBOARD VIEW -->
          <section id="view-dashboard" class="view active">
            <!-- macOS System Settings-style Volume Storage Hero -->
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
                <div>
                  <div class="meta-strip">
                    <span id="dash-vol-name" style="font-weight:600;color:var(--text-primary);">Macintosh HD</span>
                    <span>·</span>
                    <span id="dash-vol-meta">APFS Root Analysis</span>
                    <span>·</span>
                    <span id="dash-scan-meta">SQLite WAL Index</span>
                  </div>
                  <h1 id="dash-headline" class="headline mono">Scanning root filesystem...</h1>
                </div>
                <div style="display:flex;gap:8px;align-items:center;">
                  <select id="top-scope-select" title="Choose scan target">
                    <option value="/">Root Filesystem (/)</option>
                    <option value="home">Home Folder (~)</option>
                    <option value="workspace">App Workspace</option>
                  </select>
                  <button type="button" class="btn danger-soft" id="btn-quick-cleanup">Reclaim Space</button>
                </div>
              </div>

              <div id="dash-seg-bar" class="seg-bar"></div>
              <div id="dash-seg-legend" class="seg-legend"></div>

              <div class="kpi-grid">
                <div>
                  <div class="caption">Total Disk Capacity</div>
                  <div id="kpi-cap" class="kpi-num mono">--</div>
                  <div class="caption">Live os.statvfs volume</div>
                </div>
                <div>
                  <div class="caption">Used Disk Space</div>
                  <div id="kpi-used" class="kpi-num mono">--</div>
                  <div id="kpi-nodes" class="caption">-- indexed objects</div>
                </div>
                <div>
                  <div class="caption">Available Space</div>
                  <div id="kpi-free" class="kpi-num mono">--</div>
                  <div id="kpi-analyzed" class="caption">Deep-indexed: --</div>
                </div>
                <div>
                  <div class="caption">Reclaimable Space</div>
                  <div id="kpi-reclaim" class="kpi-num mono ok">--</div>
                  <div id="kpi-reclaim-sub" class="caption">Duplicates + Cleanup</div>
                </div>
              </div>
            </div>

            <!-- Storage Categories (with macOS (i) Drill-down) + Largest Folders -->
            <div class="two-col">
              <div class="card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <div>
                    <h2 class="section-title">Storage Categories</h2>
                    <p class="caption">Click (i) on any category to inspect &amp; delete files to reclaim space</p>
                  </div>
                </div>
                <table>
                  <thead><tr><th>Category</th><th class="text-right">Items</th><th class="text-right">Share</th><th class="text-right">Size</th><th class="text-right">Inspect</th></tr></thead>
                  <tbody id="dash-cat-body"></tbody>
                </table>
              </div>

              <div class="card">
                <h2 class="section-title">Largest Folders (Rolled-Up Size)</h2>
                <p class="caption">Click any folder to open in Disk Analyzer, or click Trash to reclaim space</p>
                <table>
                  <thead><tr><th>Folder</th><th class="text-right">Files</th><th class="text-right">Total Size</th><th class="text-right">Action</th></tr></thead>
                  <tbody id="dash-dirs-body"></tbody>
                </table>
              </div>
            </div>

            <!-- File Type Breakdown + Installed Apps / Largest Files -->
            <div class="two-col-even">
              <div class="card">
                <h2 class="section-title">File Type &amp; Extension Breakdown</h2>
                <p class="caption">Top space-consuming file extensions across the indexed tree</p>
                <table>
                  <thead><tr><th>Extension</th><th class="text-right">Count</th><th>Distribution</th><th class="text-right">Total Size</th></tr></thead>
                  <tbody id="dash-ext-body"></tbody>
                </table>
              </div>

              <div class="card">
                <div style="display:flex;justify-content:space-between;align-items:center;">
                  <div>
                    <h2 class="section-title" id="dash-right-title">Largest Individual Files</h2>
                    <p class="caption" id="dash-right-sub">Click a file to inspect metadata, or click Trash to safely remove</p>
                  </div>
                  <div style="display:flex;gap:4px;">
                    <button type="button" class="btn sm primary" id="tab-btn-files">Files</button>
                    <button type="button" class="btn sm" id="tab-btn-apps">Apps (<span id="apps-count-lbl">0</span>)</button>
                  </div>
                </div>
                <table>
                  <thead><tr><th>Name</th><th>Category</th><th class="text-right">Size</th><th class="text-right">Action</th></tr></thead>
                  <tbody id="dash-large-body"></tbody>
                </table>
              </div>
            </div>
          </section>

          <!-- DISK ANALYZER VIEW -->
          <section id="view-analyzer" class="view">
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                  <h1 class="section-title">Hierarchical Disk Analyzer &amp; Treemap</h1>
                  <div id="an-path" class="caption mono">/</div>
                </div>
                <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
                  <button id="btn-trash-selected" class="btn danger" type="button" disabled>Move Selected to Trash</button>
                  <button id="btn-up-dir" class="btn" type="button">Up Directory</button>
                  <input id="an-search" class="mac-input" type="text" placeholder="Filter directory..." />
                </div>
              </div>

              <div id="an-filter-banner" class="filter-banner">
                <span id="an-filter-text">Filtering by category</span>
                <button type="button" class="btn sm" id="btn-clear-cat-filter">Clear Filter</button>
              </div>

              <div id="treemap-box" class="treemap"></div>

              <table>
                <thead>
                  <tr>
                    <th style="width:28px;"><input type="checkbox" id="an-select-all" title="Select all non-protected items" /></th>
                    <th>Name</th>
                    <th>Category</th>
                    <th>Permissions</th>
                    <th class="text-right">Size</th>
                    <th class="text-right">Action</th>
                  </tr>
                </thead>
                <tbody id="an-body"></tbody>
              </table>
            </div>
          </section>

          <!-- DUPLICATE FINDER VIEW -->
          <section id="view-duplicates" class="view">
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                  <h1 class="section-title">SHA-256 Duplicate File Detection</h1>
                  <p class="caption">Two-stage SQLite size grouping + cryptographic SHA-256 verification. Keeps the newest copy and safely moves redundant copies to Trash.</p>
                </div>
                <button id="btn-trash-all-dups" class="btn danger" type="button" disabled>Trash All Extra Copies</button>
              </div>
              <div id="dup-container" style="margin-top:14px;display:flex;flex-direction:column;gap:12px;"></div>
            </div>
          </section>

          <!-- SMART CLEANUP VIEW -->
          <section id="view-cleanup" class="view">
            <div class="card">
              <h1 class="section-title">Intelligent Storage Cleanup &amp; Space Reclamation</h1>
              <p class="caption">Every cleanup recommendation explains contents, safety, impact, regeneration, and exact reclaimable size before asking for confirmation.</p>
              <div id="rec-container" style="margin-top:14px;display:flex;flex-direction:column;gap:12px;"></div>
            </div>
          </section>

          <!-- TRASH & RECLAIMED VIEW -->
          <section id="view-trash" class="view">
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                  <h1 class="section-title">macOS Trash Staging &amp; Space Reclaimed</h1>
                  <p class="caption">Items moved to Trash by DiskPulse Pro can be restored anytime, or permanently emptied to free APFS blocks immediately.</p>
                </div>
                <button id="btn-empty-bin" class="btn danger" type="button">Empty Bin Permanently</button>
              </div>

              <div class="kpi-grid" style="grid-template-columns:repeat(3,minmax(0,1fr));">
                <div>
                  <div class="caption">Items Currently in Trash</div>
                  <div id="trash-kpi-count" class="kpi-num mono">0</div>
                </div>
                <div>
                  <div class="caption">Space Staged in Trash</div>
                  <div id="trash-kpi-size" class="kpi-num mono warn">0 B</div>
                </div>
                <div>
                  <div class="caption">Total Reclaimed (Audit Log)</div>
                  <div id="trash-kpi-reclaimed" class="kpi-num mono ok">0 B</div>
                </div>
              </div>
            </div>

            <div class="two-col-even">
              <div class="card">
                <h2 class="section-title">Items Staged in Trash</h2>
                <p class="caption">Click Restore to move a file or folder back to its exact original path</p>
                <table>
                  <thead><tr><th>Item</th><th>Source</th><th class="text-right">Size</th><th class="text-right">Restore</th></tr></thead>
                  <tbody id="trash-items-body"></tbody>
                </table>
              </div>

              <div class="card">
                <h2 class="section-title">Persistent Cleanup Audit Log</h2>
                <p class="caption">Recorded inside SQLite WAL (.diskpulse_index.sqlite)</p>
                <table>
                  <thead><tr><th>Time</th><th>Action</th><th class="text-right">Items</th><th class="text-right">Bytes</th></tr></thead>
                  <tbody id="audit-log-body"></tbody>
                </table>
              </div>
            </div>
          </section>

          <!-- ROOT ENGINE VIEW -->
          <section id="view-root-engine" class="view">
            <div class="card">
              <div class="meta-strip">
                <span>Hybrid Swift 6 + Python 3.11+</span>
                <span>·</span>
                <span>SQLite WAL Persistent Index</span>
                <span>·</span>
                <span>Inode Deduplication (st_dev, st_ino)</span>
              </div>
              <h1 class="headline">Root-Level Disk Analysis Engine</h1>
              <p class="caption">Dedicated Python os.scandir() + recursive folder rollup + SQLite WAL indexer paired with native Swift 6 Concurrency traversal.</p>
              <div class="controls-row">
                <label>Root Target
                  <select id="opt-root">
                    <option value="/">/ (Root Filesystem)</option>
                    <option value="home">~ (Home Folder)</option>
                    <option value="workspace">App Workspace</option>
                  </select>
                </label>
                <label>Workers
                  <select id="opt-workers">
                    <option value="2">2 Workers</option>
                    <option value="6" selected>6 Workers</option>
                    <option value="8">8 Workers</option>
                  </select>
                </label>
                <label style="display:flex;align-items:center;gap:6px;cursor:pointer;">
                  <input id="opt-cache" type="checkbox" checked />
                  SQLite Incremental Hash Cache
                </label>
                <button id="btn-engine-scan" class="btn primary" type="button">Run Python + SQLite Scan</button>
                <button id="btn-benchmark" class="btn" type="button">
                  <span>Run Benchmark</span>
                  <span class="kbd">⌘B</span>
                </button>
              </div>
            </div>

            <div class="two-col">
              <div class="card">
                <h2 class="section-title">8-Stage Root Scanning Pipeline</h2>
                <p id="pipe-duration" class="caption">Live telemetry from scanner/diskpulse_engine.py</p>
                <table>
                  <thead><tr><th>#</th><th>Stage</th><th>Status</th><th>Detail</th></tr></thead>
                  <tbody id="pipe-body"></tbody>
                </table>
              </div>
              <div class="card">
                <h2 class="section-title">Persistent SQLite WAL Telemetry</h2>
                <p id="sql-db-path" class="caption mono">--</p>
                <table>
                  <tbody id="sql-telemetry-body"></tbody>
                </table>
                <h3 class="section-title" style="margin-top:18px;">Cold vs Incremental Benchmark</h3>
                <table>
                  <thead><tr><th>Mode</th><th class="text-right">Duration</th><th class="text-right">Cache Hits</th></tr></thead>
                  <tbody id="bench-body"><tr><td colspan="3" class="caption">Press ⌘B or click Run Benchmark to measure live timings.</td></tr></tbody>
                </table>
              </div>
            </div>

            <div class="card">
              <h2 class="section-title">Root-Level Location Status Probe (3-State Classification)</h2>
              <p class="caption">Distinguishes Successfully Scanned, Partially Scanned, and Inaccessible directories</p>
              <table>
                <thead><tr><th>Root Directory</th><th>Scan State</th><th>Permission &amp; Mount Detail</th></tr></thead>
                <tbody id="probe-body"></tbody>
              </table>
            </div>
          </section>

          <!-- SWIFT 6 + PYTHON CODEBASE EXPLORER -->
          <section id="view-codebase" class="view">
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                  <h1 class="section-title">Native Swift 6 + Python 3.11+ Codebase</h1>
                  <p class="caption">Build on macOS 14+ with <span class="mono">cd macos-swift &amp;&amp; swift run</span> or open <span class="mono">Package.swift</span> in Xcode 16</p>
                </div>
                <a class="btn primary" href="/api/download-bundle">Download macOS Project (.zip)</a>
              </div>
              <div class="code-shell">
                <div id="code-file-list" class="file-list"></div>
                <pre id="code-viewer" class="code-view">Loading Swift 6 and Python source files...</pre>
              </div>
            </div>
          </section>
        </main>

        <!-- Slide-Out Right File Inspector Panel -->
        <aside class="inspector hidden" id="inspector-panel" aria-label="File Inspector">
          <div>
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
              <span class="section-title">Inspector</span>
              <button type="button" class="icon-btn" id="btn-close-inspector" title="Close Inspector (Esc)">
                <svg viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
              </button>
            </div>
            <div id="inspector-name" style="font-size:14px;font-weight:600;word-break:break-word;">--</div>
            <div id="inspector-sub" class="caption mono" style="margin-bottom:14px;">--</div>
            <div id="inspector-rows"></div>
          </div>

          <div class="floating-action-bar">
            <button type="button" class="btn sm" id="insp-copy-path">Copy Path</button>
            <button type="button" class="btn sm" id="insp-open-parent">Reveal</button>
            <button type="button" class="btn sm danger" id="insp-trash-btn">Move to Trash</button>
          </div>
        </aside>
      </div>

      <footer class="bottom-bar mono">
        <span id="status-text">Initializing Python os.scandir() + SQLite WAL Root Scanner...</span>
        <span>⌘K Command Palette · ⌘/ Shortcuts · Safe macOS Trash Reclamation</span>
      </footer>
    </div>
  </div>

  <!-- Explicit Delete / Empty Bin Confirmation Modal -->
  <div class="modal-backdrop" id="confirm-backdrop">
    <div class="palette-modal" role="dialog" aria-label="Confirm Space Reclamation" style="width:520px;padding:18px 20px;">
      <div style="display:flex;justify-content:space-between;align-items:center;">
        <h2 id="confirm-title" class="section-title">Confirm Move to Trash</h2>
        <button type="button" class="icon-btn" id="btn-close-confirm" title="Cancel (Esc)">
          <svg viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <p id="confirm-desc" class="caption" style="margin-top:6px;line-height:17px;"></p>
      <div id="confirm-size-row" style="margin-top:10px;padding:9px 12px;border-radius:6px;background:var(--bg-secondary);display:flex;justify-content:space-between;align-items:center;">
        <span style="font-size:12px;color:var(--text-secondary);">Estimated Space to Reclaim</span>
        <strong id="confirm-reclaim-size" class="mono ok" style="font-size:14px;">0 B</strong>
      </div>
      <div id="confirm-paths" class="confirm-path-list mono"></div>
      <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:14px;">
        <button type="button" class="btn" id="btn-confirm-cancel">Cancel</button>
        <button type="button" class="btn danger" id="btn-confirm-exec">Move to Trash</button>
      </div>
    </div>
  </div>

  <!-- Command Palette Modal (⌘K) -->
  <div class="modal-backdrop" id="palette-backdrop">
    <div class="palette-modal" role="dialog" aria-label="Command Palette">
      <div class="palette-head">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" style="opacity:0.6"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
        <input id="palette-input" type="text" placeholder="Jump to view, run scan, or search indexed files..." />
        <span class="kbd">Esc</span>
      </div>
      <div class="palette-results" id="palette-results"></div>
    </div>
  </div>

  <!-- Keyboard Shortcuts Cheat Sheet Modal (⌘/) -->
  <div class="modal-backdrop" id="shortcuts-backdrop">
    <div class="palette-modal" role="dialog" aria-label="Keyboard Shortcuts" style="width:420px;padding:18px;">
      <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:12px;">
        <h2 class="section-title">Keyboard Shortcuts</h2>
        <button type="button" class="icon-btn" id="btn-close-shortcuts" title="Close (Esc)">
          <svg viewBox="0 0 24 24"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
      </div>
      <div class="insp-row"><span>Open Command Palette</span><span class="kbd">⌘K</span></div>
      <div class="insp-row"><span>Run Python + SQLite Root Scan</span><span class="kbd">⌘⇧R</span></div>
      <div class="insp-row"><span>Run Cold vs Incremental Benchmark</span><span class="kbd">⌘B</span></div>
      <div class="insp-row"><span>Toggle Sidebar</span><span class="kbd">⌘\</span></div>
      <div class="insp-row"><span>Switch Views (Dashboard → Code)</span><span class="kbd">⌘1 – ⌘7</span></div>
      <div class="insp-row" style="border-bottom:none;"><span>Dismiss Panel or Modal</span><span class="kbd">Esc</span></div>
    </div>
  </div>

  <!-- Optimistic Toast Notification -->
  <div class="toast" id="toast" role="status" aria-live="polite">
    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--sys-green)" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>
    <span id="toast-msg">Done</span>
  </div>

  <script>
    const CAT_COLORS = {
      'Documents': 'var(--sys-red)',
      'Applications': 'var(--sys-orange)',
      'Developer': 'var(--sys-yellow)',
      'Mail & Messages': 'var(--sys-green)',
      'Caches & Logs': 'var(--sys-purple)',
      'Downloads': 'var(--accent)',
      'Photos': 'var(--sys-teal)',
      'Videos': 'var(--sys-pink)',
      'Music & Audio': '#5856D6',
      'Bin (Trash)': '#AEAEB2',
      'System Data': '#8E8E93',
      'Other': '#636366'
    };

    const NAV_ORDER = [
      ['dashboard', 'Storage Overview'],
      ['analyzer', 'Disk Analyzer'],
      ['duplicates', 'Duplicate Finder'],
      ['cleanup', 'Smart Cleanup'],
      ['trash', 'Trash & Reclaimed'],
      ['root-engine', 'Root Engine'],
      ['codebase', 'Swift 6 + Python Code']
    ];

    let scanData = null;
    let sourceFiles = [];
    let currentDir = '/';
    let activeCategoryFilter = null;
    let selectedPaths = new Set();
    let inspectedFile = null;
    let rightCardTab = 'files';
    let pendingConfirmAction = null;
    let toastTimer = null;

    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
      document.documentElement.setAttribute('data-theme', 'light');
    }

    function fmtBytes(bytes) {
      if (!bytes || bytes <= 0) return '0 B';
      const units = ['B', 'KB', 'MB', 'GB', 'TB'];
      let idx = 0, val = bytes;
      while (val >= 1024 && idx < units.length - 1) { val /= 1024; idx++; }
      return val.toFixed(idx === 0 ? 0 : 2) + ' ' + units[idx];
    }

    function esc(str) {
      return String(str ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }

    function showToast(msg) {
      const el = document.getElementById('toast');
      document.getElementById('toast-msg').textContent = msg;
      el.classList.add('show');
      clearTimeout(toastTimer);
      toastTimer = setTimeout(() => el.classList.remove('show'), 2800);
    }

    function switchView(viewId, label) {
      document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
      const target = document.getElementById('view-' + viewId);
      if (target) target.classList.add('active');
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === viewId));
      document.getElementById('crumb-title').textContent = label || viewId;
    }

    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => switchView(btn.dataset.view, btn.dataset.title));
    });

    // Confirmation Modal for Safe Deletion / Permanent Empty Bin
    const confirmBackdrop = document.getElementById('confirm-backdrop');
    function openConfirmModal(opts) {
      pendingConfirmAction = opts;
      document.getElementById('confirm-title').textContent = opts.title;
      document.getElementById('confirm-desc').textContent = opts.description;
      document.getElementById('confirm-reclaim-size').textContent = fmtBytes(opts.reclaimableBytes || 0);
      document.getElementById('btn-confirm-exec').textContent = opts.confirmLabel || 'Move to Trash';
      const listEl = document.getElementById('confirm-paths');
      const paths = opts.paths || [];
      if (paths.length === 0) {
        listEl.innerHTML = '<div style="color:var(--text-secondary);">All staged files inside macOS Trash / Bin</div>';
      } else {
        const preview = paths.slice(0, 30);
        listEl.innerHTML = preview.map(p => '<div style="word-break:break-all;">' + esc(p) + '</div>').join('') +
          (paths.length > 30 ? '<div style="color:var(--text-secondary);">... and ' + (paths.length - 30) + ' more paths</div>' : '');
      }
      confirmBackdrop.classList.add('open');
    }

    function closeConfirmModal() {
      pendingConfirmAction = null;
      confirmBackdrop.classList.remove('open');
    }

    document.getElementById('btn-close-confirm').addEventListener('click', closeConfirmModal);
    document.getElementById('btn-confirm-cancel').addEventListener('click', closeConfirmModal);
    confirmBackdrop.addEventListener('click', e => { if (e.target === confirmBackdrop) closeConfirmModal(); });

    document.getElementById('btn-confirm-exec').addEventListener('click', async () => {
      if (!pendingConfirmAction) return;
      const action = pendingConfirmAction;
      const execBtn = document.getElementById('btn-confirm-exec');
      execBtn.disabled = true;
      execBtn.textContent = 'Processing...';
      try {
        if (action.mode === 'empty-bin') {
          const res = await fetch('/api/trash/empty', { method: 'POST' });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || 'Failed to empty Bin');
          showToast('Emptied Bin permanently: reclaimed ' + fmtBytes(data.freedBytes));
        } else {
          const res = await fetch('/api/trash', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ paths: action.paths, sourceAction: action.sourceAction || 'User Cleanup' })
          });
          const data = await res.json();
          if (!res.ok) throw new Error(data.error || 'Delete request failed');
          const count = (data.deleted || []).length;
          const failCount = (data.failed || []).length;
          if (count > 0) {
            showToast('Moved ' + count + ' item(s) to Trash (' + fmtBytes(data.reclaimedBytes) + ' reclaimed)');
          } else if (failCount > 0) {
            showToast('Blocked: ' + (data.failed[0].reason || 'Permission denied'));
          }
        }
        selectedPaths.clear();
        closeConfirmModal();
        closeInspector();
        await runScan(true);
      } catch (err) {
        showToast('Error: ' + err.message);
      } finally {
        execBtn.disabled = false;
      }
    });

    function requestTrashPaths(paths, totalSize, sourceAction, titleText) {
      const cleanPaths = (paths || []).filter(Boolean);
      if (cleanPaths.length === 0) return;
      openConfirmModal({
        mode: 'trash',
        title: titleText || ('Move ' + cleanPaths.length + ' Item(s) to Trash?'),
        description: 'Reversible safe cleanup: items are moved to macOS Trash (~/.Trash) and removed from the active index. SIP-protected system paths are strictly blocked. You can restore anytime from Trash & Reclaimed.',
        paths: cleanPaths,
        reclaimableBytes: totalSize,
        sourceAction: sourceAction || 'User Cleanup',
        confirmLabel: 'Move to Trash'
      });
    }

    function requestEmptyBin(estBytes) {
      openConfirmModal({
        mode: 'empty-bin',
        title: 'Permanently Empty Bin (Trash)?',
        description: 'Permanent action: deletes all files currently inside Trash staging (~/.Trash on macOS) and immediately reclaims physical APFS storage blocks. This cannot be undone.',
        paths: [],
        reclaimableBytes: estBytes || 0,
        confirmLabel: 'Empty Bin Permanently'
      });
    }

    // Slide-Out Right File Inspector
    function openInspector(file) {
      if (!file) return;
      inspectedFile = file;
      document.getElementById('inspector-panel').classList.remove('hidden');
      document.getElementById('inspector-name').textContent = file.name;
      document.getElementById('inspector-sub').textContent = (file.category || 'File') + ' · ' + fmtBytes(file.size);
      const rows = [
        ['Full Path', file.path],
        ['Parent', file.parentPath || '/'],
        ['Type', file.isDirectory ? 'Directory (Rolled-Up)' : (file.extension ? '.' + file.extension : 'File')],
        ['Permissions', file.permissions || '--'],
        ['Owner', file.owner || '--'],
        ['Modified', (file.modifiedAt || '').slice(0, 19).replace('T', ' ')],
        ['Protection', file.isProtected ? 'SIP / System Protected' : 'User Eligible for Trash'],
        ['SHA-256', file.sha256 ? file.sha256.slice(0, 20) + '…' : 'Not hashed']
      ];
      document.getElementById('inspector-rows').innerHTML = rows.map(([k, v]) =>
        '<div class="insp-row"><span class="insp-key">' + esc(k) + '</span><span class="insp-val mono">' + esc(v) + '</span></div>'
      ).join('');
      const trashBtn = document.getElementById('insp-trash-btn');
      trashBtn.disabled = Boolean(file.isProtected);
      trashBtn.title = file.isProtected ? 'Protected macOS system path cannot be deleted' : 'Move safely to Trash';
    }

    function closeInspector() {
      inspectedFile = null;
      document.getElementById('inspector-panel').classList.add('hidden');
    }

    document.getElementById('btn-close-inspector').addEventListener('click', closeInspector);
    document.getElementById('insp-copy-path').addEventListener('click', async () => {
      if (!inspectedFile) return;
      try { await navigator.clipboard.writeText(inspectedFile.path); } catch {}
      showToast('Path copied to clipboard');
    });
    document.getElementById('insp-open-parent').addEventListener('click', () => {
      if (!inspectedFile) return;
      activeCategoryFilter = null;
      currentDir = inspectedFile.isDirectory ? inspectedFile.path : (inspectedFile.parentPath || '/');
      switchView('analyzer', 'Disk Analyzer');
      renderAnalyzer();
    });
    document.getElementById('insp-trash-btn').addEventListener('click', () => {
      if (!inspectedFile || inspectedFile.isProtected) return;
      requestTrashPaths([inspectedFile.path], inspectedFile.size, 'File Inspector', 'Move "' + inspectedFile.name + '" to Trash?');
    });

    // Sidebar Toggle & Theme Switch
    function toggleSidebar() {
      const sb = document.getElementById('sidebar');
      const showBtn = document.getElementById('btn-show-sidebar');
      const collapsed = sb.classList.toggle('collapsed');
      showBtn.style.display = collapsed ? 'inline-flex' : 'none';
    }
    document.getElementById('btn-toggle-sidebar').addEventListener('click', toggleSidebar);
    document.getElementById('btn-show-sidebar').addEventListener('click', toggleSidebar);

    document.getElementById('btn-theme-toggle').addEventListener('click', () => {
      const cur = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      showToast('Switched to ' + (next === 'dark' ? 'Dark' : 'Light') + ' Appearance');
    });

    // Dashboard Right Card Tab (Files vs Apps)
    document.getElementById('tab-btn-files').addEventListener('click', () => {
      rightCardTab = 'files';
      renderDashboardRightCard();
    });
    document.getElementById('tab-btn-apps').addEventListener('click', () => {
      rightCardTab = 'apps';
      renderDashboardRightCard();
    });

    function renderDashboardRightCard() {
      if (!scanData) return;
      const btnF = document.getElementById('tab-btn-files');
      const btnA = document.getElementById('tab-btn-apps');
      btnF.classList.toggle('primary', rightCardTab === 'files');
      btnA.classList.toggle('primary', rightCardTab === 'apps');
      const apps = scanData.applications || [];
      document.getElementById('apps-count-lbl').textContent = apps.length;
      const body = document.getElementById('dash-large-body');

      if (rightCardTab === 'apps') {
        document.getElementById('dash-right-title').textContent = 'Installed Applications (.app)';
        document.getElementById('dash-right-sub').textContent = 'Measured recursively across /Applications & ~/Applications';
        if (apps.length === 0) {
          body.innerHTML = '<tr><td colspan="4" class="caption">No macOS .app bundles detected in current scan target. Switch to Files tab or scan / on macOS.</td></tr>';
          return;
        }
        const topApps = apps.slice(0, 10);
        body.innerHTML = topApps.map((a, idx) =>
          '<tr class="clickable" data-app-idx="' + idx + '">' +
            '<td class="mono" style="max-width:190px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-weight:500;">' + esc(a.name) + '</td>' +
            '<td>Applications</td>' +
            '<td class="text-right mono">' + fmtBytes(a.size) + '</td>' +
            '<td class="text-right"><button type="button" class="icon-btn danger" data-trash-app="' + idx + '" title="Move Application to Trash">' +
              '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg></button></td>' +
          '</tr>'
        ).join('');
        body.querySelectorAll('[data-trash-app]').forEach(btn => {
          btn.addEventListener('click', e => {
            e.stopPropagation();
            const a = topApps[Number(btn.dataset.trashApp)];
            requestTrashPaths([a.path], a.size, 'Applications Cleanup', 'Move "' + a.name + '" to Trash?');
          });
        });
        body.querySelectorAll('tr[data-app-idx]').forEach(tr => {
          tr.addEventListener('click', () => {
            const a = topApps[Number(tr.dataset.appIdx)];
            openInspector({
              name: a.name, path: a.path, parentPath: '/Applications', size: a.size,
              category: 'Applications', isDirectory: false, extension: 'app',
              permissions: 'drwxr-xr-x', owner: 'macOS', modifiedAt: a.modifiedAt, isProtected: false
            });
          });
        });
      } else {
        document.getElementById('dash-right-title').textContent = 'Largest Individual Files';
        document.getElementById('dash-right-sub').textContent = 'Click a row to inspect, or click Trash to safely remove';
        const largest = (scanData.files || []).filter(f => !f.isDirectory).slice(0, 10);
        if (largest.length === 0) {
          body.innerHTML = '<tr><td colspan="4" class="caption">No indexed files found yet.</td></tr>';
          return;
        }
        body.innerHTML = largest.map((f, idx) =>
          '<tr class="clickable" data-large-idx="' + idx + '">' +
            '<td class="mono" style="max-width:190px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="' + esc(f.path) + '">' + esc(f.name) + '</td>' +
            '<td>' + esc(f.category) + '</td>' +
            '<td class="text-right mono">' + fmtBytes(f.size) + '</td>' +
            '<td class="text-right"><button type="button" class="icon-btn danger" data-trash-lg="' + idx + '" ' + (f.isProtected ? 'disabled title="SIP Protected"' : 'title="Move to Trash"') + '>' +
              '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg></button></td>' +
          '</tr>'
        ).join('');
        body.querySelectorAll('[data-trash-lg]').forEach(btn => {
          btn.addEventListener('click', e => {
            e.stopPropagation();
            const f = largest[Number(btn.dataset.trashLg)];
            requestTrashPaths([f.path], f.size, 'Largest Files Cleanup', 'Move "' + f.name + '" to Trash?');
          });
        });
        body.querySelectorAll('tr[data-large-idx]').forEach(tr => {
          tr.addEventListener('click', () => openInspector(largest[Number(tr.dataset.largeIdx)]));
        });
      }
    }

    // Master Render
    function renderAll() {
      if (!scanData) return;
      const d = scanData;
      const cap = d.discovery?.totalCapacityBytes || 1;
      const used = Math.max(d.discovery?.usedBytes || 0, d.analyzedBytes || 0);
      const avail = d.discovery?.availableBytes || 0;
      const pctUsed = Math.min(100, Math.round((used / cap) * 100));
      const dupReclaim = (d.duplicateGroups || []).reduce((s, g) => s + (g.reclaimableBytes || 0), 0);
      const recReclaim = (d.recommendations || []).reduce((s, r) => s + (r.reclaimableBytes || 0), 0);

      const primaryVol = (d.discovery?.volumes || [])[0];
      document.getElementById('dash-vol-name').textContent = primaryVol ? primaryVol.name : 'Macintosh HD';
      document.getElementById('dash-vol-meta').textContent = primaryVol ? primaryVol.filesystemType : 'APFS';
      document.getElementById('dash-scan-meta').textContent = 'Indexed in ' + d.durationMs + ' ms';
      document.getElementById('topbar-root-crumb').textContent = d.rootPath;

      document.getElementById('dash-headline').textContent = fmtBytes(used) + ' of ' + fmtBytes(cap) + ' used';
      document.getElementById('kpi-cap').textContent = fmtBytes(cap);
      document.getElementById('kpi-used').textContent = fmtBytes(used);
      document.getElementById('kpi-nodes').textContent = d.indexedFilesCount.toLocaleString() + ' files · ' + d.indexedDirsCount.toLocaleString() + ' folders';
      document.getElementById('kpi-free').textContent = fmtBytes(avail);
      document.getElementById('kpi-analyzed').textContent = 'Deep-indexed: ' + fmtBytes(d.analyzedBytes);
      document.getElementById('kpi-reclaim').textContent = fmtBytes(dupReclaim + recReclaim);
      document.getElementById('kpi-reclaim-sub').textContent = (d.duplicateGroups || []).length + ' dup clusters · ' + (d.recommendations || []).length + ' cleanup rules';

      document.getElementById('side-used').textContent = fmtBytes(used);
      document.getElementById('side-free').textContent = 'Free: ' + fmtBytes(avail);
      document.getElementById('side-pct').textContent = pctUsed + '% used';
      document.getElementById('side-bar').style.width = Math.max(4, pctUsed) + '%';
      document.getElementById('nav-dup-count').textContent = (d.duplicateGroups || []).length;
      document.getElementById('nav-rec-count').textContent = (d.recommendations || []).length;
      document.getElementById('nav-trash-count').textContent = (d.trashItems || []).length;

      // Segmented macOS Storage Bar + Legend
      const cats = (d.sqliteCategorySummary || []).filter(c => c.totalBytes > 0);
      const barDenom = Math.max(1, d.rootPath === '/' ? cap : cats.reduce((s, c) => s + c.totalBytes, 0));
      document.getElementById('dash-seg-bar').innerHTML = cats.map(c => {
        const pct = Math.max(1.2, (c.totalBytes / barDenom) * 100);
        const col = CAT_COLORS[c.category] || 'var(--accent)';
        return '<div class="seg" style="width:' + pct + '%;background:' + col + '" title="' + esc(c.category + ': ' + fmtBytes(c.totalBytes)) + '"></div>';
      }).join('');

      const legendEl = document.getElementById('dash-seg-legend');
      legendEl.innerHTML = cats.slice(0, 8).map(c =>
        '<span class="legend-item" data-cat-jump="' + esc(c.category) + '">' +
          '<span class="legend-dot" style="background:' + (CAT_COLORS[c.category] || 'var(--accent)') + '"></span>' +
          '<span>' + esc(c.category) + '</span>' +
          '<span class="mono" style="color:var(--text-primary);font-weight:500;">' + fmtBytes(c.totalBytes) + '</span>' +
        '</span>'
      ).join('');
      legendEl.querySelectorAll('[data-cat-jump]').forEach(el => {
        el.addEventListener('click', () => openCategoryInAnalyzer(el.dataset.catJump));
      });

      // Storage Categories Table with macOS (i) Inspect Button
      const totalCatBytes = Math.max(1, cats.reduce((s, c) => s + c.totalBytes, 0));
      const catBody = document.getElementById('dash-cat-body');
      catBody.innerHTML = cats.map(c => {
        const share = ((c.totalBytes / totalCatBytes) * 100).toFixed(1);
        return '<tr class="clickable" data-cat-row="' + esc(c.category) + '">' +
          '<td><span class="legend-dot" style="display:inline-block;margin-right:8px;background:' + (CAT_COLORS[c.category] || 'var(--accent)') + '"></span><strong>' + esc(c.category) + '</strong></td>' +
          '<td class="text-right mono" style="color:var(--text-secondary);">' + c.fileCount.toLocaleString() + '</td>' +
          '<td class="text-right mono" style="color:var(--text-secondary);">' + share + '%</td>' +
          '<td class="text-right mono" style="font-weight:600;">' + fmtBytes(c.totalBytes) + '</td>' +
          '<td class="text-right"><button type="button" class="info-circle-btn" data-cat-info="' + esc(c.category) + '" title="Inspect & clean ' + esc(c.category) + '">i</button></td>' +
        '</tr>';
      }).join('');
      catBody.querySelectorAll('[data-cat-row]').forEach(tr => {
        tr.addEventListener('click', () => openCategoryInAnalyzer(tr.dataset.catRow));
      });

      // Largest Folders Table (True Rolled-Up Sizes!)
      const topDirs = d.topDirectories || [];
      const dirBody = document.getElementById('dash-dirs-body');
      if (topDirs.length === 0) {
        dirBody.innerHTML = '<tr><td colspan="4" class="caption">No subdirectories with indexed files yet.</td></tr>';
      } else {
        dirBody.innerHTML = topDirs.slice(0, 10).map((dir, idx) =>
          '<tr class="clickable" data-dir-idx="' + idx + '">' +
            '<td class="mono" style="max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="' + esc(dir.path) + '"><strong>' + esc(dir.name) + '/</strong><div class="caption" style="margin:0;overflow:hidden;text-overflow:ellipsis;">' + esc(dir.parentPath) + '</div></td>' +
            '<td class="text-right mono" style="color:var(--text-secondary);">' + (dir.itemCount || 0).toLocaleString() + '</td>' +
            '<td class="text-right mono" style="font-weight:600;">' + fmtBytes(dir.size) + '</td>' +
            '<td class="text-right"><button type="button" class="icon-btn danger" data-trash-dir="' + idx + '" ' + (dir.isProtected ? 'disabled title="Protected Directory"' : 'title="Move Folder to Trash"') + '>' +
              '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg></button></td>' +
          '</tr>'
        ).join('');
        dirBody.querySelectorAll('[data-trash-dir]').forEach(btn => {
          btn.addEventListener('click', e => {
            e.stopPropagation();
            const dir = topDirs[Number(btn.dataset.trashDir)];
            requestTrashPaths([dir.path], dir.size, 'Folder Cleanup', 'Move Folder "' + dir.name + '" to Trash?');
          });
        });
        dirBody.querySelectorAll('tr[data-dir-idx]').forEach(tr => {
          tr.addEventListener('click', () => {
            const dir = topDirs[Number(tr.dataset.dirIdx)];
            activeCategoryFilter = null;
            currentDir = dir.path;
            switchView('analyzer', 'Disk Analyzer');
            renderAnalyzer();
          });
        });
      }

      // File Type / Extension Breakdown
      const exts = d.fileTypeBreakdown || [];
      const maxExt = Math.max(1, exts[0]?.totalBytes || 1);
      const extBody = document.getElementById('dash-ext-body');
      extBody.innerHTML = exts.length === 0
        ? '<tr><td colspan="4" class="caption">No file extensions analyzed yet.</td></tr>'
        : exts.map(x => {
            const w = Math.max(4, Math.round((x.totalBytes / maxExt) * 100));
            return '<tr><td class="mono" style="font-weight:600;">' + esc(x.extension) + '</td>' +
              '<td class="text-right mono" style="color:var(--text-secondary);">' + x.fileCount.toLocaleString() + '</td>' +
              '<td><span class="mini-track"><span class="mini-fill" style="width:' + w + '%"></span></span></td>' +
              '<td class="text-right mono">' + fmtBytes(x.totalBytes) + '</td></tr>';
          }).join('');

      renderDashboardRightCard();

      // Root Engine Telemetry
      document.getElementById('pipe-duration').textContent = 'Completed in ' + d.durationMs + ' ms · Scan ID ' + d.scanId;
      document.getElementById('pipe-body').innerHTML = (d.pipelineStages || []).map(p =>
        '<tr><td class="mono">0' + p.stage + '</td><td style="font-weight:500;">' + esc(p.name) + '</td><td class="ok mono">' + esc(p.status) + '</td><td class="mono" style="color:var(--text-secondary);">' + esc(p.detail) + '</td></tr>'
      ).join('');

      const t = d.sqliteTelemetry || {};
      document.getElementById('sql-db-path').textContent = t.databaseFile || '.diskpulse_index.sqlite';
      document.getElementById('sql-telemetry-body').innerHTML = [
        ['Journal Mode', String(t.journalMode || 'wal').toUpperCase()],
        ['file_index Rows', (t.totalFileIndexRows ?? 0).toLocaleString()],
        ['hash_cache Rows', (t.totalHashCacheRows ?? 0).toLocaleString()],
        ['skipped_locations', (t.totalSkippedRows ?? 0).toLocaleString()],
        ['Recorded Scan Runs', t.totalScanRuns ?? 0],
        ['Incremental Cache Hits', d.cachedHits ?? 0]
      ].map(([k, v]) => '<tr><td style="color:var(--text-secondary);">' + esc(k) + '</td><td class="text-right mono" style="font-weight:600;">' + esc(v) + '</td></tr>').join('');

      document.getElementById('probe-body').innerHTML = (d.rootLocationsProbe || []).map(loc => {
        const cls = loc.state === 'Successfully Scanned' ? 'ok' : (loc.state === 'Inaccessible' ? 'err' : 'warn');
        return '<tr><td class="mono" style="font-weight:600;">' + esc(loc.path) + '</td><td class="' + cls + '" style="font-weight:600;">' + esc(loc.state) + '</td><td class="mono" style="color:var(--text-secondary);">' + esc(loc.note) + '</td></tr>';
      }).join('');

      renderAnalyzer();
      renderDuplicates();
      renderRecommendations();
      renderTrashView();
    }

    function openCategoryInAnalyzer(categoryName) {
      if (categoryName === 'Bin (Trash)') {
        switchView('trash', 'Trash & Reclaimed');
        return;
      }
      activeCategoryFilter = categoryName;
      selectedPaths.clear();
      switchView('analyzer', 'Disk Analyzer');
      renderAnalyzer();
    }

    function updateSelectedTrashButton(visibleList) {
      const btn = document.getElementById('btn-trash-selected');
      const matched = (scanData?.files || []).filter(f => selectedPaths.has(f.path));
      const sum = matched.reduce((s, f) => s + (f.size || 0), 0);
      if (selectedPaths.size === 0) {
        btn.disabled = true;
        btn.textContent = 'Move Selected to Trash';
      } else {
        btn.disabled = false;
        btn.textContent = 'Move ' + selectedPaths.size + ' to Trash (' + fmtBytes(sum) + ')';
      }
    }

    function renderAnalyzer() {
      if (!scanData) return;
      const q = (document.getElementById('an-search').value || document.getElementById('global-search').value || '').toLowerCase();
      document.getElementById('an-path').textContent = activeCategoryFilter ? ('Category: ' + activeCategoryFilter) : currentDir;
      const banner = document.getElementById('an-filter-banner');
      if (activeCategoryFilter) {
        banner.classList.add('show');
        document.getElementById('an-filter-text').textContent = 'Showing indexed items in category: ' + activeCategoryFilter;
      } else {
        banner.classList.remove('show');
      }

      const all = scanData.files || [];
      let children;
      if (activeCategoryFilter) {
        children = all.filter(f => !f.isDirectory && f.category === activeCategoryFilter);
      } else {
        children = all.filter(f => f.parentPath === currentDir);
        if (children.length === 0 && currentDir === '/') children = all.slice(0, 60);
      }
      if (q) {
        children = all.filter(f => f.name.toLowerCase().includes(q) || f.path.toLowerCase().includes(q));
      }
      children.sort((a, b) => (b.size - a.size) || a.name.localeCompare(b.name));

      // Interactive Treemap (Real Rolled-Up Sizes!)
      const topTm = children.slice(0, 7);
      const sumTm = Math.max(1, topTm.reduce((s, x) => s + Math.max(1024, x.size), 0));
      document.getElementById('treemap-box').innerHTML = topTm.length === 0
        ? '<div class="caption" style="padding:18px;">No indexed children inside this directory. Click Up Directory to go back.</div>'
        : topTm.map((item, idx) => {
            const flex = Math.max(9, (Math.max(1024, item.size) / sumTm) * 100);
            return '<button type="button" class="tm-block" style="flex:' + flex + '" data-tm-idx="' + idx + '">' +
              '<div style="font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(item.name) + (item.isDirectory ? '/' : '') + '</div>' +
              '<div class="mono" style="font-size:11px;color:var(--text-secondary);">' + fmtBytes(item.size) + '</div></button>';
          }).join('');

      document.querySelectorAll('.tm-block').forEach(el => {
        el.addEventListener('click', () => {
          const target = topTm[Number(el.dataset.tmIdx)];
          if (target.isDirectory) { activeCategoryFilter = null; currentDir = target.path; selectedPaths.clear(); renderAnalyzer(); }
          else { openInspector(target); }
        });
      });

      const listSlice = children.slice(0, 100);
      const bodyEl = document.getElementById('an-body');
      bodyEl.innerHTML = listSlice.map((item, idx) => {
        const checked = selectedPaths.has(item.path) ? 'checked' : '';
        return '<tr class="clickable' + (checked ? ' selected' : '') + '" data-an-idx="' + idx + '">' +
          '<td><input type="checkbox" class="an-row-cb" data-cb-idx="' + idx + '" ' + checked + ' ' + (item.isProtected ? 'disabled title="SIP Protected"' : '') + ' /></td>' +
          '<td class="mono" style="max-width:260px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="' + esc(item.path) + '">' + (item.isDirectory ? '<strong>' + esc(item.name) + '/</strong>' : esc(item.name)) + '</td>' +
          '<td>' + esc(item.category) + '</td>' +
          '<td class="mono" style="color:var(--text-secondary);">' + esc(item.permissions) + '</td>' +
          '<td class="text-right mono" style="font-weight:600;">' + fmtBytes(item.size) + '</td>' +
          '<td class="text-right"><button type="button" class="icon-btn danger" data-an-trash="' + idx + '" ' + (item.isProtected ? 'disabled title="SIP Protected"' : 'title="Move to Trash"') + '>' +
            '<svg viewBox="0 0 24 24"><polyline points="3 6 5 6 21 6"/><path d="M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/></svg></button></td>' +
        '</tr>';
      }).join('');

      bodyEl.querySelectorAll('.an-row-cb').forEach(cb => {
        cb.addEventListener('click', e => e.stopPropagation());
        cb.addEventListener('change', () => {
          const item = listSlice[Number(cb.dataset.cbIdx)];
          if (cb.checked) selectedPaths.add(item.path);
          else selectedPaths.delete(item.path);
          cb.closest('tr').classList.toggle('selected', cb.checked);
          updateSelectedTrashButton(listSlice);
        });
      });

      bodyEl.querySelectorAll('[data-an-trash]').forEach(btn => {
        btn.addEventListener('click', e => {
          e.stopPropagation();
          const item = listSlice[Number(btn.dataset.anTrash)];
          requestTrashPaths([item.path], item.size, 'Disk Analyzer', 'Move "' + item.name + '" to Trash?');
        });
      });

      bodyEl.querySelectorAll('tr[data-an-idx]').forEach(tr => {
        tr.addEventListener('click', () => {
          const item = listSlice[Number(tr.dataset.anIdx)];
          if (item.isDirectory) { activeCategoryFilter = null; currentDir = item.path; selectedPaths.clear(); renderAnalyzer(); }
          else { openInspector(item); }
        });
      });

      const selectAll = document.getElementById('an-select-all');
      selectAll.checked = false;
      selectAll.onchange = () => {
        listSlice.forEach(item => {
          if (item.isProtected) return;
          if (selectAll.checked) selectedPaths.add(item.path);
          else selectedPaths.delete(item.path);
        });
        renderAnalyzer();
      };

      updateSelectedTrashButton(listSlice);
    }

    function renderDuplicates() {
      const groups = scanData?.duplicateGroups || [];
      const container = document.getElementById('dup-container');
      const allExtraPaths = [];
      let allExtraBytes = 0;
      groups.forEach(g => {
        (g.files || []).slice(1).forEach(f => {
          if (!f.isProtected) { allExtraPaths.push(f.path); allExtraBytes += f.size; }
        });
      });

      const allBtn = document.getElementById('btn-trash-all-dups');
      allBtn.disabled = allExtraPaths.length === 0;
      allBtn.textContent = allExtraPaths.length > 0
        ? ('Trash All ' + allExtraPaths.length + ' Extra Copies (' + fmtBytes(allExtraBytes) + ')')
        : 'Trash All Extra Copies';
      allBtn.onclick = () => requestTrashPaths(allExtraPaths, allExtraBytes, 'Duplicate Finder', 'Move ' + allExtraPaths.length + ' Redundant Duplicate Copies to Trash?');

      if (groups.length === 0) {
        container.innerHTML = '<div class="caption">No exact SHA-256 duplicate clusters detected in current root scope. Try scanning Home Folder (~) or Root (/).</div>';
        return;
      }
      container.innerHTML = groups.map((g, gi) => {
        const extras = (g.files || []).slice(1).filter(f => !f.isProtected);
        return '<div style="background:var(--bg-secondary);border-radius:8px;padding:14px;box-shadow:var(--shadow-card);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">' +
            '<div><strong>' + esc(g.files[0]?.name || 'Duplicate') + '</strong> <span class="mono caption">SHA-256: ' + esc(g.sha256.slice(0, 18)) + '… · ' + g.files.length + ' copies · ' + fmtBytes(g.fileSize) + ' each</span></div>' +
            '<div style="display:flex;align-items:center;gap:10px;">' +
              '<span class="mono ok" style="font-weight:600;">Reclaim ' + fmtBytes(g.reclaimableBytes) + '</span>' +
              '<button type="button" class="btn sm danger-soft" data-dup-clean="' + gi + '" ' + (extras.length === 0 ? 'disabled' : '') + '>Trash ' + extras.length + ' Extra</button>' +
            '</div>' +
          '</div>' +
          '<div style="margin-top:8px;display:flex;flex-direction:column;gap:4px;">' +
            g.files.map((f, fi) =>
              '<div class="mono" data-dup="' + gi + ':' + fi + '" style="cursor:pointer;font-size:11.5px;padding:4px 6px;border-radius:4px;display:flex;justify-content:space-between;gap:8px;color:' + (fi === 0 ? 'var(--sys-green)' : 'var(--text-secondary)') + ';">' +
                '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">[' + (fi === 0 ? 'KEEP NEWEST' : 'DUPLICATE') + '] ' + esc(f.path) + '</span>' +
                '<span style="flex-shrink:0;">' + fmtBytes(f.size) + '</span>' +
              '</div>'
            ).join('') +
          '</div>' +
        '</div>';
      }).join('');

      container.querySelectorAll('[data-dup-clean]').forEach(btn => {
        btn.addEventListener('click', () => {
          const g = groups[Number(btn.dataset.dupClean)];
          const extras = (g.files || []).slice(1).filter(f => !f.isProtected);
          requestTrashPaths(extras.map(f => f.path), g.reclaimableBytes, 'Duplicate Cluster Cleanup', 'Keep Newest & Trash ' + extras.length + ' Duplicate(s)?');
        });
      });

      container.querySelectorAll('[data-dup]').forEach(el => {
        el.addEventListener('click', () => {
          const [gi, fi] = el.dataset.dup.split(':').map(Number);
          openInspector(groups[gi].files[fi]);
        });
      });
    }

    function renderRecommendations() {
      const recs = scanData?.recommendations || [];
      const container = document.getElementById('rec-container');
      if (recs.length === 0) {
        container.innerHTML = '<div class="caption">Your scanned scope is clean! No high-impact cleanup rules triggered.</div>';
        return;
      }
      container.innerHTML = recs.map((r, ri) => {
        const riskCls = r.risk === 'Safe' ? 'ok' : (r.risk === 'Low Risk' ? 'warn' : 'err');
        const btnLabel = r.isTrashEmptyAction
          ? ('Empty Bin Permanently (' + fmtBytes(r.reclaimableBytes) + ')')
          : ('Move to Trash (' + fmtBytes(r.reclaimableBytes) + ')');
        return '<div style="background:var(--bg-secondary);border-radius:8px;padding:15px;box-shadow:var(--shadow-card);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">' +
            '<div><strong>' + esc(r.title) + '</strong><div class="caption">' + esc(r.category) + ' · Risk: <span class="' + riskCls + '" style="font-weight:600;">' + esc(r.risk) + '</span> · ' + (r.affectedPaths || []).length + ' path(s)</div></div>' +
            '<button type="button" class="btn danger" data-rec-clean="' + ri + '">' + esc(btnLabel) + '</button>' +
          '</div>' +
          '<div style="margin-top:10px;display:grid;gap:5px;font-size:12px;">' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">1. Contents:</span> ' + esc(r.whatItContains) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">2. Why Safe:</span> ' + esc(r.whySafeToDelete) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">3. Impact:</span> ' + esc(r.deletionImpact) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">4. Regenerates:</span> ' + (r.regeneratesAutomatically ? 'Yes' : 'No') + ' — ' + esc(r.regenerationNote) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">5. Reclaimable:</span> <span class="mono ok" style="font-weight:600;">' + fmtBytes(r.reclaimableBytes) + '</span></div>' +
          '</div>' +
        '</div>';
      }).join('');

      container.querySelectorAll('[data-rec-clean]').forEach(btn => {
        btn.addEventListener('click', () => {
          const r = recs[Number(btn.dataset.recClean)];
          if (r.isTrashEmptyAction) {
            requestEmptyBin(r.reclaimableBytes);
          } else {
            requestTrashPaths(r.affectedPaths || [], r.reclaimableBytes, r.title, 'Clean "' + r.title + '"?');
          }
        });
      });
    }

    function renderTrashView() {
      const items = scanData?.trashItems || [];
      const logs = scanData?.auditLog || [];
      const stagedBytes = items.reduce((s, it) => s + (it.size || 0), 0);
      const totalReclaimed = logs
        .filter(l => l.action && !l.action.startsWith('Restored'))
        .reduce((s, l) => s + (l.bytesReclaimed || 0), 0);

      document.getElementById('trash-kpi-count').textContent = items.length.toLocaleString();
      document.getElementById('trash-kpi-size').textContent = fmtBytes(stagedBytes);
      document.getElementById('trash-kpi-reclaimed').textContent = fmtBytes(totalReclaimed);

      const emptyBtn = document.getElementById('btn-empty-bin');
      emptyBtn.onclick = () => requestEmptyBin(stagedBytes);

      const itemsBody = document.getElementById('trash-items-body');
      if (items.length === 0) {
        itemsBody.innerHTML = '<tr><td colspan="4" class="caption">No items staged in DiskPulse Trash yet. Delete items from Dashboard, Disk Analyzer, Duplicates, or Smart Cleanup to reclaim space.</td></tr>';
      } else {
        itemsBody.innerHTML = items.map(it =>
          '<tr>' +
            '<td class="mono" style="max-width:210px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;" title="' + esc(it.originalPath) + '"><strong>' + esc(it.name) + '</strong><div class="caption" style="margin:0;overflow:hidden;text-overflow:ellipsis;">' + esc(it.originalPath) + '</div></td>' +
            '<td>' + esc(it.sourceAction) + '</td>' +
            '<td class="text-right mono">' + fmtBytes(it.size) + '</td>' +
            '<td class="text-right"><button type="button" class="btn sm" data-restore-id="' + esc(it.trashId) + '">Restore</button></td>' +
          '</tr>'
        ).join('');
        itemsBody.querySelectorAll('[data-restore-id]').forEach(btn => {
          btn.addEventListener('click', async () => {
            btn.disabled = true;
            try {
              const res = await fetch('/api/trash/restore', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ trashId: btn.dataset.restoreId })
              });
              const data = await res.json();
              if (data.restored) {
                showToast('Restored "' + data.name + '" to original path');
                await runScan(true);
              } else {
                showToast('Restore failed: ' + (data.error || 'Unknown error'));
                btn.disabled = false;
              }
            } catch (err) {
              showToast('Restore error: ' + err.message);
              btn.disabled = false;
            }
          });
        });
      }

      const logBody = document.getElementById('audit-log-body');
      if (logs.length === 0) {
        logBody.innerHTML = '<tr><td colspan="4" class="caption">No cleanup actions recorded yet.</td></tr>';
      } else {
        logBody.innerHTML = logs.map(l =>
          '<tr><td class="mono" style="color:var(--text-secondary);">' + esc((l.timestamp || '').slice(11, 19)) + '</td>' +
          '<td>' + esc(l.action) + '<div class="caption mono" style="margin:0;max-width:200px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">' + esc(l.detail) + '</div></td>' +
          '<td class="text-right mono">' + l.itemCount + '</td>' +
          '<td class="text-right mono ok">' + fmtBytes(l.bytesReclaimed) + '</td></tr>'
        ).join('');
      }
    }

    async function runScan(silentToast) {
      const btn1 = document.getElementById('btn-run-scan');
      const btn2 = document.getElementById('btn-engine-scan');
      btn1.disabled = btn2.disabled = true;
      const rootPath = document.getElementById('opt-root').value;
      const workers = Number(document.getElementById('opt-workers').value);
      const incremental = document.getElementById('opt-cache').checked;
      document.getElementById('status-text').textContent = 'Scanning ' + rootPath + ' via Python os.scandir() + recursive folder rollup + SQLite WAL...';
      try {
        const res = await fetch('/api/scan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ rootPath, workers, incremental })
        });
        scanData = await res.json();
        if (!res.ok) throw new Error(scanData.error || 'Scan failed');
        currentDir = scanData.rootPath || '/';
        document.getElementById('status-text').textContent =
          'Scan Complete in ' + scanData.durationMs + ' ms · ' + scanData.indexedFilesCount.toLocaleString() + ' files · ' + scanData.indexedDirsCount.toLocaleString() + ' dirs · ' + scanData.cachedHits + ' cache hits · ' + scanData.skippedCount + ' skipped';
        renderAll();
        if (!silentToast) showToast('Disk analysis complete (' + scanData.durationMs + ' ms)');
      } catch (err) {
        document.getElementById('status-text').textContent = 'Scan error: ' + err.message;
        showToast('Scan error: ' + err.message);
      } finally {
        btn1.disabled = btn2.disabled = false;
      }
    }

    async function runBenchmark() {
      const btn = document.getElementById('btn-benchmark');
      btn.disabled = true;
      document.getElementById('bench-body').innerHTML = '<tr><td colspan="3" class="caption">Running Cold vs Incremental SQLite WAL benchmark...</td></tr>';
      try {
        const res = await fetch('/api/benchmark', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            rootPath: document.getElementById('opt-root').value,
            workers: Number(document.getElementById('opt-workers').value)
          })
        });
        const b = await res.json();
        document.getElementById('bench-body').innerHTML = (b.runs || []).map(r =>
          '<tr><td>' + esc(r.label) + '</td><td class="text-right mono">' + r.durationMs + ' ms</td><td class="text-right mono ok">' + r.cachedHits + '</td></tr>'
        ).join('');
        showToast('Benchmark finished');
      } finally {
        btn.disabled = false;
      }
    }

    async function loadSources() {
      const res = await fetch('/api/sources');
      const data = await res.json();
      sourceFiles = data.files || [];
      document.getElementById('nav-file-count').textContent = sourceFiles.length;
      const listEl = document.getElementById('code-file-list');
      listEl.innerHTML = sourceFiles.map((f, idx) =>
        '<button type="button" class="' + (idx === 0 ? 'active' : '') + '" data-idx="' + idx + '">' +
          '<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">' + esc(f.path) + '</span>' +
          '<span style="font-size:10.5px;color:var(--text-tertiary);">' + esc(f.language) + ' · ' + f.lines + ' lines</span>' +
        '</button>'
      ).join('');
      if (sourceFiles[0]) document.getElementById('code-viewer').textContent = sourceFiles[0].content;
      listEl.querySelectorAll('button').forEach(btn => {
        btn.addEventListener('click', () => {
          listEl.querySelectorAll('button').forEach(b => b.classList.remove('active'));
          btn.classList.add('active');
          document.getElementById('code-viewer').textContent = sourceFiles[Number(btn.dataset.idx)].content;
        });
      });
    }

    // Keep Dashboard scope dropdown and Root Engine scope dropdown synced
    const topScope = document.getElementById('top-scope-select');
    const engScope = document.getElementById('opt-root');
    topScope.addEventListener('change', () => { engScope.value = topScope.value; runScan(false); });
    engScope.addEventListener('change', () => { topScope.value = engScope.value; });

    document.getElementById('btn-quick-cleanup').addEventListener('click', () => switchView('cleanup', 'Smart Cleanup'));
    document.getElementById('btn-clear-cat-filter').addEventListener('click', () => { activeCategoryFilter = null; renderAnalyzer(); });
    document.getElementById('btn-trash-selected').addEventListener('click', () => {
      const matched = (scanData?.files || []).filter(f => selectedPaths.has(f.path) && !f.isProtected);
      const total = matched.reduce((s, f) => s + (f.size || 0), 0);
      requestTrashPaths(matched.map(f => f.path), total, 'Disk Analyzer Multi-Select');
    });

    // Command Palette (⌘K) & Shortcuts (⌘/)
    const paletteBackdrop = document.getElementById('palette-backdrop');
    const paletteInput = document.getElementById('palette-input');
    const paletteResults = document.getElementById('palette-results');
    const shortcutsBackdrop = document.getElementById('shortcuts-backdrop');

    function openPalette() {
      paletteBackdrop.classList.add('open');
      paletteInput.value = '';
      renderPalette('');
      paletteInput.focus();
    }
    function closeModals() {
      paletteBackdrop.classList.remove('open');
      shortcutsBackdrop.classList.remove('open');
      closeConfirmModal();
    }

    function renderPalette(q) {
      const lower = q.toLowerCase();
      const items = [
        { label: 'Run Python + SQLite Root Scan', hint: '⌘⇧R', run: () => { closeModals(); runScan(false); } },
        { label: 'Run Cold vs Incremental Benchmark', hint: '⌘B', run: () => { closeModals(); switchView('root-engine', 'Root Engine'); runBenchmark(); } },
        ...NAV_ORDER.map(([id, title], idx) => ({
          label: 'Go to ' + title,
          hint: '⌘' + (idx + 1),
          run: () => { closeModals(); switchView(id, title); }
        })),
        ...((scanData?.files || []).filter(f => !f.isDirectory && (!lower || f.name.toLowerCase().includes(lower) || f.path.toLowerCase().includes(lower))).slice(0, 6).map(f => ({
          label: f.name + ' — ' + fmtBytes(f.size),
          hint: f.category,
          run: () => { closeModals(); openInspector(f); }
        })))
      ].filter(x => !lower || x.label.toLowerCase().includes(lower));

      paletteResults.innerHTML = items.map((it, idx) =>
        '<button type="button" class="palette-item' + (idx === 0 ? ' selected' : '') + '" data-pidx="' + idx + '">' +
          '<span>' + esc(it.label) + '</span><span class="kbd">' + esc(it.hint) + '</span></button>'
      ).join('');
      paletteResults.querySelectorAll('.palette-item').forEach((btn, idx) => {
        btn.addEventListener('click', () => items[idx].run());
      });
    }

    paletteInput.addEventListener('input', () => renderPalette(paletteInput.value));
    paletteBackdrop.addEventListener('click', e => { if (e.target === paletteBackdrop) closeModals(); });
    shortcutsBackdrop.addEventListener('click', e => { if (e.target === shortcutsBackdrop) closeModals(); });
    document.getElementById('btn-shortcuts').addEventListener('click', () => shortcutsBackdrop.classList.add('open'));
    document.getElementById('btn-close-shortcuts').addEventListener('click', closeModals);

    document.getElementById('global-search').addEventListener('input', e => {
      if (e.target.value.trim().length > 0) {
        activeCategoryFilter = null;
        switchView('analyzer', 'Disk Analyzer');
        renderAnalyzer();
      }
    });

    document.addEventListener('keydown', e => {
      const mod = e.metaKey || e.ctrlKey;
      if (e.key === 'Escape') {
        if (paletteBackdrop.classList.contains('open') || shortcutsBackdrop.classList.contains('open') || confirmBackdrop.classList.contains('open')) {
          closeModals();
        } else {
          closeInspector();
        }
        return;
      }
      if (mod && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openPalette();
      } else if (mod && e.key === '/') {
        e.preventDefault();
        shortcutsBackdrop.classList.toggle('open');
      } else if (mod && e.key === '\\') {
        e.preventDefault();
        toggleSidebar();
      } else if (mod && e.shiftKey && e.key.toLowerCase() === 'r') {
        e.preventDefault();
        runScan(false);
      } else if (mod && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        switchView('root-engine', 'Root Engine');
        runBenchmark();
      } else if (mod && ['1','2','3','4','5','6','7'].includes(e.key)) {
        e.preventDefault();
        const pair = NAV_ORDER[Number(e.key) - 1];
        if (pair) switchView(pair[0], pair[1]);
      }
    });

    // Drag-and-Drop Overlay
    const winEl = document.getElementById('macos-window');
    const dropOverlay = document.getElementById('drop-overlay');
    let dragCounter = 0;
    winEl.addEventListener('dragenter', e => { e.preventDefault(); dragCounter++; dropOverlay.classList.add('active'); });
    winEl.addEventListener('dragover', e => { e.preventDefault(); });
    winEl.addEventListener('dragleave', () => { dragCounter--; if (dragCounter <= 0) { dragCounter = 0; dropOverlay.classList.remove('active'); } });
    winEl.addEventListener('drop', e => {
      e.preventDefault();
      dragCounter = 0;
      dropOverlay.classList.remove('active');
      const files = Array.from(e.dataTransfer?.files || []);
      if (files.length > 0) {
        const f = files[0];
        openInspector({
          name: f.name, path: 'Dropped Local File / ' + f.name, parentPath: '/',
          size: f.size, category: 'Dropped Item', permissions: '-rw-r--r--',
          owner: 'local-user', modifiedAt: new Date(f.lastModified).toISOString(),
          isProtected: true, sha256: null
        });
        showToast('Inspected ' + files.length + ' dropped item(s)');
      }
    });

    document.getElementById('btn-run-scan').addEventListener('click', () => runScan(false));
    document.getElementById('btn-engine-scan').addEventListener('click', () => runScan(false));
    document.getElementById('btn-benchmark').addEventListener('click', runBenchmark);
    document.getElementById('an-search').addEventListener('input', renderAnalyzer);
    document.getElementById('btn-up-dir').addEventListener('click', () => {
      activeCategoryFilter = null;
      if (currentDir === '/' || !currentDir) return;
      const parts = currentDir.split('/').filter(Boolean);
      parts.pop();
      currentDir = parts.length ? '/' + parts.join('/') : '/';
      selectedPaths.clear();
      renderAnalyzer();
    });

    loadSources();
    runScan(true);
  </script>
</body>
</html>
"""


class DiskPulseHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass

    def _send_json(self, payload: Dict[str, Any], status: int = 200) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> Dict[str, Any]:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_GET(self) -> None:
        if self.path == "/" or self.path.startswith("/?"):
            body = HTML_PAGE.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/api/health":
            self._send_json({"status": "ok", "stack": "Hybrid Swift 6 + Python 3.11+"})
            return

        if self.path == "/api/sources":
            self._send_json({"files": list_hybrid_source_files()})
            return

        if self.path == "/api/trash":
            with SCAN_LOCK:
                state = get_trash_and_audit_state(SQLITE_DB_PATH)
            self._send_json(state)
            return

        if self.path == "/api/download-bundle":
            zip_bytes = build_zip_bundle()
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header(
                "Content-Disposition",
                'attachment; filename="DiskPulsePro-Swift6-Python.zip"',
            )
            self.send_header("Content-Length", str(len(zip_bytes)))
            self.end_headers()
            self.wfile.write(zip_bytes)
            return

        self._send_json({"error": "Not found"}, status=404)

    def do_POST(self) -> None:
        try:
            if self.path == "/api/scan":
                body = self._read_json_body()
                req_root = str(body.get("rootPath", "/"))
                target_root = resolve_target_root(req_root)
                workers = max(1, min(16, int(body.get("workers", 6))))
                incremental = bool(body.get("incremental", True))
                max_files = max(500, min(25000, int(body.get("maxFiles", 12000))))
                max_depth = max(3, min(10, int(body.get("maxDepth", 7))))

                with SCAN_LOCK:
                    result = run_root_scan_pipeline(
                        root_path=target_root,
                        db_path=SQLITE_DB_PATH,
                        max_files=max_files,
                        max_depth=max_depth,
                        workers=workers,
                        use_incremental_cache=incremental,
                    )
                self._send_json(result)
                return

            if self.path == "/api/trash":
                body = self._read_json_body()
                raw_paths = body.get("paths", [])
                if not isinstance(raw_paths, list) or not raw_paths:
                    self._send_json({"error": "No valid paths provided"}, status=400)
                    return
                paths = [str(p) for p in raw_paths if isinstance(p, str) and p.strip()]
                source_action = str(body.get("sourceAction", "User Cleanup"))[:80]
                with SCAN_LOCK:
                    res = move_paths_to_trash(paths, SQLITE_DB_PATH, source_action=source_action)
                self._send_json(res)
                return

            if self.path == "/api/trash/restore":
                body = self._read_json_body()
                trash_id = str(body.get("trashId", "")).strip()
                if not trash_id:
                    self._send_json({"error": "Missing trashId"}, status=400)
                    return
                with SCAN_LOCK:
                    res = restore_from_trash(trash_id, SQLITE_DB_PATH)
                self._send_json(res, status=200 if res.get("restored") else 400)
                return

            if self.path == "/api/trash/empty":
                with SCAN_LOCK:
                    res = empty_trash_bin(SQLITE_DB_PATH)
                self._send_json(res)
                return

            if self.path == "/api/benchmark":
                body = self._read_json_body()
                req_root = str(body.get("rootPath", "/"))
                target_root = resolve_target_root(req_root)
                workers = max(1, min(16, int(body.get("workers", 6))))

                with SCAN_LOCK:
                    cold = run_root_scan_pipeline(
                        root_path=target_root,
                        db_path=SQLITE_DB_PATH,
                        max_files=2500,
                        max_depth=5,
                        workers=workers,
                        use_incremental_cache=False,
                    )
                    warm = run_root_scan_pipeline(
                        root_path=target_root,
                        db_path=SQLITE_DB_PATH,
                        max_files=2500,
                        max_depth=5,
                        workers=workers,
                        use_incremental_cache=True,
                    )

                self._send_json(
                    {
                        "targetRoot": target_root,
                        "runs": [
                            {
                                "label": "Python + SQLite WAL Cold Scan (--no-cache)",
                                "durationMs": cold["durationMs"],
                                "cachedHits": cold["cachedHits"],
                                "indexedFiles": cold["indexedFilesCount"],
                            },
                            {
                                "label": "Python + SQLite WAL Incremental Cache Scan",
                                "durationMs": warm["durationMs"],
                                "cachedHits": warm["cachedHits"],
                                "indexedFiles": warm["indexedFilesCount"],
                            },
                        ],
                    }
                )
                return

            self._send_json({"error": "Not found"}, status=404)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)


def main() -> None:
    port = int(os.environ.get("PORT", "3000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), DiskPulseHandler)
    print(f"DiskPulse Pro (Hybrid Swift 6 + Python 3.11+) listening on http://0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
