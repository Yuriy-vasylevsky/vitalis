import VitalisCore

/// Presentation data; no HealthKit, storage or network access.
struct DashboardState {
    let title: String
    let dateContext: String
    let scoreText: String
    let scoreExplanation: String
    let recoveryText: String
    let historyExplanation: String
    var scoreTitle: String = "Recovery · після сну"
    var secondaryTitle: String = "Особистий baseline"
    var measurements: [String] = []
    var recoveryValue: Double? = nil
    var monitor: [HealthMonitorItem] = []

    static let initial = DashboardState(title: "Ваш простір відновлення",
        dateContext: "Період даних не обрано", scoreText: "—",
        scoreExplanation: "VITAL Score ще недоступний. Дані здоров’я не підключено.",
        recoveryText: "Немає розрахованого результату",
        historyExplanation: "Тренд з’явиться після окремо погодженого підключення даних та аналітики.")
}

struct HealthMonitorItem: Identifiable {
    enum Style { case cyan, green, gold }
    let id: String
    let title: String
    let value: String
    let unit: String
    let caption: String
    let detail: String
    let symbol: String
    let style: Style
    var numericValue: Double? = nil
    var range: MonitorRange? = nil
    var rangeCaption: String {
        guard let numericValue else { return "Немає даних" }
        return range?.status(for: numericValue) ?? "Формуємо діапазон"
    }
}
