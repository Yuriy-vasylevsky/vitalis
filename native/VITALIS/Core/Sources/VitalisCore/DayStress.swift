import Foundation

public struct StressInput: Codable, Sendable {
    public enum Kind: String, Codable, Sendable { case hrv, pulse, sleep, workout, mindful }
    public let id: UUID
    public let kind: Kind
    public let start: Date
    public let end: Date
    public let value: Double?
    public let source: String
    public let sedentary: Bool
    public init(id: UUID = UUID(), kind: Kind, start: Date, end: Date, value: Double? = nil, source: String = "", sedentary: Bool = false) {
        self.id = id; self.kind = kind; self.start = start; self.end = end; self.value = value; self.source = source; self.sedentary = sedentary
    }
}
public enum StressEstimateKind: String, Codable, Sendable { case full, preliminary }

public struct StressPoint: Codable, Sendable, Identifiable {
    public let id: UUID
    public let measuredAt: Date
    public var score: Double?
    public var reason: String?
    public var hrv: Double?
    public var pulse: Double?
    public var zHRV: Double?
    public var zPulse: Double?
    public var baselineDays = 0
    public var support = 0.0
    public let source: String
    // Optional fields keep the existing protected event ledger decodable.
    public var estimateKind: StressEstimateKind?
    public var hrvMeasuredAt: Date?
    public var pulseMeasuredAt: Date?
    public var hrvInputID: UUID?
    public var pulseInputIDs: [UUID]?
    public var hrvWeight: Double?
    public var hrvBaselineDays: Int?
    public var pulseBaselineDays: Int?
}
public struct StressReport: Codable, Sendable {
    public let version: String
    public let calculatedAt: Date
    public let points: [StressPoint]
    public let latest: StressPoint?
    /// Display only: never use a stale/previously blocked point for a current alert.
    public func lastAvailable(at now: Date, calendar: Calendar) -> StressPoint? {
        points.filter { $0.score?.isFinite == true && $0.measuredAt <= now && calendar.isDate($0.measuredAt, inSameDayAs: now) }
            .max { $0.measuredAt < $1.measuredAt }
    }
    public func current(at now: Date) -> StressPoint? {
        guard let latest, latest.score != nil, now >= latest.measuredAt, now.timeIntervalSince(latest.measuredAt) <= 30 * 60 else { return nil }
        return latest
    }
}
public enum DayStress {
    public static let version = "vitalis-day-stress-preview-0.2.0"
    public static let highThreshold = 75.0
    public static func evaluate(_ inputs: [StressInput], asOf: Date, calendar: Calendar) -> StressReport {
        let today = calendar.startOfDay(for: asOf)
        let lower = calendar.date(byAdding: .day, value: -28, to: today)!
        let rows = inputs.filter { $0.start <= $0.end && $0.end <= asOf && $0.start >= lower }
        // Merge context intervals first: testing every pulse against every sleep stage is too costly.
        typealias Span = (start: Date, end: Date)
        var exclusions: [StressInput.Kind: [Span]] = [:]
        for kind in [StressInput.Kind.sleep, .workout, .mindful] {
            let before: Double = kind == .workout ? 900 : kind == .mindful ? 300 : 0
            let after: Double = kind == .workout ? 3600 : kind == .mindful ? 600 : 0
            let spans = rows.filter { $0.kind == kind }.map { (start: $0.start.addingTimeInterval(-before), end: $0.end.addingTimeInterval(after)) }
                .sorted { $0.start < $1.start }
            var merged: [Span] = []
            for span in spans {
                if let last = merged.last, span.start <= last.end { merged[merged.count - 1].end = max(last.end, span.end) }
                else { merged.append(span) }
            }
            exclusions[kind] = merged
        }
        func overlaps(_ kind: StressInput.Kind, _ start: Date, _ end: Date) -> Bool {
            let list = exclusions[kind] ?? []
            var left = 0, right = list.count
            while left < right { let mid = (left + right) / 2; if list[mid].end < start { left = mid + 1 } else { right = mid } }
            return left < list.count && list[left].start <= end
        }
        func blocked(_ input: StressInput) -> String? {
            if overlaps(.sleep, input.start, input.end) { return "Вимірювання під час сну" }
            if overlaps(.workout, input.start, input.end) { return "Тренування або відновлення після нього" }
            if overlaps(.mindful, input.start, input.end) { return "Сеанс усвідомленості / дихання" }
            return nil
        }
        let pulse = Dictionary(grouping: rows.filter { $0.kind == .pulse && $0.sedentary && !$0.source.isEmpty && $0.value.map { $0.isFinite && $0 > 0 } == true }) { $0.source }
            .mapValues { $0.sorted { $0.start < $1.start } }
        func near(_ time: Date, source: String) -> [StressInput] {
            let list = pulse[source] ?? [], start = time.addingTimeInterval(-300), end = time.addingTimeInterval(300)
            var left = 0, right = list.count
            while left < right { let mid = (left + right) / 2; if list[mid].start < start { left = mid + 1 } else { right = mid } }
            var result: [StressInput] = []
            while left < list.count && list[left].start <= end {
                if blocked(list[left]) == nil { result.append(list[left]) }
                left += 1
            }
            return result
        }
        func z(_ value: Double, _ history: [Double], floor: Double) -> Double {
            let center = LiveAnalytics.median(history)
            return (value - center) / max(1.482602218505602 * LiveAnalytics.median(history.map { abs($0 - center) }), floor)
        }
        func score(_ zh: Double, _ zp: Double, hrvWeight: Double) -> Double {
            min(100, max(0, 50 + 20 * (-hrvWeight * min(3, max(-3, zh)) + (1 - hrvWeight) * min(3, max(-3, zp)))))
        }
        var points = rows.filter { $0.kind == .hrv && $0.value.map { $0.isFinite && $0 > 0 } == true }
            .sorted { $0.end == $1.end ? $0.id.uuidString < $1.id.uuidString : $0.end < $1.end }.map { row -> StressPoint in
                var point = StressPoint(id: row.id, measuredAt: row.end, hrv: row.value, source: row.source)
                if let reason = blocked(row) { point.reason = reason; return point }
                guard !row.source.isEmpty else { point.reason = "Невідоме джерело вимірювання"; return point }
                let pair = near(row.start, source: row.source)
                guard !pair.isEmpty else { point.reason = "Немає близького пульсу з підтвердженим станом спокою"; return point }
                point.estimateKind = .full
                point.hrvMeasuredAt = row.end; point.pulseMeasuredAt = pair.map(\.end).max()
                point.hrvInputID = row.id; point.pulseInputIDs = pair.map(\.id); point.hrvWeight = 0.65
                point.pulse = LiveAnalytics.median(pair.compactMap(\.value))

                point.support = pair.count >= 3 ? 0.8 : 0.6
                return point
            }
        struct Key: Hashable { let source: String; let band: Int; let day: Date }
        let grouped = Dictionary(grouping: points.filter { $0.reason == nil && $0.pulse != nil }) {
            Key(source: $0.source, band: calendar.component(.hour, from: $0.measuredAt) / 6, day: calendar.startOfDay(for: $0.measuredAt))
        }
        let daily = grouped.mapValues { values in
            (LiveAnalytics.median(values.compactMap(\.hrv).map(log1p)), LiveAnalytics.median(values.compactMap(\.pulse)))
        }
        for index in points.indices where points[index].reason == nil {
            let point = points[index], day = calendar.startOfDay(for: point.measuredAt)
            let start = calendar.date(byAdding: .day, value: -28, to: day)!
            let band = calendar.component(.hour, from: point.measuredAt) / 6
            let reference = daily.filter { $0.key.source == point.source && $0.key.band == band && $0.key.day >= start && $0.key.day < day }.map(\.value)
            points[index].baselineDays = reference.count
            guard reference.count >= 7, let hrv = point.hrv, let hr = point.pulse else {
                points[index].reason = "Потрібно ≥7 попередніх днів у спокої в цьому часовому діапазоні; зараз \(reference.count)"; continue
            }
            let zh = z(log1p(hrv), reference.map(\.0), floor: 0.10)
            let zp = z(hr, reference.map(\.1), floor: 3)
            points[index].zHRV = zh; points[index].zPulse = zp
            points[index].score = score(zh, zp, hrvWeight: 0.65)
            points[index].support *= min(1, Double(reference.count) / 21)
        }
        // Independent, prior-date daily medians make pulse-led estimates possible without
        // demanding a simultaneous HRV on every historical day. Both still need ≥7 dates.
        let eligibleHRV = rows.filter { $0.kind == .hrv && !$0.source.isEmpty && $0.value.map { $0.isFinite && $0 > 0 } == true && blocked($0) == nil }
        let eligiblePulse = pulse.values.flatMap { $0 }.filter { blocked($0) == nil }
        func key(_ row: StressInput) -> Key {
            Key(source: row.source, band: calendar.component(.hour, from: row.end) / 6, day: calendar.startOfDay(for: row.end))
        }
        let hrvDays = Dictionary(grouping: eligibleHRV, by: key).mapValues { LiveAnalytics.median($0.compactMap(\.value).map(log1p)) }
        let pulseDays = Dictionary(grouping: eligiblePulse, by: key).mapValues { LiveAnalytics.median($0.compactMap(\.value)) }
        let hrvStreams = Dictionary(grouping: eligibleHRV, by: \.source).mapValues { $0.sorted { $0.end < $1.end } }
        let fullStreams = Dictionary(grouping: points.filter { $0.score != nil }, by: \.source).mapValues { $0.sorted { $0.measuredAt < $1.measuredAt } }
        for row in eligiblePulse where row.end >= today {
            // A full estimate within ±5 minutes takes precedence over the pulse-led estimate.
            let full = fullStreams[row.source] ?? []
            var left = 0, right = full.count
            while left < right { let mid = (left + right) / 2; if full[mid].measuredAt < row.end.addingTimeInterval(-300) { left = mid + 1 } else { right = mid } }
            if left < full.count && full[left].measuredAt <= row.end.addingTimeInterval(300) { continue }
            let hrv = hrvStreams[row.source] ?? []
            left = 0; right = hrv.count
            while left < right { let mid = (left + right) / 2; if hrv[mid].end <= row.end { left = mid + 1 } else { right = mid } }
            guard left > 0, let hr = row.value, let value = hrv[left - 1].value else { continue }
            let last = hrv[left - 1], age = row.end.timeIntervalSince(last.end)
            // Six-hour maximum and a two-hour exponential decay are provisional engineering choices.
            guard age <= 6 * 3600, !overlaps(.sleep, last.end, row.end) else { continue }
            let day = calendar.startOfDay(for: row.end), start = calendar.date(byAdding: .day, value: -28, to: day)!
            let pulseKey = key(row), hrvKey = key(last)
            let hrvStart = calendar.date(byAdding: .day, value: -28, to: hrvKey.day)!
            let hrRef = pulseDays.filter { $0.key.source == row.source && $0.key.band == pulseKey.band && $0.key.day >= start && $0.key.day < day }.map(\.value)
            let hrvRef = hrvDays.filter { $0.key.source == row.source && $0.key.band == hrvKey.band && $0.key.day >= hrvStart && $0.key.day < hrvKey.day }.map(\.value)
            guard hrRef.count >= 7, hrvRef.count >= 7 else { continue }
            let weight = 0.65 * exp(-age / (2 * 3600))
            let zh = z(log1p(value), hrvRef, floor: 0.10), zp = z(hr, hrRef, floor: 3)
            var point = StressPoint(id: row.id, measuredAt: row.end, hrv: value, pulse: hr, source: row.source)
            point.estimateKind = .preliminary; point.hrvMeasuredAt = last.end; point.pulseMeasuredAt = row.end
            point.hrvInputID = last.id; point.pulseInputIDs = [row.id]; point.hrvWeight = weight
            point.hrvBaselineDays = hrvRef.count; point.pulseBaselineDays = hrRef.count
            point.baselineDays = min(hrRef.count, hrvRef.count); point.zHRV = zh; point.zPulse = zp
            point.score = score(zh, zp, hrvWeight: weight)
            point.support = 0.4 * min(1, Double(point.baselineDays) / 21)
            points.append(point)
        }
        points.sort { $0.measuredAt == $1.measuredAt ? $0.id.uuidString < $1.id.uuidString : $0.measuredAt < $1.measuredAt }
        return StressReport(version: version, calculatedAt: asOf, points: points.filter { $0.measuredAt >= today }, latest: points.last)

    }
}

