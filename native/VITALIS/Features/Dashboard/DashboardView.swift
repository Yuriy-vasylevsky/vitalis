import SwiftUI

struct DashboardView: View {
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize
    @State private var selectedMetric: HealthMonitorItem?
    let state: DashboardState
    var refreshing = false
    var refresh: (() -> Void)?
    var recalculate: (() -> Void)?
    var sleep: (() -> Void)?
    var sleepSummary = "—"
    var syncStatus = ""
    var selectDate: (() -> Void)?
    var stressValue = "—"
    var stressTitle = "Стрес"
    var stressNote = ""
    var openStress: (() -> Void)?
    var energyValue = "—"
    var openEnergy: (() -> Void)?

    private var recoveryHeading: String {
        guard let value = state.recoveryValue else { return "Знайомимося з твоїм ритмом" }
        if value >= 80 { return "Високе відновлення" }
        if value >= 50 { return "Помірне відновлення" }
        return "Час для відновлення"
    }
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .top) {
                    Button { selectDate?() } label: {
                        HStack(spacing: 8) {
                            Text("Сьогодні").font(.system(.title3, design: .rounded))
                            Image(systemName: "chevron.down").font(.system(size: 12, weight: .medium))
                        }
                        .foregroundStyle(DesignTokens.Color.accent)
                        .frame(minHeight: 44)
                    }
                    .buttonStyle(.plain)
                    .disabled(selectDate == nil)
                    .accessibilityHint("Вибір інших дат з’явиться пізніше")
                    Spacer()
                    if let refresh {
                        Button(action: refresh) {
                            Group {
                                if refreshing { ProgressView().tint(DesignTokens.Color.accent) }
                                else { Image(systemName: "arrow.triangle.2.circlepath").font(.system(size: 17, weight: .light)) }
                            }.frame(width: 44, height: 44)
                        }.buttonStyle(.plain).foregroundStyle(DesignTokens.Color.accent.opacity(0.8))
                            .disabled(refreshing).accessibilityLabel(refreshing ? "Оновлення даних" : "Оновити показники")
                    }
                }
                VitalisBubbleField(recovery: state.scoreText, sleep: sleepSummary, openSleep: sleep, stress: stressValue, stressTitle: stressTitle, openStress: openStress, energy: energyValue, openEnergy: openEnergy)
                    .padding(.top, 8).padding(.bottom, 26)
                if !stressNote.isEmpty {
                    Text(stressNote).font(.caption).foregroundStyle(.secondary).padding(.bottom, 16)
                }
                VStack(alignment: .leading, spacing: 10) {
                    Text("ТВІЙ СТАН").font(.system(size: 10, weight: .medium)).tracking(4)
                        .foregroundStyle(DesignTokens.Color.accent.opacity(0.55))
                    Text(recoveryHeading).font(.system(.title2, design: .rounded).weight(.light))
                }.padding(.bottom, 20)
                if let recalculate {
                    Button(action: recalculate) {
                        Label("Уточнено нічні дані · перерахувати", systemImage: "arrow.clockwise")
                            .font(.subheadline).padding(.vertical, 14)
                    }.tint(DesignTokens.Color.accent)
                }
                if !state.monitor.isEmpty {
                    Text("Монітор здоров’я")
                        .font(.system(.title3, design: .rounded).weight(.medium))
                        .padding(.top, 26).padding(.bottom, 6)
                    Text("Зелена зона — твій звичний діапазон")
                        .font(.caption2).foregroundStyle(.white.opacity(0.45)).padding(.bottom, 16)
                    LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12), count: dynamicTypeSize.isAccessibilitySize ? 1 : 2), spacing: 12) {
                        ForEach(state.monitor) { item in
                            Button {
                                if item.id == "sleep" { sleep?() }
                                else { selectedMetric = item }
                            } label: { HealthMonitorCard(item: item) }
                            .buttonStyle(.plain)
                            .accessibilityLabel("\(item.title), \(item.value) \(item.unit), \(item.rangeCaption)")
                        }
                    }
                }
                if !syncStatus.isEmpty {
                    Text(syncStatus).font(.caption2).foregroundStyle(.white.opacity(0.35))
                        .padding(.top, 12).accessibilityAddTraits(.updatesFrequently)
                }
                Text("Експериментальна оцінка самопочуття")
                    .font(.caption2).foregroundStyle(.white.opacity(0.30)).padding(.top, 10)
            }
            .padding(.horizontal, 24).padding(.top, 8).padding(.bottom, 24)
            .frame(maxWidth: 540).frame(maxWidth: .infinity)
        }
        .background(VitalisAtmosphere())
        .foregroundStyle(DesignTokens.Color.text)
        .toolbar(.hidden, for: .navigationBar)
        .sheet(item: $selectedMetric) { item in
            NavigationStack {
                VStack(alignment: .leading, spacing: 20) {
                    Label(item.title, systemImage: item.symbol).font(.title2)
                    HStack(alignment: .firstTextBaseline) {
                        Text(item.value).font(.system(size: 48, weight: .light, design: .rounded))
                        Text(item.unit).foregroundStyle(.secondary)
                    }
                    Text(item.caption).foregroundStyle(DesignTokens.Color.accent)
                    if let range = item.range {
                        Text("Особистий діапазон: \(range.lower.formatted(.number.precision(.fractionLength(1))))–\(range.upper.formatted(.number.precision(.fractionLength(1)))) \(item.unit)").font(.subheadline)
                        Text("За \(range.days) попередніми днями або ночами. Зелена зона описує звичні для тебе значення, а не медичну норму.").font(.caption).foregroundStyle(.secondary)
                    } else if item.numericValue != nil {
                        Text("Потрібно щонайменше 7 попередніх придатних днів або ночей того самого джерела для особистого діапазону.").font(.caption).foregroundStyle(.secondary)
                    }
                    Text(item.detail).font(.subheadline).foregroundStyle(.secondary)
                    Spacer()
                }.padding(24).frame(maxWidth: .infinity, alignment: .leading)
                    .background(DesignTokens.Color.background)
                    .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Готово") { selectedMetric = nil } } }
            }.presentationDetents([.medium, .large]).presentationDragIndicator(.visible)
        }
    }
}

