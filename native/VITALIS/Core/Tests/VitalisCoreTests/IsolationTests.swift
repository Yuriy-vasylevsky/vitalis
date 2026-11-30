import XCTest
@testable import VitalisCore

final class IsolationTests: XCTestCase {
    private let id = UUID(uuidString: "00000000-0000-0000-0000-000000000001")!
    private func dataset(_ kind: DatasetKind = .synthetic) -> DatasetID { DatasetID(kind: kind, id: id) }
    private func sample(_ dataset: DatasetID, value: String = "fictional", nativeID: UUID? = nil) -> HealthSample {
        HealthSample(dataset: dataset, nativeID: nativeID ?? id, metric: .steps,
            originalValue: value, unit: "count", start: Date(timeIntervalSince1970: 0),
            end: Date(timeIntervalSince1970: 1), sourceIdentifier: "fictional-test-source")
    }
    private func batch(_ dataset: DatasetID, samples: [HealthSample], deleted: Set<UUID> = [], anchor: UInt8 = 1) -> HealthChangeBatch {
        HealthChangeBatch(dataset: dataset, metric: .steps, samples: samples, deletedIDs: deleted, nextAnchor: Data([anchor]))
    }
    func testDatasetKindsCannotShareIdentity() {
        XCTAssertNotEqual(dataset(), dataset(.importedPersonal))
        XCTAssertNotEqual(dataset(.importedPersonal), dataset(.liveHealthKit))
    }
    func testRetryPreservesOneRecord() async throws {
        let repo = InMemorySyntheticRepository(), data = dataset()
        let change = batch(data, samples: [sample(data)])
        try await repo.apply(change); try await repo.apply(change)
        let saved = try await repo.samples(in: data, metric: .steps)
        XCTAssertEqual(saved.count, 1)
    }
    func testPersonalAndLiveWritesRejected() async {
        let repo = InMemorySyntheticRepository()
        for kind in [DatasetKind.importedPersonal, .liveHealthKit] {
            do { try await repo.apply(batch(dataset(kind), samples: [])); XCTFail("Personal writes must remain disabled") }
            catch { XCTAssertEqual(error as? LocalStorageError, .nonSyntheticWriteDisabled) }
        }
    }
    func testWrongNamespaceRollsBackWholeBatchAndAnchor() async throws {
        let repo = InMemorySyntheticRepository(), data = dataset()
        let other = DatasetID(kind: .synthetic, id: UUID())
        do { try await repo.apply(batch(data, samples: [sample(data), sample(other)])); XCTFail("Expected rejection") }
        catch { XCTAssertEqual(error as? LocalStorageError, .namespaceMismatch) }
        let rows = try await repo.samples(in: data, metric: .steps)
        let anchor = try await repo.anchor(in: data, metric: .steps)
        XCTAssertTrue(rows.isEmpty); XCTAssertNil(anchor)
    }
    func testConflictDoesNotAdvanceAnchorOrReplaceSample() async throws {
        let repo = InMemorySyntheticRepository(), data = dataset()
        try await repo.apply(batch(data, samples: [sample(data)], anchor: 1))
        do { try await repo.apply(batch(data, samples: [sample(data, value: "different")], anchor: 2)); XCTFail("Expected conflict") }
        catch { XCTAssertEqual(error as? LocalStorageError, .conflictingSample) }
        let anchor = try await repo.anchor(in: data, metric: .steps)
        let rows = try await repo.samples(in: data, metric: .steps)
        XCTAssertEqual(anchor, Data([1])); XCTAssertEqual(rows.first?.originalValue, "fictional")
    }
    func testDeletionIsIdempotentAndPreventsResurrection() async throws {
        let repo = InMemorySyntheticRepository(), data = dataset()
        try await repo.apply(batch(data, samples: [sample(data)]))
        try await repo.apply(batch(data, samples: [], deleted: [id], anchor: 2))
        try await repo.apply(batch(data, samples: [sample(data)], anchor: 3))
        let rows = try await repo.samples(in: data, metric: .steps)
        XCTAssertTrue(rows.isEmpty)
    }
    func testSeparateSyntheticDatasetsDoNotLeak() async throws {
        let repo = InMemorySyntheticRepository(), data = dataset()
        try await repo.apply(batch(data, samples: [sample(data)]))
        let other = DatasetID(kind: .synthetic, id: UUID())
        let rows = try await repo.samples(in: other, metric: .steps)
        let anchor = try await repo.anchor(in: other, metric: .steps)
        XCTAssertTrue(rows.isEmpty); XCTAssertNil(anchor)
    }
    func testDisabledProviderNeverReturnsFakeAuthorizationOrSamples() async {
        let service = DisabledHealthService()
        let capability = await service.capability()
        XCTAssertEqual(capability, .verificationRequired)
        do { _ = try await service.requestReadAccess(to: [.hrvSDNN]); XCTFail("Expected disabled provider") }
        catch { XCTAssertEqual(error as? HealthServiceError, .capabilityNotVerified) }
        do { _ = try await service.changes(in: dataset(.liveHealthKit), metric: .hrvSDNN, after: nil); XCTFail("Expected disabled provider") }
        catch { XCTAssertEqual(error as? HealthServiceError, .capabilityNotVerified) }
    }
}
