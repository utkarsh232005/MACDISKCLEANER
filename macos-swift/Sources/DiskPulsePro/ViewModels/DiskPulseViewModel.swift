import Foundation
import Observation
import AppKit

public enum SidebarSection: String, CaseIterable, Identifiable, Sendable {
    case dashboard = "Dashboard"
    case rootEngine = "Root Engine (Swift + Python)"
    case analyzer = "Disk Analyzer"
    case largeFiles = "Large Files"
    case duplicates = "Duplicate Finder"
    case smartCleanup = "Smart Cleanup"
    case historyTrash = "Scan History & Trash"
    case settings = "Settings"

    public var id: String { rawValue }

    public var symbolName: String {
        switch self {
        case .dashboard: return "gauge.with.dots.needle.33percent"
        case .rootEngine: return "cpu"
        case .analyzer: return "square.grid.2x2"
        case .largeFiles: return "doc.text.magnifyingglass"
        case .duplicates: return "doc.on.doc"
        case .smartCleanup: return "sparkles"
        case .historyTrash: return "clock.arrow.circlepath"
        case .settings: return "gearshape"
        }
    }
}

@MainActor
@Observable
public final class DiskPulseViewModel {
    public var selectedSection: SidebarSection = .dashboard
    public var isScanning: Bool = false
    public var isPaused: Bool = false
    public var statusMessage: String = "Ready — Hybrid Swift 6 + Python 3.11 SQLite Engine"
    public var progressFraction: Double = 0

    public var rootPath: String = "/"
    public var workerCount: Int = 4
    public var incrementalCacheEnabled: Bool = true
    public var fullDiskAccessGranted: Bool = false

    public var totalCapacityBytes: Int64 = 1_000_000_000_000
    public var availableBytes: Int64 = 0
    public var usedBytes: Int64 = 0

    public var volumes: [MountedAPFSVolume] = []
    public var files: [IndexedFileNode] = []
    public var skippedLocations: [SkippedLocation] = []
    public var rootLocationsProbe: [RootLocationProbe] = []
    public var pipelineStages: [PipelineStageReport] = []
    public var sqliteTelemetry: SQLiteTelemetry?
    public var duplicateGroups: [DuplicateGroup] = []
    public var recommendations: [CleanupRecommendation] = []
    public var trashedEntries: [TrashedFileEntry] = []
    public var scanHistory: [ScanHistoryEntry] = []

    public var currentAnalyzerPath: String = "/"
    public var globalSearchQuery: String = ""
    public var inspectedFile: IndexedFileNode? = nil
    public var showCommandPalette: Bool = false
    public var showShortcutsSheet: Bool = false
    public var toastMessage: String? = nil
    public var pendingTrashConfirmation: [IndexedFileNode]? = nil
    public var pendingTrashActionLabel: String = ""
    public var lastError: String? = nil

    public func showToast(_ message: String) {
        self.toastMessage = message
        Task {
            try? await Task.sleep(nanoseconds: 2_500_000_000)
            if self.toastMessage == message {
                self.toastMessage = nil
            }
        }
    }

    private let scanner = DiskScannerActor(maxConcurrentWorkers: 8)
    private var activeScanTask: Task<Void, Never>?

    public init() {
        self.fullDiskAccessGranted = scanner.hasFullDiskAccess()
        Task {
            let discovered = await scanner.discoverMountedAPFSVolumes()
            self.volumes = discovered
            if let rootVol = discovered.first(where: { $0.mountPoint == "/" }) ?? discovered.first {
                self.totalCapacityBytes = rootVol.totalBytes
                self.availableBytes = rootVol.availableBytes
                self.usedBytes = rootVol.usedBytes
            }
        }
    }

    public var categoryTotals: [(category: String, bytes: Int64, count: Int)] {
        var map: [String: (Int64, Int)] = [:]
        for file in files where !file.isDirectory {
            let existing = map[file.category] ?? (0, 0)
            map[file.category] = (existing.0 + file.size, existing.1 + 1)
        }
        return map
            .map { (category: $0.key, bytes: $0.value.0, count: $0.value.1) }
            .sorted { $0.bytes > $1.bytes }
    }

    public var totalReclaimableBytes: Int64 {
        let dupBytes = duplicateGroups.reduce(Int64(0)) { $0 + $1.reclaimableBytes }
        let recBytes = recommendations.reduce(Int64(0)) { $0 + $1.reclaimableBytes }
        return dupBytes + recBytes
    }

    // MARK: Run Hybrid Python 3.11 + SQLite WAL Deep Root Scan

    public func runHybridPythonRootScan() {
        activeScanTask?.cancel()
        isScanning = true
        isPaused = false
        lastError = nil
        progressFraction = 0.2
        statusMessage = "Running Python 3.11 os.scandir() + SQLite WAL deep scan on \(rootPath)..."

        let targetRoot = rootPath
        let workers = workerCount
        let incremental = incrementalCacheEnabled

        activeScanTask = Task.detached(priority: .userInitiated) { [scanner] in
            let scriptURL = Self.resolvePythonScannerURL()
            let dbPath = NSHomeDirectory() + "/.diskpulse_index.sqlite"
            do {
                let payload = try scanner.invokePythonDeepAnalysisEngine(
                    pythonScriptURL: scriptURL,
                    rootPath: targetRoot,
                    sqliteDatabasePath: dbPath,
                    maxFiles: 2500,
                    maxDepth: targetRoot == "/" ? 4 : 6,
                    workers: workers,
                    incremental: incremental
                )
                await MainActor.run {
                    self.applyPythonPayload(payload)
                }
            } catch {
                await MainActor.run {
                    self.isScanning = false
                    self.lastError = error.localizedDescription
                    self.statusMessage = "Python scan error: \(error.localizedDescription)"
                }
            }
        }
    }

