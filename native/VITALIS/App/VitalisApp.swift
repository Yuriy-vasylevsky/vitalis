import SwiftUI
import VitalisCore
import HealthKit
import CryptoKit
import Charts
import UserNotifications

@main
struct VitalisApp: App {
    @StateObject private var healthConnection = AppleHealthConnection()
    @Environment(\.scenePhase) private var scenePhase
    var body: some Scene {
        WindowGroup {
            RootView()
                .environmentObject(healthConnection)
                .preferredColorScheme(.dark)
                .task { await healthConnection.activate() }
                .onChange(of: scenePhase) { _, phase in
                    if phase == .active { Task { await healthConnection.activate() } }
                    else { healthConnection.pauseAutomaticUpdates() }
                }
        }
    }
}

/// Composition root only. Presentation never reaches into storage or HealthKit.
struct RootView: View {
    @State private var tab: AppTab = .today

    var body: some View {
        TabView(selection: $tab) {
            NavigationStack { ConnectedDashboardView().toolbar(.hidden, for: .tabBar) }
                .tabItem { Label("Сьогодні", systemImage: "circle.circle") }.tag(AppTab.today)
            NavigationStack { LiveHistoryView().toolbar(.hidden, for: .tabBar) }
            .tabItem { Label("Історія", systemImage: "chart.xyaxis.line") }.tag(AppTab.history)
            NavigationStack { SettingsView().toolbar(.hidden, for: .tabBar) }
                .tabItem { Label("Профіль", systemImage: "person.crop.circle") }.tag(AppTab.profile)
        }
        .tint(DesignTokens.Color.accent)
        .onReceive(NotificationCenter.default.publisher(for: Notification.Name("vitalis.openStress"))) { _ in tab = .today }
        .safeAreaInset(edge: .bottom, spacing: 0) {
            HStack(spacing: 4) {
                tabButton(.today, title: "Сьогодні", symbol: "circle.inset.filled")
                tabButton(.history, title: "Історія", symbol: "chart.xyaxis.line")
                tabButton(.profile, title: "Профіль", symbol: "person")
            }
            .padding(7)
            .background {
                Capsule().fill(Color(red: 0.045, green: 0.075, blue: 0.065).opacity(0.96))
            }
            .overlay(Capsule().stroke(.white.opacity(0.17), lineWidth: 0.7))
            .padding(.horizontal, 24).padding(.top, 4).padding(.bottom, 14)
            .frame(maxWidth: 540).frame(maxWidth: .infinity)
        }
        .ignoresSafeArea(.container, edges: .bottom)
    }
    private func tabButton(_ item: AppTab, title: String, symbol: String) -> some View {
        Button { tab = item } label: {
            VStack(spacing: 5) {
                Image(systemName: symbol).font(.system(size: 22, weight: tab == item ? .semibold : .light))
                Text(title).font(.caption).tracking(0.3)
            }
            .foregroundStyle(tab == item ? DesignTokens.Color.accent : .white.opacity(0.70))
            .frame(maxWidth: .infinity).frame(minHeight: 58)
            .background {
                if tab == item {
                    Capsule().fill(LinearGradient(colors: [DesignTokens.Color.accent.opacity(0.23), DesignTokens.Color.accent.opacity(0.05)], startPoint: .bottomLeading, endPoint: .topTrailing))
                        .overlay(Capsule().stroke(DesignTokens.Color.accent.opacity(0.12), lineWidth: 0.5))
                }
            }
            .contentShape(Capsule())
        }.buttonStyle(.plain).accessibilityAddTraits(tab == item ? .isSelected : [])
    }
}

private enum AppTab: Hashable { case today, history, profile }

