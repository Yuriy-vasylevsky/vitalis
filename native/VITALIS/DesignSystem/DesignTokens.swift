import SwiftUI

/// Provisional theme: all screen-level styling is replaceable here.
enum DesignTokens {
    enum Color {
        static let background = SwiftUI.Color(red: 0.015, green: 0.031, blue: 0.027)
        static let surface = SwiftUI.Color(red: 0.060, green: 0.077, blue: 0.065)
        static let accent = SwiftUI.Color(red: 0.45, green: 0.855, blue: 0.59)
        static let text = SwiftUI.Color(white: 0.94)
        static let secondary = SwiftUI.Color(white: 0.66)
        static let outline = SwiftUI.Color.white.opacity(0.10)
        static let glass = SwiftUI.Color.white
    }
    enum Typography {
        static let wordmark = Font.system(.caption, design: .rounded).weight(.semibold)
        static let title = Font.system(.largeTitle, design: .rounded).weight(.light)
        static let heading = Font.system(.headline)
        static let body = Font.system(.body)
        static let caption = Font.system(.caption)
        static let value = Font.system(.largeTitle, design: .rounded).weight(.light)
    }
    enum Space { static let xs: CGFloat = 4; static let sm: CGFloat = 8
        static let md: CGFloat = 16; static let lg: CGFloat = 24; static let xl: CGFloat = 32 }
    enum Radius { static let card: CGFloat = 24 }
    enum Layout {
        static let contentMax: CGFloat = 540
        static let sphereMax: CGFloat = 350
        static let todaySphereMax: CGFloat = 200
        static let border: CGFloat = 1
        static let minimumTouch: CGFloat = 44
        static let wordmarkTracking: CGFloat = 5
    }
    enum Motion {
        static let frameInterval: TimeInterval = 1.0 / 24.0
        static let breathPeriod: TimeInterval = 7
        static let orbitPeriod: TimeInterval = 48
        static let breathAmplitude = 0.018
    }
    /// Internal decorative geometry is intentionally owned by the sphere, not application logic.
    enum Sphere {
        static let diameterRatio = 0.76
        static let haloCount = 36
        static let interiorCount = 40
        static let filamentCount = 5
        static let quietLight = 0.24
        static let previewLight = 0.8
        static let glowOpacity = 0.12
        static let rimOpacity = 0.45
        static let reflectionOpacity = 0.38
        static let shadowRadius: CGFloat = 16
    }
}

struct SurfaceCard<Content: View>: View {
    let content: Content
    init(@ViewBuilder content: () -> Content) { self.content = content() }
    var body: some View {
        content.padding(DesignTokens.Space.lg)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(DesignTokens.Color.surface, in: RoundedRectangle(cornerRadius: DesignTokens.Radius.card))
            .overlay(RoundedRectangle(cornerRadius: DesignTokens.Radius.card)
                .stroke(DesignTokens.Color.outline, lineWidth: DesignTokens.Layout.border))
    }
}
