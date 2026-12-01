import XCTest
@testable import VitalisCore

final class DayStressTests: XCTestCase {
    var calendar: Calendar { var c = Calendar(identifier:.gregorian); c.timeZone = TimeZone(secondsFromGMT:0)!; return c }
    var now: Date { calendar.date(from:DateComponents(year:2026,month:12,day:1,hour:14))! }
    func rows(days:Int = 21, currentHRV:Double = 40, currentHR:Double = 60, sedentary:Bool = true) -> [StressInput] {
        var rows: [StressInput] = []
        for day in 0...days {
            let date = now.addingTimeInterval(-Double(day)*86400 - 60)
            rows.append(StressInput(kind:.hrv,start:date,end:date,value:day == 0 ? currentHRV : 40,source:"watch"))
            rows.append(StressInput(kind:.pulse,start:date,end:date,value:day == 0 ? currentHR : 60,source:"watch",sedentary:day == 0 ? sedentary : true))
        }
        return rows
    }
    func report(_ rows:[StressInput]) -> StressReport { DayStress.evaluate(rows,asOf:now,calendar:calendar) }
    func testPersonalMedianAndHighDeviation() throws {
        let normal = try XCTUnwrap(report(rows()).current(at:now))
        XCTAssertEqual(try XCTUnwrap(normal.score),50,accuracy:1e-9)
        XCTAssertEqual(normal.baselineDays,21)
        let high = try XCTUnwrap(report(rows(currentHRV:10,currentHR:85)).current(at:now))
        XCTAssertEqual(try XCTUnwrap(high.score),100,accuracy:1e-9)
        XCTAssertEqual(report(rows()).points.count,1)
    }
    func testSparseUnknownMotionAndMismatchedSourcesDoNotScore() {
        XCTAssertNil(report(rows(days:6)).current(at:now))
        XCTAssertNil(report(rows(sedentary:false)).current(at:now))
        let noPulse = rows().filter { $0.kind != .pulse }
        XCTAssertNil(report(noPulse).current(at:now))
        let other = StressInput(kind:.pulse,start:now.addingTimeInterval(-60),end:now.addingTimeInterval(-60),value:60,source:"other-watch",sedentary:true)
        XCTAssertNil(report(noPulse+[other]).current(at:now))
    }
    func testMindfulSleepAndWorkoutExclusions() {
        for kind in [StressInput.Kind.mindful,.sleep,.workout] {
            let block = StressInput(kind:kind,start:now.addingTimeInterval(-120),end:now)
            let result = report(rows(currentHRV:10,currentHR:85)+[block])
            XCTAssertNil(result.current(at:now)); XCTAssertNotNil(result.latest?.reason)
        }
    }
    func testFutureAndCurrentDayNeverEnterReferenceAndStaleIsNotCurrent() throws {
        var data = rows()
        let future = StressInput(kind:.hrv,start:now.addingTimeInterval(100),end:now.addingTimeInterval(100),value:1,source:"watch")
        data.append(future)
        let r = report(data)
        XCTAssertEqual(r.latest?.baselineDays,21)
        XCTAssertEqual(r.latest?.score,50)
        XCTAssertNil(r.current(at:now.addingTimeInterval(31*60)))
        XCTAssertNil(r.current(at:now.addingTimeInterval(-120)))
    }
    func testLastDisplaySurvivesExcludedNewMeasurementButNeverBecomesCurrent() throws {
        var values = rows().filter { $0.start < calendar.startOfDay(for: now) }
        let old = now.addingTimeInterval(-40 * 60), recent = now.addingTimeInterval(-30)
        values += [StressInput(kind: .hrv, start: old, end: old, value: 10, source: "watch"),
                   StressInput(kind: .pulse, start: old, end: old, value: 85, source: "watch", sedentary: true),
                   StressInput(kind: .hrv, start: recent, end: recent, value: 40, source: "watch"),
                   StressInput(kind: .mindful, start: recent, end: recent)]
        let r = report(values)
        XCTAssertNil(r.current(at: now))
        XCTAssertEqual(r.latest?.reason, "Сеанс усвідомленості / дихання")
        XCTAssertEqual(r.lastAvailable(at: now, calendar: calendar)?.measuredAt, old)
        XCTAssertEqual(r.lastAvailable(at: now, calendar: calendar)?.score, 100)
        XCTAssertNil(r.lastAvailable(at: old.addingTimeInterval(-1), calendar: calendar))
        XCTAssertNil(r.lastAvailable(at: now.addingTimeInterval(86400), calendar: calendar))
        let restored = try JSONDecoder().decode(StressReport.self, from: JSONEncoder().encode(r))
        XCTAssertEqual(restored.lastAvailable(at: now, calendar: calendar)?.id, r.lastAvailable(at: now, calendar: calendar)?.id)
    }
    func testStaleDisplayedHighNeverTriggersNotification() async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".json")
        defer { try? FileManager.default.removeItem(at: file) }
        let r = report(rows(currentHRV: 10, currentHR: 85)), later = now.addingTimeInterval(31 * 60)
        XCTAssertNotNil(r.lastAvailable(at: later, calendar: calendar))
        let ledger = StressEventStore(file: file)
        _ = try await ledger.record(r, now: later)
        let candidate = try await ledger.notificationCandidate(for: r, now: later)
        XCTAssertNil(candidate)
    }
    func testDurableHighEventsDeduplicateAcrossReopen() async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString+".json")
        defer { try? FileManager.default.removeItem(at:file) }
        let high = report(rows(currentHRV:10,currentHR:85)), store = StressEventStore(file:file)
        let first = try await store.record(high,now:now)
        let repeated = try await store.record(high,now:now)
        XCTAssertEqual(first.count,1); XCTAssertEqual(repeated.count,1)
        let event = try await store.notificationCandidate(for:high,now:now)
        XCTAssertNotNil(event)
        try await store.markNotified(try XCTUnwrap(event).id,at:now)
        let reopened = StressEventStore(file:file)
        let retry = try await reopened.notificationCandidate(for:high,now:now)
        XCTAssertNil(retry)
        let stale = try await reopened.notificationCandidate(for:high,now:now.addingTimeInterval(3600))
        XCTAssertNil(stale)
    }
    func testNewHighMeasurementsNotifyWithoutHourlyLimitAndAcknowledgementIsStable() async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString+".json")
        defer { try? FileManager.default.removeItem(at:file) }
        let store = StressEventStore(file:file)
        let initial = report(rows(currentHRV:10,currentHR:85))
        _ = try await store.record(initial,now:now)
        let candidate = try await store.notificationCandidate(for:initial,now:now)
        let event = try XCTUnwrap(candidate)
        try await store.markNotified(event.id,at:now)
        func high(_ offset: Double) -> StressReport {
            let at = now.addingTimeInterval(offset)
            let values = rows().filter { $0.start < calendar.startOfDay(for:now) } + [
                StressInput(kind:.hrv,start:at,end:at,value:10,source:"watch"),
                StressInput(kind:.pulse,start:at,end:at,value:85,source:"watch",sedentary:true)]
            return DayStress.evaluate(values,asOf:at,calendar:calendar)
        }
        let second = high(600)
        _ = try await store.record(second,now:now.addingTimeInterval(600))
        let nextCandidate = try await store.notificationCandidate(for:second,now:now.addingTimeInterval(600))
        XCTAssertNotNil(nextCandidate)
        try await store.markNotified(event.id,at:now.addingTimeInterval(3500))
        let later = high(3660)
        _ = try await store.record(later,now:now.addingTimeInterval(3660))
        let allowed = try await store.notificationCandidate(for:later,now:now.addingTimeInterval(3660))
        XCTAssertNotNil(allowed)
    }
}

