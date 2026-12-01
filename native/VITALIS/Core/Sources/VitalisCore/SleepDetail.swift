import Foundation

public enum SleepStage: String, CaseIterable, Codable, Sendable {
    case awake, rem, core, deep, unspecified, conflict, unknown
    public var title: String {
        switch self {
        case .awake: return "Пробудження"
        case .rem: return "REM"
        case .core: return "Базовий"
        case .deep: return "Глибокий"
        case .unspecified: return "Сон без стадії"
        case .conflict: return "Суперечливі стадії"
        case .unknown: return "Немає запису"
        }
    }
    public var isAsleep: Bool { [.rem, .core, .deep, .unspecified, .conflict].contains(self) }
}
public struct SleepSegment: Codable, Sendable {
    public let start: Date
    public var end: Date
    public let stage: SleepStage
}
public struct SleepDetail: Codable, Sendable {
    public let start: Date
    public let end: Date
    public let source: String
    public let updatedAt: Date
    public let segments: [SleepSegment]
    public func seconds(_ stage: SleepStage) -> Double {
        segments.filter { $0.stage == stage }.reduce(0) { $0 + $1.end.timeIntervalSince($1.start) }
    }
    public var asleepSeconds: Double { segments.filter { $0.stage.isAsleep }.reduce(0) { $0 + $1.end.timeIntervalSince($1.start) } }
    public var awakeningCount: Int { segments.filter { $0.stage == .awake }.count }

    /// Display the same source/episode as Recovery. If baseline is unavailable, show the latest primary episode independently.
    public static func latest(samples: [HealthSample], recovery: CurrentRecovery, calendar: Calendar, asOf: Date,
                              aggregatedObservations: [LiveObservation]? = nil) -> SleepDetail? {
        let observations = (aggregatedObservations ?? LiveAnalytics.aggregate(samples: samples, steps: [], calendar: calendar, asOf: asOf, includeCurrentDay: true))
            .filter { $0.feature == .duration }
        let selectedIDs = Set(recovery.components.first { $0.name == "duration" }?.inputIDs ?? [])
        let observation = observations.first { !selectedIDs.isEmpty && Set($0.inputIDs) == selectedIDs }
            ?? observations.sorted { a, b in
                if a.day != b.day { return a.day > b.day }
                if a.value != b.value { return a.value > b.value }
                return a.source < b.source
            }.first
        guard let observation else { return nil }
        let ids = Set(observation.inputIDs)
        return make(samples: samples.filter { ids.contains($0.nativeID) }, source: observation.source, asOf: asOf)
    }
    public static func make(samples: [HealthSample], source: String, asOf: Date) -> SleepDetail? {
        let rows = samples.filter { $0.metric == .sleep && $0.unit == "HKCategoryValueSleepAnalysis" && $0.end <= asOf && $0.end > $0.start }
        let asleep = rows.filter { [1,3,4,5].contains(Int($0.originalValue) ?? -1) }
        guard let start = asleep.map(\.start).min(), let end = asleep.map(\.end).max(), end > start,
              asOf.timeIntervalSince(end) <= 36 * 3600 else { return nil }
        let boundaries = Set(rows.flatMap { [max(start, min(end, $0.start)), max(start, min(end, $0.end))] }).sorted()
        var segments: [SleepSegment] = []
        for (left, right) in zip(boundaries, boundaries.dropFirst()) where right > left {
            let values = Set(rows.filter { $0.start < right && $0.end > left }.compactMap { Int($0.originalValue) })
            let detailed = values.intersection([3,4,5])
            let stage: SleepStage
            if values.contains(2) { stage = .awake }
            else if detailed.count > 1 { stage = .conflict }
            else if detailed.contains(3) { stage = .core }
            else if detailed.contains(4) { stage = .deep }
            else if detailed.contains(5) { stage = .rem }
            else if values.contains(1) { stage = .unspecified }
            else { stage = .unknown }
            if segments.last?.stage == stage { segments[segments.count - 1].end = right }
            else { segments.append(SleepSegment(start: left, end: right, stage: stage)) }
        }
        return SleepDetail(start: start, end: end, source: source, updatedAt: asOf, segments: segments)
    }
}
