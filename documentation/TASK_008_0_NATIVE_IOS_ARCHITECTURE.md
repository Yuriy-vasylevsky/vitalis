# TASK 008.0 — Native iOS foundation and hybrid development readiness

Date: 2026-11-08. Status: architecture submitted for owner approval. Windows remains the authoring environment; macOS provides Apple SDK compilation and signing. No native implementation, dependency installation, cloud workflow, account enrollment, upload or purchase was performed.


## Owner clarification ? zero-budget baseline (governing revision)

The owner has **no Apple Developer Program membership**. Budget is **zero until explicitly approved**. This revision supersedes any earlier suggestion to prioritize paid membership, TestFlight, or Xcode Cloud. Cost figures later in this document are comparisons only, not a purchasing plan. No account login, enrollment, cloud execution, service purchase or implementation has occurred.

### Revised delivery priorities

1. Native SwiftUI application shell and native navigation, without restricted capabilities.
2. Approved near-black/emerald visual system.
3. Reusable animated **EnergySphere**: translucent glass, internal green particles and external halo together; bounded animation, Reduce Motion/Low Power handling, neutral missing state. Fictional preview values are visibly synthetic and never represent owner physiology.
4. Offline local data architecture and isolated fictional storage tests; no imported personal database bundled into the app or CI.
5. HealthKit integration protocols and explanatory permission screens, with the real adapter disabled until capability verification. A designed permission screen is not a working system authorization flow.
6. Manual cloud-build feasibility: owner-triggered unsigned simulator compilation first, eligible Personal Team device testing only when an actual supported signing/install path is available at no cost.

These shell/design/storage/interface deliverables belong in 008.1, rather than delaying every visual until 008.8. Stage 008.8 remains the connected, hardware-validated dashboard. Stages 008.2?008.4 remain capability-gated; 008.6 is optional and disabled, not a reason to purchase services.

### Free account and Personal Team: verified limits and unverified capabilities

