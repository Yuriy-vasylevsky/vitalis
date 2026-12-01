import SwiftUI

struct SettingsView: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    var body: some View {
        List {
            Section("Стрес і сповіщення") {
                Button(connection.stressAlertsEnabled ? "Вимкнути сповіщення про стрес" : "Увімкнути сповіщення про стрес") {
                    Task { await connection.configureStressAlerts(enable: !connection.stressAlertsEnabled) }
                }.disabled(connection.stressConfigBusy)
                Text(connection.stressAlertStatus).font(.caption)
            }
            Section("Джерела даних") {
                Label("Apple Health · локальне сховище", systemImage: "lock.shield")
                NavigationLink("Apple Health") { HealthPermissionView() }
                Text("Записи Apple Health зберігаються окремо від синтетичних та імпортованих даних, лише на цьому iPhone.")
                    .foregroundStyle(DesignTokens.Color.secondary)
            }
            Section("Про застосунок") {
                Text("VITALIS · нативний прототип")
                Text("Без мережевих запитів. Денні показники й експериментальні попередні розрахунки — у вкладці Історія.")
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
    @EnvironmentObject private var connection: AppleHealthConnection
    var body: some View {
        List {
            Section("Підключення") {
                Text("Лише читання показників і тренувань. Перший запуск завантажує всю доступну історію дозволених типів; наступні — нові записи й видалення. Тримай застосунок відкритим і iPhone розблокованим. Після синхронізації оновлюються денні показники та попередні розрахунки.")
                Button(connection.busy ? "Синхронізуємо…" : "Синхронізувати Apple Health") {
                    Task { await connection.connect() }
                }
                .disabled(connection.busy || connection.analyticsBusy)
                if connection.busy { ProgressView() }
                Text(connection.status)
                Button("Повторно перевірити всю історію") {
                    Task { await connection.connect(fullScan: true) }
                }
                .disabled(connection.busy || connection.analyticsBusy)
                Text("Використай повторну перевірку, якщо розширив дозволи Apple Health. Наявні записи зберігаються без дублів за UUID. Відкликання дозволу не видаляє попередньо збережені записи.")
            }
            if !connection.rows.isEmpty {
                Section("Доступні записи") {
                    ForEach(connection.rows, id: \.self) { Text($0) }
                }
            }
        }
        .navigationTitle("Apple Health")
    }
}