private struct HealthMonitorCard: View {
    let item: HealthMonitorItem
    private var outsideRange: Bool {
        guard let value = item.numericValue, let range = item.range else { return false }
        return value < range.lower || value > range.upper
    }
    private var tint: Color {
        switch item.style {
        case .cyan: return Color(red: 0.35, green: 0.85, blue: 0.94)
        case .green: return Color(red: 0.40, green: 0.91, blue: 0.63)
        case .gold: return Color(red: 0.84, green: 0.80, blue: 0.48)
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(item.title).font(.caption).foregroundStyle(.white.opacity(0.78))
                .lineLimit(2).frame(maxWidth: .infinity, minHeight: 32, alignment: .topLeading)
            HStack(spacing: 10) {
                MonitorSilk(tint: tint, symbol: item.symbol)
                    .frame(width: 30, height: 49).accessibilityHidden(true)
                VStack(alignment: .leading, spacing: 2) {
                    value
                    unit
                }.frame(maxWidth: .infinity, minHeight: 52, alignment: .leading)
            }
            rangeTracker
        }
        .padding(14)
        .frame(maxWidth: .infinity, minHeight: 174, alignment: .topLeading)
        .background {
            RoundedRectangle(cornerRadius: 20).fill(Color(red: 0.02, green: 0.065, blue: 0.055).opacity(0.96))
            RoundedRectangle(cornerRadius: 20).fill(LinearGradient(colors: [tint.opacity(0.13), .clear, tint.opacity(0.08)], startPoint: .topLeading, endPoint: .bottomTrailing))
            RoundedRectangle(cornerRadius: 20).fill(RadialGradient(colors: [tint.opacity(0.14), .clear], center: .bottomLeading, startRadius: 0, endRadius: 100))
        }
        .overlay {
            RoundedRectangle(cornerRadius: 20).stroke(LinearGradient(stops: [
                .init(color: tint.opacity(0.9), location: 0), .init(color: tint.opacity(0.16), location: 0.35),
                .init(color: tint.opacity(0.12), location: 0.65), .init(color: tint.opacity(0.65), location: 1)],
                startPoint: .topLeading, endPoint: .bottomTrailing), lineWidth: 0.8)
        }
        .shadow(color: tint.opacity(0.08), radius: 8, y: 2)
        .contentShape(RoundedRectangle(cornerRadius: 20))
    }
    private var rangeTracker: some View {
        VStack(alignment: .leading, spacing: 5) {
            GeometryReader { proxy in
                let length = max(0, proxy.size.width - 10)
                ZStack(alignment: .leading) {
                    Capsule().fill(.white.opacity(0.10)).frame(height: 4).padding(.horizontal, 5)
                    if let value = item.numericValue, let range = item.range, let positions = range.position(of: value) {
                        Capsule().fill(DesignTokens.Color.accent.opacity(0.70))
                            .frame(width: length * (positions.normalEnd - positions.normalStart), height: 5)
                            .offset(x: 5 + length * positions.normalStart)
                        Circle().fill(value >= range.lower && value <= range.upper ? Color.white : Color.orange)
                            .frame(width: 9, height: 9)
                            .overlay(Circle().stroke(Color.black.opacity(0.5), lineWidth: 1))
                            .offset(x: length * positions.marker + 0.5)
                    }
                }.frame(height: 12)
            }.frame(height: 12).accessibilityHidden(true)
            Text(item.rangeCaption).font(.system(size: 10))
                .foregroundStyle(item.range == nil ? .white.opacity(0.42) : outsideRange ? .orange.opacity(0.9) : DesignTokens.Color.accent.opacity(0.9))
                .lineLimit(2).frame(maxWidth: .infinity, minHeight: 24, alignment: .topLeading)
        }
    }
    private var value: some View {
        Text(item.value).font(.system(size: 25, weight: .light, design: .rounded))
            .monospacedDigit().foregroundStyle(.white.opacity(0.95)).lineLimit(1)
    }
    private var unit: some View { Text(item.unit).font(.caption2).foregroundStyle(tint.opacity(0.75)) }
}

/// Decorative silk, not a measured physiological waveform. Static to preserve animation headroom.
private struct MonitorSilk: View {
    let tint: Color
    let symbol: String
    var body: some View {
        ZStack {
            Canvas { context, size in
                for index in 0..<9 {
                    let fraction = Double(index) / 8
                    var path = Path()
                    path.move(to: CGPoint(x: 0, y: size.height * (0.38 + fraction * 0.12)))
                    path.addCurve(to: CGPoint(x: size.width, y: size.height * (0.45 + fraction * 0.14)),
                        control1: CGPoint(x: size.width * 0.35, y: size.height * (1.03 - fraction * 0.18)),
                        control2: CGPoint(x: size.width * 0.55, y: size.height * (-0.18 + fraction * 0.45)))
                    context.stroke(path, with: .linearGradient(Gradient(colors: [tint.opacity(0.08), tint.opacity(0.85), tint.opacity(0.15)]),
                        startPoint: .zero, endPoint: CGPoint(x: size.width, y: size.height)), lineWidth: 0.7)
                }
            }
            Image(systemName: symbol).font(.system(size: 13, weight: .light)).foregroundStyle(tint.opacity(0.85))
                .offset(y: -24)
        }
    }
}
