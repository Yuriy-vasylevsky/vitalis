# Security and privacy

## Foundation policy

- Use synthetic data only. Never upload personal health data to external services.
- Never hardcode API keys. Local secrets belong in ignored environment files; examples contain placeholders only.
- Bind the development API to `127.0.0.1`. No public exposure or deployment is configured.
- Exclude databases, environments, logs, and credentials from Git. Review staged files before committing.
- Never claim browser access to HealthKit or real Apple Watch collection.
- Keep analytics independent of model providers and external network services.

## Local storage

SQLite does not provide application-level encryption by default. Do not store real health information during this phase. Production identity, consent, encryption, retention, deletion, access control, and recovery policies remain design work, not implemented safeguards.

Keep the working repository outside consumer synchronization folders where practical, especially before introducing sensitive data. Avoid logging health records or secrets. Backups and exports require the same handling as source data.

## Dependencies

Use official distribution sources, isolated environments, recorded versions, and dependency review before release. Exact pins are not proof that dependencies are vulnerability-free. No production security audit or regulatory compliance claim has been made.
