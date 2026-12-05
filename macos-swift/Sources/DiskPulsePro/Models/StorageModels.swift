import Foundation

// MARK: - Core Storage Categories

public enum StorageCategory: String, CaseIterable, Codable, Sendable, Identifiable {
    case applications = "Applications"
    case documents = "Documents"
    case downloads = "Downloads"
    case photos = "Photos"
    case videos = "Videos"
    case audio = "Audio"
    case developerFiles = "Developer Files"
    case caches = "Caches"
    case systemData = "System Data"
    case other = "Other"

    public var id: String { rawValue }
}

// MARK: - 3-State Root Location Classification

public enum LocationScanState: String, Codable, Sendable {
    case successfullyScanned = "Successfully Scanned"
    case partiallyScanned = "Partially Scanned"
    case inaccessible = "Inaccessible"
}

public struct RootLocationProbe: Codable, Sendable, Identifiable {
    public var id: String { path }
    public let path: String
    public let state: LocationScanState
    public let note: String
}

// MARK: - APFS Volume Discovery

public struct MountedAPFSVolume: Codable, Sendable, Identifiable {
    public var id: String { mountPoint }
    public let name: String
    public let mountPoint: String
    public let filesystemType: String
    public let totalBytes: Int64
    public let availableBytes: Int64
    public let usedBytes: Int64
}

// MARK: - Indexed File Record

public struct IndexedFileNode: Codable, Sendable, Identifiable, Hashable {
    public let id: String
    public let name: String
    public let path: String
    public let parentPath: String
    public let size: Int64
    public let isDirectory: Bool
    public let isSymlink: Bool
    public let symlinkTarget: String?
    public let extensionName: String
    public let category: String
    public let modifiedAt: String
    public let accessedAt: String
    public let createdAt: String
    public let permissions: String
    public let owner: String
    public var sha256: String?
    public let isHidden: Bool
    public let isProtected: Bool
    public let volume: String

    enum CodingKeys: String, CodingKey {
        case id, name, path, parentPath, size, isDirectory, isSymlink, symlinkTarget
        case extensionName = "extension"
        case category, modifiedAt, accessedAt, createdAt, permissions, owner
        case sha256, isHidden, isProtected, volume
    }
}

// MARK: - Skipped Path Telemetry

public struct SkippedLocation: Codable, Sendable, Identifiable {
    public var id: String { path }
    public let path: String
    public let reason: String
    public let severity: String
}

// MARK: - Duplicate Detection Cluster

public struct DuplicateGroup: Codable, Sendable, Identifiable {
    public var id: String { sha256 }
    public let sha256: String
    public let fileSize: Int64
    public let reclaimableBytes: Int64
    public let files: [IndexedFileNode]
}

// MARK: - Smart Cleanup Recommendation (All 5 Mandatory Explanations)

public enum CleanupRiskLevel: String, Codable, Sendable {
    case safe = "Safe"
    case lowRisk = "Low Risk"
    case reviewRequired = "Review Required"
}

public struct CleanupRecommendation: Codable, Sendable, Identifiable {
    public let id: String
    public let title: String
    public let category: String
    public let risk: CleanupRiskLevel
    public let reclaimableBytes: Int64
    public let whatItContains: String
    public let whySafeToDelete: String
    public let deletionImpact: String
    public let regeneratesAutomatically: Bool
    public let regenerationNote: String
    public let affectedPaths: [String]
}

// MARK: - SQLite WAL Telemetry & Python Engine Payload

public struct SQLiteTelemetry: Codable, Sendable {
    public let databaseFile: String
    public let journalMode: String
    public let totalFileIndexRows: Int
    public let totalHashCacheRows: Int
    public let totalSkippedRows: Int
    public let totalScanRuns: Int
}

public struct PipelineStageReport: Codable, Sendable, Identifiable {
    public var id: Int { stage }
    public let stage: Int
    public let name: String
    public let status: String
    public let detail: String
}

public struct DiscoveryReport: Codable, Sendable {
    public let totalCapacityBytes: Int64
    public let availableBytes: Int64
    public let usedBytes: Int64
    public let volumes: [MountedAPFSVolume]
}

public struct PythonEngineScanPayload: Codable, Sendable {
    public let scanId: String
    public let engine: String
    public let sqliteDbPath: String
    public let rootPath: String
    public let indexedFilesCount: Int
    public let indexedDirsCount: Int
    public let analyzedBytes: Int64
    public let cachedHits: Int
    public let skippedCount: Int
    public let durationMs: Int
    public let discovery: DiscoveryReport
    public let rootLocationsProbe: [RootLocationProbe]
    public let pipelineStages: [PipelineStageReport]
    public let sqliteTelemetry: SQLiteTelemetry
    public let duplicateGroups: [DuplicateGroup]
    public let recommendations: [CleanupRecommendation]
    public let files: [IndexedFileNode]
    public let skipped: [SkippedLocation]
}

// MARK: - Live Progress, Trash Staging & Scan History

public struct LiveScanProgress: Sendable {
    public let currentDirectory: String
    public let scannedDirectoriesCount: Int
    public let indexedFilesCount: Int
    public let skippedPathsCount: Int
    public let analyzedBytes: Int64
    public let cachedHitsCount: Int
    public let progressFraction: Double
}

public struct TrashedFileEntry: Identifiable, Sendable {
    public let id = UUID()
    public let originalFile: IndexedFileNode
    public let trashedURL: URL?
    public let trashedAt: Date
    public let sourceAction: String
}

public struct ScanHistoryEntry: Identifiable, Sendable {
    public let id: String
    public let timestamp: Date
    public let engineName: String
    public let rootPath: String
    public let indexedFiles: Int
    public let analyzedBytes: Int64
    public let skippedCount: Int
    public let durationMs: Int
}

// MARK: - Byte Formatting Helper

public enum ByteFormat {
    public static func format(_ bytes: Int64) -> String {
        let formatter = ByteCountFormatter()
        formatter.countStyle = .file
        formatter.allowedUnits = [.useBytes, .useKB, .useMB, .useGB, .useTB]
        return formatter.string(fromByteCount: max(0, bytes))
    }
}
