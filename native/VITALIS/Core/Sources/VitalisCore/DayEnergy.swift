import Foundation

public struct EnergyActivity: Codable, Sendable {
    public let current: Double?
    public let reference: [Double]
    public init(current: Double?, reference: [Double]) { self.current = current; self.reference = reference }
}
public struct EnergySnapshot: Codable, Sendable {
    public let version: String
    public let updatedAt: Date
    public let timezone: String
    public let wake: Date
    public let morning: Double
    public let activity: EnergyActivity
    public let naps: [SleepSegment]
    public init(updatedAt: Date, timezone: String, wake: Date, morning: Double, activity: EnergyActivity, naps: [SleepSegment]) {
        version = DayEnergy.version; self.updatedAt = updatedAt; self.timezone = timezone
        self.wake = wake; self.morning = morning; self.activity = activity; self.naps = naps
    }
}
public struct EnergyReport: Sendable {
    public let value: Double
    public let morning: Double
    public let awakeCost: Double
    public let activityCost: Double?
    public let sleepCredit: Double
    public let awakeHours: Double
    public let napMinutes: Double
    public let baselineDays: Int
}
/// Engineering preview, not a physiological battery measurement. Pure replay, no accumulating mutations.
public enum DayEnergy {
    public static let version = "vitalis-day-energy-preview-0.1.0"
    public static func evaluate(_ input: EnergySnapshot, at now: Date) -> EnergyReport? {
        guard input.version == version, input.morning.isFinite, (0...100).contains(input.morning),
              now >= input.updatedAt, input.updatedAt >= input.wake, now.timeIntervalSince(input.wake) <= 24 * 3600 else { return nil }
        // Merge intervals: duplicate records and overlapping stages never grant extra credit.
        let spans = input.naps.filter { $0.stage.isAsleep && $0.stage != .conflict && $0.end <= input.updatedAt }
            .map { (max(input.wake, $0.start), min(now, $0.end)) }.filter { $0.1 > $0.0 }.sorted { $0.0 < $1.0 }
        var merged: [(Date, Date)] = []
        for span in spans {
            if let last = merged.last, span.0 <= last.1 { merged[merged.count - 1].1 = max(last.1, span.1) }
            else { merged.append(span) }
        }
        let sleep = merged.reduce(0.0) { $0 + $1.1.timeIntervalSince($1.0) }
        let awake = max(0, now.timeIntervalSince(input.wake) - sleep) / 3600
        // Transparent provisional weights: 3 points/awake hour; up to 12 points for sleep (8/hour).
        let awakeCost = min(100, awake * 3), credit = min(12, sleep / 3600 * 8)
        let reference = input.activity.reference.filter { $0.isFinite && $0 >= 0 }.sorted()
        var activityCost: Double?
        if reference.count >= 7, let current = input.activity.current, current.isFinite, current >= 0 {
            let middle = reference.count / 2
            let median = reference.count % 2 == 0 ? (reference[middle - 1] + reference[middle]) / 2 : reference[middle]
            // Usual activity already represented by awake cost. Only extra activity adds cost, capped at 20.
            activityCost = min(20, max(0, current - median) / max(100, median) * 10)
        }
        return EnergyReport(value: min(100, max(0, input.morning - awakeCost - (activityCost ?? 0) + credit)),
            morning: input.morning, awakeCost: awakeCost, activityCost: activityCost, sleepCredit: credit,
            awakeHours: awake, napMinutes: sleep / 60, baselineDays: reference.count)
    }
    /// Keep a single physical sleep stream, partition at every boundary; awake and conflicts win.
    public static func daytimeSleep(samples: [HealthSample], recovery: CurrentRecovery, asOf: Date) -> [SleepSegment] {
        guard let wake = recovery.sleepEndedAt,
              let nightID = recovery.components.first(where: { $0.name == "duration" })?.inputIDs.first,
              let night = samples.first(where: { $0.nativeID == nightID }) else { return [] }
        let rows = samples.filter { $0.metric == .sleep && $0.unit == "HKCategoryValueSleepAnalysis"
            && $0.sourceIdentifier == night.sourceIdentifier && $0.deviceDescriptor == night.deviceDescriptor
            && $0.start >= wake && $0.end <= asOf && $0.end > $0.start }
        guard !rows.isEmpty else { return [] }
        return SleepDetail.make(samples: rows, source: night.sourceIdentifier, asOf: asOf)?.segments ?? []
    }
}