public struct StressEvent: Codable, Sendable, Identifiable {
    public let id: UUID
    public let point: StressPoint
    public let detectedAt: Date
    public var notifiedAt: Date?
    public var algorithmVersion: String? = DayStress.version
}
public actor StressEventStore {
    private let file: URL
    public init(file: URL) { self.file = file }
    private func load() throws -> [StressEvent] {
        guard FileManager.default.fileExists(atPath:file.path) else { return [] }
        return try JSONDecoder().decode([StressEvent].self,from:Data(contentsOf:file))
    }
    private func save(_ events: [StressEvent]) throws {
        #if os(iOS)
        try JSONEncoder().encode(events).write(to:file,options:[.atomic,.completeFileProtection])
        #else
        try JSONEncoder().encode(events).write(to:file,options:.atomic)
        #endif
    }
    public func record(_ report: StressReport, now: Date) throws -> [StressEvent] {
        var events = try load(); var ids = Set(events.map(\.id))
        for point in report.points where (point.score ?? -1) >= DayStress.highThreshold && !ids.contains(point.id) {
            events.append(StressEvent(id:point.id,point:point,detectedAt:now,algorithmVersion:report.version)); ids.insert(point.id)
        }
        try save(events)
        return events
    }
    public func notificationCandidate(for report: StressReport, now: Date) throws -> StressEvent? {
        let freshHighIDs = Set(report.points.filter {
            ($0.score ?? -1) >= DayStress.highThreshold && $0.measuredAt <= now && now.timeIntervalSince($0.measuredAt) <= 30 * 60
        }.map(\.id))
        return try load().filter { freshHighIDs.contains($0.id) && $0.notifiedAt == nil }
            .sorted { $0.point.measuredAt == $1.point.measuredAt ? $0.id.uuidString < $1.id.uuidString : $0.point.measuredAt > $1.point.measuredAt }.first
    }
    public func markNotified(_ id: UUID, at date: Date) throws {
        var events = try load()
        guard let index = events.firstIndex(where: { $0.id == id }) else { return }
        guard events[index].notifiedAt == nil else { return }
        events[index].notifiedAt = date; try save(events)
    }
}
