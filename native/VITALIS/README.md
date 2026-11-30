# VITALIS native foundation

Provisional, replaceable SwiftUI presentation. No health data, network transport, HealthKit entitlement or live score calculation. Budget: zero. Requires macOS/Xcode for SwiftUI compilation; no successful Apple build is claimed from Windows.

## Source boundaries

- `App`: composition root and native tabs; injects an explicitly disabled HealthKit provider and volatile synthetic-only repository. Neither supplies fake dashboard measurements.
- `Features`: Dashboard consumes a presentation state; History is empty; Profile explains isolation and links to a read-only permission education screen. No data-service imports.
- `DesignSystem`: centralized theme tokens, reusable surfaces/placeholders and isolated decorative EnergySphere. Replace these files and view composition without changing storage or HealthKit contracts.
- `Core`: dependency-free Swift package with framework-independent dataset identities, read-only HealthKit interfaces and transactional repository contract. Its in-memory implementation is fictional test storage, not durable personal storage.
- `VITALIS.xcodeproj`: app target and shared scheme, local Core package, iOS 17 deployment target, no team or HealthKit entitlements. Bundle identifier is a prototype placeholder; choose an owner-controlled unique ID before provisioning.

The visual layer is not a final production design. Glass, internal emerald filaments and external halo match the current direction; Canvas approximates optical effects without a shader or downloaded image. Illumination is decorative in this shell, not a score. No red health state is invented. EnergySphere accepts tint/light/motion appearance only; any future score-to-color mapper must remain a separate presentation adapter.

Layout uses a width-capped scroll view and native TabView/NavigationStack safe areas. Background alone ignores safe areas. System text styles support Dynamic Type. No fixed dashboard height or fabricated trend is used. Canvas is hidden from accessibility; semantic score and explanatory text remain accessible. Animation uses a bounded 24 fps schedule, fixed 40 interior/36 halo particles and five filaments. Reduce Motion, inactive scenes, disappearing views and Low Power Mode pause decorative motion. There is no claim of measured battery performance or exact offscreen occlusion detection while scrolling.

## Windows checks

From repository root, with the existing Python venv:

```powershell
backend/.venv/Scripts/python.exe scripts/generate_native_project.py --check
backend/.venv/Scripts/python.exe scripts/test_native_foundation.py
```

The generator is stdlib-only and deterministic. It refuses to overwrite differing Xcode metadata. Review manual Xcode changes before regenerating; do not destroy them. Windows checks inspect structure/boundaries, not Swift syntax, Apple linking or UI rendering.

## Swift core tests (not executed on this Windows machine)

With a compatible Swift toolchain, no third-party packages:

```sh
cd native/VITALIS/Core
swift test
```

Eight XCTest cases cover namespace identity, synthetic-only writes, idempotent retry, rollback/cursor consistency, conflicting UUIDs, deletion replay, cross-dataset isolation and disabled HealthKit. They execute Swift logic; Python checks do not substitute for them. The actor test store has no disk durability and must not be used as a real HealthKit persistence implementation.

## Required macOS verification

No cloud workflow is installed or dispatched by this task. On an approved available macOS/Xcode machine or within an approved zero-spend runner allowance:

```sh
xcodebuild -list -project native/VITALIS/VITALIS.xcodeproj
xcodebuild -project native/VITALIS/VITALIS.xcodeproj -scheme VITALIS \
  -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
  -derivedDataPath /tmp/vitalis-derived CODE_SIGNING_ALLOWED=NO build
swift test --package-path native/VITALIS/Core
```

Select an installed simulator using `xcrun simctl list devices available`; build/run on its explicit destination and inspect 320/375/390/430-point portrait widths, landscape, largest accessibility text, VoiceOver, tab changes, scroll, explanation sheet, profile/permission navigation, Reduce Motion, Low Power Mode and background/foreground. Check render/thermal cost on an actual phone before calling the animation smooth or battery efficient.

An unsigned simulator build is not a device-installable build. For eligible Personal Team shell testing, use authorized compatible Xcode access, sign in directly, choose a unique bundle ID/team and pair/trust the physical iPhone as supported; enable Developer Mode when required. Do not place account credentials in CI. Profiles expire under Apple's free-account limits; no TestFlight/Xcode Cloud entitlement is assumed. No available free interactive cloud Mac/device-pairing path has yet been demonstrated.

HealthKit remains disabled even if the shell installs. Before enabling it in a separate task, verify capability/provisioning/signature entitlements and physical read authorization/query behavior with the owner's account. If unsupported, retain the disabled adapter and seek an owner decision; do not purchase membership automatically. Personal and imported data must never enter Git or cloud build inputs. No existing web/backend/API/database is replaced.
