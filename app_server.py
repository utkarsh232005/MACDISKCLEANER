#!/usr/bin/env python3
"""
DiskPulse Pro — Pure Python 3.11 Companion Server & Native Swift 6 Project Hub
Designed with macos-design-skill (https://github.com/ceorkm/macos-design-skill):
- Independent Light & Dark mode palettes (Apple HIG colors, never inverted)
- Authentic macOS window chrome, 10px radius, layered 0.5px shadows, traffic lights
- Translucent vibrancy sidebar & top bar (backdrop-filter: saturate(180%) blur(20px))
- Monoline SF-Symbol-style SVG icons, 8px spacing grid, 13px SF Pro typography
- Slide-out right File Inspector panel with Floating Action Bar
- Command Palette (⌘K), Keyboard Shortcuts Sheet (⌘/), Drag-and-Drop, Optimistic Toasts
Zero React · Zero Node.js · Zero Vite · 100% Hybrid Swift 6 + Python 3.11
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
import pathlib
import threading
import zipfile
from typing import Any, Dict, List

from scanner.diskpulse_engine import run_root_scan_pipeline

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


HTML_PAGE = """<!doctype html>
<html lang="en" data-theme="dark">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>DiskPulse Pro — Hybrid Swift 6 + Python macOS Disk Analyzer</title>
  <meta name="description" content="Native macOS-designed Hybrid Swift 6 + Python 3.11 root-level disk analyzer with SQLite WAL batch indexing, SHA-256 duplicate detection, and safe cleanup recommendations." />
  <meta property="og:title" content="DiskPulse Pro — Hybrid Swift 6 + Python macOS Disk Analyzer" />
  <meta property="og:description" content="Native macOS-designed Hybrid Swift 6 + Python 3.11 root-level disk analyzer with SQLite WAL batch indexing, SHA-256 duplicate detection, and safe cleanup recommendations." />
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
      --panel-bg: rgba(255, 255, 255, 0.86);
      --floating-bg: rgba(255, 255, 255, 0.82);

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
      --panel-bg: rgba(38, 38, 41, 0.86);
      --floating-bg: rgba(44, 44, 46, 0.82);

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

    /* Translucent Vibrancy Sidebar (228px) */
    aside.sidebar {
      width: 228px;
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

    /* Integrated Traffic Lights + Drag Zone (~50px) */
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

    /* Main Content Column */
    .main-column {
      flex: 1;
      min-width: 0;
      display: flex;
      flex-direction: column;
      background: var(--bg-primary);
      position: relative;
    }

    /* Top Bar (~50px, translucent vibrancy, sparse & uncluttered) */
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

    /* macOS Inline Top Bar Search Field */
    .mac-search {
      display: flex;
      align-items: center;
      gap: 6px;
      height: 28px;
      width: 224px;
      padding: 0 9px;
      border-radius: 6px;
      background: var(--bg-secondary);
      box-shadow: inset 0 0 0 0.5px var(--border-strong);
      transition: width var(--duration-normal) var(--ease-out), box-shadow var(--duration-fast) var(--ease-out);
    }
    .mac-search:focus-within {
      width: 272px;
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

    /* macOS Buttons & Icon Buttons (28px height, 6px radius) */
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
      transition: background var(--duration-fast) var(--ease-out), transform 100ms ease;
    }
    .btn:hover { background: var(--bg-tertiary); }
    .btn:active { transform: scale(0.98); }
    .btn.primary {
      background: var(--accent);
      color: #FFFFFF;
      box-shadow: 0 0 0 0.5px rgba(0, 0, 0, 0.12), 0 1px 2px rgba(0, 122, 255, 0.25);
    }
    .btn.primary:hover { background: var(--accent-hover); }
    .btn:disabled { opacity: 0.55; cursor: wait; }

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
    .icon-btn svg {
      width: 16px;
      height: 16px;
      stroke: currentColor;
      fill: none;
      stroke-width: 1.65;
      stroke-linecap: round;
      stroke-linejoin: round;
    }

    /* Keyboard Shortcut <kbd> Hint (macos-design-skill) */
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
      padding: 20px 24px 28px;
      display: flex;
      flex-direction: column;
      gap: 20px;
    }

    /* Cards & Surface Hierarchy (Level 2 cards — subtle 0.5px shadow, 8px radius) */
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

    /* KPI 4-Column Row */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 14px;
      margin-top: 16px;
      padding-top: 16px;
      border-top: 0.5px solid var(--border);
    }
    .kpi-num {
      font-size: 17px;
      font-weight: 600;
      letter-spacing: -0.01em;
      margin-top: 3px;
    }

    /* macOS Storage Segmented Bar */
    .seg-bar {
      height: 14px;
      border-radius: 6px;
      background: var(--bg-secondary);
      box-shadow: inset 0 0 0 0.5px var(--border);
      padding: 2px;
      display: flex;
      gap: 2px;
      margin-top: 14px;
      overflow: hidden;
    }
    .seg { height: 100%; border-radius: 4px; transition: opacity var(--duration-fast); }
    .seg:hover { opacity: 0.84; }

    .two-col { display: grid; grid-template-columns: 7fr 5fr; gap: 16px; }

    /* Native macOS Tables */
    table { width: 100%; border-collapse: collapse; font-size: 12.5px; margin-top: 12px; }
    th {
      text-align: left;
      font-size: 11px;
      font-weight: 600;
      color: var(--text-secondary);
      padding: 7px 10px;
      border-bottom: 0.5px solid var(--border-strong);
    }
    td {
      padding: 9px 10px;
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

    /* Segmented Controls & Native Inputs */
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

    /* Interactive Treemap */
    .treemap {
      display: flex;
      gap: 6px;
      height: 112px;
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

    /* Slide-Out Right File Inspector Panel (macOS Detail Context Pattern) */
    aside.inspector {
      width: 300px;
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

    /* Floating Action Bar inside Inspector (macos-design-skill) */
    .floating-action-bar {
      position: sticky;
      bottom: 4px;
      margin: 16px auto 0;
      display: inline-flex;
      gap: 4px;
      padding: 5px 8px;
      background: var(--floating-bg);
      backdrop-filter: saturate(180%) blur(20px);
      -webkit-backdrop-filter: saturate(180%) blur(20px);
      border-radius: 10px;
      box-shadow: var(--shadow-popover);
    }

    /* Native Swift 6 + Python Codebase Explorer */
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

    /* Command Palette (⌘K) & Keyboard Shortcuts Sheet (⌘/) */
    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(0, 0, 0, 0.34);
      display: none;
      align-items: flex-start;
      justify-content: center;
      padding-top: 12vh;
      z-index: 100;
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

    /* Optimistic macOS Toast Notification */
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

    /* Drag-and-Drop Overlay (macos-design-skill) */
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

    /* Views & Bottom Status Bar */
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

    @media (max-width: 980px) {
      body { padding: 0; }
      .macos-window { border-radius: 0; min-height: 100vh; }
      .kpi-grid { grid-template-columns: repeat(2, 1fr); }
      .two-col, .code-shell { grid-template-columns: 1fr; }
      .mac-search { width: 150px; }
    }
  </style>
</head>
<body>
  <div class="macos-window" id="macos-window">
    <!-- Drag-and-Drop Zone -->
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
          <button type="button" class="icon-btn" id="btn-toggle-sidebar" title="Toggle Sidebar (⌘\\)">
            <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/></svg>
          </button>
        </div>

        <div class="sidebar-scroll">
          <div class="nav-section-label">Storage</div>
          <button class="nav-btn active" data-view="dashboard" data-title="Dashboard">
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
          <span>Swift 6 + Py</span>
        </div>
      </div>
    </aside>

    <!-- Main Column -->
    <div class="main-column">
      <!-- Sparse Translucent Top Bar (~50px) -->
      <header class="topbar">
        <div class="topbar-left">
          <button type="button" class="icon-btn" id="btn-show-sidebar" style="display:none;" title="Show Sidebar (⌘\\)">
            <svg viewBox="0 0 24 24"><rect x="3" y="4" width="18" height="16" rx="2"/><line x1="9" y1="4" x2="9" y2="20"/></svg>
          </button>
          <div>
            <div class="topbar-title" id="crumb-title">Dashboard</div>
          </div>
          <span class="topbar-subtitle mono" id="topbar-root-crumb">/</span>
        </div>

        <div class="topbar-right">
          <div class="mac-search" title="Search files or press ⌘K for Command Palette">
            <svg viewBox="0 0 24 24"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
            <input id="global-search" type="text" placeholder="Search files..." />
            <span class="kbd">⌘K</span>
          </div>

          <button type="button" class="icon-btn" id="btn-theme-toggle" title="Switch Light / Dark Appearance">
            <svg id="theme-icon" viewBox="0 0 24 24"><circle cx="12" cy="12" r="5"/><line x1="12" y1="1" x2="12" y2="3"/><line x1="12" y1="21" x2="12" y2="23"/><line x1="4.22" y1="4.22" x2="5.64" y2="5.64"/><line x1="18.36" y1="18.36" x2="19.78" y2="19.78"/><line x1="1" y1="12" x2="3" y2="12"/><line x1="21" y1="12" x2="23" y2="12"/><line x1="4.22" y1="19.78" x2="5.64" y2="18.36"/><line x1="18.36" y1="5.64" x2="19.78" y2="4.22"/></svg>
          </button>

          <button type="button" class="icon-btn" id="btn-shortcuts" title="Keyboard Shortcuts (⌘/)">
            <svg viewBox="0 0 24 24"><rect x="2" y="6" width="20" height="12" rx="2"/><line x1="6" y1="10" x2="6.01" y2="10"/><line x1="10" y1="10" x2="10.01" y2="10"/><line x1="14" y1="10" x2="14.01" y2="10"/><line x1="18" y1="10" x2="18.01" y2="10"/><line x1="8" y1="14" x2="16" y2="14"/></svg>
          </button>

          <!-- Apple Universal Share Button -> Download Swift 6 + Python Bundle -->
          <a class="icon-btn" href="/api/download-bundle" title="Export Native Swift 6 + Python Project (.zip)">
            <svg viewBox="0 0 24 24"><path d="M4 12v8a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-8"/><polyline points="16 6 12 2 8 6"/><line x1="12" y1="2" x2="12" y2="15"/></svg>
          </a>

          <button id="btn-run-scan" class="btn primary" type="button">
            <span>Scan Root (/)</span>
            <span class="kbd">⌘⇧R</span>
          </button>
        </div>
      </header>

      <!-- Main Workspace + Slide-Out Right File Inspector -->
      <div class="workspace-body">
        <main class="content">
          <!-- DASHBOARD VIEW -->
          <section id="view-dashboard" class="view active">
            <div class="card">
              <div class="meta-strip">
                <span>APFS Root Analysis</span>
                <span>·</span>
                <span>Python 3.11 os.scandir() + SQLite WAL</span>
                <span>·</span>
                <span>Swift 6 Concurrency Module</span>
              </div>
              <h1 id="dash-headline" class="headline mono">Indexing root filesystem...</h1>
              <div id="dash-seg-bar" class="seg-bar"></div>
              <div class="kpi-grid">
                <div>
                  <div class="caption">Total Volume Capacity</div>
                  <div id="kpi-cap" class="kpi-num mono">--</div>
                  <div class="caption">os.statvfs root mount</div>
                </div>
                <div>
                  <div class="caption">Analyzed Storage</div>
                  <div id="kpi-used" class="kpi-num mono">--</div>
                  <div id="kpi-nodes" class="caption">-- indexed objects</div>
                </div>
                <div>
                  <div class="caption">Available Space</div>
                  <div id="kpi-free" class="kpi-num mono">--</div>
                  <div class="caption">Live volume headroom</div>
                </div>
                <div>
                  <div class="caption">Reclaimable Identified</div>
                  <div id="kpi-reclaim" class="kpi-num mono ok">--</div>
                  <div id="kpi-reclaim-sub" class="caption">Duplicates + Cleanup</div>
                </div>
              </div>
            </div>

            <div class="two-col">
              <div class="card">
                <h2 class="section-title">Storage Distribution by Category</h2>
                <p class="caption">Aggregated directly inside SQLite WAL index (.diskpulse_index.sqlite)</p>
                <table>
                  <thead><tr><th>Category</th><th class="text-right">Files</th><th class="text-right">Size</th></tr></thead>
                  <tbody id="dash-cat-body"></tbody>
                </table>
              </div>

              <div class="card">
                <h2 class="section-title">Largest Indexed Files</h2>
                <p class="caption">Click any file row to open the slide-out Inspector panel</p>
                <table>
                  <thead><tr><th>File</th><th>Category</th><th class="text-right">Size</th></tr></thead>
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
                  <h1 class="section-title">Hierarchical Disk Analyzer & Treemap</h1>
                  <div id="an-path" class="caption mono">/</div>
                </div>
                <div style="display:flex;gap:8px;align-items:center;">
                  <button id="btn-up-dir" class="btn" type="button">Up Directory</button>
                  <input id="an-search" class="mac-input" type="text" placeholder="Filter directory..." />
                </div>
              </div>
              <div id="treemap-box" class="treemap"></div>
              <table>
                <thead><tr><th>Name</th><th>Category</th><th>Permissions</th><th class="text-right">Size</th></tr></thead>
                <tbody id="an-body"></tbody>
              </table>
            </div>
          </section>

          <!-- DUPLICATE FINDER VIEW -->
          <section id="view-duplicates" class="view">
            <div class="card">
              <h1 class="section-title">SHA-256 Duplicate File Detection</h1>
              <p class="caption">Two-stage SQLite size grouping + cryptographic SHA-256 verification. Click any file to inspect.</p>
              <div id="dup-container" style="margin-top:14px;display:flex;flex-direction:column;gap:12px;"></div>
            </div>
          </section>

          <!-- SMART CLEANUP VIEW -->
          <section id="view-cleanup" class="view">
            <div class="card">
              <h1 class="section-title">Intelligent Storage Cleanup Recommendations</h1>
              <p class="caption">Each recommendation provides all 5 explanations before moving anything safely to Trash.</p>
              <div id="rec-container" style="margin-top:14px;display:flex;flex-direction:column;gap:12px;"></div>
            </div>
          </section>

          <!-- ROOT ENGINE VIEW -->
          <section id="view-root-engine" class="view">
            <div class="card">
              <div class="meta-strip">
                <span>Hybrid Swift 6 + Python 3.11</span>
                <span>·</span>
                <span>SQLite WAL Persistent Index</span>
                <span>·</span>
                <span>Inode Deduplication (st_dev, st_ino)</span>
              </div>
              <h1 class="headline">Root-Level Disk Analysis Engine</h1>
              <p class="caption">Dedicated Python 3.11 os.scandir() + SQLite WAL indexer paired with native Swift 6 Concurrency FileManager traversal.</p>
              <div class="controls-row">
                <label>Root Target
                  <select id="opt-root">
                    <option value="/">/ (Root Filesystem)</option>
                    <option value="workspace">/app/applet (Project Volume)</option>
                  </select>
                </label>
                <label>Workers
                  <select id="opt-workers">
                    <option value="2">2 Workers</option>
                    <option value="4" selected>4 Workers</option>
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
                <thead><tr><th>Root Directory</th><th>Scan State</th><th>Permission & Mount Detail</th></tr></thead>
                <tbody id="probe-body"></tbody>
              </table>
            </div>
          </section>

          <!-- SWIFT 6 + PYTHON CODEBASE EXPLORER -->
          <section id="view-codebase" class="view">
            <div class="card">
              <div style="display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;">
                <div>
                  <h1 class="section-title">Native Swift 6 + Python 3.11 Codebase</h1>
                  <p class="caption">Build on macOS 14+ with <span class="mono">cd macos-swift && swift run</span> or open <span class="mono">Package.swift</span> in Xcode 16</p>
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

        <!-- Slide-Out Right File Inspector Panel (keeps context!) -->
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

          <!-- Floating Action Bar -->
          <div class="floating-action-bar">
            <button type="button" class="btn" id="insp-copy-path" title="Copy Full Path">Copy Path</button>
            <button type="button" class="btn" id="insp-open-parent" title="Open Parent Folder in Analyzer">Reveal Folder</button>
          </div>
        </aside>
      </div>

      <!-- Subtle macOS Bottom Status Bar -->
      <footer class="bottom-bar mono">
        <span id="status-text">Initializing Python 3.11 + SQLite WAL Root Scanner...</span>
        <span>⌘K Command Palette · ⌘/ Shortcuts · Drop folders to inspect</span>
      </footer>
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
      <div class="insp-row"><span>Run Python + SQLite Root Scan (/)</span><span class="kbd">⌘⇧R</span></div>
      <div class="insp-row"><span>Run Cold vs Incremental Benchmark</span><span class="kbd">⌘B</span></div>
      <div class="insp-row"><span>Toggle Sidebar</span><span class="kbd">⌘\\</span></div>
      <div class="insp-row"><span>Switch Views (Dashboard → Code)</span><span class="kbd">⌘1 – ⌘6</span></div>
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
      'Developer Files': 'var(--accent)',
      'System Data': '#8E8E93',
      'Caches': 'var(--sys-orange)',
      'Applications': 'var(--sys-purple)',
      'Videos': 'var(--sys-pink)',
      'Photos': 'var(--sys-teal)',
      'Downloads': 'var(--sys-yellow)',
      'Documents': 'var(--sys-green)',
      'Audio': '#5856D6',
      'Other': '#636366'
    };

    const NAV_ORDER = [
      ['dashboard', 'Dashboard'],
      ['analyzer', 'Disk Analyzer'],
      ['duplicates', 'Duplicate Finder'],
      ['cleanup', 'Smart Cleanup'],
      ['root-engine', 'Root Engine'],
      ['codebase', 'Swift 6 + Python Code']
    ];

    let scanData = null;
    let sourceFiles = [];
    let currentDir = '/';
    let inspectedFile = null;
    let toastTimer = null;

    // Respect prefers-color-scheme on initial load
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
      toastTimer = setTimeout(() => el.classList.remove('show'), 2400);
    }

    function switchView(viewId, label) {
      document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
      document.getElementById('view-' + viewId).classList.add('active');
      document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === viewId));
      document.getElementById('crumb-title').textContent = label || viewId;
    }

    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.addEventListener('click', () => switchView(btn.dataset.view, btn.dataset.title));
    });

    // Slide-Out Right File Inspector
    function openInspector(file) {
      if (!file) return;
      inspectedFile = file;
      const panel = document.getElementById('inspector-panel');
      panel.classList.remove('hidden');
      document.getElementById('inspector-name').textContent = file.name;
      document.getElementById('inspector-sub').textContent = file.category + ' · ' + fmtBytes(file.size);
      const rows = [
        ['Full Path', file.path],
        ['Parent', file.parentPath],
        ['Permissions', file.permissions],
        ['Owner', file.owner],
        ['Modified', (file.modifiedAt || '').slice(0, 19).replace('T', ' ')],
        ['Protection', file.isProtected ? 'SIP / Protected' : 'User Eligible'],
        ['SHA-256', file.sha256 ? file.sha256.slice(0, 20) + '…' : 'Not hashed']
      ];
      document.getElementById('inspector-rows').innerHTML = rows.map(([k, v]) =>
        '<div class="insp-row"><span class="insp-key">' + esc(k) + '</span><span class="insp-val mono">' + esc(v) + '</span></div>'
      ).join('');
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
      currentDir = inspectedFile.parentPath || '/';
      switchView('analyzer', 'Disk Analyzer');
      renderAnalyzer();
      showToast('Opened ' + currentDir);
    });

    // Sidebar Toggle (⌘\\)
    function toggleSidebar() {
      const sb = document.getElementById('sidebar');
      const showBtn = document.getElementById('btn-show-sidebar');
      const collapsed = sb.classList.toggle('collapsed');
      showBtn.style.display = collapsed ? 'inline-flex' : 'none';
    }
    document.getElementById('btn-toggle-sidebar').addEventListener('click', toggleSidebar);
    document.getElementById('btn-show-sidebar').addEventListener('click', toggleSidebar);

    // Light / Dark Mode Independent Switch
    document.getElementById('btn-theme-toggle').addEventListener('click', () => {
      const cur = document.documentElement.getAttribute('data-theme') || 'dark';
      const next = cur === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      showToast('Switched to ' + (next === 'dark' ? 'Dark' : 'Light') + ' Appearance');
    });

    // Render Data
    function renderAll() {
      if (!scanData) return;
      const d = scanData;
      const cap = d.discovery?.totalCapacityBytes || 1;
      const avail = d.discovery?.availableBytes || 0;
      const dupReclaim = (d.duplicateGroups || []).reduce((s, g) => s + (g.reclaimableBytes || 0), 0);
      const recReclaim = (d.recommendations || []).reduce((s, r) => s + (r.reclaimableBytes || 0), 0);

      document.getElementById('topbar-root-crumb').textContent = d.rootPath;
      document.getElementById('dash-headline').textContent = fmtBytes(d.analyzedBytes) + ' analyzed of ' + fmtBytes(cap);
      document.getElementById('kpi-cap').textContent = fmtBytes(cap);
      document.getElementById('kpi-used').textContent = fmtBytes(d.analyzedBytes);
      document.getElementById('kpi-nodes').textContent = d.indexedFilesCount + ' files · ' + d.indexedDirsCount + ' dirs';
      document.getElementById('kpi-free').textContent = fmtBytes(avail);
      document.getElementById('kpi-reclaim').textContent = fmtBytes(dupReclaim + recReclaim);
      document.getElementById('kpi-reclaim-sub').textContent = (d.duplicateGroups || []).length + ' dup clusters · ' + (d.recommendations || []).length + ' rules';

      document.getElementById('side-used').textContent = fmtBytes(d.analyzedBytes);
      document.getElementById('side-free').textContent = 'Free: ' + fmtBytes(avail);
      document.getElementById('side-bar').style.width = Math.min(100, Math.max(4, (d.analyzedBytes / cap) * 100)) + '%';
      document.getElementById('nav-dup-count').textContent = (d.duplicateGroups || []).length;
      document.getElementById('nav-rec-count').textContent = (d.recommendations || []).length;

      const cats = d.sqliteCategorySummary || [];
      const totalCatBytes = Math.max(1, cats.reduce((s, c) => s + c.totalBytes, 0));
      document.getElementById('dash-seg-bar').innerHTML = cats.map(c => {
        const pct = Math.max(2, (c.totalBytes / totalCatBytes) * 100);
        const col = CAT_COLORS[c.category] || 'var(--accent)';
        return '<div class="seg" style="width:' + pct + '%;background:' + col + '" title="' + esc(c.category + ': ' + fmtBytes(c.totalBytes)) + '"></div>';
      }).join('');

      document.getElementById('dash-cat-body').innerHTML = cats.map(c =>
        '<tr><td><span style="display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:8px;background:' + (CAT_COLORS[c.category] || 'var(--accent)') + '"></span>' + esc(c.category) + '</td><td class="text-right mono">' + c.fileCount + '</td><td class="text-right mono">' + fmtBytes(c.totalBytes) + '</td></tr>'
      ).join('');

      const largest = (d.files || []).filter(f => !f.isDirectory).slice(0, 8);
      const largeBody = document.getElementById('dash-large-body');
      largeBody.innerHTML = largest.map((f, idx) =>
        '<tr class="clickable" data-large-idx="' + idx + '"><td class="mono" style="max-width:220px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;">' + esc(f.name) + '</td><td>' + esc(f.category) + '</td><td class="text-right mono">' + fmtBytes(f.size) + '</td></tr>'
      ).join('');
      largeBody.querySelectorAll('tr').forEach(tr => {
        tr.addEventListener('click', () => openInspector(largest[Number(tr.dataset.largeIdx)]));
      });

      document.getElementById('pipe-duration').textContent = 'Completed in ' + d.durationMs + ' ms · Scan ID ' + d.scanId;
      document.getElementById('pipe-body').innerHTML = (d.pipelineStages || []).map(p =>
        '<tr><td class="mono">0' + p.stage + '</td><td style="font-weight:500;">' + esc(p.name) + '</td><td class="ok mono">' + esc(p.status) + '</td><td class="mono" style="color:var(--text-secondary);">' + esc(p.detail) + '</td></tr>'
      ).join('');

      const t = d.sqliteTelemetry || {};
      document.getElementById('sql-db-path').textContent = t.databaseFile || '.diskpulse_index.sqlite';
      document.getElementById('sql-telemetry-body').innerHTML = [
        ['Journal Mode', String(t.journalMode || 'wal').toUpperCase()],
        ['file_index Rows', t.totalFileIndexRows ?? 0],
        ['hash_cache Rows', t.totalHashCacheRows ?? 0],
        ['skipped_locations', t.totalSkippedRows ?? 0],
        ['Recorded Scan Runs', t.totalScanRuns ?? 0],
        ['Cache Hits', d.cachedHits ?? 0]
      ].map(([k, v]) => '<tr><td style="color:var(--text-secondary);">' + esc(k) + '</td><td class="text-right mono" style="font-weight:600;">' + esc(v) + '</td></tr>').join('');

      document.getElementById('probe-body').innerHTML = (d.rootLocationsProbe || []).map(loc => {
        const cls = loc.state === 'Successfully Scanned' ? 'ok' : (loc.state === 'Inaccessible' ? 'err' : 'warn');
        return '<tr><td class="mono" style="font-weight:600;">' + esc(loc.path) + '</td><td class="' + cls + '" style="font-weight:600;">' + esc(loc.state) + '</td><td class="mono" style="color:var(--text-secondary);">' + esc(loc.note) + '</td></tr>';
      }).join('');

      renderAnalyzer();
      renderDuplicates();
      renderRecommendations();
    }

    function renderAnalyzer() {
      if (!scanData) return;
      const q = (document.getElementById('an-search').value || document.getElementById('global-search').value || '').toLowerCase();
      document.getElementById('an-path').textContent = currentDir;
      const all = scanData.files || [];
      let children = all.filter(f => f.parentPath === currentDir);
      if (children.length === 0 && currentDir === '/') children = all.slice(0, 40);
      if (q) children = all.filter(f => f.name.toLowerCase().includes(q) || f.path.toLowerCase().includes(q));
      children.sort((a, b) => (b.size - a.size) || a.name.localeCompare(b.name));

      const topTm = children.slice(0, 7);
      const sumTm = Math.max(1, topTm.reduce((s, x) => s + Math.max(1024, x.size), 0));
      document.getElementById('treemap-box').innerHTML = topTm.map((item, idx) => {
        const flex = Math.max(8, (Math.max(1024, item.size) / sumTm) * 100);
        return '<button type="button" class="tm-block" style="flex:' + flex + '" data-tm-idx="' + idx + '">' +
          '<div style="font-size:12px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">' + esc(item.name) + '</div>' +
          '<div class="mono" style="font-size:11px;color:var(--text-secondary);">' + fmtBytes(item.size) + '</div></button>';
      }).join('');

      document.querySelectorAll('.tm-block').forEach(el => {
        el.addEventListener('click', () => {
          const target = topTm[Number(el.dataset.tmIdx)];
          if (target.isDirectory) { currentDir = target.path; renderAnalyzer(); }
          else { openInspector(target); }
        });
      });

      const listSlice = children.slice(0, 80);
      const bodyEl = document.getElementById('an-body');
      bodyEl.innerHTML = listSlice.map((item, idx) =>
        '<tr class="clickable" data-an-idx="' + idx + '"><td class="mono">' + (item.isDirectory ? '<strong>' + esc(item.name) + '/</strong>' : esc(item.name)) +
        '</td><td>' + esc(item.category) + '</td><td class="mono" style="color:var(--text-secondary);">' + esc(item.permissions) + '</td><td class="text-right mono">' + fmtBytes(item.size) + '</td></tr>'
      ).join('');

      bodyEl.querySelectorAll('tr').forEach(tr => {
        tr.addEventListener('click', () => {
          const item = listSlice[Number(tr.dataset.anIdx)];
          if (item.isDirectory) { currentDir = item.path; renderAnalyzer(); }
          else { openInspector(item); }
        });
      });
    }

    function renderDuplicates() {
      const groups = scanData?.duplicateGroups || [];
      const container = document.getElementById('dup-container');
      if (groups.length === 0) {
        container.innerHTML = '<div class="caption">No exact SHA-256 duplicate clusters detected in current root scope.</div>';
        return;
      }
      container.innerHTML = groups.map((g, gi) =>
        '<div style="background:var(--bg-secondary);border-radius:8px;padding:14px;box-shadow:var(--shadow-card);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;">' +
            '<div><strong>' + esc(g.files[0]?.name || 'Duplicate') + '</strong> <span class="mono caption">SHA-256: ' + esc(g.sha256.slice(0, 20)) + '… · ' + g.files.length + ' copies</span></div>' +
            '<div class="mono ok" style="font-weight:600;">Reclaim ' + fmtBytes(g.reclaimableBytes) + '</div>' +
          '</div>' +
          '<div style="margin-top:8px;display:flex;flex-direction:column;gap:4px;">' +
            g.files.map((f, fi) => '<div class="mono" data-dup="' + gi + ':' + fi + '" style="cursor:pointer;font-size:11.5px;padding:3px 6px;border-radius:4px;color:' + (fi === 0 ? 'var(--sys-green)' : 'var(--text-secondary)') + ';">[' + (fi === 0 ? 'KEEP' : 'COPY') + '] ' + esc(f.path) + ' (' + fmtBytes(f.size) + ')</div>').join('') +
          '</div>' +
        '</div>'
      ).join('');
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
        container.innerHTML = '<div class="caption">No cleanup recommendations triggered in current scope.</div>';
        return;
      }
      container.innerHTML = recs.map(r =>
        '<div style="background:var(--bg-secondary);border-radius:8px;padding:14px;box-shadow:var(--shadow-card);">' +
          '<div style="display:flex;justify-content:space-between;align-items:center;gap:12px;">' +
            '<div><strong>' + esc(r.title) + '</strong><div class="caption">' + esc(r.category) + ' · Risk: ' + esc(r.risk) + ' · ' + r.affectedPaths.length + ' paths</div></div>' +
            '<div class="mono ok" style="font-size:15px;font-weight:700;">' + fmtBytes(r.reclaimableBytes) + '</div>' +
          '</div>' +
          '<div style="margin-top:10px;display:grid;gap:5px;font-size:12px;">' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">1. Contents:</span> ' + esc(r.whatItContains) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">2. Why Safe:</span> ' + esc(r.whySafeToDelete) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">3. Impact:</span> ' + esc(r.deletionImpact) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">4. Regenerates:</span> ' + (r.regeneratesAutomatically ? 'Yes' : 'No') + ' — ' + esc(r.regenerationNote) + '</div>' +
            '<div><span style="color:var(--text-secondary);font-weight:600;">5. Reclaimable:</span> <span class="mono ok">' + fmtBytes(r.reclaimableBytes) + '</span></div>' +
          '</div>' +
        '</div>'
      ).join('');
    }

    async function runScan(silentToast) {
      const btn1 = document.getElementById('btn-run-scan');
      const btn2 = document.getElementById('btn-engine-scan');
      btn1.disabled = btn2.disabled = true;
      const rootPath = document.getElementById('opt-root').value;
      const workers = Number(document.getElementById('opt-workers').value);
      const incremental = document.getElementById('opt-cache').checked;
      document.getElementById('status-text').textContent = 'Scanning ' + rootPath + ' via Python 3.11 os.scandir() + SQLite WAL...';
      try {
        const res = await fetch('/api/scan', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ rootPath, workers, incremental })
        });
        scanData = await res.json();
        currentDir = scanData.rootPath || '/';
        document.getElementById('status-text').textContent =
          'Scan Complete in ' + scanData.durationMs + ' ms · ' + scanData.indexedFilesCount + ' files · ' + scanData.cachedHits + ' SQLite cache hits · ' + scanData.skippedCount + ' skipped';
        renderAll();
        if (!silentToast) showToast('Root scan complete (' + scanData.durationMs + ' ms)');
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

    // Command Palette (⌘K)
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
    }

    function renderPalette(q) {
      const lower = q.toLowerCase();
      const items = [
        { label: 'Run Python + SQLite Root Scan (/)', hint: '⌘⇧R', run: () => { closeModals(); runScan(false); } },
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

    // Inline Top Bar Search
    document.getElementById('global-search').addEventListener('input', e => {
      if (e.target.value.trim().length > 0) {
        switchView('analyzer', 'Disk Analyzer');
        renderAnalyzer();
      }
    });

    // macOS First-Class Keyboard Shortcuts
    document.addEventListener('keydown', e => {
      const mod = e.metaKey || e.ctrlKey;
      if (e.key === 'Escape') {
        if (paletteBackdrop.classList.contains('open') || shortcutsBackdrop.classList.contains('open')) {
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
      } else if (mod && e.key === '\\\\') {
        e.preventDefault();
        toggleSidebar();
      } else if (mod && e.shiftKey && e.key.toLowerCase() === 'r') {
        e.preventDefault();
        runScan(false);
      } else if (mod && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        switchView('root-engine', 'Root Engine');
        runBenchmark();
      } else if (mod && ['1','2','3','4','5','6'].includes(e.key)) {
        e.preventDefault();
        const pair = NAV_ORDER[Number(e.key) - 1];
        if (pair) switchView(pair[0], pair[1]);
      }
    });

    // Drag-and-Drop Content In (macos-design-skill)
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
          name: f.name,
          path: 'Dropped Local File / ' + f.name,
          parentPath: '/',
          size: f.size,
          category: 'Dropped Item',
          permissions: '-rw-r--r--',
          owner: 'local-user',
          modifiedAt: new Date(f.lastModified).toISOString(),
          isProtected: false,
          sha256: null
        });
        showToast('Inspected ' + files.length + ' dropped item(s)');
      }
    });

    document.getElementById('btn-run-scan').addEventListener('click', () => runScan(false));
    document.getElementById('btn-engine-scan').addEventListener('click', () => runScan(false));
    document.getElementById('btn-benchmark').addEventListener('click', runBenchmark);
    document.getElementById('an-search').addEventListener('input', renderAnalyzer);
    document.getElementById('btn-up-dir').addEventListener('click', () => {
      if (currentDir === '/' || !currentDir) return;
      const parts = currentDir.split('/').filter(Boolean);
      parts.pop();
      currentDir = parts.length ? '/' + parts.join('/') : '/';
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
            self._send_json({"status": "ok", "stack": "Hybrid Swift 6 + Python 3.11"})
            return

        if self.path == "/api/sources":
            self._send_json({"files": list_hybrid_source_files()})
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
                target_root = str(ROOT_DIR) if req_root == "workspace" else "/"
                workers = max(1, min(16, int(body.get("workers", 4))))
                incremental = bool(body.get("incremental", True))
                max_files = max(200, min(2500, int(body.get("maxFiles", 900))))
                max_depth = 3 if target_root == "/" else 5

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

            if self.path == "/api/benchmark":
                body = self._read_json_body()
                req_root = str(body.get("rootPath", "/"))
                target_root = str(ROOT_DIR) if req_root == "workspace" else "/"
                workers = max(1, min(16, int(body.get("workers", 4))))
                max_depth = 3 if target_root == "/" else 5

                with SCAN_LOCK:
                    cold = run_root_scan_pipeline(
                        root_path=target_root,
                        db_path=SQLITE_DB_PATH,
                        max_files=600,
                        max_depth=max_depth,
                        workers=workers,
                        use_incremental_cache=False,
                    )
                    warm = run_root_scan_pipeline(
                        root_path=target_root,
                        db_path=SQLITE_DB_PATH,
                        max_files=600,
                        max_depth=max_depth,
                        workers=workers,
                        use_incremental_cache=True,
                    )

                self._send_json(
                    {
                        "targetRoot": target_root,
                        "runs": [
                            {
                                "label": "Python 3.11 + SQLite WAL Cold Scan (--no-cache)",
                                "durationMs": cold["durationMs"],
                                "cachedHits": cold["cachedHits"],
                                "indexedFiles": cold["indexedFilesCount"],
                            },
                            {
                                "label": "Python 3.11 + SQLite WAL Incremental Cache Scan",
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
    print(f"DiskPulse Pro (Hybrid Swift 6 + Python 3.11) listening on http://0.0.0.0:{port}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