private struct ConnectedDashboardView: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    @State private var showSleep = false
    @State private var showEnergy = false
    @State private var confirmRecalculation = false
    @State private var stressDisplayTime = Date()
    var body: some View {
        let result = connection.fixedRecovery?.result ?? connection.currentRecovery
        let displayTime = max(stressDisplayTime, Date())
        let freshStress = connection.stressReport?.current(at: displayTime)
        let displayedStress = freshStress ?? connection.stressReport?.lastAvailable(at: displayTime, calendar: .current)

        DashboardView(state: DashboardState(
            title: "Сьогодні",
            dateContext: connection.fixedRecovery.map { "Recovery за \($0.day.formatted(date: .abbreviated, time: .omitted)) · зафіксовано \($0.fixedAt.formatted(date: .omitted, time: .shortened))" }
                ?? "Очікуємо перший розрахунок Recovery",
            scoreText: formattedScore(result?.value),
            scoreExplanation: result?.value == nil
                ? "Для Recovery потрібні нічний HRV, пульс спокою, останній сон та ≥7 придатних попередніх ночей."
                : (connection.fixedRecovery == nil ? "Оцінка ще не зафіксована. " : "Recovery зафіксовано на день. ")
                    + (connection.nightDataChanged ? "Нічні дані уточнено. Бал збережено; перерахунок лише за твоїм підтвердженням." : "Денні вимірювання оновлюються окремо. Не медичний показник."),
            recoveryText: result.map { value in
                let dates = value.components.map { "\(componentTitle($0.name)): \($0.baselineCount) днів" }.joined(separator: " · ")
                return (value.shortBaseline ? "Короткий baseline — оцінка попередня. " : "Порівняння з попередніми 28 днями. ") + dates
            } ?? "Очікуємо дані Apple Health.",
            historyExplanation: result.map {
                "Пульс спокою: \($0.windowStart.formatted(date: .abbreviated, time: .shortened)) — \($0.asOf.formatted(date: .abbreviated, time: .shortened)). Регулярність сну не блокує добовий Recovery."
            } ?? "Нічний HRV і останній сон; не потрібно чекати завершення сьогоднішнього дня.",
            measurements: measurementRows(connection.currentRecovery), recoveryValue: result?.value,
            monitor: monitorItems()),
            refreshing: connection.busy || connection.analyticsBusy,
            refresh: { Task { await connection.connect() } },
            recalculate: connection.nightDataChanged && !connection.busy && !connection.analyticsBusy ? { confirmRecalculation = true } : nil,
            sleep: { showSleep = true },
            sleepSummary: connection.sleepDetail.map {
                let minutes = Int(($0.asleepSeconds / 60).rounded())
                return String(format: "%d:%02d", minutes / 60, minutes % 60)
            } ?? "—",
            syncStatus: connection.busy ? connection.status : connection.lastRead.map { "Оновлено \($0.formatted(date: .omitted, time: .shortened))" } ?? "",
            stressValue: (displayedStress?.estimateKind == .preliminary ? "≈" : "") + formattedScore(displayedStress?.score),
            stressTitle: displayedStress.map { "Стрес · \($0.measuredAt.formatted(date: .omitted, time: .shortened))" } ?? "Стрес",
            stressNote: freshStress == nil && displayedStress != nil ? "Показано останню оцінку стресу за сьогодні. Свіжої оцінки зараз немає."
                : (freshStress?.estimateKind == .preliminary ? "Попередня оцінка за новим пульсом і старішим HRV. Натисни кульку, щоб переглянути час вимірювань." : ""),


            openStress: { connection.showStressDetails = true },
            energyValue: formattedScore(connection.energy(at: stressDisplayTime)?.value),
            openEnergy: { showEnergy = true })
        .onReceive(Timer.publish(every: 60, on: .main, in: .common).autoconnect()) { stressDisplayTime = $0 }
        .sheet(isPresented: $showEnergy) { NavigationStack { DayEnergyDetail() } }
        .sheet(isPresented: $connection.showStressDetails) { NavigationStack { DayStressDetail() } }
        .sheet(isPresented: $showSleep) {
            NavigationStack {
                SleepDetailView(detail: connection.sleepDetail)
                    .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Готово") { showSleep = false } } }
            }
        }
        .confirmationDialog("Перерахувати за уточненими даними? Поточний ранковий бал буде замінено новою збереженою версією.", isPresented: $confirmRecalculation, titleVisibility: .visible) {
            Button("Перерахувати Recovery") { Task { await connection.recalculateFixedRecovery() } }
            Button("Залишити ранковий бал", role: .cancel) {}
        }
    }
    private func measurementRows(_ result: CurrentRecovery?) -> [String] {
        guard let result else { return [] }
        var rows = result.components.filter { $0.name != "duration" }.map { part in
            let unit = part.name == "hrv" ? "мс" : part.name == "rhr" ? "уд/хв" : "хв"
            let value = part.raw.map { "\(formattedScore($0)) \(unit)" } ?? "немає свіжого запису"
            return "\(part.name == "hrv" ? "Нічний HRV" : componentTitle(part.name)): \(value)"
        }
        rows.append("Кроки сьогодні: " + (result.stepsToday.map { "\(Int($0.rounded()))" } ?? "—"))
        return rows
    }
    private func monitorItems() -> [HealthMonitorItem] {
        let current = connection.currentRecovery
        func observed(_ metric: HealthMetric, id: String, title: String, unit: String, symbol: String, style: HealthMonitorItem.Style) -> HealthMonitorItem {
            let reading = connection.monitorReadings.first { $0.metric == metric && Date().timeIntervalSince($0.recordedAt) <= 36 * 3600 }
            return HealthMonitorItem(id: id, title: title, value: reading.map { formattedScore($0.value) } ?? "—", unit: unit,
                caption: reading.map { $0.recordedAt.formatted(date: .omitted, time: .shortened) } ?? "Немає даних",
                detail: reading.map { "Останній доступний запис: \($0.recordedAt.formatted(date: .abbreviated, time: .shortened)). Джерело: \($0.source)." }
                    ?? "Немає доступного вимірювання за останні 36 годин. Перевір наявність записів і дозволи Apple Health.",
                symbol: symbol, style: style, numericValue: reading?.value, range: reading?.range)
        }
        func component(_ name: String, id: String, title: String, unit: String, symbol: String, style: HealthMonitorItem.Style) -> HealthMonitorItem {
            let part = current?.components.first { $0.name == name }
            let at = name == "hrv" ? current?.latestHRVAt : current?.latestRHRAt
            return HealthMonitorItem(id: id, title: title, value: part?.raw.map { formattedScore($0) } ?? "—", unit: unit,
                caption: at.map { $0.formatted(date: .omitted, time: .shortened) } ?? "Немає даних",
                detail: (name == "hrv" ? "Нічна медіана HRV (SDNN), використовується для поточного розрахунку. " : "Поточний запис пульсу спокою. ")
                    + (at.map { "Виміряно \($0.formatted(date: .abbreviated, time: .shortened)). " } ?? "")
                    + (part?.source.map { "Джерело: \($0)." } ?? "Немає доступного джерела."), symbol: symbol, style: style,
                numericValue: part?.raw, range: part?.monitorRange)
        }
        let sleep = connection.sleepDetail
        let minutes = sleep.map { Int(($0.asleepSeconds / 60).rounded()) }
        return [
            observed(.respiratoryRate, id: "respiration", title: "Частота дихання", unit: "вд/хв", symbol: "wind", style: .cyan),
            component("rhr", id: "rhr", title: "Пульс у спокої", unit: "уд/хв", symbol: "heart", style: .green),
            component("hrv", id: "hrv", title: "Нічний HRV", unit: "мс", symbol: "waveform.path.ecg", style: .cyan),
            observed(.oxygenSaturation, id: "oxygen", title: "SpO₂", unit: "%", symbol: "drop", style: .cyan),
            observed(.sleepingWristTemperature, id: "temperature", title: "Температура", unit: "°C", symbol: "thermometer.medium", style: .gold),
            HealthMonitorItem(id: "sleep", title: "Сон", value: minutes.map { String(format: "%d:%02d", $0 / 60, $0 % 60) } ?? "—",
                unit: "год:хв", caption: sleep == nil ? "Немає даних" : "Записаний сон", detail: "", symbol: "moon", style: .green,
                numericValue: sleep.map { $0.asleepSeconds / 60 }, range: current?.components.first { $0.name == "duration" }?.monitorRange)
        ]
    }
}
private func componentTitle(_ name: String) -> String {
    name == "load" ? "Недавня активність" : LiveFeature(rawValue: name)?.title ?? name
}
private struct CurrentRecoveryDetail: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    @State private var confirmRecalculation = false
    let result: CurrentRecovery?
    var body: some View {
        List {
            if let result {
                Section("Recovery зараз · попередня оцінка") {
                    Text("\(formattedScore(result.value)) / 100")
                    Text("Підтримка даними: \(Int((result.support * 100).rounded()))%. Це індикатор обсягу та якості даних, не медична ймовірність.")
                    Text("Ваги: HRV 32,05%, пульс спокою 32,05%, сон 35,90% (25:25:28). Усі три компоненти обов’язкові. Регулярність і навантаження не входять у цю добову версію.")
                    if let fixed = connection.fixedRecovery {
                        Text("Зафіксовано \(fixed.fixedAt.formatted(date: .abbreviated, time: .shortened)) · версія запису \(fixed.revision)")
                        Text("Нижче — знімок, із якого отримано зафіксований бал. Поточні вимірювання на головному екрані можуть відрізнятися.")
                        if connection.nightDataChanged { Text("Нічні дані уточнено. Збережений бал не змінено.") }
                        Button("Перерахувати Recovery за моїм запитом") { confirmRecalculation = true }
                            .disabled(connection.busy || connection.analyticsBusy)
                    }
                    Text(connection.recoveryFixStatus)
                }
                Section("Поточні компоненти") {
                    ForEach(result.components, id: \.name) { part in
                        VStack(alignment: .leading, spacing: DesignTokens.Space.sm) {
                            Text(part.name == "hrv" ? "Нічний HRV" : componentTitle(part.name))
                            Text(part.reason ?? "\(formattedScore(part.value)) / 100 · підтримка \(Int((part.support * 100).rounded()))%")
                            if let raw = part.raw { Text("Поточне: \(formattedScore(raw)) · особиста медіана: \(formattedScore(part.reference))") }
                            Text("Baseline: \(part.baselineCount) придатних днів, мінімум 7, бажано ≥21")
                            if let source = part.source { Text("Джерело: \(source)").font(.caption) }
                            if let start = part.baselineStart, let end = part.baselineEnd {
                                Text("Історія: \(start.formatted(date: .abbreviated, time: .omitted)) — \(end.formatted(date: .abbreviated, time: .omitted)), кінець не включено").font(.caption)
                            }
                        }
                    }
                }
                Section("Свіжість даних") {
                    if result.sleepMayStillUpdate { Text("На момент фіксації сон ще міг оновлюватися. Уточнення не змінюють бал автоматично.") }
                    Text("Нічний HRV: " + timestamp(result.latestHRVAt))
                    Text("Вимірювань за ніч: \(result.nightHRVSampleCount) · охоплено \(result.nightCoverageParts)/3 частин сну")
                    Text("HRV після пробудження: " + timestamp(result.latestDaytimeHRVAt))
                    Text("Пульс спокою: " + timestamp(result.latestRHRAt))
                    Text("Сон до: " + timestamp(result.sleepEndedAt))
                    Text("Кроки оновлено: " + timestamp(result.stepsUpdatedAt))
                    Text("Нові дані з’являються після синхронізації годинника з Apple Health. Онови показники на головному екрані.")
                }
                Section("Метод") {
                    Text("HRV — медіана SDNN лише під час записаних інтервалів сну, без записаних пробуджень. Мінімум 3 вимірювання у ≥2 з 3 частин епізоду — технічне правило якості, не клінічний стандарт. Ніч порівнюється лише з попередніми придатними ночами того самого джерела; денний HRV не входить у Recovery. RHR залишається за останні 24 години в одному часовому діапазоні. Сон — останній епізод за ≤36 годин; свіжі записи показуються одразу з позначкою про можливе уточнення. Ваги не змінено.")
                    Text("Це окремий експериментальний добовий алгоритм; він не змінює історичний Python-рушій і не активує затверджений baseline. 100/100 не означає ідеальне здоров’я.")
                    Text(result.version + " · " + result.timezone).font(.caption)
                }
            } else { Text("Онови показники на головному екрані.") }
        }
        .navigationTitle("Добовий Recovery")
        .confirmationDialog("Перерахувати Recovery? Ранковий запис залишиться в історії версій, а новий стане активним.", isPresented: $confirmRecalculation, titleVisibility: .visible) {
            Button("Перерахувати") { Task { await connection.recalculateFixedRecovery() } }
            Button("Скасувати", role: .cancel) {}
        }
    }
    private func timestamp(_ date: Date?) -> String { date?.formatted(date: .abbreviated, time: .shortened) ?? "немає свіжого запису" }
}

