"""Additive SQLite v2 migration and strict immutable-write primitives."""

from datetime import UTC,datetime
import json
import sqlite3

from app.analytics.versioning import canonical,fingerprint,plain


class IntegrityFailure(ValueError):
    """Persisted representations disagree; never return a verified score."""


class MigrationRequiredError(ValueError):
    pass


def row_dict(cursor):
    row=cursor.fetchone()
    return dict(zip((d[0] for d in cursor.description),row)) if row is not None else None


def insert_exact(connection,table,values):
    columns=connection.execute(f'PRAGMA table_info({table})').fetchall()
    primary=sorted((c for c in columns if c[5]),key=lambda c:c[5])
    indices=[c[0] for c in primary]
    if not indices:raise IntegrityFailure('Immutable table has no primary key')
    where=' AND '.join(f'{c[1]}=?' for c in primary)
    old=connection.execute(f'SELECT * FROM {table} WHERE {where}',tuple(values[i] for i in indices)).fetchone()
    if old is not None:
        if tuple(old)!=tuple(values):raise IntegrityFailure(f'Immutable {table} content conflict')
        return False
    connection.execute(f'INSERT INTO {table} VALUES({",".join("?" for _ in values)})',tuple(values))
    return True


def configure(connection):
    connection.execute('PRAGMA foreign_keys=ON')
    connection.execute('PRAGMA recursive_triggers=ON')
    connection.execute('PRAGMA busy_timeout=5000')
    if connection.execute('PRAGMA foreign_keys').fetchone()[0]!=1 or connection.execute('PRAGMA recursive_triggers').fetchone()[0]!=1:
        raise IntegrityFailure('Required SQLite connection guards are not enabled')


def guard_tables(connection,tables):
    for table in tables:
        columns=connection.execute(f'PRAGMA table_info({table})').fetchall()
        primary=sorted((c for c in columns if c[5]),key=lambda c:c[5])
        predicate=' AND '.join(f'{c[1]}=NEW.{c[1]}' for c in primary)
        connection.execute(f'''CREATE TRIGGER IF NOT EXISTS strict_insert_{table} BEFORE INSERT ON {table}
            WHEN EXISTS(SELECT 1 FROM {table} WHERE {predicate})
            BEGIN SELECT RAISE(ABORT,'immutable analytics identity: conflicting insert or replace'); END''')
        for action in ('UPDATE','DELETE'):
            connection.execute(f'''CREATE TRIGGER IF NOT EXISTS strict_{action.lower()}_{table} BEFORE {action} ON {table}
                BEGIN SELECT RAISE(ABORT,'immutable analytics history'); END''')


def approval_record(approval):
    b=approval.baseline
    return (fingerprint(approval),b.baseline_id,b.user_id,b.feature,canonical(b.stream),
            plain(approval.effective_at),plain(b.window_end),b.timezone,b.epoch,canonical(approval))


def _install_ledger_guards(c):
    c.execute('''CREATE TRIGGER IF NOT EXISTS ledger_activation_conflict BEFORE INSERT ON analytics_approval_ledger
      WHEN EXISTS(SELECT 1 FROM analytics_approval_ledger a
        WHERE a.user_id=NEW.user_id AND a.feature=NEW.feature AND a.stream=NEW.stream
        AND NOT EXISTS(SELECT 1 FROM analytics_activation_cancellations x WHERE x.approval_id=a.approval_id)
        AND (a.effective_at=NEW.effective_at OR a.timezone!=NEW.timezone OR a.epoch!=NEW.epoch
          OR (a.effective_at<NEW.effective_at AND a.window_end>NEW.window_end)
          OR (a.effective_at>NEW.effective_at AND a.window_end<NEW.window_end)))
      BEGIN SELECT RAISE(ABORT,'conflicting or non-monotonic baseline activation'); END''')
    c.execute('''CREATE TRIGGER IF NOT EXISTS cancellation_requires_future BEFORE INSERT ON analytics_activation_cancellations
      WHEN NOT EXISTS(SELECT 1 FROM analytics_approval_ledger a WHERE a.approval_id=NEW.approval_id
          AND NEW.cancelled_at<a.effective_at AND length(trim(NEW.actor))>0 AND length(trim(NEW.reason))>0)
      BEGIN SELECT RAISE(ABORT,'cancellation must precede scheduled activation'); END''')


