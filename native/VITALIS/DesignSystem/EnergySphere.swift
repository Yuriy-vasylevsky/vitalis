import SwiftUI
import UIKit

/// The render server animates persistent layers; SwiftUI updates only values and lifecycle.
struct VitalisBubbleField: View {
    let recovery: String
    let sleep: String
    var openSleep: (() -> Void)?
    var stress = "—"
    var stressTitle = "Стрес"
    var openStress: (() -> Void)?
    var energy = "—"
    var openEnergy: (() -> Void)?
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase
    @State private var visible = false
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
    @State private var unavailable: String?
    private var animating: Bool { visible && scenePhase == .active && !reduceMotion && !lowPower }
    private let mint = Color(red: 0.48, green: 0.94, blue: 0.68)
    private let blue = Color(red: 0.43, green: 0.79, blue: 0.97)
    private let gold = Color(red: 0.91, green: 0.83, blue: 0.44)
    private let violet = Color(red: 0.76, green: 0.55, blue: 0.95)

    var body: some View {
        GeometryReader { geometry in
            let width = geometry.size.width
            ZStack {
                bubble(value: recovery, title: "Recovery", symbol: nil, tint: mint, diameter: width * 0.60, phase: 0)
                    .position(x: geometry.size.width * 0.30, y: geometry.size.height * 0.43)
                Button { openSleep?() } label: {
                    bubble(value: sleep, title: "Сон", symbol: "moon", tint: blue, diameter: width * 0.40, phase: 1.8)
                }.buttonStyle(.plain)
                    .accessibilityLabel("Сон, \(sleep). Відкрити деталі")
                    .position(x: geometry.size.width * 0.76, y: geometry.size.height * 0.21)
                Button { openStress?() } label: {
                    bubble(value: stress, title: stressTitle, symbol: "bolt", tint: gold, diameter: width * 0.43, phase: 3.7)
                }.buttonStyle(.plain)
                    .accessibilityLabel("\(stressTitle), \(stress). Відкрити деталі")
                    .position(x: geometry.size.width * 0.76, y: geometry.size.height * 0.68)
                Button { openEnergy?() } label: {
                    bubble(value: energy, title: "Енергія", symbol: "heart", tint: violet, diameter: width * 0.36, phase: 5.2)
                }.buttonStyle(.plain)
                    .accessibilityLabel("Енергія, \(energy). Відкрити деталі")
                    .position(x: geometry.size.width * 0.28, y: geometry.size.height * 0.86)
            }
        }
        .aspectRatio(1 / 1.34, contentMode: .fit)
        .onAppear { visible = true }
        .onDisappear { visible = false }
        .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)) { _ in
            lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        }
        .alert(unavailable ?? "", isPresented: Binding(get: { unavailable != nil }, set: { if !$0 { unavailable = nil } })) {
            Button("Зрозуміло", role: .cancel) { unavailable = nil }
        } message: { Text("Цей показник ще не розраховується. Тут з’явиться твоє значення після реалізації алгоритму.") }
    }
    private func bubble(value: String, title: String, symbol: String?, tint: Color, diameter: CGFloat, phase: Double) -> some View {
        BubbleSurface(value: value, title: title, symbol: symbol, tint: UIColor(tint), phase: phase, animating: animating)
        .frame(width: diameter, height: diameter)
        .contentShape(Circle())
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("\(title), \(value)")
    }
}

