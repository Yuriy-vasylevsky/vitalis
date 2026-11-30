import SwiftUI

struct SettingsView: View {
    var body: some View {
        List {
            Section("Джерела даних") {
                Label("Особистий профіль не активовано", systemImage: "lock.shield")
                NavigationLink("Apple Health") { HealthPermissionView() }
                Text("Синтетичні, імпортовані та live-дані мають окремі простори зберігання. Жоден не підключено до цього екрана.")
                    .foregroundStyle(DesignTokens.Color.secondary)
            }
            Section("Про застосунок") {
                Text("VITALIS · нативний прототип")
                Text("Офлайн-оболонка. Без мережевих запитів і розрахунків показників здоров’я.")
                Text("Візуальний дизайн попередній і повністю змінний.")
            }
        }
        .font(DesignTokens.Typography.body)
        .scrollContentBackground(.hidden)
        .background(DesignTokens.Color.background)
        .navigationTitle("Профіль")
    }
}

struct HealthPermissionView: View {
    var body: some View {
        PlaceholderView(title: "Apple Health ще не підключено", symbol: "heart.text.clipboard",
            message: "Це інформаційний екран. Доступ HealthKit і підпис Personal Team ще не перевірено на iPhone. Запит дозволів та синхронізація вимкнені. Майбутній доступ буде лише для читання.")
            .navigationTitle("Apple Health")
    }
}