    // MARK: Run Primary Native Swift 6 Concurrency Root Scan

    public func runNativeSwiftRootScan() {
        activeScanTask?.cancel()
        isScanning = true
        isPaused = false
        lastError = nil
        progressFraction = 0.05
        statusMessage = "Starting Native Swift 6 FileManager traversal on \(rootPath)..."

        let targetRoot = rootPath
        activeScanTask = Task {
            let start = Date()
            let result = await scanner.runNativeSwiftRootScan(rootPath: targetRoot) { progress in
                Task { @MainActor in
                    self.progressFraction = progress.progressFraction
                    self.statusMessage = "Swift Engine scanning \(progress.currentDirectory) (\(progress.indexedFilesCount) files)"
                }
            }

            let elapsed = Int(Date().timeIntervalSince(start) * 1000)
            self.files = result.files
            self.skippedLocations = result.skipped
            self.usedBytes = result.analyzedBytes
            self.currentAnalyzerPath = targetRoot
            self.progressFraction = 1.0
            self.isScanning = false
            self.statusMessage = "Swift 6 scan completed: \(result.files.count) nodes in \(elapsed) ms"

            self.scanHistory.insert(
                ScanHistoryEntry(
                    id: "swift-\(Int(Date().timeIntervalSince1970))",
                    timestamp: Date(),
                    engineName: "Swift 6 Concurrency Actor (FileManager)",
                    rootPath: targetRoot,
                    indexedFiles: result.files.count,
                    analyzedBytes: result.analyzedBytes,
                    skippedCount: result.skipped.count,
                    durationMs: elapsed
                ),
                at: 0
            )
        }
    }

    public func togglePause() {
        Task {
            if isPaused {
                await scanner.resume()
                isPaused = false
            } else {
                await scanner.pause()
                isPaused = true
            }
        }
    }

    public func cancelScan() {
        activeScanTask?.cancel()
        Task { await scanner.cancel() }
        isScanning = false
        isPaused = false
        statusMessage = "Scan cancelled by user"
    }

    private func applyPythonPayload(_ payload: PythonEngineScanPayload) {
        self.files = payload.files
        self.skippedLocations = payload.skipped
        self.rootLocationsProbe = payload.rootLocationsProbe
        self.pipelineStages = payload.pipelineStages
        self.sqliteTelemetry = payload.sqliteTelemetry
        self.duplicateGroups = payload.duplicateGroups
        self.recommendations = payload.recommendations
        self.volumes = payload.discovery.volumes
        self.totalCapacityBytes = payload.discovery.totalCapacityBytes
        self.availableBytes = payload.discovery.availableBytes
        self.usedBytes = payload.analyzedBytes
        self.currentAnalyzerPath = payload.rootPath
        self.progressFraction = 1.0
        self.isScanning = false
        self.statusMessage = "Hybrid Python + SQLite WAL scan completed in \(payload.durationMs) ms (\(payload.indexedFilesCount) files, \(payload.cachedHits) cache hits)"

        self.scanHistory.insert(
            ScanHistoryEntry(
                id: payload.scanId,
                timestamp: Date(),
                engineName: payload.engine,
                rootPath: payload.rootPath,
                indexedFiles: payload.indexedFilesCount,
                analyzedBytes: payload.analyzedBytes,
                skippedCount: payload.skippedCount,
                durationMs: payload.durationMs
            ),
            at: 0
        )
    }

    // MARK: Safe Trash Confirmation & Execution

    public func requestTrash(files targets: [IndexedFileNode], actionLabel: String) {
        let safeTargets = targets.filter { !$0.isProtected }
        guard !safeTargets.isEmpty else { return }
        self.pendingTrashConfirmation = safeTargets
        self.pendingTrashActionLabel = actionLabel
    }

    public func confirmMovePendingToTrash() {
        guard let targets = pendingTrashConfirmation else { return }
        var removedPaths = Set<String>()

        for file in targets {
            do {
                let trashURL = try scanner.moveSafelyToMacOSTrash(path: file.path)
                removedPaths.insert(file.path)
                trashedEntries.insert(
                    TrashedFileEntry(
                        originalFile: file,
                        trashedURL: trashURL,
                        trashedAt: Date(),
                        sourceAction: pendingTrashActionLabel
                    ),
                    at: 0
                )
            } catch {
                lastError = "Could not trash \(file.name): \(error.localizedDescription)"
            }
        }

        files.removeAll { removedPaths.contains($0.path) }
        pendingTrashConfirmation = nil
    }

    public func revealInFinder(_ path: String) {
        scanner.revealInFinder(path: path)
    }

    public func openFullDiskAccessSettings() {
        if let url = URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_AllFiles") {
            NSWorkspace.shared.open(url)
        }
    }

    private nonisolated static func resolvePythonScannerURL() -> URL {
        let cwd = FileManager.default.currentDirectoryPath
        let candidates = [
            URL(fileURLWithPath: cwd).appendingPathComponent("../scanner/diskpulse_engine.py"),
            URL(fileURLWithPath: cwd).appendingPathComponent("scanner/diskpulse_engine.py"),
            Bundle.main.resourceURL?.appendingPathComponent("diskpulse_engine.py")
        ].compactMap { $0 }

        for candidate in candidates {
            if FileManager.default.fileExists(atPath: candidate.path) {
                return candidate.standardizedFileURL
            }
        }
        return URL(fileURLWithPath: cwd).appendingPathComponent("scanner/diskpulse_engine.py")
    }
}