/// Owns animation definitions and local time, so detached/recreated render animations can recover.
@MainActor
private final class PersistentLayerPlayback {
    private struct Entry {
        weak var layer: CALayer?
        let key: String
        let animation: CAAnimation
    }
    private let root: CALayer
    private var entries: [Entry] = []
    private var requested = false
    private var attached = false
    private var appActive = true
    private var paused = true
    private var timer: Timer?
    init(root: CALayer) {
        self.root = root
        // Nonzero origin avoids Core Animation's special automatic beginTime == 0 behavior.
        root.speed = 0; root.beginTime = 0; root.timeOffset = 1
    }
    deinit { timer?.invalidate() }
    func setRequested(_ value: Bool) { requested = value; reconcile() }
    func setAttached(_ value: Bool) { attached = value; reconcile() }
    func setAppActive(_ value: Bool) { appActive = value; reconcile() }
    func install(_ animation: CAAnimation, on layer: CALayer, key: String) {
        let definition = animation.copy() as! CAAnimation
        definition.beginTime = layer.convertTime(CACurrentMediaTime(), from: nil)
        definition.isRemovedOnCompletion = false
        entries.removeAll { $0.layer === layer && $0.key == key }
        entries.append(Entry(layer: layer, key: key, animation: definition))
        layer.add(definition, forKey: key)
    }
    func clear() {
        for entry in entries { entry.layer?.removeAnimation(forKey: entry.key) }
        entries.removeAll()
    }
    func repair() {
        guard requested && attached && appActive else { return }
        for entry in entries {
            guard let layer = entry.layer, layer.animation(forKey: entry.key) == nil else { continue }
            // Same original beginTime: repair continues the existing phase instead of restarting.
            layer.add(entry.animation, forKey: entry.key)
        }
    }
    private func reconcile() {
        let active = requested && attached && appActive
        CATransaction.begin(); CATransaction.setDisableActions(true)
        if active && paused {
            let saved = root.timeOffset
            root.speed = 1; root.timeOffset = 0; root.beginTime = 0
            root.beginTime = root.convertTime(CACurrentMediaTime(), from: nil) - saved
            paused = false
        } else if !active && !paused {
            let saved = root.convertTime(CACurrentMediaTime(), from: nil)
            root.speed = 0; root.timeOffset = saved
            paused = true
        }
        CATransaction.commit()
        if active {
            repair()
            if timer == nil {
                let check = Timer(timeInterval: 3, repeats: true) { [weak self] _ in
                    Task { @MainActor [weak self] in self?.repair() }
                }
                RunLoop.main.add(check, forMode: .common)
                timer = check
            }
        } else {
            timer?.invalidate(); timer = nil
        }
    }
}

/// UIKit attachment and application events supplement SwiftUI's visibility/environment updates.
private class AnimatedLayerHost: UIView {
    var animationRoot: CALayer { layer }
    private(set) lazy var playback = PersistentLayerPlayback(root: animationRoot)
    private var observations: [NSObjectProtocol] = []
    override init(frame: CGRect) {
        super.init(frame: frame)
        for name in [UIApplication.didBecomeActiveNotification, UIApplication.willResignActiveNotification, UIApplication.didEnterBackgroundNotification] {
            observations.append(NotificationCenter.default.addObserver(forName: name, object: nil, queue: .main) { [weak self] notification in
                let active = notification.name == UIApplication.didBecomeActiveNotification
                Task { @MainActor [weak self] in self?.playback.setAppActive(active) }
            })
        }
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) is unsupported") }
    deinit { for observation in observations { NotificationCenter.default.removeObserver(observation) } }
    override func didMoveToWindow() {
        super.didMoveToWindow()
        playback.setAppActive(UIApplication.shared.applicationState == .active)
        playback.setAttached(window != nil)
    }
    func setRunning(_ active: Bool) { playback.setRequested(active) }
}

/// Persistent UIKit backing: no TimelineView, per-frame SwiftUI state or Canvas rendering.
private struct BubbleSurface: UIViewRepresentable {
    let value: String
    let title: String
    let symbol: String?
    let tint: UIColor
    let phase: Double
    let animating: Bool
    func makeUIView(context: Context) -> BubbleSurfaceView { BubbleSurfaceView() }
    func updateUIView(_ view: BubbleSurfaceView, context: Context) {
        view.configure(value: value, title: title, symbol: symbol, tint: tint, phase: phase, animating: animating)
    }
    static func dismantleUIView(_ view: BubbleSurfaceView, coordinator: ()) { view.setRunning(false) }
}

private final class BubbleSurfaceView: AnimatedLayerHost {
    private let floating = UIView()
    private let number = UILabel()
    private let caption = UILabel()
    private let icon = UIImageView()
    private var glassLayers: [CALayer] = []
    private var builtSize = CGSize.zero
    private var color = UIColor.systemMint
    private var phase = 0.0
    private var symbol: String?
    override var animationRoot: CALayer { floating.layer }

