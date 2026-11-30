# Development roadmap

## Current progress: TASK006.2

TASK006.1 is owner-approved. The single connected Today Dashboard, responsive layout, truthful missing-data states and private-LAN launcher are implemented and submitted for owner acceptance. Desktop and mobile-viewport verification are recorded in TASK_006_2_DASHBOARD_REPORT.md; physical iPhone/Safari verification remains for the owner's device. TASK006.3 and secondary pages require separate approval.

1. **Foundation (Task 001):** audit Windows tools, install approved Python, create repository structure and English documentation, verify local prerequisites and minimal API.
2. **Domain and synthetic fixtures:** agree metric definitions, validate units and timestamps, define SQLite schema and migrations, create deterministic labeled fixtures and meaningful analytics tests.
3. **Local web prototype:** initialize Next.js with TypeScript and Tailwind, add Recharts only when charts are needed, add Vitest for product behavior. Preserve npm lockfile.
4. **Analytics:** implement independently testable calculations, explicit missing-data behavior, and explainable results. No simulated Watch readings presented as real.
5. **Optional AI:** define local adapters and evaluate usefulness without exposing personal records to external services.
6. **Hardening:** privacy controls, threat review, backup/restore validation, selected Playwright flows, accessibility and performance checks.
7. **Native Apple integration:** requires access to macOS; implement SwiftUI and permission-aware HealthKit integration and validate on supported Apple hardware.
8. **Later infrastructure:** evaluate PostgreSQL only when concurrency and persistence requirements justify it. No paid deployment is authorized by this roadmap.

Each phase requires its own acceptance criteria and verification record. Dates and delivery estimates are intentionally not committed yet.

## Progress through TASK006.1

- TASK001–005.2 are owner-approved, including deterministic analytics, independent remediation and a verified schema-2 development database with preserved read-only historical backups.
- TASK006 environment/dependency setup is completed: exact local npm versions and lockfile; no global packages or browser downloads.
- TASK006.1 implements the persisted read-only API and its explicit DTOs. Owner acceptance is pending; see TASK_006_1_API_REPORT.md for actual tests and preservation evidence.
- Next: one working Today Dashboard connected to the accepted API, with permanent synthetic labeling and correct null/revision/date behavior. Other product pages and full TASK006 acceptance remain later work.
- TASK007, AI, HealthKit, native Apple integration, subscriptions and production authentication are not started by these changes.