/// Foreground incremental ingestion. No networking, background delivery or score calculation.
@MainActor
final class AppleHealthConnection: NSObject, ObservableObject, UNUserNotificationCenterDelegate {
    @Published private(set) var energySnapshot: EnergySnapshot?
    @Published private(set) var energyStatus = "Очікуємо ранковий Recovery та дані сну."
    @Published private(set) var stressReport: StressReport?
    @Published private(set) var stressEvents: [StressEvent] = []
    @Published private(set) var stressStatus = "Оцінка ще не розрахована."
    @Published private(set) var stressAlertsEnabled = UserDefaults.standard.bool(forKey: "stress.alerts.enabled")
    @Published private(set) var stressAlertStatus = "Сповіщення про високий індекс: від 75/100, без годинного ліміту для повних і попередніх оцінок."
    @Published private(set) var stressConfigBusy = false
    @Published var showStressDetails = false
    private var stressObservers: [HKObserverQuery] = []
    private var stressRefreshTask: Task<Void, Never>?
    private var stressDirty = false
    private var stressEventStore: StressEventStore?
    private var stressConfiguredThisLaunch = false
    override init() {
        super.init()
        UNUserNotificationCenter.current().delegate = self
        if stressAlertsEnabled { startStressObservers() }
    }
    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, willPresent notification: UNNotification) async -> UNNotificationPresentationOptions { [.banner, .sound, .list] }
    nonisolated func userNotificationCenter(_ center: UNUserNotificationCenter, didReceive response: UNNotificationResponse) async {
        await MainActor.run { self.showStressDetails = true; NotificationCenter.default.post(name: Notification.Name("vitalis.openStress"), object: nil) }
    }
    @Published private(set) var monitorReadings: [MonitorReading] = []
    @Published private(set) var sleepDetail: SleepDetail?
    @Published private(set) var busy = false
    @Published private(set) var status = "Apple Health ще не синхронізовано."
    @Published private(set) var rows: [String] = []
    @Published private(set) var accessibleCount = 0
    @Published private(set) var lastRead: Date?
    @Published private(set) var analyses: [LiveDayAnalysis] = []
    @Published private(set) var currentRecovery: CurrentRecovery?
    @Published private(set) var fixedRecovery: FrozenRecovery?
    @Published private(set) var nightDataChanged = false
    @Published private(set) var recoveryFixStatus = ""
    @Published private(set) var analyticsBusy = false
    @Published private(set) var analyticsStatus = "Розрахунок ще не виконано."
    var latestAnalysis: LiveDayAnalysis? { analyses.first }
    private let store = HKHealthStore()
    private var repository: FileHealthRepository?
    private var dailyRecoveryStore: DailyRecoveryStore?
    private var activating = false
    private var restored = false
    private var foreground = true
    private var observers: [HKObserverQuery] = []
    private var pendingUpdate: Task<Void, Never>?
    private var automaticUpdateID = UUID()
    private var observedChangesPending = false

    func activate() async {
        foreground = true
        guard !activating && !busy && !analyticsBusy else { return }
        activating = true
        defer { activating = false }
        if !restored { await restore() }
        // Existing local data establishes a previous connection; first-time authorization stays user initiated.
        if accessibleCount > 0 && foreground {
            startObservers()
            await connect(requestAuthorization: false)
            if foreground && ((stressAlertsEnabled && !stressConfiguredThisLaunch) || !UserDefaults.standard.bool(forKey: "stress.alerts.asked")) {
                await configureStressAlerts(enable: true)
            }
        }
    }
    func pauseAutomaticUpdates() {
        foreground = false
        automaticUpdateID = UUID(); observedChangesPending = false
        pendingUpdate?.cancel(); pendingUpdate = nil
        for query in observers { store.stop(query) }
        observers = []
    }
    private func startObservers() {
        guard foreground && observers.isEmpty else { return }
        for (_, _, type, _) in types {
            let query = HKObserverQuery(sampleType: type, predicate: nil) { [weak self] _, completion, error in
                Task { @MainActor [weak self] in
                    defer { completion() }
                    guard let self, error == nil else { return }
                    self.scheduleUpdate()
                }
            }
            observers.append(query); store.execute(query)
        }
    }
    private func scheduleUpdate() {
        guard foreground else { return }
        observedChangesPending = true
        guard pendingUpdate == nil else { return }
        let updateID = UUID(); automaticUpdateID = updateID
        pendingUpdate = Task { [weak self] in
            guard let self else { return }
            defer { if self.automaticUpdateID == updateID { self.pendingUpdate = nil } }
            do {
                repeat {
                    try await Task.sleep(for: .seconds(2))
                    while self.busy || self.analyticsBusy || self.activating {
                        try await Task.sleep(for: .seconds(1))
                    }
                    try Task.checkCancellation()
                    guard self.foreground && self.automaticUpdateID == updateID else { return }
                    self.observedChangesPending = false
                    await self.connect(requestAuthorization: false)
                } while self.foreground && self.observedChangesPending && !Task.isCancelled
            } catch { /* Foreground observation was cancelled; next activation reads all pending changes. */ }
        }
    }
    private let types: [(String, HealthMetric, HKSampleType, HKUnit?)] = [
        ("HRV", .hrvSDNN, HKQuantityType(.heartRateVariabilitySDNN), .secondUnit(with: .milli)),
        ("Пульс спокою", .restingHeartRate, HKQuantityType(.restingHeartRate), HKUnit.count().unitDivided(by: .minute())),
        ("Пульс", .heartRate, HKQuantityType(.heartRate), HKUnit.count().unitDivided(by: .minute())),
        ("Сон", .sleep, HKCategoryType(.sleepAnalysis), nil),
        ("Усвідомленість", .mindfulSession, HKCategoryType(.mindfulSession), nil),
        ("Кроки", .steps, HKQuantityType(.stepCount), .count()),
        ("Активна енергія", .activeEnergy, HKQuantityType(.activeEnergyBurned), .kilocalorie()),
        ("Дистанція", .walkingRunningDistance, HKQuantityType(.distanceWalkingRunning), .meter()),
        ("Частота дихання", .respiratoryRate, HKQuantityType(.respiratoryRate), HKUnit.count().unitDivided(by: .minute())),
        ("SpO₂", .oxygenSaturation, HKQuantityType(.oxygenSaturation), .percent()),
        ("VO₂ max", .vo2Max, HKQuantityType(.vo2Max), HKUnit(from: "ml/kg*min")),
        ("Температура зап’ястя уві сні", .sleepingWristTemperature, HKQuantityType(.appleSleepingWristTemperature), .degreeCelsius()),
        ("Тренування", .workouts, HKObjectType.workoutType(), nil)
    ]
    private func storage() throws -> FileHealthRepository {
        if let repository { return repository }
        let location = try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask,
            appropriateFor: nil, create: true).appendingPathComponent("VITALIS-LiveHealth", isDirectory: true)
        let created = try FileHealthRepository(directory: location)
        repository = created
        return created
    }
    func restore() async {
        guard !busy else { return }
        busy = true
        defer { busy = false }
        do {
            let repo = try storage()
            try await refresh(repo)
            restored = true
            if accessibleCount > 0 {
                status = "Відновлено локально збережені записи. Натисни «Синхронізувати», щоб перевірити зміни в Apple Health. Збережені записи не підтверджують поточний дозвіл на читання."
                // Display the previous snapshot immediately; live synchronization follows once.
                if let data = try? Data(contentsOf: localFile("current-recovery.json")),
                   let cached = try? JSONDecoder().decode(CurrentRecovery.self, from: data) {
                    if Calendar.current.isDate(cached.asOf, inSameDayAs: Date()) { currentRecovery = cached }
                    if dailyRecoveryStore == nil {
                        dailyRecoveryStore = try DailyRecoveryStore(file: localFile("daily-recovery-ledger.json"), dataset: repo.dataset)
                    }
                    if let dailyRecoveryStore {
                        let saved = try await dailyRecoveryStore.resolve(cached)
                        fixedRecovery = saved.fixed
                        nightDataChanged = saved.nightDataChanged
                    }
                }
                if let data = try? Data(contentsOf: localFile("day-stress.json")),
                   let cached = try? JSONDecoder().decode(StressReport.self, from: data), cached.version == DayStress.version {
                    stressReport = cached
                    stressStatus = "Збережений звіт. Перевіряємо нові вимірювання Apple Health."
                }
                if let data = try? Data(contentsOf: localFile("day-energy.json")),
                   let cached = try? JSONDecoder().decode(EnergySnapshot.self, from: data) { energySnapshot = cached }
                if let data = try? Data(contentsOf: localFile("sleep-detail.json")),
                   let cached = try? JSONDecoder().decode(SleepDetail.self, from: data),
                   Date().timeIntervalSince(cached.end) <= 36 * 3600 { sleepDetail = cached }
                if let data = try? Data(contentsOf: localFile("monitor-readings.json")),
                   let cached = try? JSONDecoder().decode([MonitorReading].self, from: data) {
                    monitorReadings = cached.filter { Date().timeIntervalSince($0.recordedAt) <= 36 * 3600 }
                }
            }
        } catch { status = "Локальне сховище недоступне. Розблокуй iPhone й повтори спробу. Дані не скинуто." }
    }
    private func refresh(_ repo: FileHealthRepository) async throws {
        var descriptions: [String] = []
        var count = 0
        for (name, metric, _, _) in types {
            let saved = try await repo.summary(in: repo.dataset, metric: metric)
            count += saved.count
            var description = "\(name): збережено \(saved.count) записів"
            if let oldest = saved.oldest, let newest = saved.newest {
                description += " · \(oldest.formatted(date: .abbreviated, time: .omitted)) — \(newest.formatted(date: .abbreviated, time: .omitted))"
            }
            descriptions.append(description)
        }
        rows = descriptions; accessibleCount = count
    }
    func connect(fullScan: Bool = false, requestAuthorization: Bool = true) async {
        guard !busy && !analyticsBusy else { return }
        guard HKHealthStore.isHealthDataAvailable() else { status = "Apple Health недоступний."; return }
        busy = true
        defer { busy = false }
        let syncStarted = Date()
        var stage = "Запит дозволів"
        do {
            let repo = try storage()
            if requestAuthorization { try await store.requestAuthorization(toShare: [], read: Set(types.map { $0.2 })) }
            var failures: [String] = []
            for (name, metric, type, unit) in types {
                stage = "Синхронізація: \(name)"
                do {
                    var anchor = fullScan ? nil : try await repo.anchor(in: repo.dataset, metric: metric)
                    var received = 0
                    while true {
                        try Task.checkCancellation()
                        status = "\(stage) · оброблено \(received) змін. Тримай застосунок відкритим."
                        let page = try await changes(type, anchor: anchor)
                        let mapped = try page.samples.map { try convert($0, metric: metric, unit: unit, dataset: repo.dataset) }
                        if !mapped.isEmpty || !page.deleted.isEmpty {
                            guard page.anchor != anchor else { throw SyncError.anchorDidNotAdvance }
                        }
                        if !mapped.isEmpty || !page.deleted.isEmpty || page.anchor != anchor {
                            try await repo.apply(HealthChangeBatch(dataset: repo.dataset, metric: metric,
                                samples: mapped, deletedIDs: page.deleted, nextAnchor: page.anchor))
                        }
                        received += mapped.count + page.deleted.count
                        if mapped.isEmpty && page.deleted.isEmpty { break }
                        anchor = page.anchor
                    }
                } catch {
                    let failure = error as NSError
                    failures.append("\(name): \(failure.localizedDescription) [\(failure.domain):\(failure.code)]")
                }
            }
            try await refresh(repo)
            stage = "Денні підсумки кроків"
            do { try await updateStepTotals() }
            catch { failures.append("Денні кроки: \((error as NSError).localizedDescription)") }
            lastRead = Date()
            status = failures.isEmpty
                ? "Синхронізацію доступних записів завершено. Зміни збережено на iPhone. Нуль записів може означати відсутність даних або дозволу."
                : "Синхронізація часткова. Уже отримані сторінки збережено; наступний запуск продовжить роботу. " + failures.joined(separator: "\n")
            await calculate(includeHistory: false)
            await refreshStress()
            status += " Оновлення: \(Date().timeIntervalSince(syncStarted).formatted(.number.precision(.fractionLength(1)))) с."
            startObservers()
        } catch {
            let failure = error as NSError
            status = "\(stage): \(failure.localizedDescription) [\(failure.domain):\(failure.code)]. Збережені дані не скинуто."
        }
    }
    private struct StepCache: Codable, Sendable {
        let timezone: String
        let asOf: Date
        let totals: [DailyStepTotal]
    }
    private func localFile(_ name: String) throws -> URL {
        _ = try storage()
        return try FileManager.default.url(for: .applicationSupportDirectory, in: .userDomainMask,
            appropriateFor: nil, create: true).appendingPathComponent("VITALIS-LiveHealth").appendingPathComponent(name)
    }
    private func updateStepTotals() async throws {
        var calendar = Calendar(identifier: .gregorian); calendar.timeZone = .current
        let end = Date()
        let today = calendar.startOfDay(for: end)
        let start = calendar.date(byAdding: .day, value: -180, to: today)!
        let totals: [DailyStepTotal] = try await withCheckedThrowingContinuation { continuation in
            let query = HKStatisticsCollectionQuery(quantityType: HKQuantityType(.stepCount),
                quantitySamplePredicate: HKQuery.predicateForSamples(withStart: start, end: end),
                options: .cumulativeSum, anchorDate: start, intervalComponents: DateComponents(day: 1))
            query.initialResultsHandler = { _, collection, error in
                if let error { continuation.resume(throwing: error); return }
                guard let collection else { continuation.resume(throwing: SyncError.unsupportedSample); return }
                var totals: [DailyStepTotal] = []
                collection.enumerateStatistics(from: start, to: end) { statistics, _ in
                    if statistics.startDate <= today {
                        totals.append(DailyStepTotal(day: statistics.startDate, value: statistics.sumQuantity()?.doubleValue(for: .count())))
                    }
                }
                continuation.resume(returning: totals)
            }
            store.execute(query)
        }
        let cache = StepCache(timezone: calendar.timeZone.identifier, asOf: Date(), totals: totals)
        try JSONEncoder().encode(cache).write(to: localFile("daily-steps.json"), options: [.atomic, .completeFileProtection])
    }
    func recalculateFixedRecovery() async {
        guard let id = fixedRecovery?.id, !busy && !analyticsBusy else { return }
        await calculate(replacing: id, includeHistory: false)
    }
    func calculate(replacing recordID: UUID? = nil, includeHistory: Bool = true) async {
        guard !analyticsBusy else { return }
        analyticsBusy = true
        defer { analyticsBusy = false }
        analyticsStatus = "Готуємо денні показники та baseline…"
        do {
            let repo = try storage()
            var samples: [HealthSample] = []
            for metric in [HealthMetric.hrvSDNN, .restingHeartRate, .sleep] {
                samples += try await repo.samples(in: repo.dataset, metric: metric)
            }
            var monitorSamples: [HealthSample] = []
            for metric in [HealthMetric.respiratoryRate, .oxygenSaturation, .sleepingWristTemperature] {
                monitorSamples += try await repo.samples(in: repo.dataset, metric: metric)
            }
            let monitor = MonitorReading.latest(samples: monitorSamples, asOf: Date())
            try JSONEncoder().encode(monitor).write(to: localFile("monitor-readings.json"), options: [.atomic, .completeFileProtection])
            monitorReadings = monitor
            var calendar = Calendar(identifier: .gregorian); calendar.timeZone = .current
            let cacheFile = try localFile("daily-steps.json")
            var totals: [DailyStepTotal] = []
            var stepsAsOf: Date?
            if FileManager.default.fileExists(atPath: cacheFile.path) {
                let cache = try JSONDecoder().decode(StepCache.self, from: Data(contentsOf: cacheFile))
                if cache.timezone == calendar.timeZone.identifier { totals = cache.totals; stepsAsOf = cache.asOf }
            }
            let now = Date(), capturedSamples = samples, capturedTotals = totals, capturedCalendar = calendar, capturedStepsAsOf = stepsAsOf
            let calculated = try await Task.detached(priority: .userInitiated) {
                let observations = LiveAnalytics.aggregate(samples: capturedSamples, steps: capturedTotals, calendar: capturedCalendar, asOf: now, includeCurrentDay: true)
                let encoder = JSONEncoder(); encoder.outputFormatting = .sortedKeys
                encoder.dateEncodingStrategy = .millisecondsSince1970
                let bytes = try encoder.encode(capturedSamples.sorted { $0.nativeID.uuidString < $1.nativeID.uuidString })
                    + encoder.encode(capturedTotals.sorted { $0.day < $1.day })
                let snapshot = SHA256.hash(data: bytes).map { String(format: "%02x", $0) }.joined()
                let today = capturedCalendar.startOfDay(for: now)
                let history = (includeHistory ? Array(1...28) : []).map { offset in
                    LiveAnalytics.evaluate(observations: observations,
                        day: capturedCalendar.date(byAdding: .day, value: -offset, to: today)!, calendar: capturedCalendar, asOf: now,
                        inputSnapshotID: snapshot)
                }
                let current = LiveAnalytics.currentRecovery(samples: capturedSamples, steps: capturedTotals, stepsAsOf: capturedStepsAsOf,
                    calendar: capturedCalendar, asOf: now, inputSnapshotID: snapshot, aggregatedObservations: observations)
                let sleep = SleepDetail.latest(samples: capturedSamples, recovery: current, calendar: capturedCalendar, asOf: now, aggregatedObservations: observations)
                return (history, current, sleep)
            }.value
            if includeHistory {
                try JSONEncoder().encode(calculated.0).write(to: localFile("analytics-preview.json"), options: [.atomic, .completeFileProtection])
                analyses = calculated.0
            }
            try JSONEncoder().encode(calculated.1).write(to: localFile("current-recovery.json"), options: [.atomic, .completeFileProtection])
            currentRecovery = calculated.1
            sleepDetail = calculated.2
            if let sleepDetail {
                try JSONEncoder().encode(sleepDetail).write(to: localFile("sleep-detail.json"), options: [.atomic, .completeFileProtection])
            }
            if dailyRecoveryStore == nil {
                dailyRecoveryStore = try DailyRecoveryStore(file: localFile("daily-recovery-ledger.json"), dataset: repo.dataset)
            }
            if let dailyRecoveryStore {
                let resolution = try await dailyRecoveryStore.resolve(calculated.1, replacing: recordID)
                fixedRecovery = resolution.fixed; nightDataChanged = resolution.nightDataChanged
                recoveryFixStatus = resolution.fixed == nil ? "Очікуємо достатньо даних для першого розрахунку." : "Recovery зафіксовано на день."
            }
            await refreshEnergy(samples: samples)
            analyticsStatus = includeHistory
                ? "Історію розраховано \(now.formatted(date: .abbreviated, time: .shortened)). Попередні оцінки за 28 завершених днів."
                : "Сьогоднішні показники оновлено. Історія розраховується при відкритті цієї вкладки або кнопкою нижче."
        } catch {
            recoveryFixStatus = "Не вдалося зафіксувати або змінити Recovery: \((error as NSError).localizedDescription). Збережену оцінку не скинуто."
            analyticsStatus = "Не вдалося розрахувати: \((error as NSError).localizedDescription). Попередні дані не скинуто."
        }
    }
    private struct Page {
        let samples: [HKSample]
        let deleted: Set<UUID>
        let anchor: Data
    }
    private enum SyncError: Error { case missingAnchor, anchorDidNotAdvance, unsupportedSample }
    private func changes(_ type: HKSampleType, anchor: Data?) async throws -> Page {
        let previous: HKQueryAnchor?
        if let anchor {
            guard let decoded = try NSKeyedUnarchiver.unarchivedObject(ofClass: HKQueryAnchor.self, from: anchor)
                else { throw SyncError.missingAnchor }
            previous = decoded
        } else { previous = nil }
        return try await withCheckedThrowingContinuation { continuation in
            let query = HKAnchoredObjectQuery(type: type, predicate: nil, anchor: previous, limit: 500) {
                _, samples, deleted, next, error in
                do {
                    if let error { throw error }
                    guard let next else { throw SyncError.missingAnchor }
                    let data = try NSKeyedArchiver.archivedData(withRootObject: next, requiringSecureCoding: true)
                    continuation.resume(returning: Page(samples: samples ?? [], deleted: Set((deleted ?? []).map(\.uuid)), anchor: data))
                } catch { continuation.resume(throwing: error) }
            }
            store.execute(query)
        }
    }
    private func convert(_ sample: HKSample, metric: HealthMetric, unit: HKUnit?, dataset: DatasetID) throws -> HealthSample {
        let value: String
        let label: String
        if let quantity = sample as? HKQuantitySample, let unit {
            value = String(quantity.quantity.doubleValue(for: unit)); label = unit.unitString
        } else if let category = sample as? HKCategorySample {
            value = String(category.value); label = metric == .sleep ? "HKCategoryValueSleepAnalysis" : "HKCategoryValueNotApplicable"
        } else if let workout = sample as? HKWorkout {
            let record = ["activityType": String(workout.workoutActivityType.rawValue), "durationSeconds": String(workout.duration)]
            let encoder = JSONEncoder(); encoder.outputFormatting = .sortedKeys
            value = String(decoding: try encoder.encode(record), as: UTF8.self); label = "workout"
        } else { throw SyncError.unsupportedSample }
        let deviceDescription: String?
        if let device = sample.device {
            let fields = ["name": device.name, "manufacturer": device.manufacturer, "model": device.model,
                "hardwareVersion": device.hardwareVersion, "firmwareVersion": device.firmwareVersion,
                "softwareVersion": device.softwareVersion, "localIdentifier": device.localIdentifier,
                "udiDeviceIdentifier": device.udiDeviceIdentifier].compactMapValues { $0 }
            let encoder = JSONEncoder(); encoder.outputFormatting = .sortedKeys
            deviceDescription = String(decoding: try encoder.encode(fields), as: UTF8.self)
        } else { deviceDescription = nil }
        return HealthSample(dataset: dataset, nativeID: sample.uuid, metric: metric, originalValue: value,
            unit: label, start: sample.startDate, end: sample.endDate,
            sourceIdentifier: sample.sourceRevision.source.bundleIdentifier,
            sourceVersion: sample.sourceRevision.version, deviceDescriptor: deviceDescription,
            timezoneMetadata: sample.metadata?[HKMetadataKeyTimeZone] as? String)
    }
}

