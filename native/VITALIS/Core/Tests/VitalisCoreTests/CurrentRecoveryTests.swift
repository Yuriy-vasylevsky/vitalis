import XCTest
@testable import VitalisCore

final class CurrentRecoveryTests: XCTestCase {
    func testMonitorBandsReuseNightAndComponentReferencesWithoutChangingScore() throws {
        let result = calculate(samples())
        XCTAssertEqual(try XCTUnwrap(result.value),100,accuracy:1e-9)
        let hrv = try XCTUnwrap(result.components.first { $0.name == "hrv" }?.monitorRange)
        XCTAssertEqual(hrv.lower,expm1(log1p(40)-0.05),accuracy:1e-9)
        XCTAssertEqual(hrv.upper,expm1(log1p(40)+0.05),accuracy:1e-9)
        let rhr = try XCTUnwrap(result.components.first { $0.name == "rhr" }?.monitorRange)
        XCTAssertEqual(rhr.lower,59); XCTAssertEqual(rhr.upper,61)
        let sleep = try XCTUnwrap(result.components.first { $0.name == "duration" }?.monitorRange)
        XCTAssertEqual(sleep.lower,465); XCTAssertEqual(sleep.upper,495)
    }
    func testReusedAggregationPreservesRecoveryExactly() throws {
        let rows = samples()
        let observations = LiveAnalytics.aggregate(samples: rows, steps: [], calendar: calendar, asOf: now, includeCurrentDay: true)
        let reused = LiveAnalytics.currentRecovery(samples: rows, steps: [], stepsAsOf: nil, calendar: calendar, asOf: now,
            aggregatedObservations: observations)
        let encoder = JSONEncoder(); encoder.outputFormatting = .sortedKeys
        XCTAssertEqual(try encoder.encode(calculate(rows)), try encoder.encode(reused))
        let originalSleep = try XCTUnwrap(SleepDetail.latest(samples: rows, recovery: reused, calendar: calendar, asOf: now))
        let reusedSleep = try XCTUnwrap(SleepDetail.latest(samples: rows, recovery: reused, calendar: calendar, asOf: now,
            aggregatedObservations: observations))
        XCTAssertEqual(originalSleep.start, reusedSleep.start)
        XCTAssertEqual(originalSleep.end, reusedSleep.end)
        XCTAssertEqual(originalSleep.asleepSeconds, reusedSleep.asleepSeconds)
    }
    private var calendar: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: "Europe/Kyiv")!; return c }
    private var today: Date { calendar.date(from: DateComponents(year: 2026, month: 12, day: 1))! }
    private var now: Date { today.addingTimeInterval(12 * 3600) }
    private let dataset = DatasetID(kind: .liveHealthKit, id: UUID())
    private func row(_ metric: HealthMetric, value: String, start: Date, end: Date, unit: String) -> HealthSample {
        HealthSample(dataset: dataset, nativeID: UUID(), metric: metric, originalValue: value, unit: unit,
            start: start, end: end, sourceIdentifier: "fixture")
    }
    private func samples(history: Int = 28, hrv: Double = 40) -> [HealthSample] {
        var rows: [HealthSample] = []
        for offset in Array(-(history + 1)...(-2)) + [0] {
            let date = calendar.date(byAdding: .day, value: offset, to: today)!
            let point = date.addingTimeInterval(8 * 3600)
            for hour in [2, 4, 6] {
                let instant = date.addingTimeInterval(Double(hour) * 3600)
                rows.append(row(.hrvSDNN, value: String(offset == 0 ? hrv : 40), start: instant, end: instant, unit: "ms"))
            }
            rows.append(row(.restingHeartRate, value: "60", start: point, end: point, unit: "count/min"))
            rows.append(row(.sleep, value: "1", start: date, end: point, unit: "HKCategoryValueSleepAnalysis"))
        }
        return rows
    }
    private func calculate(_ rows: [HealthSample], asOf: Date? = nil, steps: [DailyStepTotal] = [], stepsAsOf: Date? = nil) -> CurrentRecovery {
        LiveAnalytics.currentRecovery(samples: rows, steps: steps, stepsAsOf: stepsAsOf, calendar: calendar, asOf: asOf ?? now)
    }
    func testCurrentDayProducesRecoveryWithoutRegularityOrActivity() throws {
        let result = calculate(samples())
        XCTAssertEqual(try XCTUnwrap(result.value), 100, accuracy: 1e-9)
        XCTAssertFalse(result.shortBaseline)
        XCTAssertEqual(result.components.count, 3)
        // HRV references the wake date; the legacy RHR/duration window excludes the rolling day.
        XCTAssertEqual(result.components.first { $0.name == "hrv" }?.baselineCount, 27)
        XCTAssertTrue(result.components.filter { $0.name != "hrv" }.allSatisfy { $0.baselineCount == 28 })
        for part in result.components { XCTAssertTrue(Set(part.inputIDs).isDisjoint(with: part.referenceInputIDs)) }
    }
    func testSevenDayBaselineIsProvisionalButDoesNotBlock() throws {
        let result = calculate(samples(history: 7))
        XCTAssertEqual(try XCTUnwrap(result.value), 100, accuracy: 1e-9)
        XCTAssertTrue(result.shortBaseline)
        XCTAssertLessThan(result.support, 0.6)
    }
    func testSixDayBaselineCannotProduceRecovery() {
        let result = calculate(samples(history: 6))
        XCTAssertNil(result.value)
        XCTAssertTrue(result.components.allSatisfy { $0.reason != nil })
    }
    func testCoreWeightsAreNormalizedNotExpandedRecoveryWeights() throws {
        let result = calculate(samples(hrv: expm1(log1p(40) - 0.075)))
        XCTAssertEqual(try XCTUnwrap(result.value), 100 - 50 * 25 / 78, accuracy: 1e-9)
    }
    func testStaleCurrentMeasurementsDoNotBecomeTodayData() {
        let result = calculate(samples(), asOf: now.addingTimeInterval(3 * 86400))
        XCTAssertNil(result.value)
        XCTAssertNil(result.latestHRVAt); XCTAssertNil(result.latestRHRAt)
        XCTAssertNil(result.sleepEndedAt)
    }
    func testMissingCurrentRHRBlocksWithoutReplacingWithHistoricalMedian() {
        let rows = samples().filter { !($0.metric == .restingHeartRate && $0.start >= today) }
        let result = calculate(rows)
        XCTAssertNil(result.value)
        XCTAssertNil(result.components.first { $0.name == "rhr" }?.raw)
    }
    func testFutureSamplesExcludedAndRecentSleepRemainsVisible() throws {
        let rows = samples()
        let future = row(.hrvSDNN, value: "1", start: now.addingTimeInterval(3600), end: now.addingTimeInterval(3600), unit: "ms")
        XCTAssertEqual(calculate(rows).value, calculate(rows + [future]).value)
        let duringFinalization = calculate(rows, asOf: today.addingTimeInterval(8.5 * 3600))
        XCTAssertNotNil(duringFinalization.value)
        XCTAssertEqual(duringFinalization.components.first { $0.name == "duration" }?.raw, 480)
        XCTAssertNil(duringFinalization.components.first { $0.name == "duration" }?.reason)
        XCTAssertTrue(duringFinalization.sleepMayStillUpdate)
        XCTAssertFalse(calculate(rows).sleepMayStillUpdate)
    }
    func testTodayStepsNeverUsesYesterdaysTotal() {
        let yesterday = calendar.date(byAdding: .day, value: -1, to: today)!
        let totals = [DailyStepTotal(day: yesterday, value: 9000), DailyStepTotal(day: today, value: 123)]
        XCTAssertEqual(calculate(samples(), steps: totals, stepsAsOf: now).stepsToday, 123)
        XCTAssertNil(calculate(samples(), steps: totals, stepsAsOf: yesterday).stepsToday)
    }
    func testDaytimeHRVDoesNotChangeNightRecoveryOrReference() throws {
        let base = samples()
        let day = row(.hrvSDNN, value: "1", start: today.addingTimeInterval(11 * 3600), end: today.addingTimeInterval(11 * 3600), unit: "ms")
        let a = calculate(base), b = calculate(base + [day])
        XCTAssertEqual(a.value, b.value)
        XCTAssertEqual(b.components.first { $0.name == "hrv" }?.raw, 40)
        XCTAssertEqual(b.daytimeHRV, 1)
        XCTAssertEqual(a.components.first { $0.name == "hrv" }?.reference, b.components.first { $0.name == "hrv" }?.reference)
        XCTAssertEqual(b.nightHRVSampleCount, 3)
    }
    func testSparseNightDoesNotFallbackToDaytimeHRV() {
        var rows = samples().filter { !($0.metric == .hrvSDNN && $0.start >= today && $0.start != today.addingTimeInterval(2 * 3600)) }
        rows.append(row(.hrvSDNN, value: "50", start: today.addingTimeInterval(10 * 3600), end: today.addingTimeInterval(10 * 3600), unit: "ms"))
        let result = calculate(rows)
        XCTAssertNil(result.value)
        XCTAssertEqual(result.nightHRVSampleCount, 1)
        XCTAssertNotNil(result.components.first { $0.name == "hrv" }?.reason)
        XCTAssertEqual(result.daytimeHRV, 50)
    }
    func testClusteredNightSamplesDoNotCountAsFullNightCoverage() {
        var rows = samples().filter { !($0.metric == .hrvSDNN && $0.start >= today) }
        for minute in [0, 10, 20] {
            let instant = today.addingTimeInterval(3600 + Double(minute) * 60)
            rows.append(row(.hrvSDNN, value: "40", start: instant, end: instant, unit: "ms"))
        }
        let result = calculate(rows)
        XCTAssertEqual(result.nightCoverageParts, 1)
        XCTAssertNil(result.value)
    }
    func testHRVDuringAwakeGapDoesNotEnterNightMedian() {
        let rows = samples().filter { !($0.metric == .sleep && $0.start >= today) } + [
            row(.sleep, value: "3", start: today, end: today.addingTimeInterval(3 * 3600), unit: "HKCategoryValueSleepAnalysis"),
            row(.sleep, value: "2", start: today.addingTimeInterval(3 * 3600), end: today.addingTimeInterval(5 * 3600), unit: "HKCategoryValueSleepAnalysis"),
            row(.sleep, value: "3", start: today.addingTimeInterval(5 * 3600), end: today.addingTimeInterval(8 * 3600), unit: "HKCategoryValueSleepAnalysis")
        ]
        let result = calculate(rows)
        XCTAssertEqual(result.nightHRVSampleCount, 2)
        XCTAssertNil(result.value)
    }
    func testAwakeIntervalOverridesOverlappingUnspecifiedSleep() {
        let rows = samples() + [row(.sleep, value: "2", start: today.addingTimeInterval(3 * 3600),
            end: today.addingTimeInterval(5 * 3600), unit: "HKCategoryValueSleepAnalysis")]
        let result = calculate(rows)
        XCTAssertEqual(result.nightHRVSampleCount, 2)
        XCTAssertNil(result.value)
    }
    func testMorningSleepDurationVisibleBeforeNinetyMinutesAndDoesNotRequireRecovery() {
        let rows = samples().filter { !($0.metric == .hrvSDNN && $0.start >= today) }
        let result = calculate(rows, asOf: today.addingTimeInterval(8.9 * 3600))
        XCTAssertNil(result.value) // Missing overnight HRV still blocks Recovery, not the duration display.
        XCTAssertEqual(result.components.first { $0.name == "duration" }?.raw, 480)
        XCTAssertEqual(result.sleepEndedAt, today.addingTimeInterval(8 * 3600))
        XCTAssertTrue(result.sleepMayStillUpdate)
    }
}
