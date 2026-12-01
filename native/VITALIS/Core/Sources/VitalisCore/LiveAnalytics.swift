import Foundation

public enum LiveFeature: String, Codable, CaseIterable, Sendable {
    case hrv, rhr, duration, regularity, activity
    public var title: String {
        switch self { case .hrv: return "HRV"; case .rhr: return "Пульс спокою"
        case .duration: return "Тривалість сну"; case .regularity: return "Регулярність сну"; case .activity: return "Кроки" }
    }
    var floor: Double { switch self { case .hrv: return 0.05; case .rhr: return 1; case .duration, .regularity: return 15; case .activity: return 500 } }
}
public struct DailyStepTotal: Codable, Sendable {
    public let day: Date
    public let value: Double?
    public init(day: Date, value: Double?) { self.day = day; self.value = value }
}
public struct LiveObservation: Codable, Sendable {
    public let feature: LiveFeature
    public let day: Date
    public let value: Double
    public let source: String
    public let quality: Double
    public let inputIDs: [UUID]
    public init(feature: LiveFeature, day: Date, value: Double, source: String, quality: Double = 1, inputIDs: [UUID] = []) {
        self.feature = feature; self.day = day; self.value = value; self.source = source; self.quality = quality; self.inputIDs = inputIDs
    }
}
public struct LiveComponent: Codable, Sendable {
    public let name: String
    public var value: Double?
    public var support: Double = 0
    public var reason: String?
    public var raw: Double?
    public var reference: Double?
    public var z: Double?
    public var baselineCount = 0
    public var baselineStart: Date?
    public var baselineEnd: Date?
    public var source: String?
    public var inputIDs: [UUID] = []
    public var referenceInputIDs: [UUID] = []
    public var monitorRange: MonitorRange?
    public var available: Bool { value != nil && reason == nil && support >= 0.6 - 1e-12 }
}
public struct LiveDayAnalysis: Codable, Sendable {
    public let day: Date
    public let vital: Double?
    public let recovery: Double?
    public let vitalSupport: Double
    public let recoverySupport: Double
    public let components: [LiveComponent]
    public let daily: [LiveObservation]
    public let version: String
    public let timezone: String
    public let calculatedAt: Date
    public let scope: String
    public let inputSnapshotID: String
}