Apple documents free Personal Team device testing through signing in to **Xcode**, with up to 10 App IDs, 3 devices and 3 installed apps per device; relevant registrations/profiles expire after seven days and rebuilding/reinstallation is required. This establishes an eligible free shell-testing route when compatible macOS/Xcode and device access exist. It does not establish an unattended Windows-to-iPhone installation pipeline. [Apple account and Personal Team limits](https://developer.apple.com/help/account/basics/about-your-developer-account/).

Apple's capability reference explicitly says provisioning capabilities depend on membership. Its extracted web table lists HealthKit but loses the availability markers; therefore this audit **cannot verify Personal Team HealthKit eligibility from that rendering** and does not assert either availability or a universal prohibition. An attempted direct public HTML fetch from the local environment was network-blocked. No owner account/profile or device was accessed. HealthKit and its background-delivery entitlement remain **unverified and disabled**, independently of whether the framework compiles for a simulator. [Apple supported capabilities](https://developer.apple.com/help/account/reference/supported-capabilities-ios/).

Before implementing the real HealthKit adapter, verify in a compatible Xcode session with the owner's Personal Team: capability availability, actual generated provisioning profile, signed app entitlements (`com.apple.developer.healthkit` and, separately, background delivery), successful installation, system authorization and a read-only query on the physical iPhone. Record sanitized pass/fail evidence and precise signing errors without uploading credentials or samples. Background delivery requires its own entitlement and hardware behavior checks. A simulator query or an unsigned binary does not satisfy this gate. If the required capability cannot be provisioned for Personal Team, stop that integration; retain the shell and explain the blocker without requesting payment automatically.

### Replaceable interfaces: no architectural rewrite

Define framework-independent `HealthDataReading`, `HealthAuthorizationProviding`, `HealthChangeStreaming`, `HealthAnchorStoring` and local repository contracts. Use an explicit capability state such as `notConfigured`, `verificationRequired`, `unsupported`, or `enabledAndVerified`, separate from read-permission uncertainty and empty data. Compose the default shell with a disabled provider; use an explicitly fictional provider only in preview/tests. Neither can silently substitute for live HealthKit data.

The future HealthKit adapter implements those contracts behind a separate module/build configuration. Adding it later changes composition and signing configuration, not feature views, raw store namespaces or the approved analytics engine. The shell target must not require HealthKit/background entitlements to sign. Keep permission education/settings navigation testable without making authorization calls. Local storage and sync state-machine tests use fictional records; real observers, anchors, deletions and physical synchronization claims wait for the gate above.

### Manual cloud build and physical installation feasibility

| Route | Zero-budget feasibility | Current blocker/action |
| --- | --- | --- |
| Windows authoring | Feasible for Swift source/project metadata and generic tests; not SwiftUI SDK execution | No installation or implementation in this task |
| Manually triggered GitHub standard macOS CI | Conditional: unsigned simulator build can avoid Apple membership | Verify private-repo included allowance and enforced spending block before dispatch; no workflow is run now |
| Interactive Xcode on cloud macOS | No verified free provider/session is available in this audit | A CI runner is not a promised remote desktop; no tunneling, remote-desktop workaround or rented Mac |
| Borrowed/no-cost compatible Mac with Xcode | Potential free Personal Team provisioning and eligible phone shell testing | Owner must actually have authorized access and supported device pairing; none is assumed |
| Remote cloud Mac to local physical iPhone | Not established | Physical pairing/install connectivity must be demonstrated; a manually triggered CI build alone does not provide it |
| Xcode Cloud | Blocked for current account | Requires paid program membership and initial Xcode workflow setup; excluded from present plan |
| TestFlight/App Store | Blocked for current account | Requires paid program distribution; excluded from present plan |

No zero-cost interactive cloud Mac or Windows-only Personal Team signing service has been verified. Thus **native physical testing is presently conditional**, while unsigned simulator compilation and the existing web-on-iPhone workflow remain possible within their separate prerequisites. Do not upload Apple Account passwords or personal health records to CI. Do not change repository visibility to obtain free builds. If included CI credit is unavailable/exhausted, stop cloud jobs and continue local authoring; no paid overage is permitted.

### Exact payment boundaries

- **No membership payment is required** for authoring the SwiftUI shell, EnergySphere, local architecture, provider interfaces, fictional tests or unsigned simulator builds on an already available free runner/Mac.
- **No membership payment is inherently required for eligible Personal Team shell testing**, but compatible Xcode access, provisioning and device installation must exist. Lack of a Mac access path is a separate infrastructure blocker, not proof that membership alone solves it.
- **Membership becomes a requirement before using TestFlight, App Store distribution or Xcode Cloud**, if the owner later chooses those services. None is needed for the current shell-first scope.
- **For live HealthKit, payment is conditional on verified capability restrictions**: if the owner's free profile cannot provision required entitlements and the chosen supported route requires membership, request a separate owner decision before enrollment. Never represent membership as sufficient proof of working HealthKit; signed entitlements and physical tests still must pass.
- **Cloud-service payment becomes relevant only** if the owner explicitly chooses a paid interactive session or additional CI capacity after free options fail. At that boundary pause the dependent action and present the exact quote/scope. No recurring rental, trial requiring payment, automatic upgrade or overage is authorized.

**Revised next task:** 008.1 ? Zero-budget SwiftUI Shell, EnergySphere and Local Data Interfaces, with repository hardening and a proposed manual unsigned build. HealthKit is an optional disabled boundary. Implementation, repository upload and cloud execution still require owner approval; this clarification does not start them.

## 1. Assessment

The existing modular system can support an independent SwiftUI client while the web dashboard remains available. Recommend GitHub-hosted standard macOS runners for an initially unsigned simulator build, with free Personal Team shell testing considered only after a supported no-cost provisioning/install path is demonstrated. TestFlight is a deferred paid-membership option. This avoids a persistent rented Mac and Xcode Cloud's initial interactive Xcode setup requirement. A runner is an ephemeral CI machine, not a remotely attached physical iPhone or an interactive Xcode workstation.

Readiness is **conditional**: the local source tree is largely untracked, cloud repository visibility/account quotas are unverified, signing material and membership are not established, and repository exclusion rules have gaps. None of those prerequisites is assumed complete. No personal analytics integration is authorized by this task. TASK007.3 remains separate.

## 2. Current architecture audit

Inspection covered root configuration, dependency manifests, architecture/testing documents, backend entry point/startup, analytics/read-service boundaries, HTTP DTOs/routes, frontend transport/proxy/layout, personal-import and quality modules, launch scripts, and prior reliability/redesign reports. This is a structural readiness review, not a new exhaustive code or scientific audit.

| Area | Observed implementation | Native boundary |
| --- | --- | --- |
| Backend | FastAPI `backend/app/main.py`; lifecycle-managed read-only readiness handle; operation-scoped SQLite repository in `app/services/analytics_read.py` | Existing synthetic reader only; no personal upload endpoint |
| Analytics | 21 Python modules under `app/analytics`, deterministic Recovery/VITAL, immutable references, version identity, schema-2 persistence/replay | Remains authoritative; no Swift formula copy or use on personal samples |
| Transport | `app/api/contracts.py`, `read_routes.py`, sanitized errors and local docs; generated TypeScript contract | Native adapter may later consume the unchanged synthetic contract; secure personal sync requires a separate versioned design |
| Personal import | Separate purpose-bound SQLite raw store; deterministic batch/occurrence identities; original provenance and duplicates retained | Not the analytics DB and not an iOS seed database |
| Data quality | Independent root `data_quality/` package with source evidence, A/B/C suitability, recommendations and operational support | Recommendations do not activate sources; no claim of authenticated device identity |
| Web | Next App Router, React/TypeScript, Tailwind, Recharts/Lucide; Today feature, abortable hook, same-origin GET service | Keep running unchanged; do not embed it as the native dashboard |
| Design | Hybrid translucent glass sphere, internal luminous particles plus external halo; presentation-only score response | Recreate visual language in SwiftUI, preserving missingness and accessibility |
| Networking | Next rewrite `/api/v1/*` to loopback FastAPI; explicit private-interface iPhone launcher | Development-only synthetic LAN view; not a personal backend |
| Storage | Existing schema-2 synthetic history, isolated raw personal schema, separate derived quality DB | Live HealthKit uses a third namespace/store; no automatic consolidation |

Existing GET routes: `/api/v1/health`, `/profiles`, `/profiles/{id}/dashboard`, `/scores`, `/sleep`, `/activity`, `/heart`, `/history`, plus compatibility `/health`, local documentation and OpenAPI. UUID validation, date limits, revision identities, unavailable reasons and immutable versions remain unchanged. `/health` alone is process status, not full database readiness.

Dependency snapshots inspected: Python runtime FastAPI 0.162.1, Pydantic 2.14.3, SQLAlchemy 2.1.8, Uvicorn 0.54.0; Pytest 8.3.5 in requirements-dev. Frontend pins Next 16.4.5, React/React DOM 19.3.1, TypeScript 7.0.2, Tailwind/build adapter 4.3.5, Recharts 3.10.1, Lucide 1.70.0, Vitest 5.1.0 and Playwright 1.65.0, with package-lock. These are manifest observations, not fresh package-install or compatibility claims. No version was changed.

Testing structure: 23 backend `test*.py` modules; analytics golden/independent audit scripts; frontend Vitest/Testing Library and Edge Playwright; separate personal-import and data-quality fictional tests. Prior TASK007.2 evidence records 26 quality tests and independent checks. TASK006.3 retains the Windows large-response/forced-close transport reproduction: client-owned close passed its measured workloads, while the low-level OS cause remains unresolved. Native URLSession behavior must be measured rather than assumed fixed.

Architecture.md contains historical foundation statements superseded by later task sections (for example, the initial health-only API and prospective frontend). Current source files and accepted later reports govern this proposal.

## 3. Repository security audit and release gate

Local IDE checkout: the configured origin is an HTTPS GitHub remote; branch `main`, HEAD `cf84c4b` (`Initial commit`). `git ls-files` returns only `.gitattributes`. Backend, frontend, scripts, documentation and `.gitignore` are currently untracked. No commit, stage, fetch or push was performed. The canonical development copy is `C:/Projects/VITALIS`; it must not be treated as automatically synchronized Git history.

Current ignore rules cover `local-data/`, `.env`/`.env.*` except the intentionally reviewable `.env.example`, `*.db`, `*.sqlite`, `*.sqlite3`, dependencies/build outputs, and the three personal preview/import/quality reports. `git check-ignore` confirmed the expected archive, personal database and `.env` examples are ignored. No personal archive/database or credential is present in the tracked file list. This does not prove the remote's history, visibility, access controls or secret inventory; these were not accessed.

**Pre-upload blockers:** root rules do not currently cover signing private keys/certificates/profiles (`*.p8`, `*.p12`, `*.key`, `*.pem`, `*.mobileprovision`) or all SQLite sidecars (`*.sqlite-*`, `*.sqlite3-*`). The audit found five untracked synthetic audit journal sidecars outside `local-data/`; no personal content was inspected or claimed for those files. Root ZIP exclusion is not general: the personal archive is protected by its location. Generic debug `.txt` files and audit JSON/screenshots are also publication candidates unless reviewed. A missing ignore pattern does not establish an existing secret leak, but prevents unconditional cloud readiness.

Before any upload, in an approved foundation task:

1. Extend exclusions for signing material, SQLite sidecars, native build outputs/DerivedData, user workspace state and private exports/reports. Do not ignore shared Xcode schemes or legitimate project files. Review `.env.example` for placeholders only.
2. Build an explicit source allowlist: native code, required project metadata, approved synthetic fixtures, generic tests and sanitized docs only. Do not use an unreviewed `git add .`.
3. Scan the exact staged tree and reachable history for archives, SQLite magic/content, credentials and personal metadata, including logs/screenshots and renamed files. Ignore rules alone are insufficient. Retain only a sanitized scan result.
4. Confirm repository visibility and access before push. Prefer private source with spending blocked; do not publish VITALIS source merely to obtain free CI.
5. Recheck `git ls-files` and the CI checkout contents. Fail the build if personal archives/stores or key files are included outside explicitly managed CI secret injection. Publish only the allowlisted build products and sanitized test logs.

This architecture task intentionally proposes these changes rather than modifying repository policy or uploading anything. Existing health stores and personal reports are never cloud build inputs. Cloud compilation is distinct from synchronization of owner health data.

## 4. Native architecture

Propose an iPhone Swift/SwiftUI app with a provisional iOS 17 minimum, to be confirmed against the owner's installed iOS version and the chosen runner's Xcode/SDK before 008.1. No Apple Watch companion target is needed initially: read Watch-origin samples available in the iPhone HealthKit store. A later watchOS app has its own permissions and lifecycle and needs a separate task.

Dependency flow: SwiftUI views → feature view models → use cases → repository protocols → local store / HealthKit adapter / optional authenticated transport. Use Swift concurrency actors to serialize HealthKit import and storage mutations; keep UI state on MainActor. Business rules do not live in views. Protocol-based dependencies permit fictional offline tests without HealthKit access or server availability.

Start with Foundation, SwiftUI, HealthKit, Security and system SQLite; no third-party package is required by this proposal. A small versioned SQLite repository is recommended over coupling initial raw import directly to UI persistence. SwiftData may be reconsidered before implementation if its transaction/control requirements are demonstrated; do not maintain parallel stores for the same live records.

Local operation owns sample inspection, permissions, source separation, sync status and durable import. Personal scores remain unavailable until a separate approved analytics integration defines applicability and versioned execution. Never copy the Python scoring rules into Swift as a second unofficial engine. Future mobile score computation requires either a validated portable implementation with common golden fixtures or authenticated access to an approved first-party backend, plus explicit owner authorization for data transfer. Neither is implemented here.

Offline means local views and imports continue without a server; unavailable remote results stay unavailable. Synthetic preview screens use a distinct environment, store and permanent synthetic label. No personal measurement replaces a missing synthetic score or vice versa.

### Visual identity

Near-black surfaces, restrained emerald accents, native navigation and minimal typography remain. Dashboard hero combines translucent glass reflections, internal luminous particles and an external green halo. Use bounded SwiftUI Canvas/Core Animation work, deterministic decorative particles, slow breathing and gentle orbit. Pause offscreen/inactive, respect Reduce Motion and Low Power Mode, cap frame rate/particle count and test actual device energy usage. Unknown score uses neutral presentation; any future score color response is a display mapping, not a new health calculation. Support Dynamic Type, VoiceOver labels, sufficient contrast and non-color-only availability. Real-device performance is unmeasured.

### Proposed structure (not created)

```text
native/
  VITALIS/
    VITALIS.xcodeproj/       # reproducible shared scheme, no personal user state
    App/                    # composition root, lifecycle, environments
    Features/
      Dashboard/
      Health/
      Recovery/
      Sleep/
      History/
      Settings/
    Domain/                 # source-preserving value types and protocols
    HealthKit/              # authorization, observer/anchored query adapters
    Data/                   # isolated store, migrations, anchors, tombstones
    Services/               # use cases, optional authenticated transport
    DesignSystem/           # tokens, hybrid sphere, accessibility
    Resources/              # local assets, usage descriptions, privacy metadata
    Tests/                  # unit, persistence, sync fixtures, UI tests
documentation/
  ios/                      # future contracts and hardware protocols
```

`Domain/` explicitly adds framework-independent contracts to the suggested structure. No duplicate backend analytics engine, raw desktop personal DB copy or JavaScript bridge is introduced. Project generation approach (reviewed checked-in project versus a pinned generator on CI) is an 008.1 decision; Windows hand editing is not proof that Xcode accepts the project.

## 5. Read-only HealthKit design

Check `HKHealthStore.isHealthDataAvailable()` and SDK/type availability. Add HealthKit capability and a clear `NSHealthShareUsageDescription`; request the minimal feature-relevant read set with an **empty write/share set**. No `save` or HealthKit delete operation is part of this app. Configure the background-delivery entitlement when that stage is approved. Do not request write access or fabricate write-purpose wording for a read-only feature. [Apple authorization documentation](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data).

| Requested domain | HealthKit identifier/design |
| --- | --- |
| Heart rate / resting rate | `heartRate` / `restingHeartRate`, separate quantities and protocols |
| HRV | `heartRateVariabilitySDNN`; never relabel SDNN as RMSSD; no inferred RMSSD |
| Sleep and stages | `sleepAnalysis`; preserve individual category values, coarse asleep and detailed stages separately |
| Respiratory rate | `respiratoryRate` |
| Steps / active energy | `stepCount` / `activeEnergyBurned`; intervals and sources retained; no cross-source sum |
| Workouts | `HKObjectType.workoutType()`; no workout route/heart-series expansion unless separately approved |
| Walking/running distance | `distanceWalkingRunning`, not inferred from step count |
| VO2 max | `vo2Max`; preserve provider context |
| Wrist temperature | `appleSleepingWristTemperature` when supported and present; not a fabricated continuous body-temperature signal |

HealthKit quantity units are projected into documented storage units with explicit conversion provenance when needed; preserve the unit used for extraction, quantity description and source metadata. HealthKit's typed quantity interface does **not** guarantee recovery of an export's original lexical value/unit/timestamp strings. Do not claim byte-equivalence to XML. Preserve available timezone metadata, absolute sample start/end and their precision; absent timezone stays unknown. Never infer an IANA zone from an offset or source name.

### Incremental transaction protocol

1. Create one query configuration identity per dataset, sample type and predicate version. Store and register long-lived `HKObserverQuery` instances early in app lifecycle; enable background delivery per supported type. An observer is a wake/change signal, not sample payload.
2. Serialize/coalesce signals per type. Execute paged `HKAnchoredObjectQuery` from the last committed anchor; initial nil-anchor run is the approved historical import. Freeze predicate identity across the cursor lifetime. Changing filters requires an explicit new cursor/backfill policy.
3. Persist returned samples using `(live store namespace, sample type, HKObject UUID)` uniqueness. Preserve source revision/bundle identifier, source version, product type/OS information, available device fields and allowlisted metadata as unverified provenance. No address/name heuristic authenticates a physical Watch.
4. Persist `HKDeletedObject` UUIDs as tombstones in the same namespace. Unknown deletion UUIDs remain tombstones rather than errors; repeated deliveries are idempotent. Do not erase imported XML records or other-source records merely because a live UUID was deleted. Do not write deletions back to Apple Health.
5. Commit samples, tombstones, batch receipt and the **next anchor in one local transaction**. Securely archive the opaque anchor with secure coding and protect its bytes using iOS Data Protection. Anchor scope includes type, predicate, user/store generation and namespace; it is not a timestamp.
6. Only advance the durable anchor after successful commit. A crash before commit leaves the prior cursor; redelivery reuses UUIDs. A crash after commit but before observer acknowledgment safely repeats the query. Drain pages within the available execution budget; continue from the last committed cursor later.
7. Call each observer completion handler exactly once after its bounded processing attempt; on failure retain the old anchor, record a non-sensitive status and schedule foreground catch-up. Do not rely on withholding completion as a retry mechanism. Avoid endless background loops.

Anchor failure/store replacement triggers a visible resynchronization state and a new generation, never silent deletion of local history. A bounded backfill plus UUID upserts can recover data without manufacturing measurements. Full reconciliation and privacy erasure need explicit policies; anchor results alone do not establish permission revocation or completeness. [Apple anchored query documentation](https://developer.apple.com/documentation/healthkit/hkanchoredobjectquery), [observer processing](https://developer.apple.com/documentation/healthkit/executing-observer-queries).

Background delivery is best effort, type/system dependent and not real time. Locked-device protected data, energy limits, force quit, permission changes and system scheduling can delay work. Record last successful query/commit separately from last observed sample time. Foreground catch-up is mandatory. Simulator tests exercise contracts only; physical iPhone/Watch testing must cover overnight capture, lock/unlock, force quit, app relaunch, delayed delivery, deletion and interrupted transactions.

### Permission uncertainty

Apple intentionally does not reveal whether read permission was denied; a completed authorization request does not establish every type is readable, and `authorizationStatus(for:)` is not a read-permission detector. Empty results mean “no accessible samples,” not confirmed denial, zero health values or successful erasure. Explain how to review permissions in Health settings without repeatedly prompting. Stop collection when the owner disables it; previously cached data requires an explicit keep/delete choice. Per-type revocation cannot be reliably inferred merely from an empty query. [Apple read-privacy semantics](https://developer.apple.com/documentation/healthkit/authorizing-access-to-health-data).

## 6. Data separation and local security

Maintain three explicit dataset kinds: historical synthetic, approved imported XML, and new live HealthKit. They have separate store locations/namespace IDs, import receipts and UI context. Any later comparison must cite both datasets; same timestamp/value is only a candidate relationship. XML occurrence IDs and live sample UUIDs are different identity domains. No implicit identity bridge, deduplication or cross-export collapse is allowed.

Local schema proposal: dataset identity, source revisions, raw live samples, metadata, native UUID index, deletion tombstones, sync batches, query configurations/anchors and migration receipts. Immutable source payloads and derived suitability/selection decisions remain separate. Record raw accessible values before quality review; unusual physiology does not become a technical error. Preserve SDNN semantics and all source/measurement intervals. Future date grouping and source selection need their own approved policies.

Use app-sandbox storage with complete file protection for raw samples, anchors and database sidecars; explicitly exclude health stores from ordinary app/cloud backup and validate the effective backup policy. When protected files cannot be opened while locked, defer import and preserve the cursor rather than weakening protection silently. Checkpoint/protect sidecars as part of lifecycle handling. This protection is not SQLCipher encryption or protection against a compromised unlocked device. No iCloud/CloudKit health sync is proposed.

Use Keychain for future access/refresh credentials with a device-only accessibility class matched to the approved execution policy; never UserDefaults, source control or logs. Anchor bytes stay transactionally co-located with their protected sample store, not split into an independently committed Keychain cursor. Diagnostics contain counts/status/correlation IDs only, not samples, source names, UUID inventories, paths or query payloads.

Network synchronization is disabled by default and outside the current permission boundary. A future first-party design requires owner opt-in, TLS/ATS, authenticated subject binding, server authorization per dataset/user, expiring tokens, revocation, idempotent batches, deletion propagation, conflict receipts and explicit retention/export/erasure rules. Cloud CI is never that server. Existing personal-data external-transfer restrictions remain in force; 008.6 requires approval of destination and data scope before any transfer. Existing unauthenticated LAN API must remain synthetic-only; do not add a personal profile or expose a SQLite directory. Windows loopback is not an endpoint accessible as `127.0.0.1` from the iPhone.

Privacy disclosures must explain purpose and read-only types, local storage, source limitations, optional future destinations and deletion controls. Complete App Store privacy answers and any required privacy manifests from actual shipped SDK/API behavior before distribution. No advertising, telemetry or AI processing of personal health data is proposed.

## 7. Cloud build comparison and costs

Public official documentation checked on 2026-11-08; these are published terms, not verified owner entitlements or price guarantees. Recheck billing UI before authorizing workflows. The owner confirms there is no Apple Developer Program membership. GitHub plan, repository visibility, remaining allowance, iPhone model/OS and signing assets are unverified.

| Requirement | Apple Xcode Cloud | GitHub Actions standard macOS runner |
| --- | --- | --- |
| Accounts | Apple Developer Program, Apple Account/2FA, App Store Connect roles and permitted app record | GitHub account/repo with Actions enabled; Apple membership only for the proposed signed distribution stage |
| Repository | Supported connected Git hosting; service must be able to access reviewed source | Committed/pushed reviewed source; private recommended; current local untracked tree is insufficient |
| Setup | Initial workflow configured in Xcode on compatible macOS; later workflow operation via web | Workflow/project can be authored on Windows; hosted runner supplies macOS/Xcode; no persistent Mac rental |
| Builds/tests | Xcode build/archive and automated simulator testing | `xcodebuild`, simulator/unit/UI tests, archive/export; pin supported image/Xcode and inspect availability |
| Signing | Managed signing with appropriate team/app capability configuration | Temporary keychain, certificate/private key and matching provisioning profile, or separately reviewed signing automation; API upload key alone is not a signing identity |
| iPhone installation | Signed distribution through TestFlight is preferred | Signed export uploaded to App Store Connect/TestFlight; downloading an unsigned IPA is not installation |
| Device access | No promise of USB access to owner's phone | Hosted runner cannot directly attach to owner's iPhone; owner installs and tests locally |
| Cost/allowance | 25 compute hours/month included with paid Developer Program; additional plans optional | Public standard runners free; private GitHub Free currently includes $12/month compute value and 500 MB artifact storage; macOS standard rate $0.062/minute |
| Privacy | Source/build artifacts leave PC for Apple CI; no health inputs permitted | Source/build artifacts leave PC for GitHub CI; secrets only in protected jobs; no health inputs permitted |

Apple membership is currently **US$99 per year** (local pricing/taxes and eligibility vary); it is a separate owner purchase, not a zero-cost consequence of free CI. [Apple membership](https://developer.apple.com/programs/). Xcode Cloud's included hours are conditional on that membership; its next tier is US$49.99/month for 100 hours, not recommended here. [Xcode Cloud requirements and pricing](https://developer.apple.com/xcode-cloud/get-started/).

GitHub's current billing documentation expresses private included compute in monetary value, not the older “2,000 minutes / macOS 10x” shorthand. At the published standard macOS rate, an entirely unused $12 allocation would cover roughly **193 whole runner minutes**; 10 rounded billable minutes consume $0.62. This is arithmetic from current published rates, not the owner's available balance. Other eligible usage and artifact/cache storage can consume allowances or incur costs. Keep paid usage blocked, use short retention, manual triggers, job timeout and concurrency cancellation, and verify account budget controls before any run. [GitHub billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions), [runner pricing](https://docs.github.com/en/billing/reference/actions-runner-pricing).

For signing, a future protected job would inject owner-approved secrets into an ephemeral keychain, avoid shell echo/debug output and remove temporary keychain/profile/key files in an always-run cleanup step. Pin third-party actions to reviewed commit SHAs; grant least token permissions; never expose signing secrets to fork/untrusted-PR jobs. Do not upload certificates or entire workspaces as artifacts. [GitHub signing guidance](https://docs.github.com/en/actions/how-tos/deploy/deploy-to-third-party-platforms/sign-xcode-applications).

TestFlight requires membership, bundle/App ID, correct HealthKit capability/profiles, App Store Connect app record, signed uploaded archive and Apple's processing/required compliance steps. External testing can require beta review; internal testing requires suitable account roles. The owner installs through TestFlight and tests real hardware; CI simulator success is insufficient. Ad hoc installation is an alternative only after provisioning registered device IDs and establishing a supported installation path; not promised here. Free Personal Team signing depends on Xcode/device provisioning and limitations and is not the recommended unattended Windows-only distribution route.

**Recommendation:** begin with an owner-approved unsigned GitHub simulator build after repository hardening. If no Apple membership exists and zero spending is required, stop at simulator verification and continue the web interface on the physical phone. For native physical installation, seek separate membership/signing approval, then use TestFlight. Xcode Cloud is attractive later when membership and temporary interactive Xcode access already exist; it does not currently remove this bootstrap constraint. No account, paid workflow, repository upload or cloud run was initiated.

## 8. Staged roadmap and acceptance gates

| Stage | Scope | Required evidence before acceptance |
| --- | --- | --- |
| 008.1 | Native SwiftUI foundation; project metadata, shared scheme, design tokens, fictional local preview; repository hardening and proposed CI | Owner-approved toolchain/repo policy; reviewed staged tree; no health data/secrets; unsigned simulator build and native unit tests on approved macOS runner; web untouched |
| 008.2 | Read-only HealthKit availability/permissions abstraction | Minimal types and empty write set; unavailable/no-accessible-data states; authorization ambiguity tests; signed-device test pending distribution prerequisites |
| 008.3 | Initial historical query pipeline | Paginated import, exact UUID identities/provenance, separated dataset, interrupted-page recovery and no cross-source aggregation; use ephemeral fictional persistence until durable-store gate |
| 008.4 | Incremental observers/background/deletions | Samples/tombstones/cursor atomicity, duplicate signal/crash/relaunch tests, bounded completion handling; physical lock/background tests explicitly pending 008.7 |
| 008.5 | Durable protected personal local storage | File/sidecar protection, backup exclusion, schema migration/rollback, erasure/export and namespace isolation verified; real collection not enabled before this gate |
| 008.6 | Secure first-party backend integration design and optional implementation | Explicit transfer authorization, destination/account security, auth/subject isolation, TLS, idempotency and deletion tests; existing LAN API unchanged |
| 008.7 | Physical iPhone/Watch validation | Approved signed installation; permission changes, overnight capture, force quit, offline/lock/crash/deletion, battery/thermal and source provenance checklist with actual hardware outcomes |
| 008.8 | Native VITALIS Dashboard | Hybrid sphere, native navigation/accessibility, unavailable/loading/offline states, verified provenance; personal score display only after separately approved analytics integration |

The requested stage order is retained, but durable cursor/storage semantics are designed first: 008.3/008.4 can exercise fictional stores and adapter contracts; unattended real health persistence is blocked until 008.5 protection is accepted. A test-only native shell/permission probe may run earlier without retaining personal samples. 008.6 can remain disabled while the app operates locally. These gates prevent roadmap numbering from implying unsafe real-data enablement.

## 9. Verification performed and limitations

Performed: read-only local source/configuration inventory; Git status/index/remote inspection; representative ignore checks and untracked sensitive-extension inventory; official Apple/GitHub documentation review. Existing ignored personal data was not printed, uploaded or copied into this document. Three unreadable legacy pytest-cache directories limited broad file enumeration; explicit application/manifests and tracked-index inspection succeeded. This is not a complete filesystem secret scan or remote-history audit.

No application tests were rerun for this documentation-only task. Earlier test counts are prior evidence, not fresh results. No Swift compiler/Xcode/simulator build, cloud test, physical-device test, signing trial, membership check, remote permission check or bandwidth/battery benchmark was performed. Databases were not opened for writing, APIs/formulas were not changed and no dependency was installed. Current hardware/SDK compatibility must be confirmed in 008.1; unsupported wrist temperature or missing data must remain unavailable.

Main risks: accidental broad Git staging; signing-secret leakage; unknown account quotas and SDK availability; Xcode Cloud bootstrap; HealthKit read-permission ambiguity and delayed background delivery; protected-data lockouts; fragmented/unverified sources; mismatched import/live identities; unapproved personal analytics applicability; the unresolved Windows forced-close transport failure; and maintaining two development locations. Mitigations and stage gates above are requirements, not claims that these risks are already resolved.

## 10. Exact next task and approval boundary

**Next: TASK008.1 — Native SwiftUI Project Foundation and Repository Hardening.** Approve creation of the native project, source-only Git exclusions/allowlist, provisional iOS deployment target, and a proposed manually triggered unsigned GitHub macOS build. Before any actual cloud execution, confirm repository privacy, owner allowance/spending block and approved source contents. Use the confirmed free-account/Personal Team baseline; paid distribution is blocked until a separate spending approval. No persistent Mac rental or paid purchase is required or authorized by this recommendation.

Do not start 008.1, personal synchronization, cloud execution or signing until the owner accepts this architecture. Existing web dashboard and all synthetic/imported/derived stores remain separate and available. TASK007.3 and personal Recovery/VITAL activation are not implied by approval of the native foundation.

Additional preservation check: the personal database and 4 accessible protected database hashes match accepted TASK007.1B evidence. 4 older receipt paths were not found during this check; no claim of re-verifying those missing copies is made. No database was written.
