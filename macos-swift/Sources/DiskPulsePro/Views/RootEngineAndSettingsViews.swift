import SwiftUI

struct RootEngineView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("Hybrid Swift 6 + Python 3.11 Root-Level Disk Analysis Engine")
                            .font(.title3.bold())
                        Text("Swift 6 Concurrency Actor (Primary Native Access & macOS Trash) + Python 3.11 os.scandir() & SQLite WAL Persistent Indexer")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    HStack(spacing: 10) {
                        Button("Run Native Swift 6 Scan") {
                            viewModel.runNativeSwiftRootScan()
                        }
                        .disabled(viewModel.isScanning)

                        Button("Run Python + SQLite Scan") {
                            viewModel.runHybridPythonRootScan()
                        }
                        .buttonStyle(.borderedProminent)
                        .disabled(viewModel.isScanning)
                    }
                }

                // Engine Settings Row
                HStack(spacing: 20) {
                    Picker("Scan Root:", selection: $viewModel.rootPath) {
                        Text("/ (Root Filesystem)").tag("/")
                        Text("\(NSHomeDirectory()) (Home)").tag(NSHomeDirectory())
                    }
                    .frame(width: 280)

                    Stepper("Workers: \(viewModel.workerCount)", value: $viewModel.workerCount, in: 1...16)
                    Toggle("SQLite Incremental Hash Cache", isOn: $viewModel.incrementalCacheEnabled)
                }

                // SQLite Telemetry Card
                if let telemetry = viewModel.sqliteTelemetry {
                    GroupBox("Persistent SQLite WAL Database Telemetry") {
                        HStack(spacing: 28) {
                            VStack(alignment: .leading) {
                                Text("Journal Mode").font(.caption).foregroundStyle(.secondary)
                                Text(telemetry.journalMode.uppercased()).font(.headline.monospaced())
                            }
                            VStack(alignment: .leading) {
                                Text("file_index Rows").font(.caption).foregroundStyle(.secondary)
                                Text("\(telemetry.totalFileIndexRows)").font(.headline.monospacedDigit())
                            }
                            VStack(alignment: .leading) {
                                Text("hash_cache Rows").font(.caption).foregroundStyle(.secondary)
                                Text("\(telemetry.totalHashCacheRows)").font(.headline.monospacedDigit())
                            }
                            VStack(alignment: .leading) {
                                Text("skipped_locations").font(.caption).foregroundStyle(.secondary)
                                Text("\(telemetry.totalSkippedRows)").font(.headline.monospacedDigit())
                            }
                            Spacer()
                        }
                        .padding(8)
                    }
                }

                // 3-State Root Location Probe Table
                GroupBox("Root-Level Location Status Probe (3-State Classification)") {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(viewModel.rootLocationsProbe) { loc in
                            HStack {
                                Text(loc.path)
                                    .font(.caption.monospaced().bold())
                                    .frame(width: 140, alignment: .leading)
                                Text(loc.state.rawValue)
                                    .font(.caption.weight(.semibold))
                                    .foregroundStyle(
                                        loc.state == .successfullyScanned ? .green :
                                        loc.state == .partiallyScanned ? .orange : .red
                                    )
                                    .frame(width: 160, alignment: .leading)
                                Text(loc.note)
                                    .font(.caption.monospaced())
                                    .foregroundStyle(.secondary)
                                Spacer()
                            }
                            Divider()
                        }
                    }
                    .padding(8)
                }
            }
            .padding(24)
        }
    }
}

struct HistoryAndTrashView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                Text("Scan History & Safe Trash Audit Log")
                    .font(.title3.bold())

                GroupBox("Recent Root Scans (\(viewModel.scanHistory.count))") {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(viewModel.scanHistory) { run in
                            HStack {
                                Text(run.engineName).font(.subheadline.weight(.medium))
                                Spacer()
                                Text(run.rootPath).font(.caption.monospaced())
                                Text("\(run.indexedFiles) files · \(ByteFormat.format(run.analyzedBytes))")
                                    .font(.caption.monospacedDigit())
                                Text("\(run.durationMs) ms")
                                    .font(.caption.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                            Divider()
                        }
                    }
                    .padding(8)
                }

                GroupBox("Moved to macOS Trash (\(viewModel.trashedEntries.count))") {
                    VStack(alignment: .leading, spacing: 8) {
                        ForEach(viewModel.trashedEntries) { entry in
                            HStack {
                                Text(entry.originalFile.path).font(.caption.monospaced())
                                Spacer()
                                Text(entry.sourceAction).font(.caption).foregroundStyle(.secondary)
                                Text(ByteFormat.format(entry.originalFile.size)).font(.caption.monospacedDigit())
                            }
                            Divider()
                        }
                    }
                    .padding(8)
                }
            }
            .padding(24)
        }
    }
}

struct SettingsView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        Form {
            Section("macOS Permissions & Safety") {
                HStack {
                    Text("Full Disk Access")
                    Spacer()
                    Text(viewModel.fullDiskAccessGranted ? "Granted" : "Not Granted")
                        .foregroundStyle(viewModel.fullDiskAccessGranted ? .green : .orange)
                    Button("Open System Settings") {
                        viewModel.openFullDiskAccessSettings()
                    }
                }
                Text("System Integrity Protection (SIP) directories such as /System and /usr/bin are strictly protected and never eligible for deletion.")
                    .font(.caption)
                    .foregroundStyle(.secondary)
            }

            Section("Hybrid Scanning Engine Tuning") {
                Stepper("Concurrent Directory Workers: \(viewModel.workerCount)", value: $viewModel.workerCount, in: 1...16)
                Toggle("Persistent SQLite WAL Incremental Hash Cache", isOn: $viewModel.incrementalCacheEnabled)
            }
        }
        .formStyle(.grouped)
        .padding(24)
    }
}
