import SwiftUI

/// Visual input only. No score, measurement, HealthKit or repository dependency.
struct SphereAppearance {
    let tint: Color
    let illumination: Double
    let motionEnabled: Bool
    static let waiting = SphereAppearance(tint: DesignTokens.Color.accent,
        illumination: DesignTokens.Sphere.quietLight, motionEnabled: true)
    static let visualPreview = SphereAppearance(tint: DesignTokens.Color.accent,
        illumination: DesignTokens.Sphere.previewLight, motionEnabled: true)
}

struct EnergySphere: View {
    var appearance: SphereAppearance = .waiting
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase
    @State private var visible = false
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
    @State private var epoch = Date()

    private var animating: Bool {
        visible && scenePhase == .active && !reduceMotion && !lowPower && appearance.motionEnabled
    }
    var body: some View {
        TimelineView(.animation(minimumInterval: DesignTokens.Motion.frameInterval, paused: !animating)) { timeline in
            let elapsed = animating ? timeline.date.timeIntervalSince(epoch) : 0
            Canvas(opaque: false, rendersAsynchronously: false) { context, size in
                draw(in: &context, size: size, elapsed: elapsed)
            }
        }
        .aspectRatio(1, contentMode: .fit)
        .accessibilityHidden(true)
        .onAppear { epoch = Date(); visible = true }
        .onDisappear { visible = false }
        .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)) { _ in
            lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        }
    }

    private func draw(in context: inout GraphicsContext, size: CGSize, elapsed: TimeInterval) {
        let side = min(size.width, size.height)
        let center = CGPoint(x: size.width / 2, y: size.height / 2)
        let breath = 1 + sin(elapsed * .pi * 2 / DesignTokens.Motion.breathPeriod) * DesignTokens.Motion.breathAmplitude
        let radius = side * DesignTokens.Sphere.diameterRatio / 2 * breath
        let bounds = CGRect(x: center.x - radius, y: center.y - radius, width: radius * 2, height: radius * 2)
        let glass = Path(ellipseIn: bounds)
        let intensity = min(1, max(0, appearance.illumination.isFinite ? appearance.illumination : 0))
        let orbit = elapsed * .pi * 2 / DesignTokens.Motion.orbitPeriod

        context.fill(glass, with: .radialGradient(Gradient(colors: [appearance.tint.opacity(0.035),
            DesignTokens.Color.glass.opacity(0.015), appearance.tint.opacity(0.12)]),
            center: CGPoint(x: center.x - radius * 0.4, y: center.y - radius * 0.5), startRadius: 0, endRadius: radius * 2))

        var interior = context
        interior.clip(to: glass)
        for index in 0..<DesignTokens.Sphere.filamentCount {
            let offset = Double(index) / Double(DesignTokens.Sphere.filamentCount)
            let sway = sin(orbit + offset * .pi * 2) * radius * 0.12
            var curve = Path()
            curve.move(to: CGPoint(x: center.x - radius, y: center.y - radius * (0.72 - offset)))
            curve.addCurve(to: CGPoint(x: center.x + radius, y: center.y + radius * (0.4 - offset)),
                control1: CGPoint(x: center.x + radius * 0.9, y: center.y - radius + sway),
                control2: CGPoint(x: center.x - radius * 0.8, y: center.y + radius + sway))
            interior.stroke(curve, with: .color(appearance.tint.opacity(intensity * 0.12)), lineWidth: side * 0.018)
            interior.stroke(curve, with: .color(appearance.tint.opacity(intensity * 0.85)), lineWidth: side * 0.003)
            interior.stroke(curve, with: .color(DesignTokens.Color.glass.opacity(intensity * 0.35)), lineWidth: side * 0.001)
        }
        for index in 0..<DesignTokens.Sphere.interiorCount {
            let fraction = Double(index) / Double(DesignTokens.Sphere.interiorCount)
            let angle = fraction * 2.399963229728653 * Double(DesignTokens.Sphere.interiorCount) + orbit * 0.4
            let reach = sqrt(fraction) * radius * 0.9
            dot(in: &interior, at: CGPoint(x: center.x + cos(angle) * reach,
                y: center.y + sin(angle) * reach * 0.8), side: side, intensity: intensity)
        }
        // External halo remains outside the clipped glass: one hybrid identity.
        for index in 0..<DesignTokens.Sphere.haloCount {
            let angle = Double(index) / Double(DesignTokens.Sphere.haloCount) * .pi * 2 + orbit
            let reach = radius * (1.13 + 0.06 * sin(Double(index) * 1.7 + orbit))
            dot(in: &context, at: CGPoint(x: center.x + cos(angle) * reach,
                y: center.y + sin(angle) * reach), side: side, intensity: intensity * 0.8)
        }
        context.stroke(glass, with: .linearGradient(Gradient(colors: [DesignTokens.Color.glass.opacity(DesignTokens.Sphere.rimOpacity),
            .clear, appearance.tint.opacity(0.20), DesignTokens.Color.glass.opacity(0.25)]),
            startPoint: bounds.origin, endPoint: CGPoint(x: bounds.maxX, y: bounds.maxY)), lineWidth: side * 0.004)
        var highlight = Path()
        highlight.addArc(center: center, radius: radius * 0.95, startAngle: .degrees(205), endAngle: .degrees(285), clockwise: false)
        context.stroke(highlight, with: .color(DesignTokens.Color.glass.opacity(DesignTokens.Sphere.reflectionOpacity)),
                       style: StrokeStyle(lineWidth: side * 0.024, lineCap: .round))
        var glint = Path()
        glint.addArc(center: center, radius: radius * 0.91, startAngle: .degrees(310), endAngle: .degrees(340), clockwise: false)
        context.stroke(glint, with: .color(DesignTokens.Color.glass.opacity(0.2)),
                       style: StrokeStyle(lineWidth: side * 0.045, lineCap: .round))
    }
    private func dot(in context: inout GraphicsContext, at point: CGPoint, side: CGFloat, intensity: Double) {
        let diameter = side * 0.007
        context.fill(Path(ellipseIn: CGRect(x: point.x - diameter * 2, y: point.y - diameter * 2,
            width: diameter * 4, height: diameter * 4)), with: .color(appearance.tint.opacity(intensity * 0.07)))
        context.fill(Path(ellipseIn: CGRect(x: point.x - diameter / 2, y: point.y - diameter / 2,
            width: diameter, height: diameter)), with: .color(appearance.tint.opacity(intensity)))
    }
}
