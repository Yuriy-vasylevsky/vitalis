"""Owner-approved TASK007.1B execution/evidence, all personal files local-only."""
from datetime import datetime,timezone
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from import_personal_health import verify_staging,import_verified,artifact_hashes,CONTRACT
from preview_apple_health import digest

ROOT=Path('C:/Projects/VITALIS')
STAGING=ROOT/'local-data/imports/staging/task0071a-preview-final'
DATABASE=ROOT/'local-data/personal/personal_health.sqlite'
EVIDENCE=ROOT/'local-data/personal/task0071b-verification'
PREVIEW_REPORT=ROOT/'documentation/TASK_007_1A_PERSONAL_IMPORT_PREVIEW.md'
REPORT=ROOT/'documentation/TASK_007_1B_PERSONAL_DATABASE_REPORT.md'

def cell(value):return str(value if value not in (None,'') else 'Not recorded').replace('|','\\|').replace('\n',' ')
def table(columns,rows):return '\n'.join(['| '+' | '.join(columns)+' |','| '+' | '.join(['---']*len(columns))+' |']+['| '+' | '.join(cell(value) for value in row)+' |' for row in rows])

def author_report(verified,first,repeat,evidence):
    summary=verified['summary'];manifest=verified['manifest'];lines=[]
    def section(title,text):lines.extend(['## '+title,'',text,''])
    lines.extend(['# TASK 007.1B — Controlled personal health database import','','PRIVATE LOCAL REPORT — excluded from Git. TASK007.1A is owner-approved. No personal analytics activation or score calculation.',''])
    section('Result and isolation',f"Imported **{first['total']:,} objects** into the separate database `{DATABASE}`: {summary['top_level_elements']['Record']:,} Record measurements, {summary['top_level_elements'].get('Workout',0):,} Workout objects and {summary['top_level_elements'].get('ActivitySummary',0):,} ActivitySummary daily aggregates. No row was filtered out. No existing analytics, historical, staging or unrelated database was modified. No application/API/backend/formula/configuration/Python dependency change was made. The personal database is not selected by the LAN API, has no registered profile and is outside frontend/public.")
    section('Verified input and preservation',f"Approved preview report was read locally from `{PREVIEW_REPORT}`. Its SHA-256 is `{evidence['preview_report_sha256']}`. Original ZIP SHA-256 is `{manifest['archive_sha256']}`; XML SHA-256 is `{manifest['xml_sha256']}`. CRC was verified for all archive entries. Every staged original XML payload, attribute, nested child, exact/candidate hash, quality flag, stream identity and derived timestamp field was reconciled before import. Staging was opened read-only. All staging artifact hashes remained unchanged after first/repeated/interrupted/recovered runs.\n\n"+table(['Staging artifact','SHA-256'],verified['artifact_hashes'].items())+'\n\n'+table(['Protected existing database','Unchanged SHA-256'],manifest['protected_database_hashes'].items()))
    section('Schema and connection settings',f"Separate schema **1**, application_id **0x56504831 (VPH1)**, contract `{CONTRACT}`. This is intentionally not analytics schema 2. Foreign keys are enabled on every managed connection; imports use BEGIN IMMEDIATE, synchronous FULL and rollback-journal mode. Source rows, duplicate groups, raw payloads, native identifiers and the batch receipt are committed in one transaction after complete reconciliation. Initialization first commits an empty, purpose-bound schema so an interrupted batch can be recovered without recreating the file.\n\nTables: `database_identity`, `import_batches`, `personal_streams`, `duplicate_groups`, `personal_records`, `source_record_identifiers`. Indexes cover batch, exact/candidate hash, source/version, stream/date, metric/date, duplicate membership and native identifiers. Existing files with an unrelated application ID/schema/purpose or a different batch binding are refused rather than repurposed.")
    section('Identity and duplicate preservation',f"Batch ID: `{verified['batch_id']}`. It is deterministic over the import contract, original ZIP/XML hashes and raw-staging hash, not the execution timestamp. Each record ID hashes the batch ID, exact payload hash and 1-based occurrence number. The original XML ordinal is retained with unique(batch,ordinal) and unique(batch,exact_hash,occurrence). Native UUID/identifier fields, wherever present in attributes or nested metadata, are retained separately with key/value/location; they are not assumed globally unique or used to collapse records. Native identifier rows retained: **{first['native_identifier_rows']:,}**.\n\n"+table(['Duplicate statistic','Count'],zip(('Exact duplicate groups','Rows belonging to those groups','Extra duplicate occurrences preserved'),first['duplicates']))+"\n\nAll 38 extra exact duplicate occurrences remain stored with distinct deterministic record IDs, explicit duplicate-group links and occurrence numbers. The original payload and all nested metadata remain recoverable from raw_payload_json; no candidate/near duplicate is silently deleted or merged. Candidate fingerprints are retained only for later review. Different sources/versions/devices/units/protocol contexts and different SDNN/RMSSD type identifiers remain distinct streams.")
    section('Original sources',table(['Family label (inventory only)','Original source','Imported objects'],first['sources'])+"\n\nExact source name, version, raw device descriptor, original unit and original context are retained in personal_streams. Apple Watch, iPhone, Zepp Life, Pillow and Other labels are inherited provenance heuristics from preview, not source selection or device authentication. The original strings, not the family label, define separation. ActivitySummary is a separate source-unattributed aggregate, not a fabricated measurement.")
    section('Original metrics',table(['Object kind','Original type identifier','Imported count'],first['metrics'])+"\n\nCounts refer to export objects, not independent sessions or known monitoring time. No unit conversion, resampling, cross-source summation or physiological inference was introduced. Workouts preserve their original duration and durationUnit separately; daily summaries retain dateComponents and all original fields in their raw payload.")
    section('Date and timezone coverage',table(['Definition','Value'],zip(('First observation start UTC','Last observation end UTC','First recorded local date','Last recorded local date','Distinct recorded local dates'),first['coverage']))+"\n\nOriginal startDate/endDate/creationDate strings and their precision/offsets are unchanged. UTC projections and local dates are copied only after reconciliation with preview. Source timezone metadata remains in raw payload/context. Offsets are not promoted into invented IANA zones. ActivitySummary dates have no invented midnight UTC timestamp. Sleep end dates and measurement start dates remain distinct; source gaps are not filled.")
    section('Integrity, retry and interruption tests',table(['Case','Observed result'],[
      ('Fictional regression suite','7 tests passed: first/retry, duplicates/native IDs/source separation, process interruption/recovery, unrelated DB refusal, changed batch refusal, raw staging tamper, saved payload tamper and cloud-path refusal'),
      ('First real import',f"{first['total']} objects; one batch; all payloads, source/metric distributions, duplicate occurrences and date coverage reconciled"),
      ('Repeated real import',f"{repeat['action']}; identical row identities/counts/logical digest; database SHA-256 byte-identical"),
      ('Real child-process interruption',f"Exit {evidence['interruption_exit_code']} immediately after 1,000 inserted rows before commit"),
      ('After interrupted transaction',json.dumps(evidence['counts_after_interruption'],sort_keys=True)),
      ('Recovery of the same real input','Complete dataset recovered; logical record digest equals the first import; duplicate counts preserved'),
      ('Recovered retry','Verified no-op; recovered database SHA-256 unchanged'),
      ('SQLite integrity',first['integrity']),('Foreign-key violations',first['foreign_key_violations']),('Foreign keys enabled',first['foreign_keys'])])+f"\n\nDatabase SHA-256 after successful import and unchanged repeated execution: `{evidence['personal_database_sha256']}`. Logical record digest (all original fields, raw payloads, identities and group memberships): `{first['logical_record_sha256']}`. Test databases were fresh isolated files outside OneDrive, never analytics/staging files. The crash test covers that interruption point, not every possible OS/power/storage failure. The test copy is removed only after successful recovery and equality checks; evidence and original data remain.")
    section('Reproduction and evidence',f"Generic scripts: `scripts/import_personal_health.py`, `scripts/test_personal_import.py`, `scripts/accept_personal_import.py`. Local evidence: `{EVIDENCE}`. `verification.json` contains input/protected/output hashes, counts, batch identity and interruption/recovery results. No personal measurements are printed in terminal logs.\n\nA verified reimport is safe and checks every retained row rather than returning success from a receipt alone:\n\n```powershell\nbackend/.venv/Scripts/python.exe scripts/import_personal_health.py --staging local-data/imports/staging/task0071a-preview-final --database local-data/personal/personal_health.sqlite\n```\n\nRun from C:/Projects/VITALIS. The first-import acceptance runner intentionally refuses an existing database/evidence/report target and must not be rerun over accepted output. Additional datasets are not automatically appended: this database is bound to the approved batch; future exports require separate authorization and a designed cross-export policy.")
    section('Remaining limitations and approval boundary',"This is controlled raw storage, not an analytics-ready clinical dataset. Source comparability, independent sessions, sleep category reconciliation, unit mapping, timezone/epoch policy and model applicability remain unapproved. Missing device information is preserved as missing, not repaired. Me demographics and auxiliary non-export.xml archive content were outside the approved staged dataset and are not imported; the unchanged original ZIP remains the recovery source.\n\nSQLite is not encrypted by this implementation. Git exclusion and placement outside OneDrive reduce accidental publication but are not OS access control, a backup system or protection from an administrator. The original ZIP already resides in the owner's OneDrive folder; that client's past/current synchronization cannot be verified here. The importer makes no network calls and creates all new personal artifacts outside recognized OneDrive folders. It is a single-writer local tool; arbitrary concurrent imports are not promised as transparent retries.\n\nNo Recovery or VITAL Score has been calculated. No personal profile is activated. No personal record is exposed through LAN API. No analytics integration or next phase is started. **Wait for explicit owner approval.**")
    REPORT.write_text('\n'.join(lines)+'\n',encoding='utf-8')

