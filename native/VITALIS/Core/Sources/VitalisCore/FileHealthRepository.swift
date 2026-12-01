import Foundation

/// One app-owned live dataset. Each metric file atomically commits records, tombstones and anchor.
/// Use one repository instance per directory; concurrent independent writers are unsupported.
public actor FileHealthRepository: LocalHealthRepository {
    public nonisolated let dataset: DatasetID
    private let directory: URL
    private struct State: Codable {
        var version = 1
        var dataset: DatasetID
        var metric: HealthMetric
        var records: [UUID: HealthSample] = [:]
        var deleted: Set<UUID> = []
        var anchor: Data?
    }
    public init(directory: URL) throws {
        self.directory = directory
        try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
        var location = directory
        var values = URLResourceValues(); values.isExcludedFromBackup = true
        try location.setResourceValues(values)
        let identityFile = directory.appendingPathComponent("dataset.json")
        if FileManager.default.fileExists(atPath: identityFile.path) {
            dataset = try JSONDecoder().decode(DatasetID.self, from: Data(contentsOf: identityFile))
            guard dataset.kind == .liveHealthKit else { throw LocalStorageError.namespaceMismatch }
        } else {
            dataset = DatasetID(kind: .liveHealthKit, id: UUID())
            try Self.write(JSONEncoder().encode(dataset), to: identityFile)
        }
    }
    private static func write(_ data: Data, to file: URL) throws {
        #if os(iOS)
        try data.write(to: file, options: [.atomic, .completeFileProtection])
        #else
        try data.write(to: file, options: .atomic)
        #endif
    }
    private func file(_ metric: HealthMetric) -> URL { directory.appendingPathComponent(metric.rawValue + ".json") }
    private func load(_ id: DatasetID, _ metric: HealthMetric) throws -> State {
        guard id == dataset else { throw LocalStorageError.namespaceMismatch }
        let url = file(metric)
        guard FileManager.default.fileExists(atPath: url.path) else { return State(dataset: dataset, metric: metric) }
        let state = try JSONDecoder().decode(State.self, from: Data(contentsOf: url))
        guard state.version == 1, state.dataset == id, state.metric == metric else { throw LocalStorageError.namespaceMismatch }
        return state
    }
    public func samples(in dataset: DatasetID, metric: HealthMetric) throws -> [HealthSample] {
        try load(dataset, metric).records.values.sorted { $0.start > $1.start }
    }
    /// Counts and bounds without allocating and sorting the complete sample array.
    public func summary(in dataset: DatasetID, metric: HealthMetric) throws -> (count: Int, oldest: Date?, newest: Date?) {
        let records = try load(dataset, metric).records
        var oldest: Date?, newest: Date?
        for row in records.values {
            oldest = min(oldest ?? row.start, row.start)
            newest = max(newest ?? row.start, row.start)
        }
        return (records.count, oldest, newest)
    }
    public func anchor(in dataset: DatasetID, metric: HealthMetric) throws -> Data? {
        try load(dataset, metric).anchor
    }
    public func apply(_ batch: HealthChangeBatch) throws {
        var next = try load(batch.dataset, batch.metric)
        for sample in batch.samples {
            guard sample.dataset == dataset, sample.metric == batch.metric else { throw LocalStorageError.namespaceMismatch }
            guard sample.start <= sample.end, !sample.sourceIdentifier.isEmpty else { throw LocalStorageError.invalidSample }
            if let old = next.records[sample.nativeID], old != sample { throw LocalStorageError.conflictingSample }
            if !next.deleted.contains(sample.nativeID) { next.records[sample.nativeID] = sample }
        }
        next.deleted.formUnion(batch.deletedIDs)
        for id in batch.deletedIDs { next.records.removeValue(forKey: id) }
        next.anchor = batch.nextAnchor
        try Self.write(JSONEncoder().encode(next), to: file(batch.metric))
    }
}
