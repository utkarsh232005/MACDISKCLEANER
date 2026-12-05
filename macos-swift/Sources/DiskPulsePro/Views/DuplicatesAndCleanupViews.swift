import SwiftUI

struct DuplicateFinderView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                HStack {
                    VStack(alignment: .leading, spacing: 2) {
                        Text("Intelligent SHA-256 Duplicate Finder")
                            .font(.title3.bold())
                        Text("Two-stage size pre-filtering + cryptographic SHA-256 verification. Never deletes without explicit confirmation.")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                    }
                    Spacer()
                    Text("\(viewModel.duplicateGroups.count) verified clusters")
                        .font(.caption.monospacedDigit())
                        .foregroundStyle(.secondary)
                }

                if viewModel.duplicateGroups.isEmpty {
                    ContentUnavailableView(
                        "No Duplicate Clusters Detected",
                        systemImage: "checkmark.seal",
                        description: Text("Run the Hybrid Python + SQLite Root Scan to verify exact SHA-256 duplicates.")
                    )
                } else {
                    ForEach(viewModel.duplicateGroups) { group in
                        VStack(alignment: .leading, spacing: 10) {
                            HStack {
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(group.files.first?.name ?? "Duplicate Cluster")
                                        .font(.headline)
                                    Text("SHA-256: \(group.sha256.prefix(24))… · \(group.files.count) identical copies")
                                        .font(.caption.monospaced())
                                        .foregroundStyle(.secondary)
                                }
                                Spacer()
                                Text("Reclaim \(ByteFormat.format(group.reclaimableBytes))")
                                    .font(.subheadline.bold().monospacedDigit())
                                    .foregroundStyle(.green)

                                Button("Keep Primary & Trash \(group.files.count - 1) Copies") {
                                    let copiesToTrash = Array(group.files.dropFirst())
                                    viewModel.requestTrash(files: copiesToTrash, actionLabel: "Duplicate Removal (Keep Primary)")
                                }
                                .controlSize(.small)
                            }

                            Divider()

                            ForEach(Array(group.files.enumerated()), id: \.element.id) { idx, file in
                                HStack {
                                    Text(idx == 0 ? "KEEP" : "COPY")
                                        .font(.caption2.bold().monospaced())
                                        .foregroundStyle(idx == 0 ? .green : .orange)
                                        .frame(width: 44, alignment: .leading)
                                    Text(file.path)
                                        .font(.caption.monospaced())
                                        .lineLimit(1)
                                    Spacer()
                                    Text(ByteFormat.format(file.size))
                                        .font(.caption.monospacedDigit())
                                    Button("Finder") {
                                        viewModel.revealInFinder(file.path)
                                    }
                                    .controlSize(.mini)
                                }
                            }
                        }
                        .padding(16)
                        .background(.background, in: RoundedRectangle(cornerRadius: 12))
                        .overlay(RoundedRectangle(cornerRadius: 12).stroke(.separator, lineWidth: 1))
                    }
                }
            }
            .padding(24)
        }
    }
}

struct SmartCleanupView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                Text("Intelligent Storage Cleanup Recommendations")
                    .font(.title3.bold())
                Text("Every recommendation explains what it contains, why it is safe, its impact, whether it regenerates automatically, and exact reclaimable storage.")
                    .font(.caption)
                    .foregroundStyle(.secondary)

                ForEach(viewModel.recommendations) { rec in
                    VStack(alignment: .leading, spacing: 10) {
                        HStack {
                            VStack(alignment: .leading, spacing: 2) {
                                Text(rec.title)
                                    .font(.headline)
                                Text("\(rec.category) · Risk: \(rec.risk.rawValue) · \(rec.affectedPaths.count) paths")
                                    .font(.caption)
                                    .foregroundStyle(.secondary)
                            }
                            Spacer()
                            Text(ByteFormat.format(rec.reclaimableBytes))
                                .font(.title3.bold().monospacedDigit())
                                .foregroundStyle(.green)

                            Button("Move to Trash...") {
                                let matched = viewModel.files.filter { rec.affectedPaths.contains($0.path) }
                                viewModel.requestTrash(files: matched, actionLabel: "Smart Cleanup: \(rec.title)")
                            }
                            .buttonStyle(.borderedProminent)
                            .controlSize(.small)
                        }

                        Divider()

                        Grid(alignment: .leading, horizontalSpacing: 16, verticalSpacing: 6) {
                            GridRow {
                                Text("1. Contents:").font(.caption.bold()).foregroundStyle(.secondary)
                                Text(rec.whatItContains).font(.caption)
                            }
                            GridRow {
                                Text("2. Safety:").font(.caption.bold()).foregroundStyle(.secondary)
                                Text(rec.whySafeToDelete).font(.caption)
                            }
                            GridRow {
                                Text("3. Impact:").font(.caption.bold()).foregroundStyle(.secondary)
                                Text(rec.deletionImpact).font(.caption)
                            }
                            GridRow {
                                Text("4. Regenerates:").font(.caption.bold()).foregroundStyle(.secondary)
                                Text("\(rec.regeneratesAutomatically ? "Yes" : "No") — \(rec.regenerationNote)").font(.caption)
                            }
                            GridRow {
                                Text("5. Reclaimable:").font(.caption.bold()).foregroundStyle(.secondary)
                                Text(ByteFormat.format(rec.reclaimableBytes)).font(.caption.bold().monospacedDigit())
                            }
                        }
                    }
                    .padding(16)
                    .background(.background, in: RoundedRectangle(cornerRadius: 12))
                    .overlay(RoundedRectangle(cornerRadius: 12).stroke(.separator, lineWidth: 1))
                }
            }
            .padding(24)
        }
    }
}

struct TrashConfirmationSheet: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        let targets = viewModel.pendingTrashConfirmation ?? []
        let totalSize = targets.reduce(Int64(0)) { $0 + $1.size }

        VStack(alignment: .leading, spacing: 14) {
            Text("Confirm Safe Move to macOS Trash")
                .font(.headline)
            Text("DiskPulse Pro moves files to macOS Trash via FileManager.trashItem so they remain recoverable. SIP-protected system files are strictly blocked.")
                .font(.caption)
                .foregroundStyle(.secondary)

            List(targets) { item in
                HStack {
                    Text(item.path)
                        .font(.caption.monospaced())
                        .lineLimit(1)
                    Spacer()
                    Text(ByteFormat.format(item.size))
                        .font(.caption.monospacedDigit())
                }
            }
            .frame(height: 180)

            HStack {
                Text("Total Reclaimable: \(ByteFormat.format(totalSize)) (\(targets.count) items)")
                    .font(.subheadline.bold().monospacedDigit())
                Spacer()
                Button("Cancel", role: .cancel) {
                    viewModel.pendingTrashConfirmation = nil
                }
                Button("Move to macOS Trash", role: .destructive) {
                    viewModel.confirmMovePendingToTrash()
                }
                .buttonStyle(.borderedProminent)
            }
        }
        .padding(20)
        .frame(width: 560)
    }
}
