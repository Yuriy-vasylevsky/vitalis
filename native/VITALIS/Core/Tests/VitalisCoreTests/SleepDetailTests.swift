import XCTest
@testable import VitalisCore

final class SleepDetailTests: XCTestCase {
    let start = Date(timeIntervalSince1970: 1_796_083_200)
    let dataset = DatasetID(kind: .liveHealthKit, id: UUID())
    func row(_ value: Int, _ from: Double, _ to: Double) -> HealthSample {
        HealthSample(dataset: dataset, nativeID: UUID(), metric: .sleep, originalValue: String(value),
                     unit: "HKCategoryValueSleepAnalysis", start: start.addingTimeInterval(from * 60),
                     end: start.addingTimeInterval(to * 60), sourceIdentifier: "fixture")
    }
    func detail(_ rows: [HealthSample]) throws -> SleepDetail {
        try XCTUnwrap(SleepDetail.make(samples: rows, source: "fixture", asOf: start.addingTimeInterval(10 * 3600)))
    }
    func testOverlappingUnspecifiedSleepDoesNotDoubleCountStagesAndAwakeWins() throws {
        let result = try detail([row(1,0,120), row(3,0,60), row(4,60,90), row(5,90,120), row(2,45,50), row(3,0,60)])
        XCTAssertEqual(result.asleepSeconds,115 * 60)
        XCTAssertEqual(result.seconds(.core),55 * 60)
        XCTAssertEqual(result.seconds(.deep),30 * 60)
        XCTAssertEqual(result.seconds(.rem),30 * 60)
        XCTAssertEqual(result.seconds(.unspecified),0)
        XCTAssertEqual(result.awakeningCount,1)
    }
    func testGapsAndInBedAreNotInventedSleep() throws {
        let result = try detail([row(0,-60,180), row(3,0,60), row(5,90,120)])
        XCTAssertEqual(result.asleepSeconds,90 * 60)
        XCTAssertEqual(result.seconds(.unknown),30 * 60)
        XCTAssertEqual(result.start,start)
        XCTAssertEqual(result.end,start.addingTimeInterval(120 * 60))
        XCTAssertEqual(result.awakeningCount,0)
    }
    func testConflictingDetailedStagesAreExplicitAndCountOnlyOnce() throws {
        let result = try detail([row(3,0,60), row(4,30,90)])
        XCTAssertEqual(result.seconds(.conflict),30 * 60)
        XCTAssertEqual(result.asleepSeconds,90 * 60)
    }
    func testStaleAndFutureSleepAreUnavailable() {
        XCTAssertNil(SleepDetail.make(samples:[row(3,0,60)],source:"fixture",asOf:start.addingTimeInterval(40 * 3600)))
        XCTAssertNil(SleepDetail.make(samples:[row(3,0,60)],source:"fixture",asOf:start.addingTimeInterval(30 * 60)))
    }
    func testSleepVisibleWithoutRecoveryOrBaseline() throws {
        var calendar = Calendar(identifier:.gregorian); calendar.timeZone = TimeZone(secondsFromGMT:0)!
        let rows = [row(3,0,60),row(4,60,90)]
        let now = start.addingTimeInterval(10 * 3600)
        let recovery = LiveAnalytics.currentRecovery(samples:rows,steps:[],stepsAsOf:nil,calendar:calendar,asOf:now)
        XCTAssertNil(recovery.value)
        let result = try XCTUnwrap(SleepDetail.latest(samples:rows,recovery:recovery,calendar:calendar,asOf:now))
        XCTAssertEqual(result.asleepSeconds,90 * 60)
    }
}