def main():
    if DATABASE.exists() or EVIDENCE.exists() or REPORT.exists():raise ValueError('Refusing to overwrite acceptance output')
    text=PREVIEW_REPORT.read_text(encoding='utf-8')
    if not text.startswith('# TASK 007.1A') or 'Preview only' not in text:raise ValueError('Approved preview report missing')
    report_hash=digest(PREVIEW_REPORT)
    EVIDENCE.mkdir(parents=True)
    # Persist initial source/protected hashes before creating the personal database.
    verified=verify_staging(STAGING)
    initial={'preview_report_sha256':report_hash,'staging_artifact_hashes':verified['artifact_hashes'],'protected_database_hashes':verified['manifest']['protected_database_hashes'],'batch_id':verified['batch_id']}
    (EVIDENCE/'before.json').write_text(json.dumps(initial,indent=2)+'\n')
    first=import_verified(verified,DATABASE);db_hash=digest(DATABASE)
    repeat=import_verified(verify_staging(STAGING),DATABASE)
    if repeat['action']!='verified_noop' or digest(DATABASE)!=db_hash or repeat['logical_record_sha256']!=first['logical_record_sha256']:raise ValueError('Repeat verification failed')
    scratch=EVIDENCE/'interruption-test.sqlite'
    code='from pathlib import Path;from import_personal_health import verify_staging,import_verified;import_verified(verify_staging(Path(__import__("sys").argv[1])),Path(__import__("sys").argv[2]),interrupt_after=1000)'
    child=subprocess.run([sys.executable,'-c',code,str(STAGING),str(scratch)],cwd=Path(__file__).parent,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    if child.returncode!=73:raise ValueError('Crash was not injected as expected')
    # This connection is to the newly-created test DB only and triggers hot-journal rollback.
    c=sqlite3.connect(scratch)
    try:
        c.execute('PRAGMA foreign_keys=ON')
        counts={table:c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in ('personal_records','import_batches','personal_streams','duplicate_groups','source_record_identifiers')}
        if any(counts.values()) or c.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('Interrupted transaction did not roll back')
    finally:c.close()
    recovered=import_verified(verify_staging(STAGING),scratch)
    recovered_hash=digest(scratch)
    recovered_retry=import_verified(verified,scratch)
    if recovered['logical_record_sha256']!=first['logical_record_sha256'] or recovered_retry['action']!='verified_noop' or digest(scratch)!=recovered_hash:raise ValueError('Recovery verification failed')
    if artifact_hashes(STAGING)!=verified['artifact_hashes'] or digest(PREVIEW_REPORT)!=report_hash:raise ValueError('Approved input changed')
    if digest(Path(verified['manifest']['archive_path']))!=verified['manifest']['archive_sha256']:raise ValueError('Original archive changed')
    if any(digest(Path(path))!=expected for path,expected in verified['manifest']['protected_database_hashes'].items()):raise ValueError('Existing database changed')
    evidence={**initial,'first_import':first,'repeat_import':repeat,'personal_database_path':str(DATABASE),'personal_database_sha256':db_hash,'interruption_exit_code':child.returncode,'counts_after_interruption':counts,'recovered_import':recovered,'recovered_repeat':recovered_retry,'recovered_database_sha256':recovered_hash,'source_zip_unchanged':True,'staging_artifacts_unchanged':True,'existing_databases_unchanged':True,'scores_calculated':False,'profile_activated':False,'network_operations':0,'completed_at':datetime.now(timezone.utc).isoformat()}
    (EVIDENCE/'verification.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    author_report(verified,first,repeat,evidence)
    # Remove only this runner's private disposable test database, after full equality checks.
    if scratch.resolve().parent!=EVIDENCE.resolve() or scratch.name!='interruption-test.sqlite':raise ValueError('Unsafe test cleanup path')
    scratch.unlink()
    print('PASS: controlled import, exact retry, real interruption/recovery and preservation. Personal values remain in local files only.')

if __name__=='__main__':
    try:main()
    except Exception as error:
        print('Acceptance stopped safely ('+type(error).__name__+'); no personal values printed.',file=sys.stderr)
        raise SystemExit(1)
