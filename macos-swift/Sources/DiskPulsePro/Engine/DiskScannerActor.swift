import Foundation
import AppKit
import CryptoKit

// MARK: - Primary Swift 6 Concurrency Root Disk Scanner + Python SQLite Bridge

public actor DiskScannerActor {
    public enum ScanLifecycle: Sendable {
        case idle
        case scanning
        case paused
        case cancelled
        case completed
    }

    private var lifecycle: ScanLifecycle = .idle
    private var seenInodeKeys: Set<String> = []
    private var incrementalHashCache: [String: (size: Int64, mtime: TimeInterval, sha256: String)] = [:]
    private let maxConcurrentWorkers: Int

    public init(maxConcurrentWorkers: Int = 8) {
        self.maxConcurrentWorkers = max(1, min(16, maxConcurrentWorkers))
    }

    public func pause() {
        if lifecycle == .scanning { lifecycle = .paused }
    }

    public func resume() {
        if lifecycle == .paused { lifecycle = .scanning }
    }

    public func cancel() {
        lifecycle = .cancelled
    }

    // MARK: Stage 1: Native APFS Volume Discovery

    public func discoverMountedAPFSVolumes() -> [MountedAPFSVolume] {
        let keys: [URLResourceKey] = [
            .volumeNameKey,
            .volumeLocalizedFormatDescriptionKey,
            .volumeTotalCapacityKey,
            .volumeAvailableCapacityForImportantUsageKey,
            .volumeAvailableCapacityKey
        ]

        guard let urls = FileManager.default.mountedVolumeURLs(
            includingResourceValuesForKeys: keys,
            options: [.skipHiddenVolumes]
        ) else {
            return []
        }

        return urls.compactMap { url in
            guard let values = try? url.resourceValues(forKeys: Set(keys)) else { return nil }
            let total = Int64(values.volumeTotalCapacity ?? 0)
            let avail = max(
                0,
                values.volumeAvailableCapacityForImportantUsage
                    ?? Int64(values.volumeAvailableCapacity ?? 0)
            )
            return MountedAPFSVolume(
                name: values.volumeName ?? url.lastPathComponent,
                mountPoint: url.path,
                filesystemType: values.volumeLocalizedFormatDescription ?? "APFS",
                totalBytes: total,
                availableBytes: avail,
                usedBytes: max(0, total - avail)
            )
        }
    }

    // MARK: Native Full Disk Access Verification

    public nonisolated func hasFullDiskAccess() -> Bool {
        let protectedPath = NSHomeDirectory() + "/Library/Safari"
        if FileManager.default.fileExists(atPath: protectedPath) {
            return FileManager.default.isReadableFile(atPath: protectedPath)
        }
        return FileManager.default.isReadableFile(atPath: "/Library/Application Support/com.apple.TCC")
    }

    // MARK: Stage 2–3: Native Swift 6 Root Traversal (FileManager + URLResourceValues + Inode Dedup)

    public func runNativeSwiftRootScan(
        rootPath: String = "/",
        maxFilesLimit: Int = 50_000,
        excludedPaths: Set<String> = ["/dev", "/System/Volumes/VM"],
        onProgress: @Sendable @escaping (LiveScanProgress) -> Void
    ) async -> (files: [IndexedFileNode], skipped: [SkippedLocation], analyzedBytes: Int64) {
        lifecycle = .scanning
        seenInodeKeys.removeAll(keepingCapacity: true)

        var files: [IndexedFileNode] = []
        var skipped: [SkippedLocation] = []
        var analyzedBytes: Int64 = 0
        var scannedDirs = 0

        let resourceKeys: Set<URLResourceKey> = [
            .nameKey,
            .isDirectoryKey,
            .isSymbolicLinkKey,
            .isHiddenKey,
            .fileSizeKey,
            .totalFileAllocatedSizeKey,
            .contentModificationDateKey,
            .contentAccessDateKey,
            .creationDateKey,
            .fileResourceIdentifierKey,
            .volumeIdentifierKey
        ]

        let isoFormatter = ISO8601DateFormatter()
        var queue: [URL] = [URL(fileURLWithPath: rootPath, isDirectory: true)]

        while !queue.isEmpty && files.count < maxFilesLimit {
            if lifecycle == .cancelled { break }
            while lifecycle == .paused {
                try? await Task.sleep(nanoseconds: 150_000_000)
            }

            let currentDir = queue.removeFirst()
            let currentPath = currentDir.path

            if excludedPaths.contains(where: { currentPath == $0 || currentPath.hasPrefix($0 + "/") }) {
                continue
            }

            let children: [URL]
            do {
                children = try FileManager.default.contentsOfDirectory(
                    at: currentDir,
                    includingPropertiesForKeys: Array(resourceKeys),
                    options: [] // Include hidden files & directories
                )
            } catch {
                skipped.append(
                    SkippedLocation(
                        path: currentPath,
                        reason: "TCC / SIP PermissionError: \(error.localizedDescription)",
                        severity: "warning"
                    )
                )
                continue
            }

            scannedDirs += 1
            for entryURL in children {
                if files.count >= maxFilesLimit || lifecycle == .cancelled { break }
                let entryPath = entryURL.path

                guard let vals = try? entryURL.resourceValues(forKeys: resourceKeys) else {
                    skipped.append(
                        SkippedLocation(
                            path: entryPath,
                            reason: "Inaccessible URLResourceValues",
                            severity: "warning"
                        )
                    )
                    continue
                }

                let isSymlink = vals.isSymbolicLink ?? false
                let isDir = vals.isDirectory ?? false

                // Prevent double-counting hardlinks & shared APFS extents
                if !isDir && !isSymlink,
                   let fileId = vals.fileResourceIdentifier,
                   let volId = vals.volumeIdentifier {
                    let inodeKey = "\(volId.hashValue):\(fileId.hashValue)"
                    if seenInodeKeys.contains(inodeKey) {
                        continue
                    }
                    seenInodeKeys.insert(inodeKey)
                }

                let fileSize = isDir ? Int64(0) : Int64(vals.totalFileAllocatedSize ?? vals.fileSize ?? 0)
                let ext = isDir ? "" : entryURL.pathExtension.lowercased()
                let mtime = vals.contentModificationDate ?? Date.distantPast
                let atime = vals.contentAccessDate ?? mtime
                let ctime = vals.creationDate ?? mtime

                var symlinkTarget: String? = nil
                if isSymlink {
                    symlinkTarget = try? FileManager.default.destinationOfSymbolicLink(atPath: entryPath)
                }

                let node = IndexedFileNode(
                    id: "swift-\(entryPath.hashValue)-\(files.count)",
                    name: vals.name ?? entryURL.lastPathComponent,
                    path: entryPath,
                    parentPath: entryURL.deletingLastPathComponent().path,
                    size: fileSize,
                    isDirectory: isDir,
                    isSymlink: isSymlink,
                    symlinkTarget: symlinkTarget,
                    extensionName: ext,
                    category: Self.classify(path: entryPath, ext: ext),
                    modifiedAt: isoFormatter.string(from: mtime),
                    accessedAt: isoFormatter.string(from: atime),
                    createdAt: isoFormatter.string(from: ctime),
                    permissions: isDir ? "drwxr-xr-x" : "-rw-r--r--",
                    owner: NSUserName(),
                    sha256: nil,
                    isHidden: (vals.isHidden ?? false) || entryURL.lastPathComponent.hasPrefix("."),
                    isProtected: Self.isSIPProtected(path: entryPath),
                    volume: "Macintosh HD (APFS)"
                )

                files.append(node)
                if !isDir && !isSymlink {
                    analyzedBytes += fileSize
                }

                // Never follow symlinks recursively
                if isDir && !isSymlink {
                    queue.append(entryURL)
                }
            }

            if scannedDirs % 20 == 0 {
                onProgress(
                    LiveScanProgress(
                        currentDirectory: currentPath,
                        scannedDirectoriesCount: scannedDirs,
                        indexedFilesCount: files.count,
                        skippedPathsCount: skipped.count,
                        analyzedBytes: analyzedBytes,
                        cachedHitsCount: incrementalHashCache.count,
                        progressFraction: min(0.95, Double(files.count) / Double(maxFilesLimit))
                    )
                )
            }
        }

        lifecycle = .completed
        return (files, skipped, analyzedBytes)
    }

    // MARK: Streaming CryptoKit SHA-256 via FileHandle with Incremental Cache

    public func computeStreamingSHA256(forPath path: String, size: Int64, mtime: TimeInterval) -> (sha256: String?, cachedHit: Bool) {
        if let cached = incrementalHashCache[path],
           cached.size == size,
           abs(cached.mtime - mtime) < 0.001 {
            return (cached.sha256, true)
        }

        guard let handle = try? FileHandle(forReadingFrom: URL(fileURLWithPath: path)) else {
            return (nil, false)
        }
        defer { try? handle.close() }

        var hasher = SHA256()
        let chunkSize = 1024 * 1024
        while autoreleasepool(invoking: {
            guard let data = try? handle.read(upToCount: chunkSize), !data.isEmpty else {
                return false
            }
            hasher.update(data: data)
            return true
        }) {}

        let hex = hasher.finalize().map { String(format: "%02x", $0) }.joined()
        incrementalHashCache[path] = (size, mtime, hex)
        return (hex, false)
    }

    // MARK: Hybrid Bridge — Invoke Python 3.11 Deep Analysis & SQLite WAL Engine

    public nonisolated func invokePythonDeepAnalysisEngine(
        pythonScriptURL: URL,
        rootPath: String = "/",
        sqliteDatabasePath: String,
        maxFiles: Int = 2500,
        maxDepth: Int = 5,
        workers: Int = 4,
        incremental: Bool = true
    ) throws -> PythonEngineScanPayload {
        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        var args = [
            "python3",
            pythonScriptURL.path,
            "--root", rootPath,
            "--db", sqliteDatabasePath,
            "--max-files", String(maxFiles),
            "--max-depth", String(maxDepth),
            "--workers", String(workers)
        ]
        if !incremental {
            args.append("--no-cache")
        }
        process.arguments = args

        let stdoutPipe = Pipe()
        let stderrPipe = Pipe()
        process.standardOutput = stdoutPipe
        process.standardError = stderrPipe

        try process.run()
        let outputData = stdoutPipe.fileHandleForReading.readDataToEndOfFile()
        process.waitUntilExit()

        guard process.terminationStatus == 0 else {
            let errText = String(data: stderrPipe.fileHandleForReading.readDataToEndOfFile(), encoding: .utf8) ?? "Unknown Python engine error"
            throw NSError(
                domain: "com.diskpulse.pro.python",
                code: Int(process.terminationStatus),
                userInfo: [NSLocalizedDescriptionKey: errText]
            )
        }

        return try JSONDecoder().decode(PythonEngineScanPayload.self, from: outputData)
    }

    // MARK: Safe macOS Trash Deletion & Finder Reveal

    public nonisolated func moveSafelyToMacOSTrash(path: String) throws -> URL? {
        guard !Self.isSIPProtected(path: path) else {
            throw NSError(
                domain: "com.diskpulse.pro.safety",
                code: 403,
                userInfo: [NSLocalizedDescriptionKey: "Blocked deletion of SIP-protected system path: \(path)"]
            )
        }
        let fileURL = URL(fileURLWithPath: path)
        var trashedURL: NSURL?
        try FileManager.default.trashItem(at: fileURL, resultingItemURL: &trashedURL)
        return trashedURL as URL?
    }

    public nonisolated func revealInFinder(path: String) {
        let url = URL(fileURLWithPath: path)
        DispatchQueue.main.async {
            NSWorkspace.shared.activateFileViewerSelecting([url])
        }
    }

    // MARK: SIP Guard & Category Classifier

    public static func isSIPProtected(path: String) -> Bool {
        let prefixes = ["/System", "/usr/bin", "/usr/sbin", "/usr/lib", "/bin", "/sbin", "/private/var/db", "/Library/Apple"]
        return prefixes.contains { path == $0 || path.hasPrefix($0 + "/") }
    }

    public static func classify(path: String, ext: String) -> String {
        let lower = path.lowercased()
        if lower.contains("/caches/") || lower.contains("/.cache/") || ext == "cache" {
            return StorageCategory.caches.rawValue
        }
        if lower.contains("deriveddata") || lower.contains("docker") || lower.contains("node_modules") ||
            ["swift", "py", "rs", "go", "c", "cpp", "h", "dylib", "jar"].contains(ext) {
            return StorageCategory.developerFiles.rawValue
        }
        if lower.hasPrefix("/applications") || ext == "app" {
            return StorageCategory.applications.rawValue
        }
        if lower.contains("/downloads") || ["dmg", "pkg", "iso"].contains(ext) {
            return StorageCategory.downloads.rawValue
        }
        if lower.hasPrefix("/system") || lower.hasPrefix("/private") || lower.hasPrefix("/usr") || ext == "log" {
            return StorageCategory.systemData.rawValue
        }
        if ["mov", "mp4", "mkv", "m4v"].contains(ext) { return StorageCategory.videos.rawValue }
        if ["heic", "jpg", "jpeg", "png", "raw", "dng"].contains(ext) { return StorageCategory.photos.rawValue }
        if ["wav", "aiff", "flac", "mp3", "m4a"].contains(ext) { return StorageCategory.audio.rawValue }
        if ["pdf", "docx", "xlsx", "pptx", "md", "txt", "zip"].contains(ext) { return StorageCategory.documents.rawValue }
        return StorageCategory.other.rawValue
    }
}
