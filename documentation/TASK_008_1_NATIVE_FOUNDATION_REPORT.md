# TASK 008.1 — Native SwiftUI foundation

Date: 2026-11-09. Implemented source and submitted for owner review. **No iOS compilation or physical-device execution has been performed.** Budget remains zero; no account enrollment, paid service, package installation, cloud run or HealthKit capability activation.

## Delivered scope

`native/VITALIS/` contains a SwiftUI application entry point, shared-scheme Xcode app project, a local dependency-free Swift package, provisional design system, EnergySphere, Dashboard and minimal native navigation. Deployment target is iOS 17; confirm actual phone OS and runner SDK before the first Apple build. The Xcode project has no development team, signing key, HealthKit entitlement, health usage-purpose entry or enabled system capability. The prototype bundle identifier must be replaced with a unique owner-controlled identifier before Personal Team provisioning.

The latest implemented reference reviewed was TASK006.4: centered wordmark/title, sphere, VITAL presentation, compact Recovery, one history area and Today/History/Profile navigation. This replaces the earlier dense card grid as the composition basis. The owner's subsequent clarification governs: **the visual layer is an early replaceable prototype, not final production design**. No rendered visual fidelity, safe-area behavior or frame-rate claim is made without an Apple runtime.

## Source map and replaceability

| Location | Responsibility | Replacement boundary |
| --- | --- | --- |
| `App/VitalisApp.swift` | Composition root, native TabView/NavigationStack | Chooses disabled service/test storage; features never access them directly |
| `Features/Dashboard/DashboardState.swift` | Immutable presentation text and explicit empty state | Future use-case presenter may supply state without adding services to the view |
| `Features/Dashboard/DashboardView.swift` | Dashboard layout, explanation sheet | Replace layout independently of domain/storage/HealthKit |
| `Features/Settings/SettingsView.swift` | Profile/isolation explanation and Health permission education | No system permission request or fake success action |
| `DesignSystem/DesignTokens.swift` | Central colors, semantic typography, spacing, radii, layout and motion constants; reusable surface | Provisional lightweight token namespace, no theme engine or design-system framework |
| `DesignSystem/EnergySphere.swift` | Glass, internal filaments/particles, external halo, decorative motion | Accepts appearance only; no health model, score calculation, storage or API dependency |
| `DesignSystem/PlaceholderView.swift` | Reusable empty/information state | Screen content supplies text; token-driven styling |
| `Core/Sources/VitalisCore/` | Dataset/provenance types, HealthKit interfaces, repository contract and fictional memory store | Foundation-only Swift package; no SwiftUI, HealthKit or network import |
| `Core/Tests/VitalisCoreTests/` | Eight executable Swift XCTest cases | Platform-independent logic, pending a Swift toolchain |
| `VITALIS.xcodeproj/` | App source references, local Core package link and shared scheme | Deterministically generated metadata; actual Xcode validation pending |

Screen styles use centralized tokens and semantic scalable system fonts. Sphere-specific numeric proportions live inside its isolated renderer; they are decorative geometry rather than application rules. No screen hardcodes colors or custom font sizes. A redesign may replace tokens, views and sphere without changing interfaces or storage. No second analytics implementation was created.

## Dashboard and EnergySphere behavior

The Dashboard displays an em dash for VITAL, explains that health data is not connected, leaves Recovery unavailable and shows a history empty state. It contains no fabricated measurements, fake plotted trend, invented dates of observations or synthetic score. Profile is not activated. Display text is Ukrainian. The education sheet explains that sphere illumination is decorative and does not measure physiological energy.

Canvas draws a translucent circular gradient, neutral rim/reflection arcs, five luminous filaments, 40 interior points and 36 external halo points. Deterministic geometry avoids per-frame randomness or particle simulation. Slow breathing and orbital motion use TimelineView with a minimum 1/24-second interval. Reduce Motion, inactive scene, Low Power Mode or view disappearance pauses the animation. Opacity is bounded; tint/illumination/motion are presentation inputs. The default low-intensity green light is explicitly a decorative prototype state, not an available health result. No red “low health” state is invented when no score exists.

