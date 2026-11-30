import SwiftUI
import VitalisCore

@main
struct VitalisApp: App {
    var body: some Scene {
        WindowGroup {
            RootView()
                .preferredColorScheme(.dark)
        }
    }
}

/// Composition root only. Presentation never reaches into storage or HealthKit.
struct RootView: View {
    @State private var tab: AppTab = .today
    private let health: any HealthAuthorizationProviding = DisabledHealthService()
    private let storage: any LocalHealthRepository = InMemorySyntheticRepository()

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { DashboardView(state: .initial) }
                .tabItem { Label("Сьогодні", systemImage: "circle.circle") }.tag(AppTab.today)
            NavigationStack {
                PlaceholderView(title: "Історія", symbol: "chart.xyaxis.line",
                                message: "Збережених результатів ще немає. Особисті дані не підключено.")
                    .navigationTitle("Історія")
            }
            .tabItem { Label("Історія", systemImage: "chart.xyaxis.line") }.tag(AppTab.history)
            NavigationStack { SettingsView() }
                .tabItem { Label("Профіль", systemImage: "person.crop.circle") }.tag(AppTab.profile)
        }
        .tint(DesignTokens.Color.accent)
    }
}

private enum AppTab: Hashable { case today, history, profile }