struct LiveHistoryView: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    var body: some View {
        List {
            Section("Попередні розрахунки") {
                Text("Експериментальний аналіз завершених днів. Baseline для порівняння розраховується з попередніх 28 днів і не активується як затверджений. Оцінка 100 не означає ідеальне здоров’я.")
                Text(connection.analyticsStatus).foregroundStyle(.secondary)
                Button(connection.analyticsBusy ? "Розраховуємо…" : "Оновити розрахунок зі збережених даних") {
                    Task { await connection.calculate() }
                }.disabled(connection.analyticsBusy || connection.busy)
                if connection.analyticsBusy { ProgressView() }
            }
            Section("Завершені дні") {
                ForEach(connection.analyses, id: \.day) { analysis in
                    NavigationLink {
                        LiveDayDetail(analysis: analysis)
                    } label: {
                        VStack(alignment: .leading) {
                            Text(analysis.day.formatted(date: .abbreviated, time: .omitted))
                            Text("VITAL \(formattedScore(analysis.vital)) · Recovery \(formattedScore(analysis.recovery))")
                                .foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
        .navigationTitle("Історія")
        .task { if !connection.busy && !connection.analyticsBusy { await connection.calculate() } }
    }
}
private func formattedScore(_ value: Double?) -> String {
    value.map { $0.formatted(.number.precision(.fractionLength(1))) } ?? "—"
}
private struct LiveDayDetail: View {
    let analysis: LiveDayAnalysis
    var body: some View {
        List {
            Section("Експериментальний попередній розрахунок") {
                Text("VITAL: \(formattedScore(analysis.vital)) / 100")
                Text("Recovery: \(formattedScore(analysis.recovery)) / 100")
                Text("Підтримка даними: VITAL \(Int((analysis.vitalSupport * 100).rounded()))% · Recovery \(Int((analysis.recoverySupport * 100).rounded()))%. Це не ймовірність і не медична оцінка.")
            }
            Section("Денні показники") {
                ForEach(analysis.daily, id: \.feature) { row in
                    VStack(alignment: .leading) {
                        Text(row.feature.title)
                        Text(display(row)).foregroundStyle(.secondary)
                    }
                }
                if analysis.daily.isEmpty { Text("Придатних показників за цей день немає.") }
                Text("Сон: найдовший записаний епізод, перетини стадій не додаються двічі. Час сну віднесено до дня завершення. Кроки — денна сума HealthKit, без ручного додавання даних телефона й годинника.")
                    .foregroundStyle(.secondary)
            }
            Section("Компоненти та причини відсутності оцінки") {
                ForEach(analysis.components, id: \.name) { part in
                    VStack(alignment: .leading, spacing: DesignTokens.Space.sm) {
                        Text(componentTitle(part.name))
                        Text(part.reason ?? "\(formattedScore(part.value)) / 100 · підтримка \(Int((part.support * 100).rounded()))%")
                        if let start = part.baselineStart, let end = part.baselineEnd {
                            Text("Baseline: \(part.baselineCount)/28 днів · \(start.formatted(date: .abbreviated, time: .omitted)) до \(end.formatted(date: .abbreviated, time: .omitted)) (кінець не включено)")
                        }
                        if let source = part.source { Text("Джерело: \(source)").font(.caption) }
                    }
                }
            }
            Section("Метод") {
                Text("Ваги VITAL: HRV 20%, пульс спокою 20%, тривалість сну 28%, регулярність 12%, активність 20%. Recovery: 25%, 25%, 28%, 12% та недавня активність 10%. Немає обов’язкового компонента — немає оцінки.")
                Text("Джерела не підміняються за поточним результатом. HRV і пульс спокою порівнюються в одному 6-годинному часовому діапазоні. Для регулярності baseline не перетинається з 7 днями оцінки. Потрібно ≥21 придатного дня у 28-денному baseline та зріла історія.")
                Text("Сон використовує середину записаного епізоду, а не підтверджений час у ліжку. Це окрема адаптація для HealthKit, не сертифікована еквівалентність Python-рушію.")
                Text("\(analysis.version) · \(analysis.timezone)").font(.caption)
                Text("Вхідний знімок SHA-256: \(analysis.inputSnapshotID)").font(.caption)
                Text("Розраховано з поточного знімка даних: \(analysis.calculatedAt.formatted(date: .abbreviated, time: .shortened)). Це ретроспективний перегляд, не відтворення результату, відомого в той день.").font(.caption)
            }
        }
        .navigationTitle(analysis.day.formatted(date: .abbreviated, time: .omitted))
    }
    private func display(_ row: LiveObservation) -> String {
        switch row.feature {
        case .hrv: return "\(formattedScore(row.value)) мс"
        case .rhr: return "\(formattedScore(row.value)) уд/хв"
        case .duration: return "\(Int(row.value) / 60) год \(Int(row.value) % 60) хв"
        case .regularity:
            let minutes = Int(row.value)
            return String(format: "Середина епізоду: %02d:%02d", minutes / 60, minutes % 60)
        case .activity: return "\(Int(row.value.rounded())) кроків"
        }
    }
    private func componentTitle(_ name: String) -> String {
        name == "load" ? "Недавня активність" : LiveFeature(rawValue: name)?.title ?? name
    }
}

private func sleepDuration(_ seconds: Double) -> String {
    let minutes = Int((seconds / 60).rounded())
    return "\(minutes / 60) год \(minutes % 60) хв"
}
private struct SleepDetailView: View {
    let detail: SleepDetail?
    @State private var selectedTime: Date?
    private func color(_ stage: SleepStage) -> Color {
        switch stage {
        case .awake: return .orange
        case .rem: return .cyan
        case .core: return .blue
        case .deep: return .indigo
        case .unspecified: return .purple
        case .conflict: return .yellow
        case .unknown: return .gray
        }
    }
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 24) {
                if let detail {
                    Text(detail.end.formatted(date: .complete, time: .omitted)).foregroundStyle(.secondary)
                    Text(sleepDuration(detail.asleepSeconds)).font(.largeTitle.bold())
                    Text("Записаний час сну").foregroundStyle(.secondary)
                    HStack(alignment: .top) {
                        VStack(alignment: .leading) {
                            Label("Початок сну", systemImage: "moon.fill")
                            Text(detail.start.formatted(date: .abbreviated, time: .shortened)).bold()
                        }
                        Spacer()
                        VStack(alignment: .leading) {
                            Label("Кінець сну", systemImage: "sunrise.fill")
                            Text(detail.end.formatted(date: .abbreviated, time: .shortened)).bold()
                        }
                    }.font(.subheadline)
                    Text("Стадії протягом ночі").font(.headline)
                    Chart {
                        ForEach(Array(detail.segments.enumerated()), id: \.offset) { _, segment in
                            RectangleMark(xStart: .value("Початок", segment.start), xEnd: .value("Кінець", segment.end),
                                          y: .value("Стадія", segment.stage.title), height: .ratio(0.7))
                                .foregroundStyle(color(segment.stage))
                                .accessibilityLabel(segment.stage.title)
                                .accessibilityValue("\(segment.start.formatted(date: .omitted, time: .shortened)) — \(segment.end.formatted(date: .omitted, time: .shortened))")
                        }
                        if let selectedTime { RuleMark(x: .value("Час", selectedTime)).foregroundStyle(.white.opacity(0.6)) }
                    }
                    .chartXScale(domain: detail.start...detail.end)
                    .chartYScale(domain: SleepStage.allCases.filter { detail.seconds($0) > 0 }.map(\.title))
                    .chartXAxis { AxisMarks(values: .automatic(desiredCount: 4)) { value in
                        AxisGridLine(); AxisValueLabel(format: .dateTime.hour().minute())
                    } }
                    .chartXSelection(value: $selectedTime)
                    .frame(height: 240)
                    if let selectedTime, let segment = detail.segments.first(where: { $0.start <= selectedTime && selectedTime < $0.end }) {
                        Text("\(selectedTime.formatted(date: .omitted, time: .shortened)) · \(segment.stage.title)").font(.subheadline)
                    } else { Text("Торкнися графіка, щоб побачити стадію в обраний час.").font(.caption).foregroundStyle(.secondary) }
                    ForEach(SleepStage.allCases, id: \.self) { stage in
                        let seconds = detail.seconds(stage)
                        if seconds > 0 {
                            HStack {
                                Circle().fill(color(stage)).frame(width: 10, height: 10)
                                Text(stage.title)
                                Spacer()
                                Text(sleepDuration(seconds)).monospacedDigit()
                            }
                        }
                    }
                    Divider()
                    LabeledContent("Період від початку до кінця", value: sleepDuration(detail.end.timeIntervalSince(detail.start)))
                    LabeledContent("Записаних пробуджень", value: "\(detail.awakeningCount)")
                    Text("Пробудження рахуються лише між першим і останнім записом сну. Прогалини в записах не вважаються сном або пробудженнями. «Сон без стадії» означає, що джерело не вказало REM, базовий чи глибокий сон.")
                        .font(.caption).foregroundStyle(.secondary)
                    if detail.seconds(.conflict) > 0 { Text("Деякі стадії перекриваються й суперечать одна одній. Їх показано окремо без подвійного підрахунку.").font(.caption) }
                    Text("Це актуальні записи Apple Health. Уточнення сну не змінюють зафіксований Recovery автоматично.").font(.caption).foregroundStyle(.secondary)
                    DisclosureGroup("Джерело та оновлення") {
                        Text(detail.source).font(.caption).textSelection(.enabled)
                        Text("Прочитано \(detail.updatedAt.formatted(date: .abbreviated, time: .shortened))").font(.caption)
                        Text("Час відображено в поточному часовому поясі пристрою. Початок і кінець — межі записаного сну, а не підтверджений час у ліжку.").font(.caption)
                    }
                } else {
                    ContentUnavailableView("Немає свіжих записів сну", systemImage: "bed.double", description: Text("Синхронізуй Apple Watch з Apple Health і онови показники. Сон показується незалежно від наявності Recovery та baseline."))
                }
            }.padding(20)
        }.navigationTitle("Сон").background(DesignTokens.Color.background)
    }
}

extension AppleHealthConnection {
    func energy(at now: Date) -> EnergyReport? {
        guard let input = energySnapshot, let fixed = fixedRecovery,
              fixed.result.sleepEndedAt == input.wake, fixed.result.value == input.morning,
              input.timezone == TimeZone.current.identifier else { return nil }
        return DayEnergy.evaluate(input, at: max(now, input.updatedAt))
    }
    private func refreshEnergy(samples: [HealthSample]) async {
        guard let fixed = fixedRecovery, let morning = fixed.result.value,
              let wake = fixed.result.sleepEndedAt else {
            energySnapshot = nil; energyStatus = "Потрібні зафіксований Recovery і завершений основний сон."; return
        }
        let now = Date()
        guard now >= wake, now.timeIntervalSince(wake) <= 24 * 3600 else {
            energySnapshot = nil; energyStatus = "Очікуємо новий основний сон і ранковий Recovery."; return
        }
        var calendar = Calendar(identifier: .gregorian); calendar.timeZone = .current
        let starts = (0...28).compactMap { calendar.date(byAdding: .day, value: -$0, to: wake) }
        let ends = (0...28).compactMap { calendar.date(byAdding: .day, value: -$0, to: now) }
        var activity = EnergyActivity(current: nil, reference: [])
        var queryFailed = false
        if now.timeIntervalSince(wake) >= 60 {
            do {
                // HealthKit merges overlapping sources. Equal clock windows on 28 prior dates;
                // strict boundaries exclude samples spanning outside a comparison window.
                let predicate = NSCompoundPredicate(orPredicateWithSubpredicates: zip(starts, ends).map {
                    HKQuery.predicateForSamples(withStart: $0.0, end: $0.1, options: [.strictStartDate, .strictEndDate])
                })
                let anchor = starts.last!
                let totals: [Double?] = try await withCheckedThrowingContinuation { continuation in
                    let query = HKStatisticsCollectionQuery(quantityType: HKQuantityType(.activeEnergyBurned),
                        quantitySamplePredicate: predicate, options: .cumulativeSum, anchorDate: anchor,
                        intervalComponents: DateComponents(day: 1))
                    query.initialResultsHandler = { _, collection, error in
                        if let error { continuation.resume(throwing: error); return }
                        guard let collection else { continuation.resume(throwing: SyncError.unsupportedSample); return }
                        continuation.resume(returning: starts.map { collection.statistics(for: $0)?.sumQuantity()?.doubleValue(for: .kilocalorie()) })
                    }
                    store.execute(query)
                }
                activity = EnergyActivity(current: totals.first ?? nil, reference: totals.dropFirst().compactMap { $0 })
            } catch { queryFailed = true }
        }
        guard fixedRecovery?.id == fixed.id else { return }
        let snapshot = EnergySnapshot(updatedAt: now, timezone: calendar.timeZone.identifier, wake: wake, morning: morning,
            activity: activity, naps: DayEnergy.daytimeSleep(samples: samples, recovery: fixed.result, asOf: now))
        do {
            try JSONEncoder().encode(snapshot).write(to: localFile("day-energy.json"), options: [.atomic, .completeFileProtection])
            energySnapshot = snapshot
            energyStatus = queryFailed ? "Активність не вдалося прочитати; оцінка неповна." : "Розраховано за доступними даними."
        } catch { energyStatus = "Не вдалося зберегти новий розрахунок енергії." }
    }

