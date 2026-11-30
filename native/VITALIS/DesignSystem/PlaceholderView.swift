import SwiftUI

struct PlaceholderView: View {
    let title: String
    let symbol: String
    let message: String
    var body: some View {
        ScrollView {
            VStack(spacing: DesignTokens.Space.lg) {
                Image(systemName: symbol).font(DesignTokens.Typography.title).foregroundStyle(DesignTokens.Color.accent)
                Text(title).font(DesignTokens.Typography.title)
                Text(message).font(DesignTokens.Typography.body).foregroundStyle(DesignTokens.Color.secondary)
            }
            .multilineTextAlignment(.center).padding(DesignTokens.Space.lg)
            .frame(maxWidth: DesignTokens.Layout.contentMax).frame(maxWidth: .infinity)
        }
        .background(DesignTokens.Color.background.ignoresSafeArea())
        .foregroundStyle(DesignTokens.Color.text)
    }
}