    override init(frame: CGRect) {
        super.init(frame: frame)
        isUserInteractionEnabled = false
        backgroundColor = .clear
        floating.isUserInteractionEnabled = false
        addSubview(floating)
        floating.addSubview(number); floating.addSubview(caption); floating.addSubview(icon)
        number.textAlignment = .center; caption.textAlignment = .center
        number.adjustsFontSizeToFitWidth = true; number.minimumScaleFactor = 0.5
        number.textColor = UIColor.white.withAlphaComponent(0.94)
        icon.contentMode = .scaleAspectFit
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) is unsupported") }

    func configure(value: String, title: String, symbol: String?, tint: UIColor, phase: Double, animating: Bool) {
        number.text = value; caption.text = title
        if color != tint || self.symbol != symbol || self.phase != phase {
            color = tint; self.symbol = symbol; self.phase = phase
            builtSize = .zero
            setNeedsLayout()
        }
        setRunning(animating)
    }
    override func layoutSubviews() {
        super.layoutSubviews()
        guard bounds.size != builtSize, bounds.width > 0, bounds.height > 0 else { return }
        builtSize = bounds.size
        CATransaction.begin(); CATransaction.setDisableActions(true)
        floating.frame = bounds
        playback.clear()
        for layer in glassLayers { layer.removeFromSuperlayer() }; glassLayers.removeAll()
        floating.layer.removeAnimation(forKey: "float")
        let side = min(bounds.width, bounds.height)
        let center = CGPoint(x: side / 2, y: side / 2), radius = side * 0.47
        let orb = CGRect(x: center.x - radius, y: center.y - radius, width: radius * 2, height: radius * 2)
        let circle = UIBezierPath(ovalIn: orb).cgPath
        let backing = CAShapeLayer()
        backing.path = circle
        backing.fillColor = UIColor(red: 0.015, green: 0.031, blue: 0.027, alpha: 1).cgColor
        addGlass(backing)
        let glass = CAGradientLayer()
        glass.type = .radial; glass.frame = bounds
        glass.startPoint = CGPoint(x: 0.5, y: 0.5); glass.endPoint = CGPoint(x: 1, y: 1)
        glass.colors = [color.withAlphaComponent(0.02).cgColor, color.withAlphaComponent(0.025).cgColor,
                        color.withAlphaComponent(0.07).cgColor, color.withAlphaComponent(0.25).cgColor]
        glass.locations = [0, 0.56, 0.85, 1]
        let mask = CAShapeLayer(); mask.path = circle; glass.mask = mask
        addGlass(glass)
        let inside = CALayer(); inside.frame = bounds
        let clip = CAShapeLayer(); clip.path = circle; inside.mask = clip
        addGlass(inside)
        for index in 0..<7 {
            let fraction = Double(index) / 6
            func path(_ sway: Double) -> CGPath {
                let wave = UIBezierPath()
                wave.move(to: CGPoint(x: center.x - radius * 1.1, y: center.y + radius * (fraction * 0.35 - 0.25)))
                wave.addCurve(to: CGPoint(x: center.x + radius * 1.08, y: center.y + radius * (0.20 + fraction * 0.75)),
                    controlPoint1: CGPoint(x: center.x - radius * 0.20, y: center.y - radius * (1 - fraction * 0.50) + sway),
                    controlPoint2: CGPoint(x: center.x + radius * 0.12, y: center.y + radius * (1.45 - fraction * 1.35) + sway))
                return wave.cgPath
            }
            let wave = CAShapeLayer(); wave.path = path(-radius * 0.20)
            wave.fillColor = nil; wave.strokeColor = color.withAlphaComponent(0.40).cgColor
            wave.lineWidth = 0.65
            inside.addSublayer(wave)
            let flow = CABasicAnimation(keyPath: "path")
            flow.fromValue = path(-radius * 0.20); flow.toValue = path(radius * 0.20)
            flow.duration = 12 + fraction * 2; flow.autoreverses = true; flow.repeatCount = .infinity
            flow.timingFunction = CAMediaTimingFunction(name: .easeInEaseOut)
            flow.timeOffset = (phase + fraction) * 2
            playback.install(flow, on: wave, key: "flow")
        }
        let particles = CALayer(); particles.frame = bounds; inside.addSublayer(particles)
        for index in 0..<18 {
            let angle = Double(index) * 2.39996
            let reach = radius * sqrt(Double(index + 1) / 19) * 0.91
            let dot = CALayer()
            dot.frame = CGRect(x: center.x + cos(angle) * reach, y: center.y + sin(angle) * reach, width: 1.3, height: 1.3)
            dot.cornerRadius = 0.65; dot.backgroundColor = color.withAlphaComponent(0.40).cgColor
            particles.addSublayer(dot)
        }
        let orbit = CABasicAnimation(keyPath: "transform.rotation.z")
        orbit.fromValue = 0; orbit.toValue = Double.pi * 2
        orbit.duration = 260; orbit.repeatCount = .infinity
        orbit.timeOffset = phase * 20
        playback.install(orbit, on: particles, key: "orbit")
        let rim = CAShapeLayer(); rim.path = circle; rim.fillColor = nil
        rim.strokeColor = color.withAlphaComponent(0.52).cgColor; rim.lineWidth = 0.8
        addGlass(rim)
        let highlight = UIBezierPath(arcCenter: center, radius: radius * 0.94, startAngle: .pi * 205 / 180, endAngle: .pi * 273 / 180, clockwise: true)
        for (width, alpha) in [(0.055, 0.08), (0.038, 0.20), (0.020, 0.65)] {
            let shine = CAShapeLayer(); shine.path = highlight.cgPath; shine.fillColor = nil
            shine.strokeColor = color.withAlphaComponent(alpha).cgColor; shine.lineWidth = side * width; shine.lineCap = .round
            addGlass(shine)
        }
        let numberHeight = side * 0.25
        let numberY = symbol == nil ? side * 0.35 : side * 0.38
        number.font = .systemFont(ofSize: side * 0.21, weight: .ultraLight)
        number.frame = CGRect(x: side * 0.12, y: numberY, width: side * 0.76, height: numberHeight)
        caption.font = .systemFont(ofSize: max(12, side * 0.064), weight: .regular)
        caption.textColor = color.withAlphaComponent(0.95)
        caption.frame = CGRect(x: side * 0.10, y: numberY + numberHeight + 2, width: side * 0.8, height: 22)
        icon.image = symbol.flatMap { UIImage(systemName: $0, withConfiguration: UIImage.SymbolConfiguration(pointSize: side * 0.12, weight: .ultraLight)) }
        icon.tintColor = color
        icon.frame = CGRect(x: side * 0.43, y: side * 0.20, width: side * 0.14, height: side * 0.14)
        let drift = CAKeyframeAnimation(keyPath: "position")
        drift.path = UIBezierPath(ovalIn: CGRect(x: center.x - 3, y: center.y - 4, width: 6, height: 8)).cgPath
        drift.calculationMode = .paced; drift.duration = 24; drift.repeatCount = .infinity
        drift.timeOffset = phase / (.pi * 2) * 24
        playback.install(drift, on: floating.layer, key: "float")
        CATransaction.commit()
    }
    private func addGlass(_ layer: CALayer) {
        floating.layer.insertSublayer(layer, below: number.layer)
        glassLayers.append(layer)
    }
}