    private var stressTypes: [HKSampleType] { types.filter { [.hrvSDNN, .heartRate, .sleep, .workouts, .mindfulSession].contains($0.1) }.map { $0.2 } }
    func configureStressAlerts(enable: Bool) async {
        guard !stressConfigBusy else { return }
        stressConfigBusy = true
        defer { stressConfigBusy = false }
        stressConfiguredThisLaunch = true
        UserDefaults.standard.set(true, forKey: "stress.alerts.asked")
        if !enable {
            stressAlertsEnabled = false; UserDefaults.standard.set(false, forKey: "stress.alerts.enabled")
            for query in stressObservers { store.stop(query) }; stressObservers = []
            for type in stressTypes { try? await store.disableBackgroundDelivery(for: type) }
            stressAlertStatus = "Сповіщення вимкнено. Високі значення надалі зберігаються під час оновлення."
            return
        }
        do {
            let allowed = try await UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound])
            guard allowed else { stressAlertStatus = "Сповіщення не дозволені. Увімкни їх у налаштуваннях iPhone → VITALIS → Сповіщення."; return }
            try await store.requestAuthorization(toShare: [], read: Set(stressTypes))
            stressAlertsEnabled = true; UserDefaults.standard.set(true, forKey: "stress.alerts.enabled")
            startStressObservers()
            var failures: [String] = []
            for type in stressTypes {
                do {
                    try await withCheckedThrowingContinuation { (continuation: CheckedContinuation<Void, Error>) in
                        store.enableBackgroundDelivery(for: type, frequency: .immediate) { success, error in
                            if let error { continuation.resume(throwing:error) }
                            else if success { continuation.resume() }
                            else { continuation.resume(throwing:SyncError.unsupportedSample) }
                        }
                    }
                } catch { failures.append(error.localizedDescription) }
            }
            stressAlertStatus = failures.isEmpty
                ? "Увімкнено: високий індекс ≥75/100, без годинного ліміту для повних і попередніх оцінок. Фонову доставку запитано; час надходження визначає iOS."
                : "Сповіщення дозволено, але фонову доставку налаштовано частково: " + failures.joined(separator:"; ")
            try? JSONEncoder().encode(["notificationsAuthorized": true, "backgroundDeliveryRegistered": failures.isEmpty])
                .write(to: localFile("stress-delivery-status.json"), options: [.atomic, .completeFileProtection])
            await refreshStress()
        } catch { stressAlertStatus = "Не вдалося налаштувати сповіщення: \(error.localizedDescription)" }
    }
    private func startStressObservers() {
        guard stressObservers.isEmpty else { return }
        for type in stressTypes {
            let query = HKObserverQuery(sampleType:type,predicate:nil) { [weak self] _, completion, error in
                Task { @MainActor [weak self] in
                    defer { completion() }
                    guard let self, error == nil else { return }
                    await self.refreshStress()
                }
            }
            stressObservers.append(query); store.execute(query)
        }
    }
    private func refreshStress() async {
        stressDirty = true
        if let task = stressRefreshTask { await task.value; return }
        let task = Task { [weak self] in
            guard let self else { return }
            repeat {
                self.stressDirty = false
                await self.performStressRefresh()
            } while self.stressDirty && !Task.isCancelled
        }
        stressRefreshTask = task
        await task.value
        stressRefreshTask = nil
    }
    private func performStressRefresh() async {
        do {
            let now = Date()
            var calendar = Calendar(identifier: .gregorian); calendar.timeZone = .current
            let start = calendar.date(byAdding:.day,value:-29,to:calendar.startOfDay(for:now))!
            var inputs: [StressInput] = []
            for (name, metric, type, unit) in types where [.hrvSDNN,.heartRate,.sleep,.workouts,.mindfulSession].contains(metric) {
                stressStatus = "Перевіряємо денні вимірювання: \(name)…"
                let samples: [HKSample] = try await withCheckedThrowingContinuation { continuation in
                    let query = HKSampleQuery(sampleType:type,predicate:HKQuery.predicateForSamples(withStart:start,end:now),limit:HKObjectQueryNoLimit,sortDescriptors:nil) { _, samples, error in
                        if let error { continuation.resume(throwing:error) } else { continuation.resume(returning:samples ?? []) }
                    }
                    store.execute(query)
                }
                for sample in samples {
                    if metric == .sleep, let category = sample as? HKCategorySample, ![1,3,4,5].contains(category.value) { continue }
                    let kind: StressInput.Kind = metric == .hrvSDNN ? .hrv : metric == .heartRate ? .pulse : metric == .sleep ? .sleep : metric == .workouts ? .workout : .mindful
                    let identity = sample.sourceRevision.source.bundleIdentifier + "|" + (sample.device?.localIdentifier ?? "") + "|" + (sample.device?.model ?? "")
                    let source = sample.device == nil ? "" : identity
                    let value = (sample as? HKQuantitySample).flatMap { quantity in unit.map { quantity.quantity.doubleValue(for:$0) } }
                    let context = (sample.metadata?[HKMetadataKeyHeartRateMotionContext] as? NSNumber)?.intValue
                    inputs.append(StressInput(id:sample.uuid,kind:kind,start:sample.startDate,end:sample.endDate,value:value,source:source,
                        sedentary:context == HKHeartRateMotionContext.sedentary.rawValue))
                }
            }
            let captured = inputs, capturedCalendar = calendar
            let report = await Task.detached(priority:.utility) { DayStress.evaluate(captured,asOf:now,calendar:capturedCalendar) }.value
            try JSONEncoder().encode(report).write(to:localFile("day-stress.json"),options:[.atomic,.completeFileProtection])
            if stressEventStore == nil { stressEventStore = try StressEventStore(file:localFile("stress-events.json")) }
            guard let ledger = stressEventStore else { return }
            stressEvents = try await ledger.record(report,now:Date())
            stressReport = report
            if report.current(at: Date()) != nil { stressStatus = "Оновлено за доступними вимірюваннями." }
            else {
                let reason = report.latest?.reason ?? "Немає придатного вимірювання за останні 30 хвилин."
                stressStatus = "Свіжої оцінки немає. " + reason
            }

            if stressAlertsEnabled {
                let delivered = await UNUserNotificationCenter.current().deliveredNotifications()
                for notice in delivered where notice.request.identifier.hasPrefix("vitalis.stress.") {
                    if let id = UUID(uuidString:String(notice.request.identifier.dropFirst("vitalis.stress.".count))) {
                        try await ledger.markNotified(id,at:notice.date)
                    }
                }
                let pending = await UNUserNotificationCenter.current().pendingNotificationRequests()
                for request in pending where request.identifier.hasPrefix("vitalis.stress.") {
                    if let id = UUID(uuidString:String(request.identifier.dropFirst("vitalis.stress.".count))) { try await ledger.markNotified(id,at:Date()) }
                }
            }
            while stressAlertsEnabled, let event = try await ledger.notificationCandidate(for:report,now:Date()) {
                let settings = await UNUserNotificationCenter.current().notificationSettings()
                guard settings.authorizationStatus == .authorized || settings.authorizationStatus == .provisional else { stressAlertStatus = "Сповіщення вимкнено в iOS."; return }
                let content = UNMutableNotificationContent()
                content.title = "VITALIS · високий індекс стресу"
                let kind = event.point.estimateKind == .preliminary ? "Попередня оцінка" : "Оцінка"
                content.body = "\(kind) \(Int((event.point.score ?? 0).rounded()))/100 за вимірюванням о \(event.point.measuredAt.formatted(date:.omitted,time:.shortened)). Можна зробити спокійну паузу й перевірити самопочуття."

                content.sound = .default
                let request = UNNotificationRequest(identifier:"vitalis.stress."+event.id.uuidString,content:content,trigger:nil)
                try await UNUserNotificationCenter.current().add(request)
                try await ledger.markNotified(event.id,at:Date())
            }
        } catch { stressStatus = "Оцінку не оновлено: \(error.localizedDescription). У фоні захищені дані можуть бути недоступні до розблокування iPhone." }
    }
}

