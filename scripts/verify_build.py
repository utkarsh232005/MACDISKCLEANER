#!/usr/bin/env python3
"""Build & Integrity Verifier for Hybrid Swift 6 + Python 3.11 DiskPulse Pro."""

import pathlib
import py_compile
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def main() -> int:
    # 1. Verify zero React / TypeScript / JSX files exist
    forbidden = list(ROOT.glob("src/**/*")) + list(ROOT.glob("**/*.tsx")) + list(ROOT.glob("**/*.jsx"))
    forbidden = [p for p in forbidden if "node_modules" not in p.parts]
    if forbidden:
        print(f"ERROR: React/TSX files still present: {forbidden}", file=sys.stderr)
        return 1

    # 2. Verify required Swift 6 Package & SwiftUI files exist
    required_swift = [
        "macos-swift/Package.swift",
        "macos-swift/Info.plist",
        "macos-swift/DiskPulsePro.entitlements",
        "macos-swift/Sources/DiskPulsePro/DiskPulseProApp.swift",
        "macos-swift/Sources/DiskPulsePro/Models/StorageModels.swift",
        "macos-swift/Sources/DiskPulsePro/Engine/DiskScannerActor.swift",
        "macos-swift/Sources/DiskPulsePro/ViewModels/DiskPulseViewModel.swift",
        "macos-swift/Sources/DiskPulsePro/Views/DashboardView.swift",
        "macos-swift/Sources/DiskPulsePro/Views/DiskAnalyzerView.swift",
        "macos-swift/Sources/DiskPulsePro/Views/DuplicatesAndCleanupViews.swift",
        "macos-swift/Sources/DiskPulsePro/Views/RootEngineAndSettingsViews.swift",
    ]
    for rel in required_swift:
        if not (ROOT / rel).is_file():
            print(f"ERROR: Missing required Swift 6 file: {rel}", file=sys.stderr)
            return 1

    # 3. Compile-check all Python modules
    py_files = [
        ROOT / "app_server.py",
        ROOT / "scanner" / "diskpulse_engine.py",
        ROOT / "tests" / "test_diskpulse_engine.py",
        ROOT / "scripts" / "verify_build.py",
    ]
    for pf in py_files:
        py_compile.compile(str(pf), doraise=True)

    # 4. Run full Python unittest suite
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    if not result.wasSuccessful():
        return 1

    print("Hybrid Swift 6 + Python 3.11 verification succeeded (0 React files, all tests passed).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
