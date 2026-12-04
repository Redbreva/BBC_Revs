// swift-tools-version:5.10
import PackageDescription

let package = Package(
    name: "Revs",
    platforms: [.macOS(.v14)],
    targets: [
        .target(name: "RevsCore", resources: [.copy("Resources")]),
        .executableTarget(name: "RevsApp", dependencies: ["RevsCore"]),
        .testTarget(name: "RevsCoreTests", dependencies: ["RevsCore"]),
    ]
)
