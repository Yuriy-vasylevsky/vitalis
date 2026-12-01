import Foundation

/// Experimental personal usual band, not clinical reference limits.
public struct MonitorRange: Codable, Sendable {
    public let lower: Double
    public let upper: Double
    public let days: Int
    public init(lower: Double, upper: Double, days: Int) {
        self.lower = lower; self.upper = upper; self.days = days
    }
    public func position(of value: Double) -> (normalStart: Double, normalEnd: Double, marker: Double)? {
        guard lower.isFinite, upper.isFinite, value.isFinite, upper > lower else { return nil }
        let span = upper - lower
        let start = min(lower - span * 0.75, value - span * 0.15)
        let end = max(upper + span * 0.75, value + span * 0.15)
        return ((lower - start) / (end - start), (upper - start) / (end - start), (value - start) / (end - start))
    }
    public func status(for value: Double) -> String {
        value < lower ? "Нижче звичного" : value > upper ? "Вище звичного" : "У звичному діапазоні"
    }
}