/// The helix turns on persistent layers, independent of SwiftUI layout and bubble rendering.
struct VitalisAtmosphere: View {
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scenePhase
    @State private var visible = false
    @State private var lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
    var body: some View {
        GeometryReader { proxy in
            ZStack {
                Color(red: 0.015, green: 0.031, blue: 0.027)
                RadialGradient(colors: [DesignTokens.Color.accent.opacity(0.075), .clear], center: .init(x: 0.15, y: 0.42), startRadius: 0, endRadius: proxy.size.width * 0.8)
                DNAHelixSurface(animating: visible && scenePhase == .active && !reduceMotion && !lowPower)
            }
        }
        .ignoresSafeArea().allowsHitTesting(false).accessibilityHidden(true)
        .onAppear { visible = true }
        .onDisappear { visible = false }
        .onReceive(NotificationCenter.default.publisher(for: .NSProcessInfoPowerStateDidChange)) { _ in
            lowPower = ProcessInfo.processInfo.isLowPowerModeEnabled
        }
    }
}

private struct DNAHelixSurface: UIViewRepresentable {
    let animating: Bool
    func makeUIView(context: Context) -> DNAHelixView { DNAHelixView() }
    func updateUIView(_ view: DNAHelixView, context: Context) { view.setRunning(animating) }
    static func dismantleUIView(_ view: DNAHelixView, coordinator: ()) { view.setRunning(false) }
}

