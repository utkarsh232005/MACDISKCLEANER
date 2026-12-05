import SwiftUI
import UniformTypeIdentifiers

enum DiskPulsePalette {
    static let blushRose = Color(red: 0xF3 / 255.0, green: 0xD7 / 255.0, blue: 0xDE / 255.0)     // #F3D7DE
    static let dustyRose = Color(red: 0xD8 / 255.0, green: 0x8A / 255.0, blue: 0x9C / 255.0)     // #D88A9C
    static let mutedSage = Color(red: 0xAF / 255.0, green: 0xC3 / 255.0, blue: 0xB1 / 255.0)     // #AFC3B1
    static let warmAlabaster = Color(red: 0xF8 / 255.0, green: 0xF4 / 255.0, blue: 0xF2 / 255.0) // #F8F4F2
    static let deepCharcoal = Color(red: 0x2B / 255.0, green: 0x2B / 255.0, blue: 0x2F / 255.0)  // #2B2B2F
}

@main
struct DiskPulseProApp: App {
    @State private var viewModel = DiskPulseViewModel()

    var body: some Scene {
        WindowGroup("DiskPulse Pro") {
            MainContentView(viewModel: viewModel)
                .tint(DiskPulsePalette.dustyRose)
                .frame(minWidth: 1120, minHeight: 720)
        }
        .windowStyle(.titleBar)
        .windowToolbarStyle(.unified(showsTitle: true))
        .commands {
            CommandGroup(after: .newItem) {
                Button("Run Python + SQLite Root Scan (/)") {
                    viewModel.runHybridPythonRootScan()
                }
                .keyboardShortcut("r", modifiers: [.command, .shift])

                Button("Run Native Swift 6 Root Scan (/)") {
                    viewModel.runNativeSwiftRootScan()
                }
                .keyboardShortcut("s", modifiers: [.command, .shift])

                Divider()

                Button("Command Palette") {
                    viewModel.showCommandPalette.toggle()
                }
                .keyboardShortcut("k", modifiers: [.command])

                Button("Keyboard Shortcuts") {
                    viewModel.showShortcutsSheet.toggle()
                }
                .keyboardShortcut("/", modifiers: [.command])
            }
        }
    }
}

struct MainContentView: View {
    @Bindable var viewModel: DiskPulseViewModel
    @State private var isDropTargeted = false

    private let storageSections: [SidebarSection] = [.dashboard, .analyzer, .largeFiles, .duplicates, .smartCleanup]
    private let systemSections: [SidebarSection] = [.rootEngine, .historyTrash, .settings]

