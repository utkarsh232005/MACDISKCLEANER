// swift-tools-version: 6.0
import PackageDescription

let package = Package(
    name: "DiskPulsePro",
    platforms: [
        .macOS(.v14)
    ],
    products: [
        .executable(name: "DiskPulsePro", targets: ["DiskPulsePro"])
    ],
    targets: [
        .executableTarget(
            name: "DiskPulsePro",
            path: "Sources/DiskPulsePro",
            linkerSettings: [
                .linkedLibrary("sqlite3")
            ]
        )
    ]
)
