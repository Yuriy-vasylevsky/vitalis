import SwiftUI

struct DashboardView: View {
    let state: DashboardState
    @State private var showExplanation = false

    var body: some View {
        ScrollView {
            VStack(spacing: DesignTokens.Space.lg) {
                Text("VITALIS").font(DesignTokens.Typography.wordmark)
                    .tracking(DesignTokens.Layout.wordmarkTracking)
                    .foregroundStyle(DesignTokens.Color.accent)
                Text(state.title).font(DesignTokens.Typography.title).multilineTextAlignment(.center)
                Text(state.dateContext).font(DesignTokens.Typography.caption)
                    .foregroundStyle(DesignTokens.Color.secondary)
                EnergySphere().frame(maxWidth: DesignTokens.Layout.sphereMax)
                VStack(spacing: DesignTokens.Space.sm) {
                    Text("VITAL Score").font(DesignTokens.Typography.caption)
                    Text(state.scoreText).font(DesignTokens.Typography.value)
                    Text(state.scoreExplanation).font(DesignTokens.Typography.body)
                        .foregroundStyle(DesignTokens.Color.secondary).multilineTextAlignment(.center)
                    Button("Про візуалізацію") { showExplanation = true }
                        .font(DesignTokens.Typography.caption)
                        .frame(minHeight: DesignTokens.Layout.minimumTouch)
                }
                SurfaceCard {
                    VStack(alignment: .leading, spacing: DesignTokens.Space.sm) {
                        Label("Відновлення", systemImage: "leaf").font(DesignTokens.Typography.heading)
                        Text(state.recoveryText).font(DesignTokens.Typography.body)
                            .foregroundStyle(DesignTokens.Color.secondary)
                    }
                }
                SurfaceCard {
                    VStack(alignment: .leading, spacing: DesignTokens.Space.md) {
                        Label("Динаміка", systemImage: "chart.xyaxis.line").font(DesignTokens.Typography.heading)
                        Text(state.historyExplanation).font(DesignTokens.Typography.body)
                            .foregroundStyle(DesignTokens.Color.secondary)
                    }
                }
                Text("ПРОТОТИП ІНТЕРФЕЙСУ · БЕЗ ДАНИХ ЗДОРОВ’Я")
                    .font(DesignTokens.Typography.caption).foregroundStyle(DesignTokens.Color.secondary)
                    .multilineTextAlignment(.center)
            }
            .padding(DesignTokens.Space.lg)
            .frame(maxWidth: DesignTokens.Layout.contentMax)
            .frame(maxWidth: .infinity)
        }
        .background(DesignTokens.Color.background.ignoresSafeArea())
        .foregroundStyle(DesignTokens.Color.text)
        .toolbar(.hidden, for: .navigationBar)
        .sheet(isPresented: $showExplanation) {
            NavigationStack {
                PlaceholderView(title: "EnergySphere", symbol: "sparkles",
                    message: "Декоративний прототип. Світіння не вимірює енергію організму й зараз не відображає стан здоров’я. Дизайн можна повністю замінити.")
                    .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Готово") { showExplanation = false } } }
            }.presentationDragIndicator(.visible)
        }
    }
}
