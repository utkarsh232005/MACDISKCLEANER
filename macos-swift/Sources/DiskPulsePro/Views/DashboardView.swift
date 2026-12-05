import SwiftUI
import Charts

struct DashboardView: View {
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                // Header & Primary APFS Capacity Summary
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("APFS Root Storage Overview · \(viewModel.rootPath)")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                        Text("\(ByteFormat.format(viewModel.usedBytes)) analyzed of \(ByteFormat.format(viewModel.totalCapacityBytes))")
                            .font(.title2.bold().monospacedDigit())
                    }
                    Spacer()
                    Button("Review Reclaimable (\(ByteFormat.format(viewModel.totalReclaimableBytes)))") {
                        viewModel.selectedSection = .smartCleanup
                    }
                    .buttonStyle(.borderedProminent)
                }

                // 4-Column KPI Grid
                LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 14), count: 4), spacing: 14) {
                    KPICard(title: "Total Volume Capacity", value: ByteFormat.format(viewModel.totalCapacityBytes), detail: "Mounted APFS Volume")
                    KPICard(title: "Analyzed Used Space", value: ByteFormat.format(viewModel.usedBytes), detail: "\(viewModel.files.count) indexed nodes")
                    KPICard(title: "Available Space", value: ByteFormat.format(viewModel.availableBytes), detail: "Ready headroom")
                    KPICard(title: "Reclaimable Storage", value: ByteFormat.format(viewModel.totalReclaimableBytes), detail: "\(viewModel.duplicateGroups.count) dup clusters · \(viewModel.recommendations.count) rules")
                }

                // Full Disk Access / Partial Scan Banner
                if !viewModel.fullDiskAccessGranted || !viewModel.skippedLocations.isEmpty {
                    HStack(spacing: 12) {
                        Image(systemName: "exclamationmark.shield.fill")
                            .foregroundStyle(.orange)
                        VStack(alignment: .leading, spacing: 2) {
                            Text("Partial Root Scan Status (\(viewModel.skippedLocations.count) skipped paths)")
                                .font(.subheadline.weight(.semibold))
                            Text("Grant Full Disk Access in macOS System Settings to index protected TCC containers while preserving System Integrity Protection (SIP).")
                                .font(.caption)
                                .foregroundStyle(.secondary)
                        }
                        Spacer()
                        Button("Open Full Disk Access") {
                            viewModel.openFullDiskAccessSettings()
                        }
                        .controlSize(.small)
                    }
                    .padding(14)
                    .background(.quaternary.opacity(0.4), in: RoundedRectangle(cornerRadius: 10))
                }

                // Swift Charts Category Breakdown
                VStack(alignment: .leading, spacing: 12) {
                    Text("Storage Distribution by Category")
                        .font(.headline)

                    if viewModel.categoryTotals.isEmpty {
                        Text("Run a Swift 6 or Python + SQLite Root Scan from the toolbar to index your volume.")
                            .font(.caption)
                            .foregroundStyle(.secondary)
                            .padding(.vertical, 20)
                    } else {
                        Chart(viewModel.categoryTotals, id: \.category) { entry in
                            BarMark(
                                x: .value("Bytes", entry.bytes),
                                y: .value("Category", entry.category)
                            )
                            .foregroundStyle(by: .value("Category", entry.category))
                            .annotation(position: .trailing) {
                                Text(ByteFormat.format(entry.bytes))
                                    .font(.caption2.monospacedDigit())
                                    .foregroundStyle(.secondary)
                            }
                        }
                        .chartLegend(.hidden)
                        .frame(height: 260)
                    }
                }
                .padding(16)
                .background(.background, in: RoundedRectangle(cornerRadius: 12))
                .overlay(RoundedRectangle(cornerRadius: 12).stroke(.separator, lineWidth: 1))
            }
            .padding(24)
        }
    }
}

private struct KPICard: View {
    let title: String
    let value: String
    let detail: String

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.caption)
                .foregroundStyle(.secondary)
            Text(value)
                .font(.title3.bold().monospacedDigit())
            Text(detail)
                .font(.caption2)
                .foregroundStyle(.secondary)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding(14)
        .background(.background, in: RoundedRectangle(cornerRadius: 10))
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(.separator, lineWidth: 1))
    }
}
