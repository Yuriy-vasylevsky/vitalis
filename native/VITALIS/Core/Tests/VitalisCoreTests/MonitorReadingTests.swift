import XCTest
@testable import VitalisCore

final class MonitorReadingTests: XCTestCase {
    func testPersonalRangeRequiresSevenPreviousDaysAndExcludesCurrentDay() throws {
        var calendar = Calendar(identifier: .gregorian); calendar.timeZone = TimeZone(secondsFromGMT: 0)!
        let previous = (1...7).map { row(.respiratoryRate,"17",unit:"count/min",age:Double($0)*86400) }
        let current = row(.respiratoryRate,"24",unit:"count/min",age:0)
        let result = try XCTUnwrap(MonitorReading.latest(samples:previous+[current],asOf:now,calendar:calendar).first)
        let range = try XCTUnwrap(result.range)
        XCTAssertEqual(range.days,7); XCTAssertEqual(range.lower,16.5); XCTAssertEqual(range.upper,17.5)
        XCTAssertEqual(range.status(for:result.value),"Вище звичного")
        let sparse = MonitorReading.latest(samples:Array(previous.dropLast())+[current],asOf:now,calendar:calendar)
        XCTAssertNil(sparse.first?.range)
        let foreign = (1...10).map { row(.respiratoryRate,"12",unit:"count/min",age:Double($0)*86400,source:"other-watch") }
        XCTAssertNil(MonitorReading.latest(samples:foreign+[current],asOf:now,calendar:calendar).first?.range)
    }
    func testMarkerStaysOnTrackAndBandBoundariesAreInclusive() throws {
        let band = MonitorRange(lower:16,upper:18,days:14)
        for value in [-100.0,16,17,18,1000] {
            let positions = try XCTUnwrap(band.position(of:value))
            XCTAssertGreaterThanOrEqual(positions.marker,0); XCTAssertLessThanOrEqual(positions.marker,1)
            XCTAssertLessThan(positions.normalStart,positions.normalEnd)
        }
        XCTAssertEqual(band.status(for:16),"У звичному діапазоні")
        XCTAssertEqual(band.status(for:18),"У звичному діапазоні")
        XCTAssertNil(MonitorRange(lower:18,upper:16,days:7).position(of:17))
    }
    private let now = Date(timeIntervalSince1970: 1_796_112_000)
    private let dataset = DatasetID(kind: .liveHealthKit, id: UUID())
    private func row(_ metric: HealthMetric, _ value: String, unit: String, age: Double = 60, source: String = "watch", dataset: DatasetID? = nil) -> HealthSample {
        HealthSample(dataset: dataset ?? self.dataset, nativeID: UUID(), metric: metric, originalValue: value, unit: unit,
            start: now.addingTimeInterval(-age), end: now.addingTimeInterval(-age), sourceIdentifier: source)
    }
    func testOxygenFractionIsConvertedToPercentExactlyOnce() throws {
        let result = try XCTUnwrap(MonitorReading.latest(samples: [row(.oxygenSaturation,"0.974",unit:"%")],asOf:now).first)
        XCTAssertEqual(result.value,97.4,accuracy:1e-10)
        XCTAssertEqual(result.unit,"%")
        let data = try JSONEncoder().encode(result)
        XCTAssertEqual(try JSONDecoder().decode(MonitorReading.self,from:data).value,result.value)
    }
    func testStaleFutureWrongUnitAndSyntheticAreNotMeasurements() {
        let rows = [row(.respiratoryRate,"17",unit:"count/min",age:37*3600),
                    row(.respiratoryRate,"17",unit:"count/min",age:-60),
                    row(.oxygenSaturation,"97",unit:"%"),
                    row(.oxygenSaturation,"0.97",unit:"count"),
                    row(.sleepingWristTemperature,"nan",unit:"degC"),
                    row(.respiratoryRate,"17",unit:"count/min",dataset:DatasetID(kind:.synthetic,id:UUID()))]
        XCTAssertTrue(MonitorReading.latest(samples:rows,asOf:now).isEmpty)
    }
    func testLatestSourceIsShownSeparatelyWithoutAveragingDevices() throws {
        let rows = [row(.respiratoryRate,"16",unit:"count/min",age:120,source:"watch-a"),
                    row(.respiratoryRate,"18",unit:"count/min",age:60,source:"watch-b")]
        let result = try XCTUnwrap(MonitorReading.latest(samples:rows,asOf:now).first)
        XCTAssertEqual(result.value,18); XCTAssertEqual(result.source,"watch-b")
        XCTAssertEqual(result.recordedAt,now.addingTimeInterval(-60))
    }
    func testWristTemperatureIsAbsoluteCelsiusWithoutInventedDeviation() throws {
        let result = try XCTUnwrap(MonitorReading.latest(samples:[row(.sleepingWristTemperature,"35.8",unit:"degC")],asOf:now).first)
        XCTAssertEqual(result.value,35.8); XCTAssertEqual(result.unit,"degC")
    }
}