/// Retrospective preview only. Does not create or activate a BaselineBook approval.
/// Native HealthKit aggregation differs from the synthetic Python input contract.
public enum LiveAnalytics {
    public static let version = "vitalis-ios-retrospective-preview-0.1.0"
    public static let vitalWeights = ["hrv": 0.20, "rhr": 0.20, "duration": 0.28, "regularity": 0.12, "activity": 0.20]
    public static let recoveryWeights = ["hrv": 0.25, "rhr": 0.25, "duration": 0.28, "regularity": 0.12, "load": 0.10]
    public static func median(_ values: [Double]) -> Double {
        let x = values.sorted(); guard !x.isEmpty else { return .nan }
        return x.count % 2 == 1 ? x[x.count / 2] : (x[x.count / 2 - 1] + x[x.count / 2]) / 2
    }
    public static func circularDistance(_ a: Double, _ b: Double) -> Double {
        let d = abs(a - b).truncatingRemainder(dividingBy: 1440); return min(d, 1440 - d)
    }
    private static func transformed(_ feature: LiveFeature, _ x: Double) -> Double { feature == .hrv ? log1p(x) : x }
    private static func score(_ z: Double) -> Double { 100 - 100 * min(3, max(0, z)) / 3 }
    private static func shifted(_ day: Date, _ days: Int, _ calendar: Calendar) -> Date { calendar.date(byAdding: .day, value: days, to: day)! }
    private static func source(_ sample: HealthSample, calendar: Calendar, banded: Bool) -> String {
        // Exclude software versions so normal OS upgrades do not invent new physical sources.
        var identity = sample.sourceIdentifier
        if let raw = sample.deviceDescriptor, let data = raw.data(using: .utf8),
           let fields = try? JSONDecoder().decode([String: String].self, from: data) {
            identity += "|" + (fields["localIdentifier"] ?? fields["model"] ?? "unknown-device")
        } else { identity += "|unknown-device" }
        if banded { identity += "|band:\(calendar.component(.hour, from: sample.start) / 6)" }
        return identity
    }
    public static func aggregate(samples: [HealthSample], steps: [DailyStepTotal], calendar: Calendar, asOf: Date,
                                 includeCurrentDay: Bool = false) -> [LiveObservation] {
        let today = calendar.startOfDay(for: asOf)
        let valid = samples.filter { $0.dataset.kind == .liveHealthKit && $0.start <= $0.end && $0.end <= asOf && !$0.sourceIdentifier.isEmpty }
        struct Group: Hashable { let feature: LiveFeature; let day: Date; let source: String }
        var groups: [Group: [HealthSample]] = [:]
        for sample in valid where sample.metric == .hrvSDNN || sample.metric == .restingHeartRate {
            let feature: LiveFeature = sample.metric == .hrvSDNN ? .hrv : .rhr
            let day = calendar.startOfDay(for: sample.start)
            guard day < today || (includeCurrentDay && day == today) else { continue }
            let key = Group(feature: feature, day: day, source: source(sample, calendar: calendar, banded: true))
            groups[key, default: []].append(sample)
        }
        var output: [LiveObservation] = []
        for (key, group) in groups {
            let unit = key.feature == .hrv ? "ms" : "count/min"
            let values = group.compactMap { row -> Double? in
                guard row.unit == unit, let value = Double(row.originalValue), value.isFinite, value > 0 else { return nil }
                return value
            }
            // Invalid or exact duplicate observations quarantine the daily source slice.
            let signatures = group.map { "\($0.start.timeIntervalSince1970)|\($0.end.timeIntervalSince1970)|\($0.originalValue)|\($0.unit)" }
            guard values.count == group.count, Set(signatures).count == signatures.count else { continue }
            output.append(LiveObservation(feature: key.feature, day: key.day, value: median(values), source: key.source,
                inputIDs: group.map(\.nativeID).sorted { $0.uuidString < $1.uuidString }))
        }
        let sleep = valid.filter { $0.metric == .sleep && $0.unit == "HKCategoryValueSleepAnalysis" }
        let sleepSources = Dictionary(grouping: sleep) { source($0, calendar: calendar, banded: false) }
        for (stream, rows) in sleepSources {
            // Split recording episodes on gaps > 90 minutes. Keep source streams separate.
            let ordered = rows.sorted { $0.start < $1.start }
            var episodes: [[HealthSample]] = []
            var episode: [HealthSample] = []; var end = Date.distantPast
            for row in ordered {
                if !episode.isEmpty && row.start.timeIntervalSince(end) > 90 * 60 { episodes.append(episode); episode = [] }
                episode.append(row); end = max(end, row.end)
            }
            if !episode.isEmpty { episodes.append(episode) }
            var candidates: [Date: [(Double, Double, Double, [UUID])]] = [:]
            for episode in episodes {
                let asleep = episode.filter { [1, 3, 4, 5].contains(Int($0.originalValue) ?? -1) }
                guard let first = asleep.map(\.start).min(), let last = asleep.map(\.end).max(), last > first else { continue }
                let day = calendar.startOfDay(for: last)
                guard day < today || (includeCurrentDay && day == today) else { continue }
                // Union asleep intervals; in-bed and overlapping stage records never add twice.
                let ranges = asleep.sorted { $0.start < $1.start }
                var duration = 0.0, left = first, right = first
                for row in ranges {
                    if row.start > right { duration += right.timeIntervalSince(left); left = row.start; right = row.end }
                    else { right = max(right, row.end) }
                }
                duration += right.timeIntervalSince(left)
                guard duration > 0, duration <= 24 * 3600 else { continue }
                let midpoint = first.addingTimeInterval(last.timeIntervalSince(first) / 2)
                let clock = calendar.dateComponents([.hour, .minute, .second], from: midpoint)
                let timing = Double(clock.hour! * 60 + clock.minute!) + Double(clock.second!) / 60
                let quality = episode.contains { Int($0.originalValue) == 2 } ? 1.0 : 0.75
                candidates[day, default: []].append((duration / 60, timing, quality, episode.map(\.nativeID)))
            }
            for (day, options) in candidates {
                // Primary recorded sleep episode, without merging naps into a fabricated night.
                let main = options.sorted { $0.0 == $1.0 ? $0.1 < $1.1 : $0.0 > $1.0 }.first!
                let ids = main.3.sorted { $0.uuidString < $1.uuidString }
                output.append(LiveObservation(feature: .duration, day: day, value: main.0, source: stream, quality: main.2, inputIDs: ids))
                output.append(LiveObservation(feature: .regularity, day: day, value: main.1, source: stream, inputIDs: ids))
            }
        }
        // HealthKit cumulative statistics supply daily totals; never sum phone + watch raw samples.
        for total in steps where total.day < today {
            guard let value = total.value, value.isFinite, value >= 0 else { continue }
            output.append(LiveObservation(feature: .activity, day: calendar.startOfDay(for: total.day), value: value,
                source: "HealthKit:cumulativeSum:merged"))
        }
        return output.sorted { ($0.day, $0.feature.rawValue, $0.source) < ($1.day, $1.feature.rawValue, $1.source) }
    }
    private struct Reference {
        let center: Double; let scale: Double; let raw: Double; let theta: Double?
        let quality: Double; let coverage: Double; let count: Int; let start: Date; let end: Date; let ids: [UUID]
    }
    private static func reference(_ rows: [LiveObservation], feature: LiveFeature, end: Date, calendar: Calendar) -> (Reference?, Int) {
        let start = shifted(end, -28, calendar)
        let selected = rows.filter { $0.day >= start && $0.day < end && $0.value.isFinite && $0.quality > 0 }
        let count = selected.count
        guard count >= 21, Set(selected.map(\.day)).count == count,
              let earliest = rows.map(\.day).min(), earliest <= start else { return (nil, count) }
        let theta: Double? = feature == .regularity ? Set(selected.map(\.value)).min { a, b in
            let da = selected.reduce(0) { $0 + circularDistance($1.value, a) }
            let db = selected.reduce(0) { $0 + circularDistance($1.value, b) }
            return da == db ? a < b : da < db
        } : nil
        let y = selected.map { row in theta.map { circularDistance(row.value, $0) } ?? transformed(feature, row.value) }
        let center = median(y), scale = max(1.482602218505602 * median(y.map { abs($0 - center) }), feature.floor)
        return (Reference(center: center, scale: scale, raw: theta ?? median(selected.map(\.value)), theta: theta,
            quality: selected.reduce(0) { $0 + $1.quality } / Double(count), coverage: Double(count) / 28,
            count: count, start: start, end: end, ids: selected.flatMap(\.inputIDs).sorted { $0.uuidString < $1.uuidString }), count)
    }
    public static func evaluate(observations: [LiveObservation], day: Date, calendar: Calendar, asOf: Date,
                                inputSnapshotID: String = "unspecified") -> LiveDayAnalysis {
        let target = calendar.startOfDay(for: day)
        var components: [LiveComponent] = []
        var selectedDaily: [LiveObservation] = []
        for name in ["hrv", "rhr", "duration", "regularity", "activity", "load"] {
            let feature: LiveFeature = name == "load" ? .activity : LiveFeature(rawValue: name)!
            let offset = name == "regularity" ? -6 : name == "load" ? -3 : 0
            let end = shifted(target, offset, calendar)
            let start = shifted(end, -28, calendar)
            let rows = observations.filter {
                $0.feature == feature && $0.value.isFinite && (0...1).contains($0.quality)
                    && (feature == .activity ? $0.value >= 0 : feature == .regularity ? (0..<1440).contains($0.value) : $0.value > 0)
            }
            // Choose one historical stream for this retrospective preview, never a current-day fallback.
            let sources = Set(rows.map(\.source)).sorted()
            let source = sources.sorted { a, b in
                let ca = rows.filter { $0.source == a && $0.day >= start && $0.day < end }.count
                let cb = rows.filter { $0.source == b && $0.day >= start && $0.day < end }.count
                return ca == cb ? a < b : ca > cb
            }.first
            var part = LiveComponent(name: name, value: nil)
            if shifted(target, 1, calendar) > asOf { part.reason = "День ще не завершено"; components.append(part); continue }
            guard let source else { part.reason = "Немає придатних денних даних"; components.append(part); continue }
            part.source = source
            let stream = rows.filter { $0.source == source }
            if name != "load", let current = stream.first(where: { $0.day == target }) { selectedDaily.append(current) }
            let (baseline, count) = reference(stream, feature: feature, end: end, calendar: calendar)
            part.baselineCount = count; part.baselineStart = start; part.baselineEnd = end
            guard let baseline else {
                var explanation = "Baseline: \(count)/28 днів; потрібно ≥21."
                if let earliest = stream.map(\.day).min(), earliest > start {
                    let earliestEvaluation = shifted(earliest, 28 - offset, calendar)
                    let formatter = DateFormatter(); formatter.calendar = calendar
                    formatter.timeZone = calendar.timeZone; formatter.locale = Locale(identifier: "uk_UA")
                    formatter.dateStyle = .medium; formatter.timeStyle = .none
                    explanation += " Історія цього джерела з \(formatter.string(from: earliest)); повний період можливий не раніше \(formatter.string(from: earliestEvaluation))."
                }
                part.reason = explanation
                components.append(part); continue
            }
            part.reference = baseline.raw; part.referenceInputIDs = baseline.ids
            let currentStart = name == "regularity" ? shifted(target, -6, calendar) : name == "load" ? shifted(target, -3, calendar) : target
            let currentEnd = name == "load" ? target : shifted(target, 1, calendar)
            let current = stream.filter { $0.day >= currentStart && $0.day < currentEnd && $0.quality > 0 }.sorted { $0.day > $1.day }
            let expected = name == "regularity" ? 7 : name == "load" ? 3 : 1
            let minimum = name == "regularity" ? 5 : expected
            guard current.count >= minimum, current.count <= expected, Set(current.map(\.day)).count == current.count else {
                part.reason = "Поточні дані: \(current.count)/\(expected) днів"; components.append(part); continue
            }
            part.inputIDs = current.flatMap(\.inputIDs).sorted { $0.uuidString < $1.uuidString }
            guard Set(part.inputIDs).isDisjoint(with: baseline.ids) else {
                part.reason = "Перетин даних оцінки та baseline"; components.append(part); continue
            }
            let currentQuality = current.reduce(0) { $0 + $1.quality } / Double(expected)
            part.support = 0.8 * min(baseline.coverage * baseline.quality, currentQuality)
            let z: Double
            if name == "regularity" {
                let distance = median(current.map { circularDistance($0.value, baseline.theta!) })
                part.raw = distance; z = (distance - baseline.center) / baseline.scale
            } else if name == "load" {
                let weights = [0.5, 0.3, 0.2]
                z = zip(current, weights).reduce(0) { $0 + $1.1 * min(3, max(-3, ($1.0.value - baseline.center) / baseline.scale)) }
                part.raw = zip(current, weights).reduce(0) { $0 + $1.0.value * $1.1 }
            } else {
                part.raw = current[0].value
                z = (transformed(feature, current[0].value) - baseline.center) / baseline.scale
            }
            part.z = z
            let adverse = name == "hrv" || name == "duration" ? -z : name == "activity" ? abs(z) : z
            if part.support >= 0.6 - 1e-12 { part.value = score(adverse) }
            else { part.reason = "Недостатня підтримка даними (\(Int((part.support * 100).rounded()))%, потрібно ≥60%)" }
            components.append(part)
        }
        func composite(_ weights: [String: Double], mandatory: Set<String>, completenessGate: Double) -> (Double?, Double) {
            let available = components.filter { weights[$0.name] != nil && $0.available }
            let completeness = available.reduce(0) { $0 + weights[$1.name]! }
            let support = available.reduce(0) { $0 + weights[$1.name]! * $1.support }
            guard mandatory.isSubset(of: Set(available.map(\.name))), completeness >= completenessGate - 1e-12,
                  support >= 0.6 - 1e-12 else { return (nil, support) }
            let total = available.reduce(0) { $0 + weights[$1.name]! * $1.value! }
            return (total / completeness, support)
        }
        let vital = composite(vitalWeights, mandatory: Set(vitalWeights.keys), completenessGate: 1)
        let recovery = composite(recoveryWeights, mandatory: ["hrv", "rhr", "duration", "regularity"], completenessGate: 0.9)
        return LiveDayAnalysis(day: target, vital: vital.0, recovery: recovery.0, vitalSupport: vital.1, recoverySupport: recovery.1,
            components: components, daily: selectedDaily, version: version, timezone: calendar.timeZone.identifier, calculatedAt: asOf,
            scope: "retrospective_preview_unapproved_baselines", inputSnapshotID: inputSnapshotID)
    }
}

