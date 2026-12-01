import XCTest
@testable import VitalisCore

final class DailyRecoveryStoreTests: XCTestCase {
    private let dataset = DatasetID(kind: .liveHealthKit, id: UUID())
    private let hrvID = UUID(), sleepID = UUID()
    private var day: Date {
        var calendar = Calendar(identifier: .gregorian); calendar.timeZone = TimeZone(secondsFromGMT: 0)!
        return calendar.date(from: DateComponents(year: 2026, month: 12, day: 1))!
    }
    private func candidate(offset: Int = 0, hour: Double = 12, value: Double? = 95, hrv: Double = 50,
        rhr: Double = 55, sleepStartHour: Double = 0, sleepEndHour: Double = 8) -> CurrentRecovery {
        let base = day.addingTimeInterval(Double(offset) * 86400)
        let asOf = base.addingTimeInterval(hour * 3600)
        let h = LiveComponent(name: "hrv", value: 100, raw: hrv, inputIDs: [hrvID])
        let r = LiveComponent(name: "rhr", value: 100, raw: rhr)
        let d = LiveComponent(name: "duration", value: 90, raw: (sleepEndHour-sleepStartHour)*60, inputIDs: [sleepID])
        return CurrentRecovery(version: "test", asOf: asOf, windowStart: asOf.addingTimeInterval(-86400), timezone: "UTC",
            value: value, support: 0.8, shortBaseline: false, components: [h,r,d],
            sleepEndedAt: base.addingTimeInterval(sleepEndHour*3600), latestHRVAt: base.addingTimeInterval(6*3600),
            latestRHRAt: asOf, stepsToday: hour*100, stepsUpdatedAt: asOf, inputSnapshotID: "test-\(hour)",
            sleepStartedAt: base.addingTimeInterval(sleepStartHour*3600), nightHRVSampleCount: 4, nightCoverageParts: 3,
            daytimeHRV: hour, latestDaytimeHRVAt: asOf, sleepMayStillUpdate: false)
    }
    private func folder() throws -> URL {
        let url = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: url, withIntermediateDirectories: true)
        return url
    }
    func testMorningScoreSurvivesDaytimeUpdatesAndReopening() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let url = dir.appendingPathComponent("ledger.json")
        let store = try DailyRecoveryStore(file: url, dataset: dataset)
        let first = try await store.resolve(candidate())
        let next = try await store.resolve(candidate(hour: 18, value: 70, rhr: 65))
        XCTAssertEqual(next.fixed?.id, first.fixed?.id)
        XCTAssertEqual(next.fixed?.result.value, 95)
        XCTAssertFalse(next.nightDataChanged)
        let reopened = try DailyRecoveryStore(file: url, dataset: dataset)
        let restored = try await reopened.resolve(candidate(hour: 23, value: 80, rhr: 60))
        XCTAssertEqual(restored.fixed?.id, first.fixed?.id)
        XCTAssertEqual(restored.fixed?.fixedAt, first.fixed?.fixedAt)
    }
    func testNightCorrectionIsFlaggedUntilExplicitRecalculationAndHistoryRetained() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let url = dir.appendingPathComponent("ledger.json"), store = try DailyRecoveryStore(file: url, dataset: dataset)
        let first = try await store.resolve(candidate())
        let changed = candidate(hour: 13, value: 85, hrv: 40, sleepEndHour: 8.5)
        let observed = try await store.resolve(changed)
        XCTAssertTrue(observed.nightDataChanged); XCTAssertEqual(observed.fixed?.result.value, 95)
        let revised = try await store.resolve(changed, replacing: try XCTUnwrap(first.fixed?.id))
        XCTAssertEqual(revised.fixed?.result.value, 85); XCTAssertEqual(revised.fixed?.revision, 2)
        XCTAssertEqual(revised.fixed?.replaces, first.fixed?.id); XCTAssertFalse(revised.nightDataChanged)
        let json = try JSONSerialization.jsonObject(with: Data(contentsOf: url)) as! [String: Any]
        XCTAssertEqual((json["records"] as? [Any])?.count, 2)
        do { _ = try await store.resolve(changed, replacing: first.fixed!.id); XCTFail("Stale confirmation accepted") }
        catch { XCTAssertTrue(error is DailyRecoveryError) }
    }
    func testMissingResultNeverReplacesFixedScore() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let store = try DailyRecoveryStore(file: dir.appendingPathComponent("ledger.json"), dataset: dataset)
        let missing = try await store.resolve(candidate(value: nil))
        XCTAssertNil(missing.fixed)
        let first = try await store.resolve(candidate())
        do { _ = try await store.resolve(candidate(value: nil), replacing: first.fixed!.id); XCTFail("Missing result replaced score") }
        catch { XCTAssertTrue(error is DailyRecoveryError) }
        let saved = try await store.resolve(candidate(value: nil))
        XCTAssertEqual(saved.fixed?.result.value, 95)
    }
    func testNewMainSleepOnNextDayCreatesNewScore() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let store = try DailyRecoveryStore(file: dir.appendingPathComponent("ledger.json"), dataset: dataset)
        let first = try await store.resolve(candidate())
        let next = try await store.resolve(candidate(offset: 1, value: 80))
        XCTAssertNotEqual(first.fixed?.id, next.fixed?.id)
        XCTAssertEqual(next.fixed?.revision, 1); XCTAssertEqual(next.fixed?.result.value, 80)
        XCTAssertEqual(next.fixed?.day, day.addingTimeInterval(86400))
    }
    func testMidnightWithoutNewNightDoesNotRelabelOldScoreAsToday() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let store = try DailyRecoveryStore(file: dir.appendingPathComponent("ledger.json"), dataset: dataset)
        let first = try await store.resolve(candidate())
        let afterMidnight = try await store.resolve(candidate(hour: 25, value: 60))
        XCTAssertEqual(afterMidnight.fixed?.id, first.fixed?.id)
        XCTAssertEqual(afterMidnight.fixed?.day, day)
    }
    func testDaytimeNapDoesNotReplaceOrRequestRevisionOfMorningScore() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let store = try DailyRecoveryStore(file: dir.appendingPathComponent("ledger.json"), dataset: dataset)
        let first = try await store.resolve(candidate())
        let nap = try await store.resolve(candidate(hour: 16, value: 20, sleepStartHour: 14, sleepEndHour: 15))
        XCTAssertEqual(nap.fixed?.id, first.fixed?.id); XCTAssertFalse(nap.nightDataChanged)
    }
    func testDatasetMismatchAndCorruptLedgerCannotResetFreeze() async throws {
        let dir = try folder(); defer { try? FileManager.default.removeItem(at: dir) }
        let url = dir.appendingPathComponent("ledger.json"), store = try DailyRecoveryStore(file: url, dataset: dataset)
        _ = try await store.resolve(candidate())
        let other = try DailyRecoveryStore(file: url, dataset: DatasetID(kind: .liveHealthKit, id: UUID()))
        do { _ = try await other.resolve(candidate()); XCTFail("Wrong dataset accepted") } catch {}
        try Data("corrupt".utf8).write(to: url)
        do { _ = try await store.resolve(candidate()); XCTFail("Corrupt ledger silently reset") } catch {}
        XCTAssertEqual(try String(contentsOf: url, encoding: .utf8), "corrupt")
    }
}
