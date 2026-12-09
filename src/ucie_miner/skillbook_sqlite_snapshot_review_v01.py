"""UCIE single-database snapshot review, for authorized disposable inputs only.

The caller owns the connection and establishes provenance/access separately.
Never opens a source path or changes its journal mode. SQLite itself may use
locks/sidecars; do not apply this adapter to live protected UCIE databases.
"""
from contextlib import closing
from hashlib import sha256
import json
import re
import sqlite3
from time import monotonic

SCHEMA = 'UCIE_SQLITE_SNAPSHOT_REVIEW_V01'
TOPIC = 'PINNED_STATE_SNAPSHOT_REVIEW'
MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 20000
MAX_STEPS = 4096
HEX = re.compile(r'[a-f0-9]{64}\Z')
NAME = re.compile(r'[a-z][a-z0-9_]{0,62}\Z')


class SnapshotError(ValueError):
    pass


def need(ok, reason):
    if not ok:
        raise SnapshotError(reason)


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
                             separators=(',', ':'), allow_nan=False).encode('ascii')).hexdigest()


def scalar(connection, sql):
    return connection.execute(sql).fetchone()[0]


def bounds(connection, max_bytes):
    size = scalar(connection, 'PRAGMA main.page_size')
    count = scalar(connection, 'PRAGMA main.page_count')
    need(type(size) is int and 512 <= size <= 65536 and size & (size-1) == 0
         and type(count) is int and 0 < count <= max_bytes//size, 'PAGE_BUDGET_HOLD')
    return size, count


def identity(connection, app, version):
    need(scalar(connection, 'PRAGMA main.application_id') == app
         and scalar(connection, 'PRAGMA main.user_version') == version, 'DB_IDENTITY_HOLD')


def capture_snapshot_review(source, *, observation_pin, application_id, user_version,
                            tables, expected_schema_sha256, max_bytes=MAX_BYTES, max_rows=MAX_ROWS):
    """Copy one authorized main DB into private memory and return bounded facts.

    Use only a caller-owned, idle standard connection on a trusted disposable
    database with ordinary locking-aware access; the adapter cannot detect a
    caller that incorrectly opened immutable=1. Query-only is a connection
    setting, NOT source immutability or proof of OS read-only access. No
    paths, arbitrary SQL or raw rows accepted.
    The backup progress/time limits are cooperative, not OS resource limits.
    The serialized copy is hashed, NOT exported or reopened as a database.
    """
    need(type(source) is sqlite3.Connection, 'SOURCE_CONNECTION_HOLD')
    need(type(observation_pin) is str and HEX.fullmatch(observation_pin), 'OBSERVATION_PIN_HOLD')
    need(type(expected_schema_sha256) is str and HEX.fullmatch(expected_schema_sha256), 'SCHEMA_PIN_CONTRACT_HOLD')
    need(type(application_id) is int and 0 < application_id <= 0x7fffffff
         and type(user_version) is int and 0 <= user_version <= 0x7fffffff, 'EXPECTED_IDENTITY_HOLD')
    need(type(tables) is tuple and 1 <= len(tables) <= 16
         and all(type(x) is str and NAME.fullmatch(x) and not x.startswith('sqlite_') for x in tables)
         and len(set(tables)) == len(tables), 'TABLE_CONTRACT_HOLD')
    need(type(max_bytes) is int and 512 <= max_bytes <= MAX_BYTES
         and type(max_rows) is int and 1 <= max_rows <= MAX_ROWS, 'BUDGET_CONTRACT_HOLD')
    try:
        need(source.row_factory is None and source.text_factory is str
             and not source.in_transaction, 'IDLE_STANDARD_CONNECTION_REQUIRED')
        need([r[1] for r in source.execute('PRAGMA database_list')] == ['main'], 'ATTACHMENT_HOLD')
        need(scalar(source, 'PRAGMA query_only') == 1, 'QUERY_ONLY_REQUIRED')
        identity(source, application_id, user_version)
        page_size, _ = bounds(source, max_bytes)
        source_mode = scalar(source, 'PRAGMA main.journal_mode')
        need(source_mode in ('delete','truncate','persist','memory','wal','off'), 'JOURNAL_MODE_HOLD')
        deadline = monotonic() + 5.0
        steps = 0

        def progress(status, remaining, total):
            nonlocal steps
            steps += 1
            need(steps <= MAX_STEPS and monotonic() <= deadline, 'BACKUP_PROGRESS_HOLD')
            need(status in (sqlite3.SQLITE_OK, sqlite3.SQLITE_DONE, sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
                 and 0 <= remaining <= total <= max_bytes//page_size, 'BACKUP_PAGE_HOLD')

        with closing(sqlite3.connect(':memory:')) as copy:
            source.backup(copy, pages=16, progress=progress, name='main', sleep=0.01)
            need(steps > 0 and monotonic() <= deadline, 'BACKUP_COMPLETION_HOLD')
            identity(copy, application_id, user_version)
            size, pages = bounds(copy, max_bytes)
            need(size == page_size, 'PAGE_SIZE_DRIFT_HOLD')
            copy.execute('PRAGMA trusted_schema=OFF')
            copy.execute('PRAGMA query_only=ON')
            copy.set_progress_handler(lambda: int(monotonic() > deadline), 1000)
            # Inspect schema, then execute only our own fixed count queries.
            inventory = copy.execute('PRAGMA main.table_list').fetchall()
            actual = {r[1]:r[2] for r in inventory if r[0] == 'main' and r[1] != 'sqlite_schema'}
            need(actual == {x:'table' for x in tables}, 'ORDINARY_TABLE_SET_HOLD')
            schema = copy.execute('SELECT type,name,tbl_name,sql FROM main.sqlite_schema ORDER BY type,name LIMIT 65').fetchall()
            need(0 < len(schema) <= 64 and all(r[0] in ('table','index') and r[2] in tables for r in schema), 'SCHEMA_OBJECT_HOLD')
            schema_sha = digest(schema)
            need(schema_sha == expected_schema_sha256, 'SCHEMA_PIN_MISMATCH_HOLD')
            counts = {}
            for name in sorted(tables):
                count = copy.execute('SELECT count(*) FROM (SELECT 1 FROM main."'+name+'" LIMIT ?)', (max_rows+1,)).fetchone()[0]
                counts[name] = count
                need(sum(counts.values()) <= max_rows, 'ROW_BUDGET_HOLD')
            need(monotonic() <= deadline, 'OBSERVATION_TIME_HOLD')
            raw = copy.serialize(name='main')
            need(len(raw) == size*pages and len(raw) <= max_bytes and raw[:16] == b'SQLite format 3\0', 'SERIALIZED_COPY_HOLD')
            header = raw[18:20].hex()
            need(header in ('0101','0202'), 'COPY_HEADER_HOLD')
            snapshot_sha = sha256(raw).hexdigest()
        # These checks establish observed connection settings, not proof that
        # the source or an external writer did not change during capture.
        need(not source.in_transaction and scalar(source,'PRAGMA query_only') == 1, 'SOURCE_CONTEXT_DRIFT_HOLD')
        identity(source, application_id, user_version)
        result = {'schema': SCHEMA, 'status': 'SINGLE_DB_SNAPSHOT_OBSERVED_REVIEW_ONLY',
                  'observation_pin': observation_pin, 'application_id': application_id,
                  'user_version': user_version, 'sqlite_runtime': sqlite3.sqlite_version,
                  'source_journal_mode_observed': source_mode, 'source_query_only_observed': True,
                  'table_counts': counts, 'schema_sha256': schema_sha, 'expected_schema_sha256': expected_schema_sha256,
                  'snapshot_image_sha256': snapshot_sha, 'snapshot_image_bytes': len(raw),
                  'snapshot_header_mode': header, 'backup_progress_calls': steps,
                  'source_connection_open_mode_attested': False, 'source_identity_authenticated': False,
                  'source_immutability_verified': False, 'current_freshness_verified': False,
                  'cross_database_atomicity_verified': False, 'source_sidecar_effects_excluded': False,
                  'portable_image_produced': False, 'source_rows_exported': False, 'full_integrity_check_performed': False,
                  'independent_qa_verified': False, 'operating_use_authorized': False,
                  'rights_approved': False, 'export_allowed': False, 'auto_promoted': False}
        return {**result, 'review_sha256': digest(result)}
    except sqlite3.Error as exc:
        raise SnapshotError('SQLITE_REVIEW_HOLD:'+type(exc).__name__) from None


def source_metadata():
    return [
        {'source_id':'repo:python/cpython', 'evidence_reference':'pr:135566:c0ae92b7c07d8146bbcc6ed5197f97a7a16efded',
         'version_scope':'UNDETERMINED', 'merged_at':'2025-08-22T11:12:00Z',
         'source_blobs':{'Lib/dbm/sqlite3.py':'c8ee6f184b365bdbd1c0781ebfbc5e138a2640a2',
                         'Lib/test/test_dbm_sqlite3.py':'15826f51c54180329e8e7fd23678925aab57d47d'}},
        {'source_id':'repo:git/git', 'evidence_reference':'commit:9a2fb147f2c61d0cab52c883e7e26f5b7948e3ed',
         'version_scope':'2.52.0', 'source_blobs':{'Documentation/git-rev-parse.adoc':'5398691f3f15f751607b49827cf8a7b0e8286d29',
                                                   'Documentation/revisions.adoc':'6ea6c7cead16476a710629d1aa56c345d07b8538'}}]


def build_editorial_record():
    sources = [{'kind':'REUSABLE_SKILL','source_id':r['source_id'],'evidence_reference':r['evidence_reference'],
                'evidence_sha256':digest(r),'purpose_code':TOPIC,'version_scope':r['version_scope'],'dependencies':[]} for r in source_metadata()]
    ids = [r['source_id'] for r in sources]
    chapters = (
        ('MECHANISM','CPython dbm read-only opening uses a SQLite immutability assertion in the pinned change. Git can resolve a moving reference to a specific object identity. These are different mechanisms. UCIE proposes to separate permission to read from the identity of the state being reviewed.'),
        ('SAFE_PRECONDITIONS','Use only an already authorized caller-owned idle query-only connection on a trusted disposable database with ordinary locking-aware access. Bind expected identity, exact schema digest, table set, size and row budgets and an external observation pin. A read-only setting does not make another process stop writing. Never attach this experimental adapter to the protected operating ledger.'),
        ('BOUNDED_APPLICATION','Use the SQLite backup API to capture one database into private memory. Validate the copy identity and ordinary table inventory; collect bounded counts and hash the serialized image. Preserve the observation as historical evidence, not a live-state guarantee. Do not reopen or distribute the image. Git object identity provides an analogy for fixed state, not an interchangeable database algorithm.'),
        ('COUNTEREXAMPLES','A live WAL database can contain committed rows absent from the main file. An unjustified immutable flag can hide them, including when supplied via a caller-owned connection whose opening mode cannot be authenticated by this adapter. Even a memory backup can retain WAL header information in its serialized bytes. A branch name can move while a previously resolved commit remains the same object. None of these observations establishes cross-database atomicity or future freshness.'),
        ('VERSION_AND_QA_LIMITATIONS','The pinned CPython PR is a historical change; exact deployed dbm version remains undetermined. Git documentation is pinned to 2.52.0. Source fingerprints cover selected metadata and Git blob identities, not raw upstream bytes. SQLite runtime and actual test environment must be reported separately. The adapter is not an OS sandbox or a hard resource limit. Independent QA and rights remain pending.'))
    return {'topic':TOPIC,'draft_version':'0.1.0-draft','sources':sources,
            'chapters':[{'chapter_id':k,'body':v,'source_ids':list(ids)} for k,v in chapters],
            'machine_contract':{'interface_name':'SINGLE_DB_SNAPSHOT_REVIEW',
                'input_contract':'An authorized caller-owned idle standard query-only SQLite connection, declared application and user versions, exact expected schema digest, ordinary table names, observation pin and bounded budgets.',
                'output_contract':'Single-database backup observation, table counts, schema and image digests; no rows or reusable database image.',
                'failure_contract':'Hold wrong identity or schema digest, nonordinary or unexpected objects, open transactions, attachments, invalid bounds, failed backup or excessive rows.',
                'limits':'32 MiB image and 20000 aggregate rows, cooperative five-second deadline and 4096 progress callbacks; no source path opener, multi-DB atomicity, live-ledger authority or immutable claim.'},
            'previous_revision':None,'revision_note':'Original UCIE draft from actual corpus PR 135566, WAL counterexample and distinct Git state identity mechanism.'}


def build_review_handoff():
    from .skillbook_editorial_production_v01 import build_review_handoff as compile_handoff
    return compile_handoff(build_editorial_record())


def build_scoped_snapshot_hypothesis():
    from .ucie_v2_b4_typed_mechanism_annotation_v01 import ORIGIN, compare_scoped_draft_annotations
    from .ucie_v2_b4_w02_evidence_intake_gate_v01 import triage_w02_evidence
    book=build_editorial_record()
    queue=triage_w02_evidence(book['sources'])['review_queue']
    annotations=[{'library_item_id':r['library_item_id'],'evidence_sha256':r['evidence_sha256'],
                  'mechanisms':['CALLER_BOUNDED_SCOPE'],'preconditions':['CALLER_SCOPE_EXPLICIT','EXACT_VERSION_REQUIRED','INPUT_SCHEMA_EXPLICIT','POSITIVE_NEGATIVE_CONTROL_REQUIRED'],
                  'counterexamples':['HISTORICAL_TRIAL_NOT_CURRENT_COMPATIBILITY','DIFFERENT_OUTPUT_SHAPES'],
                  'origin':ORIGIN,'status':'REVIEW_ONLY_UNVERIFIED'} for r in queue]
    review=compare_scoped_draft_annotations(book['sources'],annotations)
    need(len(review['test_proposals'])==1 and len(review['test_proposals'][0]['supporting_scopes'])==2,'SCOPED_PARENT_HOLD')
    payload={'schema':SCHEMA,'editorial_sha256':digest(book),'scope_review':review,
             'transfer_target':'PINNED_SINGLE_DATABASE_OBSERVATION','source_digest_kind':'METADATA_AND_GIT_BLOB_IDENTITIES_NOT_RAW_BYTES',
             'test_contract':book['machine_contract'],'current_freshness_verified':False,'operating_use_authorized':False,'rights_approved':False,'export_allowed':False}
    return {**payload,'review_sha256':digest(payload)}