def install_v2(c):
    """Never rewrite legacy rows. Caller must explicitly opt into legacy migration."""
    from app.analytics.persistence import restore_baseline,restore_book
    version=c.execute('PRAGMA user_version').fetchone()[0]
    if version==2:return
    if version not in (0,):raise MigrationRequiredError('Unsupported analytics schema version')
    c.execute('BEGIN IMMEDIATE')
    try:
        if c.execute('PRAGMA foreign_key_check').fetchall():raise IntegrityFailure('Legacy foreign-key violations')
        for table in ('analytics_approval_ledger','analytics_activation_cancellations','analytics_component_approvals'):
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone():
                raise IntegrityFailure('Unversioned partial migration requires review')
        c.execute('''CREATE TABLE analytics_approval_ledger(
            approval_id TEXT PRIMARY KEY,anchor_id TEXT NOT NULL REFERENCES analytics_anchors(anchor_id),
            user_id TEXT NOT NULL,feature TEXT NOT NULL,stream TEXT NOT NULL,effective_at TEXT NOT NULL,
            window_end TEXT NOT NULL,timezone TEXT NOT NULL,epoch TEXT NOT NULL,payload TEXT NOT NULL)''')
        c.execute('''CREATE TABLE analytics_activation_cancellations(
            cancellation_id TEXT PRIMARY KEY,approval_id TEXT NOT NULL UNIQUE REFERENCES analytics_approval_ledger(approval_id),
            actor TEXT NOT NULL,reason TEXT NOT NULL,cancelled_at TEXT NOT NULL,payload TEXT NOT NULL)''')
        c.execute('''CREATE TABLE analytics_component_approvals(
            calculation_id TEXT NOT NULL,component TEXT NOT NULL,
            approval_id TEXT NOT NULL REFERENCES analytics_approval_ledger(approval_id),
            PRIMARY KEY(calculation_id,component),
            FOREIGN KEY(calculation_id,component) REFERENCES analytics_components(calculation_id,name))''')
        c.execute('''CREATE TABLE IF NOT EXISTS analytics_schema_migrations(
            version INTEGER PRIMARY KEY,applied_at TEXT NOT NULL,policy TEXT NOT NULL)''')
        # Derive new relations only from consistent retained approval content.
        for identity,anchor,user,feature,stream,effective,payload in c.execute('SELECT * FROM analytics_approvals').fetchall():
            book=restore_book({'approvals':[json.loads(payload)],'candidates':[],'events':[]})
            a=book.approvals[0]
            expected=(fingerprint(a),a.baseline.baseline_id,a.baseline.user_id,a.baseline.feature,
                      canonical(a.baseline.stream),plain(a.effective_at),canonical(a))
            if expected!=(identity,anchor,user,feature,stream,effective,payload):raise IntegrityFailure('Legacy approval ledger mismatch')
            insert_exact(c,'analytics_approval_ledger',approval_record(a))
        for identity,context_text,score_text,value,support,complete,status,variant,algorithm,baseline in c.execute(
                'SELECT calculation_id,context,score,value,support,completeness,status,variant,algorithm_version,baseline_version FROM analytics_results').fetchall():
            context,score=json.loads(context_text),json.loads(score_text)
            if (value,support,complete,status,variant,algorithm)!=(score['value'],score['support'],score['completeness'],
                    'available' if score['value'] is not None else 'unavailable',score['variant'],score['algorithm_version']):
                raise IntegrityFailure('Legacy result header/payload mismatch')
            if baseline!=fingerprint(sorted(x['baseline_id'] for x in score['components'] if x['baseline_id'])):
                raise IntegrityFailure('Legacy baseline version mismatch')
            components={r[0]:r for r in c.execute('SELECT name,anchor_id,payload FROM analytics_components WHERE calculation_id=?',(identity,))}
            if set(components)!={x['name'] for x in score['components']}:raise IntegrityFailure('Legacy component identities mismatch')
            for component in score['components']:
                name=component['name']
                if components[name][1:]!=(component['baseline_id'],canonical(component)):raise IntegrityFailure('Legacy component payload mismatch')
                if component['baseline_id']:
                    matches=[a for a in context['book']['approvals'] if a['baseline']['baseline_id']==component['baseline_id']
                             and datetime.fromisoformat(a['effective_at'])<=datetime.fromisoformat(component['period_start'])]
                    if not matches:raise IntegrityFailure('Legacy component has no approved reference')
                    selected=max(matches,key=lambda a:a['effective_at']);approval_id=fingerprint(selected)
                    row=c.execute('SELECT payload FROM analytics_approval_ledger WHERE approval_id=?',(approval_id,)).fetchone()
                    if row is None or row[0]!=canonical(selected):raise IntegrityFailure('Legacy context/normalized approval conflict')
                    insert_exact(c,'analytics_component_approvals',(identity,name,approval_id))
        _install_ledger_guards(c)
        tables=[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'analytics_%'")]
        guard_tables(c,tables)
        insert_exact(c,'analytics_schema_migrations',(2,plain(datetime.now(UTC)),'additive-ledger-strict-inserts-v2'))
        c.execute('PRAGMA user_version=2')
        if c.execute('PRAGMA foreign_key_check').fetchall():raise IntegrityFailure('Migration introduced foreign-key violations')
        c.commit()
    except Exception:
        c.rollback()
        raise
