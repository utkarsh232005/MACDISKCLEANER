import SwiftUI

struct DiskAnalyzerView: View {
    @Bindable var viewModel: DiskPulseViewModel
    @State private var searchQuery: String = ""

    private var currentChildren: [IndexedFileNode] {
        let base = viewModel.files.filter { $0.parentPath == viewModel.currentAnalyzerPath }
        let filtered = searchQuery.isEmpty ? base : base.filter { $0.name.localizedCaseInsensitiveContains(searchQuery) }
        return filtered.sorted { $0.size > $1.size }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack {
                VStack(alignment: .leading, spacing: 2) {
                    Text("Hierarchical Disk Analyzer")
                        .font(.title3.bold())
                    Text(viewModel.currentAnalyzerPath)
                        .font(.caption.monospaced())
                        .foregroundStyle(.secondary)
                }
                Spacer()
                if viewModel.currentAnalyzerPath != "/" {
                    Button("Up One Directory") {
                        let parent = (viewModel.currentAnalyzerPath as NSString).deletingLastPathComponent
                        viewModel.currentAnalyzerPath = parent.isEmpty ? "/" : parent
                    }
                }
                TextField("Filter files or folders...", text: $searchQuery)
                    .textFieldStyle(.roundedBorder)
                    .frame(width: 240)
            }

            // Proportional Treemap Strip
            if !currentChildren.isEmpty {
                let topItems = Array(currentChildren.prefix(8))
                let sumBytes = max(1, topItems.reduce(Int64(0)) { $0 + max(1, $1.size) })
                GeometryReader { geo in
                    HStack(spacing: 4) {
                        ForEach(topItems) { item in
                            let ratio = Double(max(1, item.size)) / Double(sumBytes)
                            Button {
                                if item.isDirectory {
                                    viewModel.currentAnalyzerPath = item.path
                                } else {
                                    viewModel.revealInFinder(item.path)
                                }
                            } label: {
                                VStack(alignment: .leading, spacing: 4) {
                                    Text(item.name)
                                        .font(.caption.weight(.semibold))
                                        .lineLimit(1)
                                    Text(ByteFormat.format(item.size))
                                        .font(.caption2.monospacedDigit())
                                        .foregroundStyle(.secondary)
                                }
                                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                                .padding(8)
                                .background(Color.accentColor.opacity(0.18), in: RoundedRectangle(cornerRadius: 8))
                                .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.accentColor.opacity(0.45), lineWidth: 1))
                            }
                            .buttonStyle(.plain)
                            .frame(width: max(68, geo.size.width * ratio - 4))
                        }
                    }
                }
                .frame(height: 110)
            }

            // Directory Explorer Table
            Table(currentChildren) {
                TableColumn("Name") { node in
                    HStack(spacing: 6) {
                        Image(systemName: node.isDirectory ? "folder.fill" : "doc.fill")
                            .foregroundStyle(node.isDirectory ? .blue : .secondary)
                        Text(node.name)
                            .font(.body)
                        if node.isProtected {
                            Image(systemName: "lock.fill")
                                .font(.caption2)
                                .foregroundStyle(.orange)
                        }
                    }
                }
                TableColumn("Category", value: \.category)
                TableColumn("Permissions", value: \.permissions)
                TableColumn("Size") { node in
                    Text(ByteFormat.format(node.size))
                        .font(.body.monospacedDigit())
                }
                TableColumn("Actions") { node in
                    HStack(spacing: 8) {
                        if node.isDirectory {
                            Button("Open") {
                                viewModel.currentAnalyzerPath = node.path
                            }
                            .controlSize(.small)
                        }
                        Button("Finder") {
                            viewModel.revealInFinder(node.path)
                        }
                        .controlSize(.small)
                        if !node.isProtected {
                            Button("Trash", role: .destructive) {
                                viewModel.requestTrash(files: [node], actionLabel: "Disk Analyzer Removal")
                            }
                            .controlSize(.small)
                        }
                    }
                }
            }
        }
        .padding(24)
    }
}

struct LargeFilesView: View {
    @Bindable var viewModel: DiskPulseViewModel
    @State private var selectedCategory: String = "All"

    private var rankedFiles: [IndexedFileNode] {
        viewModel.files
            .filter { !$0.isDirectory && (selectedCategory == "All" || $0.category == selectedCategory) }
            .sorted { $0.size > $1.size }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack {
                Text("Largest Files Explorer")
                    .font(.title3.bold())
                Spacer()
                Picker("Category", selection: $selectedCategory) {
                    Text("All Categories").tag("All")
                    ForEach(StorageCategory.allCases) { cat in
                        Text(cat.rawValue).tag(cat.rawValue)
                    }
                }
                .frame(width: 220)
            }

            Table(rankedFiles) {
                TableColumn("File Name", value: \.name)
                TableColumn("Full Path") { file in
                    Text(file.path)
                        .font(.caption.monospaced())
                        .foregroundStyle(.secondary)
                }
                TableColumn("Category", value: \.category)
                TableColumn("Size") { file in
                    Text(ByteFormat.format(file.size))
                        .font(.body.monospacedDigit())
                }
                TableColumn("Action") { file in
                    HStack(spacing: 8) {
                        Button("Finder") { viewModel.revealInFinder(file.path) }
                            .controlSize(.small)
                        if !file.isProtected {
                            Button("Trash", role: .destructive) {
                                viewModel.requestTrash(files: [file], actionLabel: "Large Files Cleanup")
                            }
                            .controlSize(.small)
                        }
                    }
                }
            }
        }
        .padding(24)
    }
}