The sphere approximates the reference optically; it is not a physically based glass simulation or a verified photographic match. No remote asset, image generation, shader package, video or network resource is used. Complete offscreen occlusion detection inside a scroll view is not implemented. Battery, smoothness, antialiasing and actual frame cadence require physical-device profiling. Public API references consulted: [Apple TimelineSchedule](https://developer.apple.com/documentation/swiftui/timelineschedule/animation(minimuminterval:paused:)), [Canvas rendering](https://developer.apple.com/documentation/swiftui/canvas/rendersasynchronously).

Layout uses a width-capped scroll container and a sphere capped within the available content width. Native tabs and navigation own bottom safe areas; only backgrounds ignore safe areas. Semantic font sizes, multiline text and scrollable content support later Dynamic Type verification. The decorative Canvas is hidden from accessibility, while text/buttons remain semantic controls. Portrait/landscape orientations are declared. iPhone-size, keyboard, safe-area, VoiceOver, largest text and sheet interaction checks remain **unexecuted** pending macOS/iPhone access.

## Storage and HealthKit isolation

Dataset identity includes both a namespace UUID and an explicit kind: synthetic, imported personal or live HealthKit. Samples carry their dataset, native UUID, metric, original value representation, extraction unit, timestamps and available source/version/device/timezone fields. These are contracts, not a claim of recovering original XML lexical values from HealthKit.

`LocalHealthRepository` requires atomic batch samples/deletions/anchor publication. `InMemorySyntheticRepository` is a volatile actor for fictional tests only: personal/live reads and writes are refused; retries preserve one UUID; conflicting content fails; mismatched namespaces fail before state publication; tombstones prevent resurrection within the dataset/metric namespace. Anchor and records are published without suspension only after all batch checks. This verifies an in-memory transaction design, **not** power-loss durability, encrypted storage, persistent migrations or production HealthKit ingestion. No file-backed adapter is enabled.

`HealthAuthorizationProviding`, `HealthDataReading` and `HealthChangeObserving` establish replaceable boundaries. Observer events contain no sample payload; changes carry samples, deletion IDs and opaque anchor bytes. `DisabledHealthService` reports verification required and throws for authorization/read attempts. The permission screen is informational. There is no `HKHealthStore`, Apple Health write method or sync loop. No initial historical or background synchronization is claimed.

Before a later real adapter is enabled, verify the owner's free Personal Team capability/provisioning support, inspect actual signed HealthKit/background entitlements, install on a physical iPhone and exercise read-only authorization/queries. Framework availability or simulator compilation is insufficient. No paid membership, TestFlight, Xcode Cloud or free interactive cloud-Mac availability is assumed. Existing personal-data transfer restrictions remain in force.

## Verification results

| Check | Actual result |
| --- | --- |
| Deterministic Xcode metadata generation and `--check` | PASS on Windows |
| Python structural/security regression suite | **8/8 passed** on Windows |
| PBX object identity/reference consistency | PASS within structural suite; not an Apple project parser |
| Shared scheme XML/target references | PASS within structural suite |
| Presentation dependency isolation and token boundary | PASS within structural suite |
| No native entitlements, private keys, health DB/archive or network implementation | PASS within structural suite |
| Swift XCTest logic suite | **8 cases added; NOT RUN** — Swift executable unavailable |
| SwiftUI syntax/type checking/linking | **NOT RUN** — no macOS/Xcode |
| Simulator or physical iPhone build/run | **NOT RUN** |
| Actual device layout, accessibility, performance or Personal Team signing | **NOT RUN** |

The Python tests validate metadata and source boundaries; they do not execute Swift or prove the actor logic. Swift tests cover kind-based identities, same-batch retry, personal/live rejection, cross-namespace rollback/cursor consistency, conflicting UUID rejection, idempotent deletion/tombstones, isolation between synthetic datasets and disabled-provider behavior. No test suite is represented as clinical validation.

Reproduction from repository root:

```powershell
backend/.venv/Scripts/python.exe scripts/generate_native_project.py --check
backend/.venv/Scripts/python.exe scripts/test_native_foundation.py
```

On an approved available compatible macOS machine (no paid provisioning required for simulator compilation):

```sh
xcodebuild -list -project native/VITALIS/VITALIS.xcodeproj
xcodebuild -project native/VITALIS/VITALIS.xcodeproj -scheme VITALIS \
  -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath /tmp/vitalis-derived CODE_SIGNING_ALLOWED=NO build
swift test --package-path native/VITALIS/Core
```

The generator is standard-library Python and refuses differing existing project metadata. No third-party package is needed. The Swift package tests run separately from the app shared scheme; no Xcode test target or simulator UI test is falsely claimed. A first actual build may reveal compiler/project integration issues that Windows checks cannot detect. See native README for the complete simulator/device acceptance checklist.

## Preservation, security and limitations

Only the new native tree, its two generic validation/generation scripts, this report and separate task evidence are created. No existing backend, analytics formula, API contract, web source, npm/Python manifest or database is intentionally edited. Native-local ignore rules exclude signing material, personal DBs/archives, user state and build outputs. This does not close the repository-wide pre-upload blockers identified in TASK008.0; no Git stage/commit/push or CI workflow is performed. Source-only native files may be copied between the IDE checkout and canonical development tree; personal data is never copied.

No app icon/production assets, durable personal database, authentication, network adapter, watchOS target, actual HealthKit permissions, personal score activation or additional functional dashboard page is delivered. History/Profile are minimal foundation states, not implemented health features. No existing database is opened for writing. No backend/full web regression rerun is necessary for these isolated source additions; preservation hashes are checked separately and recorded in `task0081-foundation/verification.json`.

Final canonical-copy checks passed all eight structural tests. Accepted hashes match for the personal database, four accessible protected historical/development databases, 42 backend source files and the frontend package-lock. Four older database paths from the import receipt are unavailable and were not reverified; this does not assert they were deleted by this task. Fifteen native files and the two generic scripts were synchronized between the IDE checkout and `C:/Projects/VITALIS`; no personal data was copied. Evidence includes `project-check.txt`, `structure-tests.txt` and source SHA-256 inventory in `verification.json`.

## Acceptance boundary

Source implementation and Windows structural checks are complete. **Apple build readiness is unverified until the listed macOS checks run.** The next useful verification is an owner-approved zero-spend unsigned macOS simulator build, followed by eligible Personal Team shell installation only when a supported free provisioning/device access path exists. Do not infer a working HealthKit connection or authorize spending from this delivery. Stop here and await owner review; no next stage is started.
