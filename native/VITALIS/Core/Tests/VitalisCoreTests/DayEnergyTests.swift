import XCTest
@testable import VitalisCore

final class DayEnergyTests: XCTestCase {
    let wake = Date(timeIntervalSince1970: 1_800_000_000)
    func input(hours: Double = 8, morning: Double = 80, current: Double? = 600, reference: [Double] = Array(repeating: 300, count: 7), naps: [SleepSegment] = []) -> EnergySnapshot {
        EnergySnapshot(updatedAt: wake.addingTimeInterval(hours * 3600), timezone: "UTC", wake: wake,
            morning: morning, activity: EnergyActivity(current: current, reference: reference), naps: naps)
    }
    func testMorningAndExtraActivity() throws {
        let morning = input(hours: 0, current: 0)
        XCTAssertEqual(try XCTUnwrap(DayEnergy.evaluate(morning, at: wake)).value, 80)
        let day = input()
        let report = try XCTUnwrap(DayEnergy.evaluate(day, at: day.updatedAt))
        XCTAssertEqual(report.value, 46)
        XCTAssertEqual(report.awakeCost, 24)
        XCTAssertEqual(report.activityCost, 10)
    }
    func testMissingActivityRemainsExplicitRatherThanMeasuredZero() throws {
        let day = input(current: nil)
        let report = try XCTUnwrap(DayEnergy.evaluate(day, at: day.updatedAt))
        XCTAssertNil(report.activityCost)
        XCTAssertEqual(report.value, 56)
        let sparse = input(reference: Array(repeating: 300, count: 6))
        XCTAssertNil(DayEnergy.evaluate(sparse, at: sparse.updatedAt)?.activityCost)
    }
    func testNapsDeduplicateReplayAndExcludeFutureAndConflict() throws {
        let nap = SleepSegment(start: wake.addingTimeInterval(3600), end: wake.addingTimeInterval(7200), stage: .core)
        let future = SleepSegment(start: wake.addingTimeInterval(30_000), end: wake.addingTimeInterval(32_000), stage: .core)
        let conflict = SleepSegment(start: wake.addingTimeInterval(8000), end: wake.addingTimeInterval(9000), stage: .conflict)
        let day = input(current: 300, naps: [nap, nap, future, conflict])
        let a = try XCTUnwrap(DayEnergy.evaluate(day, at: day.updatedAt))
        let restored = try JSONDecoder().decode(EnergySnapshot.self, from: JSONEncoder().encode(day))
        XCTAssertEqual(DayEnergy.evaluate(restored, at: day.updatedAt)?.value, a.value)
        XCTAssertEqual(a.napMinutes, 60)
        XCTAssertEqual(a.sleepCredit, 8)
        XCTAssertEqual(a.value, 67)
    }
    func testFreshWakeRequiredAndClamps() throws {
        let day = input(morning: 5, current: 10_000)
        XCTAssertEqual(DayEnergy.evaluate(day, at: day.updatedAt)?.value, 0)
        XCTAssertNil(DayEnergy.evaluate(day, at: wake.addingTimeInterval(-1)))
        XCTAssertNil(DayEnergy.evaluate(day, at: wake.addingTimeInterval(25 * 3600)))
        let high = input(morning: .nan)
        XCTAssertNil(DayEnergy.evaluate(high, at: high.updatedAt))
    }
    func testDaytimeSleepUsesNightSourceAndAwakeOverridesDuplicates() throws {
        let dataset = DatasetID(kind: .liveHealthKit, id: UUID())
        func sample(_ value: Int, _ start: Double, _ end: Double, source: String = "watch") -> HealthSample {
            HealthSample(dataset: dataset, nativeID: UUID(), metric: .sleep, originalValue: String(value),
                unit: "HKCategoryValueSleepAnalysis", start: wake.addingTimeInterval(start), end: wake.addingTimeInterval(end), sourceIdentifier: source)
        }
        let night = sample(3, -8 * 3600, 0)
        let now = wake.addingTimeInterval(8 * 3600)
        let recovery = CurrentRecovery(version: "fixture", asOf: now, windowStart: night.start, timezone: "UTC", value: 80,
            support: 1, shortBaseline: false, components: [LiveComponent(name: "duration", inputIDs: [night.nativeID])],
            sleepEndedAt: wake, latestHRVAt: nil, latestRHRAt: nil, stepsToday: nil, stepsUpdatedAt: nil,
            inputSnapshotID: "fixture", sleepStartedAt: night.start, nightHRVSampleCount: 0, nightCoverageParts: 0,
            daytimeHRV: nil, latestDaytimeHRVAt: nil, sleepMayStillUpdate: false)
        let nap = sample(3, 3600, 7200)
        let rows = [night, nap, nap, sample(2, 4500, 5400), sample(4, 6000, 6600),
                    sample(3, 8000, 12_000, source: "other-device"), sample(3, 30_000, 32_000)]
        let naps = DayEnergy.daytimeSleep(samples: rows, recovery: recovery, asOf: now)
        let snapshot = input(current: 300, naps: naps)
        let report = try XCTUnwrap(DayEnergy.evaluate(snapshot, at: now))
        // 60 minutes minus 15 awake minus 10 conflicting stage minutes.
        XCTAssertEqual(report.napMinutes, 35)
    }

}