private final class DNAHelixView: AnimatedLayerHost {
    private let helix = CALayer()
    private var builtSize = CGSize.zero
    override var animationRoot: CALayer { helix }
    override init(frame: CGRect) {
        super.init(frame: frame)
        isUserInteractionEnabled = false
        backgroundColor = .clear
        layer.addSublayer(helix)
    }
    required init?(coder: NSCoder) { fatalError("init(coder:) is unsupported") }
    override func layoutSubviews() {
        super.layoutSubviews()
        guard bounds.size != builtSize, bounds.width > 0, bounds.height > 0 else { return }
        builtSize = bounds.size
        CATransaction.begin(); CATransaction.setDisableActions(true)
        helix.frame = bounds
        playback.clear()
        helix.sublayers?.forEach { $0.removeFromSuperlayer() }
        let width = bounds.width, height = bounds.height
        let length = hypot(width * 1.4, height * 0.36)
        let normal = CGPoint(x: height * 0.36 / length, y: width * 1.4 / length)
        let teal = UIColor(red: 0.22, green: 0.82, blue: 0.63, alpha: 1)
        func pair(_ t: Double, _ angle: Double) -> (CGPoint, CGPoint) {
            let center = CGPoint(x: width * (-0.2 + 1.4 * t), y: height * (0.62 - 0.36 * t))
            let reach = cos(t * .pi * 4.2 + angle) * width * 0.12
            return (CGPoint(x: center.x + normal.x * reach, y: center.y + normal.y * reach),
                    CGPoint(x: center.x - normal.x * reach, y: center.y - normal.y * reach))
        }
        // Build all geometry once. Each frame has the same path topology for smooth interpolation.
        var strands: [[CGPath]] = [[], []]
        var rungs: [CGPath] = [], beads: [CGPath] = []
        for frame in 0...48 {
            let angle = Double(frame) / 48 * .pi * 2
            for strand in 0..<2 {
                let path = UIBezierPath()
                for index in 0...240 {
                    let points = pair(Double(index) / 240, angle)
                    let point = strand == 0 ? points.0 : points.1
                    if index == 0 { path.move(to: point) } else { path.addLine(to: point) }
                }
                strands[strand].append(path.cgPath)
            }
            let links = UIBezierPath(), dots = UIBezierPath()
            for index in 0...46 {
                let points = pair(Double(index) / 46, angle)
                links.move(to: points.0); links.addLine(to: points.1)
                for point in [points.0, points.1] {
                    dots.append(UIBezierPath(ovalIn: CGRect(x: point.x - 1.4, y: point.y - 1.4, width: 2.8, height: 2.8)))
                }
            }
            rungs.append(links.cgPath); beads.append(dots.cgPath)
        }
        func add(_ paths: [CGPath], alpha: CGFloat, width: CGFloat, fill: Bool = false) {
            let shape = CAShapeLayer(); shape.path = paths[0]
            shape.strokeColor = fill ? nil : teal.withAlphaComponent(alpha).cgColor
            shape.fillColor = fill ? teal.withAlphaComponent(alpha).cgColor : nil
            shape.lineWidth = width; shape.lineJoin = .round
            helix.addSublayer(shape)
            let turn = CAKeyframeAnimation(keyPath: "path")
            turn.values = paths; turn.duration = 40; turn.repeatCount = .infinity
            turn.calculationMode = .linear
            playback.install(turn, on: shape, key: "helixTurn")
        }
        add(rungs, alpha: 0.065, width: 1)
        for strand in strands {
            add(strand, alpha: 0.022, width: 13)
            add(strand, alpha: 0.045, width: 5)
            add(strand, alpha: 0.13, width: 1)
        }
        add(beads, alpha: 0.18, width: 0, fill: true)
        CATransaction.commit()
    }
}
