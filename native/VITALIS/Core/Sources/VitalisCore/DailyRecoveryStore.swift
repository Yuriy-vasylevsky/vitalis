import Foundation

public struct FrozenRecovery: Codable, Sendable {
    public let id: UUID
    public let dataset: DatasetID
    public let day: Date
    public let fixedAt: Date
    public let revision: Int
    public let replaces: UUID?
    public let result: CurrentRecovery
}
public struct RecoveryResolution: Sendable {
    public let fixed: FrozenRecovery?
    public let nightDataChanged: Bool
}
public enum DailyRecoveryError: Error { case invalidDataset, invalidFile, staleRevision, noAvailableResult }

/// Append-only revisions in one atomic, protected file. One writer per app data directory.
public actor DailyRecoveryStore {
    private let file: URL
    private let dataset: DatasetID
    private struct State: Codable {
        var schema = 1
        let dataset: DatasetID
        var records: [FrozenRecovery] = []
    }
    public init(file: URL, dataset: DatasetID) throws {
        guard dataset.kind == .liveHealthKit else { throw DailyRecoveryError.invalidDataset }
        self.file = file; self.dataset = dataset
    }
    private func load() throws -> State {
        guard FileManager.default.fileExists(atPath: file.path) else { return State(dataset: dataset) }
        let state = try JSONDecoder().decode(State.self, from: Data(contentsOf: file))
        guard state.schema == 1, state.dataset == dataset,
              Set(state.records.map(\.id)).count == state.records.count,
              state.records.allSatisfy({ $0.dataset == dataset && $0.result.value != nil }) else { throw DailyRecoveryError.invalidFile }
        return state
    }
    private func calendar(_ timezone: String) throws -> Calendar {
        guard let zone = TimeZone(identifier: timezone) else { throw DailyRecoveryError.invalidFile }
        var calendar = Calendar(identifier: .gregorian); calendar.timeZone = zone; return calendar
    }
    private func sameRecoveryDay(_ record: FrozenRecovery, _ candidate: CurrentRecovery) throws -> Bool {
        let zone = try calendar(record.result.timezone)
        // Existing reference timezone owns the day; travel must not silently replace that morning.
        if zone.isDate(record.day, inSameDayAs: candidate.asOf) { return true }
        if let end = candidate.sleepEndedAt, zone.isDate(record.day, inSameDayAs: end),
           candidate.asOf.timeIntervalSince(end) <= 36 * 3600 { return true }
        return false
    }
    private func nightChanged(_ old: CurrentRecovery, _ new: CurrentRecovery) -> Bool {
        if let a = old.sleepStartedAt, let b = old.sleepEndedAt,
           let c = new.sleepStartedAt, let d = new.sleepEndedAt, (d <= a || c >= b) {
            return false // A separate daytime nap does not revise the morning night.
        }
        if old.sleepStartedAt != new.sleepStartedAt || old.sleepEndedAt != new.sleepEndedAt { return true }
        for name in ["hrv", "duration"] {
            let a = old.components.first { $0.name == name }, b = new.components.first { $0.name == name }
            if a?.raw != b?.raw || a?.source != b?.source || Set(a?.inputIDs ?? []) != Set(b?.inputIDs ?? []) { return true }
        }
        return false
    }
    public func resolve(_ candidate: CurrentRecovery, replacing expectedID: UUID? = nil) throws -> RecoveryResolution {
        var state = try load()
        let existing = try state.records.reversed().first { try sameRecoveryDay($0, candidate) }
        if let existing, expectedID == nil {
            return RecoveryResolution(fixed: existing, nightDataChanged: nightChanged(existing.result, candidate))
        }
        if let expectedID {
            guard existing?.id == expectedID else { throw DailyRecoveryError.staleRevision }
        }
        guard let value = candidate.value, value.isFinite, (0...100).contains(value), let end = candidate.sleepEndedAt else {
            if expectedID != nil { throw DailyRecoveryError.noAvailableResult }
            return RecoveryResolution(fixed: nil, nightDataChanged: false)
        }
        let zone = try calendar(existing?.result.timezone ?? candidate.timezone)
        let day = existing?.day ?? zone.startOfDay(for: end)
        let record = FrozenRecovery(id: UUID(), dataset: dataset, day: day, fixedAt: candidate.asOf,
            revision: (existing?.revision ?? 0) + 1, replaces: existing?.id, result: candidate)
        state.records.append(record)
        let data = try JSONEncoder().encode(state)
        #if os(iOS)
        try data.write(to: file, options: [.atomic, .completeFileProtection])
        #else
        try data.write(to: file, options: .atomic)
        #endif
        return RecoveryResolution(fixed: record, nightDataChanged: false)
    }
}
