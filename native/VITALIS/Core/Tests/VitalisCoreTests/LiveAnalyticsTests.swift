import XCTest
@testable import VitalisCore

final class LiveAnalyticsTests: XCTestCase {
    private var calendar: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: "Europe/Kyiv")!; return c }
    private var target: Date { calendar.date(from: DateComponents(year: 2026, month: 11, day: 30))! }
    private func day(_ offset: Int) -> Date { calendar.date(byAdding: .day, value: offset, to: target)! }
    private func observations(quality: Double = 1) -> [LiveObservation] {
        (-70...0).flatMap { offset in
            LiveFeature.allCases.map { feature in
                let value: Double
                switch feature { case .hrv: value = 40; case .rhr: value = 60; case .duration: value = 480; case .regularity: value = 180; case .activity: value = 8000 }
                return LiveObservation(feature: feature, day: day(offset), value: value, source: "fixture", quality: quality,
                    inputIDs: [UUID()])
            }
        }
    }
    private func evaluate(_ rows: [LiveObservation], asOf: Date? = nil) -> LiveDayAnalysis {
        LiveAnalytics.evaluate(observations: rows, day: target, calendar: calendar, asOf: asOf ?? day(1))
    }
    func testNominalWeightsAndConstantReferenceMatchApprovedMath() throws {
        let result = evaluate(observations())
        XCTAssertEqual(try XCTUnwrap(result.vital), 100, accuracy: 1e-9)
        XCTAssertEqual(try XCTUnwrap(result.recovery), 100, accuracy: 1e-9)
        XCTAssertEqual(result.vitalSupport, 0.8, accuracy: 1e-9)
        XCTAssertEqual(result.components.first { $0.name == "hrv" }?.baselineCount, 28)
        for part in result.components { XCTAssertTrue(Set(part.inputIDs).isDisjoint(with: part.referenceInputIDs)) }
        XCTAssertEqual(result.scope, "retrospective_preview_unapproved_baselines")
    }
    func testLogHRVFloorAndCompositeContributions() throws {
        var rows = observations().filter { !($0.day == target && $0.feature == .hrv) }
        // log1p(value) is 1.5 floor scales below log1p(40): component=50.
        rows.append(LiveObservation(feature: .hrv, day: target, value: expm1(log1p(40) - 0.075), source: "fixture"))
        let result = evaluate(rows)
        XCTAssertEqual(try XCTUnwrap(result.components.first { $0.name == "hrv" }?.value), 50, accuracy: 1e-9)
        XCTAssertEqual(try XCTUnwrap(result.vital), 90, accuracy: 1e-9)
        XCTAssertEqual(try XCTUnwrap(result.recovery), 87.5, accuracy: 1e-9)
    }
    func testMissingMandatoryComponentNeverRenormalizesVital() {
        let rows = observations().filter { !($0.feature == .hrv && $0.day == target) }
        let result = evaluate(rows)
        XCTAssertNil(result.vital); XCTAssertNil(result.recovery)
        XCTAssertNotNil(result.components.first { $0.name == "hrv" }?.reason)
    }
    func testRecoveryCoreOnlyWithoutThreeLagDates() throws {
        let rows = observations().filter { !($0.feature == .activity && $0.day == day(-2)) }
        let result = evaluate(rows)
        XCTAssertEqual(try XCTUnwrap(result.recovery), 100, accuracy: 1e-9)
        XCTAssertEqual(result.recoverySupport, 0.72, accuracy: 1e-9)
        XCTAssertNil(result.components.first { $0.name == "load" }?.value)
    }
    func testSparseBaselineAndImmatureBaselineStayUnavailable() {
        let sparse = observations().filter { !($0.feature == .rhr && $0.day < target && $0.day >= day(-8)) }
        XCTAssertNil(evaluate(sparse).vital)
        let immature = observations().filter { $0.day >= day(-24) }
        XCTAssertNil(evaluate(immature).vital)
        XCTAssertEqual(evaluate(immature).components.first { $0.name == "rhr" }?.baselineCount, 24)
    }
    func testIncompleteDayDoesNotProduceScores() {
        let result = evaluate(observations(), asOf: target.addingTimeInterval(12 * 3600))
        XCTAssertNil(result.vital); XCTAssertNil(result.recovery)
        XCTAssertTrue(result.components.allSatisfy { $0.reason == "День ще не завершено" })
    }
    func testLowSupportBlocksScoreAndCircularClockIsNotLinear() {
        let result = evaluate(observations(quality: 0.5))
        XCTAssertNil(result.vital); XCTAssertNil(result.recovery)
        XCTAssertEqual(LiveAnalytics.circularDistance(1435, 5), 10)
        XCTAssertEqual(LiveAnalytics.median([1, 2, 4, 9]), 3)
    }
    func testHistoricalSourceSelectionHasNoCurrentDayFallback() {
        var rows = observations().filter { !($0.feature == .hrv && $0.day == target) }
        rows.append(LiveObservation(feature: .hrv, day: target, value: 40, source: "new-current-source"))
        let part = evaluate(rows).components.first { $0.name == "hrv" }!
        XCTAssertEqual(part.source, "fixture"); XCTAssertNil(part.value)
    }
    func testFutureObservationsCannotChangeEarlierPreview() throws {
        let rows = observations()
        let extra = LiveFeature.allCases.map { LiveObservation(feature: $0, day: day(1), value: 999, source: "fixture") }
        let before = evaluate(rows), after = evaluate(rows + extra)
        XCTAssertEqual(before.vital, after.vital)
        XCTAssertEqual(before.recovery, after.recovery)
        XCTAssertEqual(before.components.map(\.baselineCount), after.components.map(\.baselineCount))
    }
    private func sample(metric: HealthMetric, value: String, unit: String, start: Date, end: Date, id: UUID = UUID()) -> HealthSample {
        HealthSample(dataset: DatasetID(kind: .liveHealthKit, id: UUID()), nativeID: id, metric: metric,
            originalValue: value, unit: unit, start: start, end: end, sourceIdentifier: "fixture-source")
    }
    func testSleepStagesUnionAndWakeDate() throws {
        let start = target.addingTimeInterval(-3 * 3600)
        let rows = [
            sample(metric: .sleep, value: "0", unit: "HKCategoryValueSleepAnalysis", start: start, end: target.addingTimeInterval(6 * 3600)),
            sample(metric: .sleep, value: "1", unit: "HKCategoryValueSleepAnalysis", start: start, end: target.addingTimeInterval(5 * 3600)),
            sample(metric: .sleep, value: "3", unit: "HKCategoryValueSleepAnalysis", start: target, end: target.addingTimeInterval(4 * 3600))
        ]
        let daily = LiveAnalytics.aggregate(samples: rows, steps: [], calendar: calendar, asOf: day(1))
        let duration = try XCTUnwrap(daily.first { $0.feature == .duration })
        XCTAssertEqual(duration.day, target); XCTAssertEqual(duration.value, 480)
        XCTAssertEqual(duration.quality, 0.75)
    }
    func testDuplicateScalarSliceIsQuarantinedAndRawStepsNotSummed() {
        let instant = target.addingTimeInterval(3600)
        let rows = [
            sample(metric: .hrvSDNN, value: "40", unit: "ms", start: instant, end: instant),
            sample(metric: .hrvSDNN, value: "40", unit: "ms", start: instant, end: instant),
            sample(metric: .steps, value: "999", unit: "count", start: target, end: day(1))
        ]
        let daily = LiveAnalytics.aggregate(samples: rows, steps: [DailyStepTotal(day: target, value: 123)], calendar: calendar, asOf: day(1))
        XCTAssertNil(daily.first { $0.feature == .hrv })
        XCTAssertEqual(daily.first { $0.feature == .activity }?.value, 123)
    }
    func testMissingStepTotalIsUnknownNotZero() {
        let daily = LiveAnalytics.aggregate(samples: [], steps: [DailyStepTotal(day: target, value: nil)], calendar: calendar, asOf: day(1))
        XCTAssertTrue(daily.isEmpty)
    }
    func testLocalCalendarBoundariesIncludeDSTDay() {
        let date = calendar.date(from: DateComponents(year: 2026, month: 10, day: 25))!
        let next = calendar.date(byAdding: .day, value: 1, to: date)!
        XCTAssertEqual(next.timeIntervalSince(date), 25 * 3600)
        let daily = LiveAnalytics.aggregate(samples: [], steps: [DailyStepTotal(day: date, value: 42)], calendar: calendar, asOf: next)
        XCTAssertEqual(daily.first?.day, date)
    }
}
