import Foundation

/// A recent observed value, never a medical classification or inferred missing measurement.
public struct MonitorReading: Codable, Sendable {
    public let metric: HealthMetric
    public let value: Double
    public let unit: String
    public let recordedAt: Date
    public let source: String
    public var range: MonitorRange?
    public static func latest(samples: [HealthSample], asOf: Date, calendar: Calendar = .current) -> [MonitorReading] {
        let units: [HealthMetric: String] = [.respiratoryRate: "count/min", .oxygenSaturation: "%", .sleepingWristTemperature: "degC"]
        return units.keys.sorted { $0.rawValue < $1.rawValue }.compactMap { metric in
            let valid = samples.filter { row in
                guard row.metric == metric, row.dataset.kind == .liveHealthKit, row.unit == units[metric],
                      row.start <= row.end, row.end <= asOf,
                      !row.sourceIdentifier.isEmpty, let value = Double(row.originalValue), value.isFinite else { return false }
                if metric == .oxygenSaturation { return (0...1).contains(value) }
                return metric == .sleepingWristTemperature || value > 0
            }
            let candidates = valid.filter { $0.start >= asOf.addingTimeInterval(-36 * 3600) }.sorted { a, b in
                if a.end != b.end { return a.end > b.end }
                return a.nativeID.uuidString < b.nativeID.uuidString
            }
            guard let row = candidates.first, let value = Double(row.originalValue) else { return nil }
            let cutoff = calendar.startOfDay(for: row.start)
            let start = calendar.date(byAdding: .day, value: -28, to: cutoff)!
            let previous = valid.filter { $0.sourceIdentifier == row.sourceIdentifier && $0.deviceDescriptor == row.deviceDescriptor && $0.start >= start && $0.end < cutoff }
            let daily = Dictionary(grouping: previous) { calendar.startOfDay(for: $0.start) }.values.map { rows in
                LiveAnalytics.median(rows.compactMap { Double($0.originalValue) }.map { metric == .oxygenSaturation ? $0 * 100 : $0 })
            }
            var band: MonitorRange?
            if daily.count >= 7 {
                let center = LiveAnalytics.median(daily)
                let floor = metric == .sleepingWristTemperature ? 0.1 : 0.5
                let scale = max(1.482602218505602 * LiveAnalytics.median(daily.map { abs($0 - center) }), floor)
                band = MonitorRange(lower: metric == .sleepingWristTemperature ? center - scale : max(0, center - scale),
                    upper: metric == .oxygenSaturation ? min(100, center + scale) : center + scale, days: daily.count)
            }
            return MonitorReading(metric: metric, value: metric == .oxygenSaturation ? value * 100 : value,
                unit: metric == .oxygenSaturation ? "%" : row.unit, recordedAt: row.end,
                source: row.sourceIdentifier + (row.deviceDescriptor.map { " · " + $0 } ?? ""), range: band)
        }
    }
}