private struct DayStressDetail: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        TimelineView(.periodic(from: .now, by: 60)) { context in
        List {
            Section("Стрес · експериментальний індекс") {
                let current = connection.stressReport?.current(at: context.date)
                let last = current ?? connection.stressReport?.lastAvailable(at: context.date, calendar: .current)
                Text("\(formattedScore(last?.score)) / 100").font(.largeTitle)
                Text(current == nil ? "Остання доступна оцінка за сьогодні — не поточний рівень стресу." : (current?.estimateKind == .preliminary ? "Попередня оцінка за свіжим пульсом і старішим HRV." : "Повна оцінка за близькими вимірюваннями HRV та пульсу."))
                if last == nil { Text("Сьогодні ще немає придатної оцінки.") }
                Text(connection.stressStatus)
                if let last {
                    Text("Оцінка за вимірюванням: \(last.measuredAt.formatted(date:.abbreviated,time:.shortened))")
                    if let hrvAt = last.hrvMeasuredAt { Text("HRV виміряно: \(hrvAt.formatted(date:.abbreviated,time:.shortened))") }
                    if let pulseAt = last.pulseMeasuredAt { Text("Пульс виміряно: \(pulseAt.formatted(date:.abbreviated,time:.shortened))") }
                    if last.estimateKind == .preliminary, let weight = last.hrvWeight {
                        Text("Вага HRV в цій оцінці: \(Int((weight * 100).rounded()))%. База HRV: \(last.hrvBaselineDays ?? 0) днів; пульсу: \(last.pulseBaselineDays ?? 0) днів. Старіший HRV має менший вплив.")
                    }

                    Text("HRV \(formattedScore(last.hrv)) мс · пульс \(formattedScore(last.pulse)) уд/хв")
                    Text("Особистий baseline: \(last.baselineDays) попередніх днів у тому самому 6-годинному діапазоні й того самого джерела.")
                }
                if let latest = connection.stressReport?.latest, latest.reason != nil {
                    Text("Останній запис HRV: \(latest.measuredAt.formatted(date:.abbreviated,time:.shortened)). \(latest.reason ?? "")")
                }
                Text("Оновлення синхронізує наявні дані. VITALIS не може примусити Apple Watch виконати новий вимір HRV. Дихальні сеанси не використовуються як оцінка повсякденного стресу.").font(.caption)
                Button("Оновити дані") { Task { await connection.connect() } }.disabled(connection.busy || connection.analyticsBusy)
            }
            Section("Сповіщення") {
                Button(connection.stressAlertsEnabled ? "Вимкнути сповіщення" : "Увімкнути сповіщення") { Task { await connection.configureStressAlerts(enable:!connection.stressAlertsEnabled) } }.disabled(connection.stressConfigBusy)
                Text(connection.stressAlertStatus)
                Text("Високі значення фіксуються при надходженні доступних даних. Apple Watch та iOS можуть затримувати доставку. Це не безперервний моніторинг; після примусового закриття чи блокування телефона можливі пропуски або затримки сповіщень.")
            }
            Section("Вимірювання сьогодні") {
                if let report = connection.stressReport {
                    Chart {
                        ForEach(report.points.filter { $0.score != nil && Calendar.current.isDate($0.measuredAt, inSameDayAs: context.date) }) { point in
                            PointMark(x:.value("Час",point.measuredAt),y:.value("Індекс",point.score ?? 0))
                                .foregroundStyle((point.score ?? 0) >= DayStress.highThreshold ? Color.orange : DesignTokens.Color.accent)
                                .symbol(point.estimateKind == .preliminary ? .diamond : .circle)
                        }
                        RuleMark(y:.value("Високий",DayStress.highThreshold)).foregroundStyle(.orange.opacity(0.3))
                    }.chartYScale(domain:0...100).frame(height:190)
                    Text("Лише окремі оцінки. Коло — повна оцінка, ромб — попередня. Прогалини між точками не означають низький стрес.").font(.caption)
                }
            }
            Section("Зафіксовані високі значення") {
                if connection.stressEvents.isEmpty { Text("Високих значень ще не зафіксовано.") }
                ForEach(Array(connection.stressEvents.suffix(50).reversed())) { event in
                    VStack(alignment:.leading) {
                        Text("\(formattedScore(event.point.score))/100 · \(event.point.measuredAt.formatted(date:.abbreviated,time:.shortened))")
                        Text("Отримано \(event.detectedAt.formatted(date:.omitted,time:.shortened))").font(.caption).foregroundStyle(.secondary)
                    }
                }
            }
            Section("Як рахуємо") {
                Text("Повна оцінка: HRV та пульс у спокої того самого пристрою в межах ±5 хвилин, ≥7 попередніх придатних днів. Попередня: новий пульс у спокої та останній придатний HRV віком до 6 годин; окремі бази HRV і пульсу, щонайменше 7 попередніх дат кожна. Між HRV і новим пульсом не повинно бути записаного сну.")
                Text("Попередня оцінка: вага HRV = 0,65 × exp(−вік HRV / 2 год); решта ваги належить пульсу. Шість годин і швидкість зменшення ваги — початкові інженерні правила, не підтверджена фізіологічна модель.")
                Text("За доступними записами виключаються сон, тренування (−15/+60 хв) та дихання (−5/+10 хв). Невідомий рух не вважається спокоєм. Читання даних не гарантує повноти записів.")

                Text("Повна оцінка = 50 + 20 × (−0,65 × z(HRV) + 0,35 × z(пульсу)), обмежений 0–100; z обмежені ±3. HRV: log1p, медіана/MAD; мінімальні масштаби 0,10 для log-HRV і 3 уд/хв для пульсу. Ці ваги й пороги — експериментальні правила VITALIS. Індекс не вимірює відсоток психологічного стресу й не є діагнозом.")
                Text("Recovery та нічний HRV не змінюються від цієї оцінки.")
            }
        }
        }.navigationTitle("Денний стрес")
            .toolbar { ToolbarItem(placement:.confirmationAction) { Button("Готово") { dismiss() } } }
    }
}

