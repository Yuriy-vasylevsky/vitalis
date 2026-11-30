# Environment audit - 2026-11-07

## Observed tools

| Tool | Version / result |
| --- | --- |
| Python | Installed with approved winget package Python.Python.3.13, user scope: 3.13.17 x64 |
| pip | 26.2.2 |
| Node.js | 24.21.0, runtime reports LTS Krypton, x64 |
| npm | 11.19.0 through npm.cmd |
| Git | 2.55.0.windows.5 |
| VS Code | 1.143.1 x64; CLI reports a Crashpad access warning |
| Docker Desktop | File product version 4.90.0.238679 |
| Docker CLI | 29.7.2; Engine connection unavailable |
| PowerShell | 5.1.26100.9444 |

OS registry reports 25H2, build 26200.9457, with a legacy ProductName value of Windows 10 Pro. Exact edition was not verified through winver. CIM access was denied. Available disk space at audit: C about 151.6 GiB, D about 111.6 GiB.

## Setup completed

- Official winget Python installer hash was verified by winget before installation.
- Created C:\Projects\VITALIS from the original repository, preserving .git history and original files. No commits or pushes were made.
- Original repository remains at C:\Users\yuriy\OneDrive\Документы\GitHub\vitalis. Future development should use the prepared C:\Projects copy.
- Created independent backend virtual environments in both copies; virtual environments were not copied between locations.
- Installed selected backend runtime packages and captured transitive versions in requirements.txt.
- Added all eight requested English documents, package boundaries, reserved frontend folders, and a local health endpoint.
- Left the existing .gitattributes unchanged.

## Executed verification

- Python and pip version commands succeeded using the installed interpreter.
- venv creation and runtime dependency installation succeeded in the prepared working copy.
- pip check reported no broken requirements in the prepared working copy.
- A direct ASGI GET /health smoke check returned HTTP status 200 and JSON {"status": "ok"}.
- SQLite in-memory SELECT 1 succeeded.
- Initial Git status was clean; new foundation files remain uncommitted.

The ASGI check was in-process; a TCP listener and browser were not tested. No domain tests, frontend tests, Apple integration tests, security audit, or production readiness checks were executed. Pytest and frontend packages are not installed. No telemetry exporter, external AI client, paid service, or health data collection was configured.

## Remaining environment notes

The current terminal inherited PATH before Python installation. Restart VS Code terminals to use refreshed PATH; explicit interpreter paths already work. npm.ps1 is blocked by the effective PowerShell policy; npm.cmd works without weakening policy. Docker is optional and its engine was not started. PowerShell 7 is not required.

Open C:\Projects\VITALIS in VS Code next. Implement domain contracts and synthetic fixtures only as a separate development task; native Apple integration remains deferred.
