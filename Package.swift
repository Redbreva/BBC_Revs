// swift-tools-version:5.10
import PackageDescription

let package = Package(
    name: "Revs",
    platforms: [.macOS(.v14)],
    dependencies: [
        .package(url: "https://github.com/Redbreva/BBCGameKit.git", from: "1.3.0"),
    ],
    targets: [
        .target(name: "RevsCore", resources: [.copy("Resources")]),
        .executableTarget(
            name: "RevsApp",
            dependencies: [
                "RevsCore",
                .product(name: "BBCAppShell", package: "BBCGameKit"),
                .product(name: "BBCController", package: "BBCGameKit"),
                .product(name: "BBCFrame", package: "BBCGameKit"),
                .product(name: "BBCIconMask", package: "BBCGameKit"),
            ]
        ),
        .testTarget(name: "RevsCoreTests", dependencies: ["RevsCore"]),
    ]
)
