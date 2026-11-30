/// Presentation-only model. No imports of HealthKit, storage, network or analytics.
struct DashboardState {
    let title: String
    let dateContext: String
    let scoreText: String
    let scoreExplanation: String
    let recoveryText: String
    let historyExplanation: String

    static let initial = DashboardState(title: "Ваш простір відновлення",
        dateContext: "Період даних не обрано", scoreText: "—",
        scoreExplanation: "VITAL Score ще недоступний. Дані здоров’я не підключено.",
        recoveryText: "Немає розрахованого результату",
        historyExplanation: "Тренд з’явиться після окремо погодженого підключення даних та аналітики.")
}