public struct CurrentRecovery: Codable, Sendable {
    public let version: String
    public let asOf: Date
    public let windowStart: Date
    public let timezone: String
    public let value: Double?
    public let support: Double
    public let shortBaseline: Bool
    public let components: [LiveComponent]
    public let sleepEndedAt: Date?
    public let latestHRVAt: Date?
    public let latestRHRAt: Date?
    public let stepsToday: Double?
    public let stepsUpdatedAt: Date?
    public let inputSnapshotID: String
    public let sleepStartedAt: Date?
    public let nightHRVSampleCount: Int
    public let nightCoverageParts: Int
    public let daytimeHRV: Double?
    public let latestDaytimeHRVAt: Date?
    public let sleepMayStillUpdate: Bool
}

extension LiveAnalytics {
    /// A separate experimental daily policy, not the historical Python Recovery contract.
    /// Fixed core weights 25:25:28, normalized over all three mandatory components.
    /// A minimum of seven distinct baseline dates is required; no automatic approval is created.
    public static func currentRecovery(samples: [HealthSample], steps: [DailyStepTotal], stepsAsOf: Date?,
        calendar: Calendar, asOf: Date, inputSnapshotID: String = "unspecified", aggregatedObservations: [LiveObservation]? = nil) -> CurrentRecovery {
        let windowStart = asOf.addingTimeInterval(-24 * 3600)
        let cutoff = calendar.startOfDay(for: windowStart)
        let baselineStart = shifted(cutoff, -28, calendar)
        let observations = aggregatedObservations ?? aggregate(samples: samples, steps: [], calendar: calendar, asOf: asOf, includeCurrentDay: true)
        let valid = samples.filter { $0.dataset.kind == .liveHealthKit && $0.start <= $0.end && $0.end <= asOf }
        var parts: [LiveComponent] = []
        var sleepEnd: Date?, hrvAt: Date?, rhrAt: Date?
        let night = nightHRV(valid: valid, observations: observations, calendar: calendar, asOf: asOf)
        var short = false
        for feature in [LiveFeature.hrv, .rhr, .duration] {
            if feature == .hrv {
                parts.append(night.component); hrvAt = night.latest
                short = short || night.component.baselineCount < 21
                continue
            }
            let history = observations.filter { $0.feature == feature && $0.day >= baselineStart && $0.day < cutoff }
            let sources = Set(history.map(\.source)).sorted()
            let selected = sources.sorted { a, b in
                let ca = history.filter { $0.source == a }.count, cb = history.filter { $0.source == b }.count
                return ca == cb ? a < b : ca > cb
            }.first
            var part = LiveComponent(name: feature.rawValue, value: nil)
            part.baselineStart = baselineStart; part.baselineEnd = cutoff
            guard let selected else {
                part.reason = "Немає попередніх даних для персонального порівняння"; parts.append(part); continue
            }
            part.source = selected
            let baseline = history.filter { $0.source == selected }
            part.baselineCount = baseline.count
            part.referenceInputIDs = baseline.flatMap(\.inputIDs)
            var currentValue: Double?, currentQuality = 1.0
            if feature == .duration {
                let candidates = observations.filter { $0.feature == .duration && $0.source == selected }
                    .sorted { $0.day > $1.day }
                if let recent = candidates.first {
                    let ids = Set(recent.inputIDs)
                    let asleep = valid.filter { ids.contains($0.nativeID) && [1,3,4,5].contains(Int($0.originalValue) ?? -1) }
                    if let end = asleep.map(\.end).max(), end >= asOf.addingTimeInterval(-36 * 3600) {
                        sleepEnd = end
                        // Recorded duration is available immediately. Recency is a visible provisional flag, not missing data.
                        currentValue = recent.value; currentQuality = recent.quality; part.inputIDs = recent.inputIDs
                    }
                }
                if currentValue == nil && part.reason == nil { part.reason = "Немає записаного сну за останні 36 годин" }
            } else {
                let metric: HealthMetric = feature == .hrv ? .hrvSDNN : .restingHeartRate
                let unit = feature == .hrv ? "ms" : "count/min"
                let current = valid.filter {
                    $0.metric == metric && $0.end > windowStart && $0.end <= asOf
                        && source($0, calendar: calendar, banded: true) == selected
                }
                let values = current.compactMap { row -> Double? in
                    guard row.unit == unit, let value = Double(row.originalValue), value.isFinite, value > 0 else { return nil }
                    return value
                }
                let signatures = current.map { "\($0.start.timeIntervalSince1970)|\($0.end.timeIntervalSince1970)|\($0.originalValue)|\($0.unit)" }
                if values.count == current.count && !values.isEmpty && Set(signatures).count == signatures.count {
                    currentValue = median(values); part.inputIDs = current.map(\.nativeID)
                    if feature == .hrv { hrvAt = current.map(\.end).max() }
                    else { rhrAt = current.map(\.end).max() }
                } else {
                    part.reason = values.isEmpty ? "Немає вимірювань вибраного джерела за останні 24 години" : "Некоректні або дубльовані вимірювання за останні 24 години"
                }
            }
            part.raw = currentValue
            guard baseline.count >= 7, Set(baseline.map(\.day)).count == baseline.count else {
                short = true
                part.reason = "Потрібно ≥7 попередніх днів для \(feature.title); зараз \(baseline.count). " + (part.reason ?? "")
                parts.append(part); continue
            }
            short = short || baseline.count < 21
            guard let currentValue else { parts.append(part); continue }
            guard Set(part.inputIDs).isDisjoint(with: part.referenceInputIDs) else {
                part.reason = "Перетин поточних вимірювань і baseline"; parts.append(part); continue
            }
            let transformedValues = baseline.map { transformed(feature, $0.value) }
            let center = median(transformedValues)
            let scale = max(1.482602218505602 * median(transformedValues.map { abs($0 - center) }), feature.floor)
            part.monitorRange = MonitorRange(lower: max(0, center - scale), upper: center + scale, days: baseline.count)
            let z = (transformed(feature, currentValue) - center) / scale
            part.reference = median(baseline.map(\.value)); part.z = z
            // Evidence is reported separately: short-history estimates are explicitly provisional.
            let baselineQuality = baseline.reduce(0) { $0 + $1.quality } / Double(baseline.count)
            part.support = 0.8 * min(Double(baseline.count) / 21, 1) * min(baselineQuality, currentQuality)
            part.value = score(feature == .rhr ? z : -z)
            parts.append(part)
        }
        let weights = ["hrv": 25.0 / 78, "rhr": 25.0 / 78, "duration": 28.0 / 78]
        let complete = parts.count == 3 && parts.allSatisfy { $0.value != nil && $0.reason == nil }
        let value = complete ? parts.reduce(0) { $0 + weights[$1.name]! * $1.value! } : nil
        let support = parts.reduce(0) { $0 + weights[$1.name]! * ($1.value == nil ? 0 : $1.support) }
        let today = calendar.startOfDay(for: asOf)
        let stepsValue = stepsAsOf.map { $0 <= asOf && $0 >= today } == true
            ? steps.first { calendar.startOfDay(for: $0.day) == today }?.value : nil
        return CurrentRecovery(version: "vitalis-ios-current-recovery-preview-0.2.1", asOf: asOf,
            windowStart: windowStart, timezone: calendar.timeZone.identifier, value: value, support: support,
            shortBaseline: short, components: parts, sleepEndedAt: sleepEnd, latestHRVAt: hrvAt, latestRHRAt: rhrAt,
            stepsToday: stepsValue, stepsUpdatedAt: stepsAsOf, inputSnapshotID: inputSnapshotID,
            sleepStartedAt: night.start, nightHRVSampleCount: night.count, nightCoverageParts: night.coverage,
            daytimeHRV: night.daytime, latestDaytimeHRVAt: night.daytimeLatest,
            sleepMayStillUpdate: sleepEnd.map { asOf.timeIntervalSince($0) < 90 * 60 } ?? false)
    }
}

