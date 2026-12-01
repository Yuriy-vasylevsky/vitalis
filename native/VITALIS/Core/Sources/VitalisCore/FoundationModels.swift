import Foundation

public enum DatasetKind: String, Hashable, Codable, Sendable { case synthetic, importedPersonal, liveHealthKit }

public struct DatasetID: Hashable, Codable, Sendable {
    public let kind: DatasetKind
    public let id: UUID
    public init(kind: DatasetKind, id: UUID) { self.kind = kind; self.id = id }
}

/// A namespace is always explicit. No sample values or source names are needed by the shell.
public struct DatasetDescriptor: Equatable, Sendable {
    public let identity: DatasetID
    public let title: String
    public init(identity: DatasetID, title: String) { self.identity = identity; self.title = title }
}

public enum HealthCapability: Equatable, Sendable {
    case verificationRequired, unavailable, enabledAndVerified
}

public enum ReadAccessState: Equatable, Sendable {
    case notRequested, requestCompletedAccessUnknown, noAccessibleSamples
}

public enum HealthMetric: String, Hashable, CaseIterable, Codable, Sendable {
    case heartRate, hrvSDNN, restingHeartRate, sleep, respiratoryRate
    case steps, activeEnergy, workouts, walkingRunningDistance, vo2Max, sleepingWristTemperature, oxygenSaturation, mindfulSession
}

public enum HealthServiceError: Error, Equatable { case capabilityNotVerified }

/// Interfaces only: no HealthKit framework dependency or entitlement in the shell.
public protocol HealthAuthorizationProviding: Sendable {
    func capability() async -> HealthCapability
    func requestReadAccess(to metrics: Set<HealthMetric>) async throws -> ReadAccessState
}

public struct HealthSample: Equatable, Codable, Sendable {
    public let dataset: DatasetID
    public let nativeID: UUID
    public let metric: HealthMetric
    public let originalValue: String
    public let unit: String
    public let start: Date
    public let end: Date
    public let sourceIdentifier: String
    public let sourceVersion: String?
    public let deviceDescriptor: String?
    public let timezoneMetadata: String?

    public init(dataset: DatasetID, nativeID: UUID, metric: HealthMetric,
                originalValue: String, unit: String, start: Date, end: Date,
                sourceIdentifier: String, sourceVersion: String? = nil,
                deviceDescriptor: String? = nil, timezoneMetadata: String? = nil) {
        self.dataset = dataset; self.nativeID = nativeID; self.metric = metric
        self.originalValue = originalValue; self.unit = unit; self.start = start; self.end = end
        self.sourceIdentifier = sourceIdentifier; self.sourceVersion = sourceVersion
        self.deviceDescriptor = deviceDescriptor; self.timezoneMetadata = timezoneMetadata
    }
}

public struct HealthChangeBatch: Sendable {
    public let dataset: DatasetID
    public let metric: HealthMetric
    public let samples: [HealthSample]
    public let deletedIDs: Set<UUID>
    public let nextAnchor: Data
    public init(dataset: DatasetID, metric: HealthMetric, samples: [HealthSample],
                deletedIDs: Set<UUID>, nextAnchor: Data) {
        self.dataset = dataset; self.metric = metric; self.samples = samples
        self.deletedIDs = deletedIDs; self.nextAnchor = nextAnchor
    }
}

public protocol HealthDataReading: Sendable {
    func changes(in dataset: DatasetID, metric: HealthMetric, after anchor: Data?) async throws -> HealthChangeBatch
}

/// A signal to query changes, never a measurement payload.
public protocol HealthChangeObserving: Sendable {
    func notifications(for metric: HealthMetric) async -> AsyncStream<Void>
}

public struct DisabledHealthService: HealthAuthorizationProviding, HealthDataReading {
    public init() {}
    public func capability() async -> HealthCapability { .verificationRequired }
    public func requestReadAccess(to metrics: Set<HealthMetric>) async throws -> ReadAccessState {
        throw HealthServiceError.capabilityNotVerified
    }
    public func changes(in dataset: DatasetID, metric: HealthMetric, after anchor: Data?) async throws -> HealthChangeBatch {
        throw HealthServiceError.capabilityNotVerified
    }
}
