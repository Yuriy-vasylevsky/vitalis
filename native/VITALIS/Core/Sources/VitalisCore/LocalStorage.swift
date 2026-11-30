import Foundation

/// A future durable adapter must commit samples, deletion evidence and the anchor atomically.
/// This contract does not authorize live import or claim encrypted/persistent storage.
public protocol LocalHealthRepository: Sendable {
    func samples(in dataset: DatasetID, metric: HealthMetric) async throws -> [HealthSample]
    func anchor(in dataset: DatasetID, metric: HealthMetric) async throws -> Data?
    func apply(_ batch: HealthChangeBatch) async throws
}

public enum LocalStorageError: Error, Equatable {
    case nonSyntheticWriteDisabled, namespaceMismatch, conflictingSample, invalidSample
}

/// Volatile fictional test storage only; never accepts imported or live personal data.
public actor InMemorySyntheticRepository: LocalHealthRepository {
    private struct Key: Hashable { let dataset: DatasetID; let metric: HealthMetric }
    private var records: [Key: [UUID: HealthSample]] = [:]
    private var anchors: [Key: Data] = [:]
    private var tombstones: [Key: Set<UUID>] = [:]
    public init() {}

    public func samples(in dataset: DatasetID, metric: HealthMetric) throws -> [HealthSample] {
        guard dataset.kind == .synthetic else { throw LocalStorageError.nonSyntheticWriteDisabled }
        return (records[Key(dataset: dataset, metric: metric)] ?? [:]).values.sorted {
            $0.nativeID.uuidString < $1.nativeID.uuidString
        }
    }
    public func anchor(in dataset: DatasetID, metric: HealthMetric) throws -> Data? {
        guard dataset.kind == .synthetic else { throw LocalStorageError.nonSyntheticWriteDisabled }
        return anchors[Key(dataset: dataset, metric: metric)]
    }
    public func apply(_ batch: HealthChangeBatch) throws {
        guard batch.dataset.kind == .synthetic else { throw LocalStorageError.nonSyntheticWriteDisabled }
        let key = Key(dataset: batch.dataset, metric: batch.metric)
        var next = records[key] ?? [:]
        var deleted = tombstones[key] ?? []
        for sample in batch.samples {
            guard sample.dataset == batch.dataset, sample.metric == batch.metric else {
                throw LocalStorageError.namespaceMismatch
            }
            guard sample.start <= sample.end, !sample.sourceIdentifier.isEmpty else {
                throw LocalStorageError.invalidSample
            }
            if let existing = next[sample.nativeID], existing != sample {
                throw LocalStorageError.conflictingSample
            }
            if !deleted.contains(sample.nativeID) { next[sample.nativeID] = sample }
        }
        deleted.formUnion(batch.deletedIDs)
        for id in deleted { next.removeValue(forKey: id) }
        // No suspension between validation and publication: failure leaves every field unchanged.
        records[key] = next; tombstones[key] = deleted; anchors[key] = batch.nextAnchor
    }
}