extension DayStressTests {
    func preliminaryRows(hrvAge: Double = 7200, currentHR: Double = 85, source: String = "watch", sedentary: Bool = true) -> [StressInput] {
        let recent = now, old = recent.addingTimeInterval(-hrvAge)
        return rows().filter { $0.start < calendar.startOfDay(for: now) } + [
            StressInput(kind: .hrv, start: old, end: old, value: 40, source: "watch"),
            StressInput(kind: .pulse, start: recent, end: recent, value: currentHR, source: source, sedentary: sedentary)]
    }
    func testPulseLedEstimateDecaysHRVAndUsesIndependentPriorBaselines() throws {
        let data = preliminaryRows(), r = report(data), last = try XCTUnwrap(r.current(at: now))
        XCTAssertEqual(last.estimateKind, .preliminary)
        XCTAssertEqual(last.baselineDays, 21)
        XCTAssertEqual(last.hrvBaselineDays, 21)
        XCTAssertEqual(last.pulseBaselineDays, 21)
        let weight = 0.65 * exp(-1.0)
        XCTAssertEqual(try XCTUnwrap(last.hrvWeight), weight, accuracy: 1e-9)
        XCTAssertEqual(try XCTUnwrap(last.score), 50 + 60 * (1 - weight), accuracy: 1e-9)
        XCTAssertEqual(last.hrvMeasuredAt, now.addingTimeInterval(-7200))
        XCTAssertEqual(last.pulseMeasuredAt, now)
        XCTAssertEqual(last.pulseInputIDs, [data.last!.id])
        XCTAssertEqual(last.hrvInputID, data[data.count - 2].id)
        XCTAssertEqual(report(rows()).current(at: now)?.estimateKind, .full)
        let roundtrip = try JSONDecoder().decode(StressReport.self, from: JSONEncoder().encode(r))
        XCTAssertEqual(roundtrip.latest?.hrvWeight, last.hrvWeight)
    }
    func testPulseLedModeRejectsUnknownMotionOtherDeviceOldOrFutureHRVAndContexts() {
        XCTAssertNil(report(preliminaryRows(source: "other-watch")).current(at: now))
        XCTAssertNil(report(preliminaryRows(sedentary: false)).current(at: now))
        XCTAssertNil(report(preliminaryRows(hrvAge: 7 * 3600)).current(at: now))
        XCTAssertNil(report(preliminaryRows(hrvAge: -600)).current(at: now))
        let recent = now
        for kind in [StressInput.Kind.sleep, .workout, .mindful] {
            let block = StressInput(kind: kind, start: recent.addingTimeInterval(-10), end: recent)
            XCTAssertNil(report(preliminaryRows() + [block]).current(at: now))
        }
        let between = StressInput(kind: .sleep, start: now.addingTimeInterval(-4000), end: now.addingTimeInterval(-3000))
        XCTAssertNil(report(preliminaryRows() + [between]).current(at: now))
    }
    func testOlderHRVHasLessWeightAndSameDayValuesDoNotChangeReference() throws {
        let near = try XCTUnwrap(report(preliminaryRows(hrvAge: 1800)).current(at: now))
        let far = try XCTUnwrap(report(preliminaryRows(hrvAge: 7200)).current(at: now))
        XCTAssertGreaterThan(try XCTUnwrap(near.hrvWeight), try XCTUnwrap(far.hrvWeight))
        let extra = StressInput(kind: .pulse, start: now.addingTimeInterval(-100), end: now.addingTimeInterval(-100), value: 200, source: "watch", sedentary: true)
        XCTAssertEqual(report(preliminaryRows() + [extra]).current(at: now)?.score, far.score)
        XCTAssertNil(report(preliminaryRows().filter { $0.start > now.addingTimeInterval(-7 * 86400) }).current(at: now))
    }
    func testPreliminaryHighAlertsAndMultipleFreshHighsDrainWithoutDuplicates() async throws {
        let file = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".json")
        defer { try? FileManager.default.removeItem(at: file) }
        let ledger = StressEventStore(file: file)
        let second = StressInput(kind: .pulse, start: now.addingTimeInterval(-120), end: now.addingTimeInterval(-120), value: 85, source: "watch", sedentary: true)
        let r = report(preliminaryRows() + [second])
        _ = try await ledger.record(r, now: now)
        let firstCandidate = try await ledger.notificationCandidate(for: r, now: now)
        let first = try XCTUnwrap(firstCandidate)
        XCTAssertEqual(first.point.estimateKind, .preliminary)
        XCTAssertEqual(first.algorithmVersion, DayStress.version)
        try await ledger.markNotified(first.id, at: now)
        let next = try await ledger.notificationCandidate(for: r, now: now)
        let other = try XCTUnwrap(next)
        XCTAssertNotEqual(other.id, first.id)
        try await ledger.markNotified(other.id, at: now)
        let none = try await ledger.notificationCandidate(for: r, now: now)
        XCTAssertNil(none)
        let reopened = StressEventStore(file: file)
        _ = try await reopened.record(r, now: now)
        let retry = try await reopened.notificationCandidate(for: r, now: now)
        XCTAssertNil(retry)
    }
}
