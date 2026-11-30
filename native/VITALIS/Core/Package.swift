// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "VitalisCore",
    platforms: [.macOS(.v13), .iOS(.v17)],
    products: [.library(name: "VitalisCore", targets: ["VitalisCore"])],
    targets: [
        .target(name: "VitalisCore"),
        .testTarget(name: "VitalisCoreTests", dependencies: ["VitalisCore"])
    ]
)