    var body: some View {
        NavigationSplitView {
            List(selection: $viewModel.selectedSection) {
                Section("Storage") {
                    ForEach(storageSections) { section in
                        Label(section.rawValue, systemImage: section.symbolName)
                            .tag(section)
                    }
                }
                Section("Engine & System") {
                    ForEach(systemSections) { section in
                        Label(section.rawValue, systemImage: section.symbolName)
                            .tag(section)
                    }
                }
            }
            .listStyle(.sidebar)
            .navigationSplitViewColumnWidth(min: 208, ideal: 232, max: 260)
            .safeAreaInset(edge: .bottom) {
                VStack(alignment: .leading, spacing: 6) {
                    Divider()
                    HStack {
                        Label("Macintosh HD", systemImage: "internaldrive")
                            .font(.caption.weight(.semibold))
                        Spacer()
                        Text(ByteFormat.format(viewModel.usedBytes))
                            .font(.caption.monospacedDigit())
                            .foregroundStyle(.secondary)
                    }
                    ProgressView(
                        value: Double(viewModel.usedBytes),
                        total: Double(max(1, viewModel.totalCapacityBytes))
                    )
                    .tint(.accentColor)
                    HStack {
                        Text("Free: \(ByteFormat.format(viewModel.availableBytes))")
                        Spacer()
                        Text("⌘K Search")
                    }
                    .font(.caption2.monospacedDigit())
                    .foregroundStyle(.secondary)
                }
                .padding(12)
                .background(.ultraThinMaterial)
            }
        } detail: {
            ZStack(alignment: .bottomTrailing) {
                VStack(spacing: 0) {
                    if viewModel.isScanning {
                        HStack(spacing: 12) {
                            ProgressView(value: viewModel.progressFraction)
                                .frame(width: 140)
                            Text(viewModel.statusMessage)
                                .font(.caption.monospaced())
                                .lineLimit(1)
                            Spacer()
                            Button(viewModel.isPaused ? "Resume" : "Pause") {
                                viewModel.togglePause()
                            }
                            .controlSize(.small)
                            Button("Cancel", role: .destructive) {
                                viewModel.cancelScan()
                            }
                            .controlSize(.small)
                        }
                        .padding(.horizontal, 16)
                        .padding(.vertical, 8)
                        .background(.bar)
                        Divider()
                    }

                    Group {
                        switch viewModel.selectedSection {
                        case .dashboard:
                            DashboardView(viewModel: viewModel)
                        case .rootEngine:
                            RootEngineView(viewModel: viewModel)
                        case .analyzer:
                            DiskAnalyzerView(viewModel: viewModel)
                        case .largeFiles:
                            LargeFilesView(viewModel: viewModel)
                        case .duplicates:
                            DuplicateFinderView(viewModel: viewModel)
                        case .smartCleanup:
                            SmartCleanupView(viewModel: viewModel)
                        case .historyTrash:
                            HistoryAndTrashView(viewModel: viewModel)
                        case .settings:
                            SettingsView(viewModel: viewModel)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }

                // Optimistic macOS Toast Notification
                if let toast = viewModel.toastMessage {
                    HStack(spacing: 8) {
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundStyle(.green)
                        Text(toast)
                            .font(.caption.weight(.medium))
                    }
                    .padding(.horizontal, 14)
                    .padding(.vertical, 9)
                    .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 10))
                    .overlay(RoundedRectangle(cornerRadius: 10).stroke(.separator, lineWidth: 0.5))
                    .shadow(color: .black.opacity(0.14), radius: 12, y: 4)
                    .padding(20)
                    .transition(.move(edge: .bottom).combined(with: .opacity))
                }
            }
            .animation(.easeOut(duration: 0.2), value: viewModel.toastMessage)
            .overlay {
                if isDropTargeted {
                    RoundedRectangle(cornerRadius: 10)
                        .stroke(Color.accentColor, style: StrokeStyle(lineWidth: 2, dash: [6]))
                        .background(Color.accentColor.opacity(0.06), in: RoundedRectangle(cornerRadius: 10))
                        .padding(12)
                }
            }
            .onDrop(of: [.fileURL], isTargeted: $isDropTargeted) { providers in
                guard let provider = providers.first else { return false }
                _ = provider.loadObject(ofClass: URL.self) { url, _ in
                    guard let droppedURL = url else { return }
                    Task { @MainActor in
                        viewModel.rootPath = droppedURL.path
                        viewModel.showToast("Scanning dropped folder: \(droppedURL.lastPathComponent)")
                        viewModel.runHybridPythonRootScan()
                    }
                }
                return true
            }
            .inspector(isPresented: Binding(
                get: { viewModel.inspectedFile != nil },
                set: { if !$0 { viewModel.inspectedFile = nil } }
            )) {
                if let file = viewModel.inspectedFile {
                    FileInspectorPanel(file: file, viewModel: viewModel)
                }
            }
            .searchable(text: $viewModel.globalSearchQuery, placement: .toolbar, prompt: "Filter files, paths, or categories (⌘K)")
            .toolbar {
                ToolbarItemGroup(placement: .primaryAction) {
                    Button {
                        viewModel.showCommandPalette = true
                    } label: {
                        Label("Command Palette", systemImage: "command")
                    }
                    .help("Open Command Palette (⌘K)")

                    Button {
                        viewModel.runNativeSwiftRootScan()
                    } label: {
                        Label("Swift 6 Scan", systemImage: "bolt.horizontal.fill")
                    }
                    .disabled(viewModel.isScanning)
                    .help("Run Native Swift 6 Scan (⌘⇧S)")

                    Button {
                        viewModel.runHybridPythonRootScan()
                    } label: {
                        Label("Python + SQLite Scan", systemImage: "cylinder.split.1x2.fill")
                    }
                    .buttonStyle(.borderedProminent)
                    .disabled(viewModel.isScanning)
                    .help("Run Python + SQLite Root Scan (⌘⇧R)")
                }
            }
            .sheet(isPresented: $viewModel.showCommandPalette) {
                CommandPaletteSheet(viewModel: viewModel)
            }
            .sheet(isPresented: $viewModel.showShortcutsSheet) {
                ShortcutsCheatSheet(viewModel: viewModel)
            }
            .sheet(
                isPresented: Binding(
                    get: { viewModel.pendingTrashConfirmation != nil },
                    set: { if !$0 { viewModel.pendingTrashConfirmation = nil } }
                )
            ) {
                TrashConfirmationSheet(viewModel: viewModel)
            }
        }
    }
}

// MARK: - Slide-Out Inspector Panel with Floating Action Bar

struct FileInspectorPanel: View {
    let file: IndexedFileNode
    @Bindable var viewModel: DiskPulseViewModel