extension LiveAnalytics {
    private struct NightHRV {
        let day: Date
        let sleepSource: String
        let source: String
        let start: Date
        let end: Date
        let samples: [HealthSample]
        let coverage: Int
        let valid: Bool
        var value: Double { median(samples.compactMap { Double($0.originalValue) }) }
        var usable: Bool { valid && samples.count >= 3 && coverage >= 2 }
    }
    private struct NightResult {
        var component = LiveComponent(name: "hrv", value: nil)
        var start: Date?
        var latest: Date?
        var count = 0
        var coverage = 0
        var daytime: Double?
        var daytimeLatest: Date?
    }
    private static func nightHRV(valid: [HealthSample], observations: [LiveObservation], calendar: Calendar, asOf: Date) -> NightResult {
        var result = NightResult()
        let ids = Dictionary(valid.map { ($0.nativeID, $0) }, uniquingKeysWith: { a, _ in a })
        let sleep = observations.filter { $0.feature == .duration }
        let hrv = valid.filter { $0.metric == .hrvSDNN }
        var nights: [NightHRV] = []
        // Each night's actual asleep intervals define its HRV protocol, not a fixed clock band.
        for episode in sleep {
            let asleep = episode.inputIDs.compactMap { ids[$0] }.filter { [1,3,4,5].contains(Int($0.originalValue) ?? -1) }
            let awake = episode.inputIDs.compactMap { ids[$0] }.filter { Int($0.originalValue) == 2 }
            guard let start = asleep.map(\.start).min(), let end = asleep.map(\.end).max(), end > start else { continue }
            let matching = hrv.filter { sample in
                asleep.contains { sample.start >= $0.start && sample.end <= $0.end && sample.start < $0.end }
                    && !awake.contains { interval in
                        sample.start < interval.end && (sample.end > interval.start || sample.start == interval.start)
                    }
            }
            let streams = Dictionary(grouping: matching) { source($0, calendar: calendar, banded: false) }
            for (stream, samples) in streams {
                let values = samples.compactMap { row -> Double? in
                    guard row.unit == "ms", let value = Double(row.originalValue), value.isFinite, value > 0 else { return nil }
                    return value
                }
                let signatures = samples.map { "\($0.start.timeIntervalSince1970)|\($0.end.timeIntervalSince1970)|\($0.originalValue)" }
                let coverage = Set(samples.map { row in
                    min(2, max(0, Int(row.start.addingTimeInterval(row.end.timeIntervalSince(row.start) / 2).timeIntervalSince(start) / end.timeIntervalSince(start) * 3)))
                }).count
                nights.append(NightHRV(day: episode.day, sleepSource: episode.source, source: stream, start: start, end: end,
                    samples: samples, coverage: coverage,
                    valid: values.count == samples.count && Set(signatures).count == signatures.count))
            }
        }
        // Match the same historical sleep source used by the duration component.
        let cutoff = calendar.startOfDay(for: asOf.addingTimeInterval(-86400))
        let start = shifted(cutoff, -28, calendar)
        let sleepSources = Set(sleep.map(\.source)).sorted()
        let selectedSleep = sleepSources.sorted { a, b in
            let ca = sleep.filter { $0.source == a && $0.day >= start && $0.day < cutoff }.count
            let cb = sleep.filter { $0.source == b && $0.day >= start && $0.day < cutoff }.count
            return ca == cb ? a < b : ca > cb
        }.first
        guard let selectedSleep, let currentSleep = sleep.filter({ $0.source == selectedSleep }).max(by: { $0.day < $1.day }) else {
            result.component.reason = "Немає записаного сну для нічного HRV"; return result
        }
        let asleep = currentSleep.inputIDs.compactMap { ids[$0] }.filter { [1,3,4,5].contains(Int($0.originalValue) ?? -1) }
        guard let currentStart = asleep.map(\.start).min(), let currentEnd = asleep.map(\.end).max(),
              currentEnd >= asOf.addingTimeInterval(-36 * 3600) else {
            result.component.reason = "Немає свіжого епізоду сну для нічного HRV"; return result
        }
        result.start = currentStart
        // Anchor to wake date so passing midnight does not change the night's reference window.
        let referenceEnd = currentSleep.day, referenceStart = shifted(referenceEnd, -28, calendar)
        result.component.baselineStart = referenceStart; result.component.baselineEnd = referenceEnd
        let history = nights.filter { $0.sleepSource == selectedSleep && $0.day >= referenceStart && $0.day < referenceEnd && $0.usable && $0.end <= currentStart }
        let candidates = nights.filter { $0.sleepSource == selectedSleep && $0.day == currentSleep.day }
        let sources = Set(history.map(\.source)).sorted()
        let selected = sources.sorted { a, b in
            let ca = history.filter { $0.source == a }.count, cb = history.filter { $0.source == b }.count
            return ca == cb ? a < b : ca > cb
        }.first ?? candidates.sorted { $0.samples.count == $1.samples.count ? $0.source < $1.source : $0.samples.count > $1.samples.count }.first?.source
        guard let selected else { result.component.reason = "Немає HRV під час останнього сну; денні записи його не замінюють"; return result }
        result.component.source = selected + "|night|sleep:" + selectedSleep
        let reference = history.filter { $0.source == selected }
        result.component.baselineCount = reference.count
        result.component.referenceInputIDs = reference.flatMap { $0.samples.map(\.nativeID) }
        let daytime = hrv.filter {
            $0.start >= currentEnd && $0.end <= asOf && source($0, calendar: calendar, banded: false) == selected
        }
        let daytimeValues = daytime.compactMap { row -> Double? in
            guard row.unit == "ms", let value = Double(row.originalValue), value.isFinite, value > 0 else { return nil }; return value
        }
        if daytimeValues.count == daytime.count && !daytimeValues.isEmpty {
            result.daytime = median(daytimeValues); result.daytimeLatest = daytime.map(\.end).max()
        }
        guard let current = candidates.first(where: { $0.source == selected }) else {
            result.component.reason = "У вибраного джерела немає HRV під час останнього сну"; return result
        }
        result.count = current.samples.count; result.coverage = current.coverage
        result.latest = current.samples.map(\.end).max()
        if current.valid { result.component.raw = current.value }
        result.component.inputIDs = current.samples.map(\.nativeID)
        guard current.usable else {
            result.component.reason = "Нічний HRV: \(result.count) записів, охоплено \(result.coverage)/3 частин сну. Потрібно ≥3 записи у ≥2 частинах; значення не підміняємо денним."; return result
        }
        guard reference.count >= 7, Set(reference.map(\.day)).count == reference.count else {
            result.component.reason = "Нічний baseline: \(reference.count) придатних ночей; потрібно ≥7"; return result
        }
        guard Set(result.component.inputIDs).isDisjoint(with: result.component.referenceInputIDs) else {
            result.component.reason = "Перетин поточної ночі та baseline"; return result
        }
        let transformed = reference.map { log1p($0.value) }, center = median(transformed)
        let scale = max(1.482602218505602 * median(transformed.map { abs($0 - center) }), 0.05)
        result.component.monitorRange = MonitorRange(lower: max(0, expm1(center - scale)), upper: expm1(center + scale), days: reference.count)
        let z = (log1p(current.value) - center) / scale
        result.component.reference = median(reference.map(\.value)); result.component.z = z
        let quality = min(Double(current.coverage) / 3, reference.map { Double($0.coverage) / 3 }.reduce(0, +) / Double(reference.count))
        result.component.support = 0.8 * min(Double(reference.count) / 21, 1) * quality
        result.component.value = score(-z)
        return result
    }
}