private struct DayEnergyDetail: View {
    @EnvironmentObject private var connection: AppleHealthConnection
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        TimelineView(.periodic(from: .now, by: 60)) { context in
            List {
                Section("Енергія зараз · попередня оцінка") {
                    let report = connection.energy(at: context.date)
                    Text("\(formattedScore(report?.value)) / 100").font(.largeTitle).foregroundStyle(.purple)
                    Text(connection.energyStatus)
                    if let report {
                        Text(report.activityCost == nil ? "Неповні дані: денне навантаження не враховано." : "Враховано час неспання, додаткову активність і доступні записи денного сну.")
                    }
                    if let input = connection.energySnapshot {
                        Text("Дані оновлено: \(input.updatedAt.formatted(date: .abbreviated, time: .shortened))")
                        if context.date.timeIntervalSince(input.updatedAt) > 2 * 3600 {
                            Text("Дані активності та сну застаріли. Онови показники; зараз змінюється лише внесок часу неспання.").foregroundStyle(.orange)
                        }
                    }
                }
                if let report = connection.energy(at: context.date), let input = connection.energySnapshot {
                    Section("Що вплинуло") {
                        LabeledContent("Ранковий Recovery", value: formattedScore(report.morning))
                        LabeledContent("Неспання · \(formattedScore(report.awakeHours)) год", value: "−\(formattedScore(report.awakeCost))")
                        LabeledContent("Додаткова активність", value: report.activityCost.map { "−\(formattedScore($0))" } ?? "Немає достатньо даних")
                        LabeledContent("Денний сон · \(Int(report.napMinutes)) хв", value: "+\(formattedScore(report.sleepCredit))")
                        Text("Від пробудження: \(input.wake.formatted(date: .abbreviated, time: .shortened)). Recovery залишається зафіксованим.")
                        Text("Активність: \(formattedScore(input.activity.current)) ккал. Особиста база: \(report.baselineDays) попередніх дат за той самий час доби; потрібно щонайменше 7.")
                    }
                }
                Section("Повнота даних") {
                    Text("Навантаження враховується лише через активні калорії Apple Health. Кроки й тренування повторно не додаються. Відсутні записи не вважаються нульовою активністю.")
                    Text("Враховуємо лише доступні записи сну з того самого джерела й пристрою, що й основний сон. Відсутність запису не підтверджує відсутність денного сну.")
                    Text("Стрес у цій версії ще не впливає на енергію: денні вимірювання нерегулярні. Низький пульс або спокій не вважаються підзарядкою.")
                }
                Section("Як рахується") {
                    Text("Старт = ранковий Recovery. Неспання: −3 бали/год. Додаткова активність понад особисту медіану: −10 × перевищення / max(100 ккал, медіана), максимум −20. Денний сон: +8 балів/год, максимум +12; час сну виключається з неспання. Результат обмежено 0–100.")
                    Text("Це початкові інженерні коефіцієнти, які потребують перевірки за самопочуттям. Індекс не вимірює фізіологічний запас енергії та не має підтвердженої клінічної валідності.")
                    Text(DayEnergy.version).font(.caption).foregroundStyle(.secondary)
                }
            }
        }
        .navigationTitle("Енергія")
        .toolbar { ToolbarItem(placement: .confirmationAction) { Button("Готово") { dismiss() } } }
    }
}
