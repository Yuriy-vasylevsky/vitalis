import XCTest
@testable import VitalisCore

final class FileRepositoryTests: XCTestCase {
    func testSummaryReflectsCommittedRecordsAndDeletion() async throws {
        let folder = directory(); defer { try? FileManager.default.removeItem(at: folder) }
        let repo = try FileHealthRepository(directory: folder), row = sample(repo.dataset)
        let empty = try await repo.summary(in: repo.dataset, metric: .steps)
        XCTAssertEqual(empty.count, 0); XCTAssertNil(empty.oldest); XCTAssertNil(empty.newest)
        try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [row], deletedIDs: [], nextAnchor: Data([1])))
        let saved = try await repo.summary(in: repo.dataset, metric: .steps)
        XCTAssertEqual(saved.count, 1); XCTAssertEqual(saved.oldest, row.start); XCTAssertEqual(saved.newest, row.start)
        try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [], deletedIDs: [row.nativeID], nextAnchor: Data([2])))
        let deleted = try await repo.summary(in: repo.dataset, metric: .steps)
        XCTAssertEqual(deleted.count, 0); XCTAssertNil(deleted.oldest); XCTAssertNil(deleted.newest)
    }
    private func directory() -> URL { FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString) }
    private func sample(_ dataset: DatasetID, id: UUID = UUID(), value: String = "12") -> HealthSample {
        HealthSample(dataset: dataset, nativeID: id, metric: .steps, originalValue: value, unit: "count",
            start: Date(timeIntervalSince1970: 1), end: Date(timeIntervalSince1970: 2), sourceIdentifier: "test")
    }
    func testReopenRetryDeletionAndNamespace() async throws {
        let folder = directory(); defer { try? FileManager.default.removeItem(at: folder) }
        let repo = try FileHealthRepository(directory: folder)
        let data = repo.dataset, row = sample(repo.dataset)
        let batch = HealthChangeBatch(dataset: data, metric: .steps, samples: [row], deletedIDs: [], nextAnchor: Data([1]))
        try await repo.apply(batch); try await repo.apply(batch)
        let reopened = try FileHealthRepository(directory: folder)
        XCTAssertEqual(reopened.dataset, data)
        let saved = try await reopened.samples(in: data, metric: .steps)
        XCTAssertEqual(saved, [row])
        let anchor = try await reopened.anchor(in: data, metric: .steps)
        XCTAssertEqual(anchor, Data([1]))
        try await reopened.apply(HealthChangeBatch(dataset: data, metric: .steps, samples: [], deletedIDs: [row.nativeID], nextAnchor: Data([2])))
        try await reopened.apply(batch)
        let afterDelete = try FileHealthRepository(directory: folder)
        let empty = try await afterDelete.samples(in: data, metric: .steps)
        XCTAssertTrue(empty.isEmpty)
        do {
            _ = try await afterDelete.samples(in: DatasetID(kind: .synthetic, id: data.id), metric: .steps)
            XCTFail("Wrong namespace accepted")
        } catch { XCTAssertEqual(error as? LocalStorageError, .namespaceMismatch) }
    }
    func testConflictDoesNotCommitRecordsOrAnchor() async throws {
        let folder = directory(); defer { try? FileManager.default.removeItem(at: folder) }
        let repo = try FileHealthRepository(directory: folder), row = UUID()
        let original = sample(repo.dataset, id: row)
        try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [original], deletedIDs: [], nextAnchor: Data([1])))
        do {
            try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps,
                samples: [sample(repo.dataset), sample(repo.dataset, id: row, value: "different")], deletedIDs: [], nextAnchor: Data([2])))
            XCTFail("Conflict accepted")
        } catch { XCTAssertEqual(error as? LocalStorageError, .conflictingSample) }
        let reopened = try FileHealthRepository(directory: folder)
        let rows = try await reopened.samples(in: repo.dataset, metric: .steps)
        let anchor = try await reopened.anchor(in: repo.dataset, metric: .steps)
        XCTAssertEqual(rows, [original]); XCTAssertEqual(anchor, Data([1]))
    }
    func testCorruptionIsNotSilentlyReset() async throws {
        let folder = directory(); defer { try? FileManager.default.removeItem(at: folder) }
        let repo = try FileHealthRepository(directory: folder)
        try Data("broken".utf8).write(to: folder.appendingPathComponent("steps.json"))
        do { _ = try await repo.anchor(in: repo.dataset, metric: .steps); XCTFail("Corruption hidden") } catch {}
    }
    func testFailedDiskWriteDoesNotPublishAnchor() async throws {
        let folder = directory(), displaced = directory()
        defer { try? FileManager.default.removeItem(at: folder); try? FileManager.default.removeItem(at: displaced) }
        let repo = try FileHealthRepository(directory: folder), row = sample(repo.dataset)
        try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [row], deletedIDs: [], nextAnchor: Data([1])))
        try FileManager.default.moveItem(at: folder, to: displaced)
        do {
            try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [], deletedIDs: [], nextAnchor: Data([2])))
            XCTFail("Write to missing directory succeeded")
        } catch {}
        try FileManager.default.moveItem(at: displaced, to: folder)
        let reopened = try FileHealthRepository(directory: folder)
        let anchor = try await reopened.anchor(in: repo.dataset, metric: .steps)
        let rows = try await reopened.samples(in: repo.dataset, metric: .steps)
        XCTAssertEqual(anchor, Data([1])); XCTAssertEqual(rows, [row])
    }
    func testInvalidBatchLeavesPreviousPageIntact() async throws {
        let folder = directory(); defer { try? FileManager.default.removeItem(at: folder) }
        let repo = try FileHealthRepository(directory: folder), row = sample(repo.dataset)
        try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [row], deletedIDs: [], nextAnchor: Data([1])))
        // An invalid batch fails before the atomic file replacement.
        let foreign = sample(DatasetID(kind: .liveHealthKit, id: UUID()))
        do {
            try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: .steps, samples: [foreign], deletedIDs: [row.nativeID], nextAnchor: Data([2])))
            XCTFail("Foreign row accepted")
        } catch { XCTAssertEqual(error as? LocalStorageError, .namespaceMismatch) }
        let rows = try await repo.samples(in: repo.dataset, metric: .steps)
        let anchor = try await repo.anchor(in: repo.dataset, metric: .steps)
        XCTAssertEqual(rows, [row]); XCTAssertEqual(anchor, Data([1]))
    }
}