    var body: some View {
        ZStack(alignment: .bottom) {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    HStack(spacing: 10) {
                        Image(systemName: file.isDirectory ? "folder.fill" : "doc.fill")
                            .font(.title2)
                            .foregroundStyle(file.isDirectory ? Color.accentColor : .secondary)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(file.name)
                                .font(.headline)
                                .lineLimit(2)
                            Text("\(file.category) · \(ByteFormat.format(file.size))")
                                .font(.caption.monospacedDigit())
                                .foregroundStyle(.secondary)
                        }
                    }

                    Divider()

                    LabeledContent("Path") {
                        Text(file.path)
                            .font(.caption.monospaced())
                            .multilineTextAlignment(.trailing)
                    }
                    LabeledContent("Permissions", value: file.permissions)
                    LabeledContent("Owner", value: file.owner)
                    LabeledContent("Modified", value: file.modifiedAt)
                    if let sha = file.sha256 {
                        LabeledContent("SHA-256") {
                            Text(String(sha.prefix(20)) + "…")
                                .font(.caption.monospaced())
                        }
                    }
                    if file.isProtected {
                        Label("SIP Protected System Path", systemImage: "lock.shield.fill")
                            .font(.caption.weight(.medium))
                            .foregroundStyle(.orange)
                    }
                }
                .padding(16)
                .padding(.bottom, 64)
            }

            // Floating Action Bar (macOS Design Skill Pattern)
            HStack(spacing: 8) {
                Button {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(file.path, forType: .string)
                    viewModel.showToast("Path copied to clipboard")
                } label: {
                    Image(systemName: "doc.on.clipboard")
                }
                .help("Copy Path")

                Button {
                    viewModel.revealInFinder(file.path)
                } label: {
                    Image(systemName: "folder")
                }
                .help("Reveal in Finder")

                if !file.isProtected {
                    Button(role: .destructive) {
                        viewModel.requestTrash(files: [file], actionLabel: "Inspector Removal")
                    } label: {
                        Image(systemName: "trash")
                    }
                    .help("Move to macOS Trash")
                }
            }
            .buttonStyle(.borderless)
            .padding(.horizontal, 14)
            .padding(.vertical, 8)
            .background(.ultraThinMaterial, in: Capsule())
            .overlay(Capsule().stroke(.separator, lineWidth: 0.5))
            .shadow(color: .black.opacity(0.14), radius: 10, y: 3)
            .padding(.bottom, 14)
        }
        .inspectorColumnWidth(min: 260, ideal: 290, max: 340)
    }
}

// MARK: - Command Palette (⌘K) & Keyboard Shortcuts Sheet (⌘/)

struct CommandPaletteSheet: View {
    @Bindable var viewModel: DiskPulseViewModel
    @State private var query = ""

    var body: some View {
        VStack(spacing: 0) {
            HStack(spacing: 8) {
                Image(systemName: "magnifyingglass")
                    .foregroundStyle(.secondary)
                TextField("Jump to section, run scan, or filter indexed files...", text: $query)
                    .textFieldStyle(.plain)
                    .font(.title3)
                Text("ESC")
                    .font(.caption2.monospaced())
                    .padding(.horizontal, 6)
                    .padding(.vertical, 2)
                    .background(.quaternary, in: RoundedRectangle(cornerRadius: 4))
            }
            .padding(16)

            Divider()

            List {
                Section("Quick Actions") {
                    Button("Run Python + SQLite Root Scan (/)  ⌘⇧R") {
                        viewModel.showCommandPalette = false
                        viewModel.runHybridPythonRootScan()
                    }
                    Button("Run Native Swift 6 Scan (/)  ⌘⇧S") {
                        viewModel.showCommandPalette = false
                        viewModel.runNativeSwiftRootScan()
                    }
                }
                Section("Navigation") {
                    ForEach(SidebarSection.allCases.filter { query.isEmpty || $0.rawValue.localizedCaseInsensitiveContains(query) }) { sec in
                        Button {
                            viewModel.selectedSection = sec
                            viewModel.showCommandPalette = false
                        } label: {
                            Label(sec.rawValue, systemImage: sec.symbolName)
                        }
                    }
                }
            }
            .listStyle(.inset)
            .frame(height: 280)
        }
        .frame(width: 520)
        .background(.regularMaterial)
    }
}

struct ShortcutsCheatSheet: View {
    @Bindable var viewModel: DiskPulseViewModel

    private let rows: [(String, String)] = [
        ("⌘K", "Open Command Palette"),
        ("⌘⇧R", "Run Python 3.11 + SQLite Root Scan (/)"),
        ("⌘⇧S", "Run Native Swift 6 Concurrency Scan (/)"),
        ("⌘/", "Show Keyboard Shortcuts"),
        ("Esc", "Dismiss active sheet or inspector")
    ]

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            Text("Keyboard Shortcuts")
                .font(.headline)
            ForEach(rows, id: \.0) { shortcut, label in
                HStack {
                    Text(label).font(.body)
                    Spacer()
                    Text(shortcut)
                        .font(.caption.monospaced().weight(.medium))
                        .padding(.horizontal, 8)
                        .padding(.vertical, 3)
                        .background(.quaternary, in: RoundedRectangle(cornerRadius: 4))
                }
            }
            HStack {
                Spacer()
                Button("Done") { viewModel.showShortcutsSheet = false }
                    .keyboardShortcut(.cancelAction)
            }
        }
        .padding(20)
        .frame(width: 420)
    }
}
