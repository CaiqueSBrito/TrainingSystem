"""Focal T-044: catálogo, SQL efetivamente emitido e commits seriais."""
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from inspect import getfile, getsource, signature
import os
from pathlib import Path
import re
from uuid import UUID

from sqlalchemy import URL, create_engine, event, text

from training_contracts.documentos import EstadoPedido, MotivoPedido
from training_contracts.ingestao import (
    CanonicalSpan, CanonicalTextRecord, ChunkProvenanceRecord, EmbeddingInputRecord,
    IngestionAuditEvent, ReconciliationJob,
)
from training_contracts.linhagem import ChunkRecord, DocumentVersionRecord
from training_lineage import LineageRepository, migrate
from training_lineage.chat import ChatLineageRepository
from training_lineage.documentos import DocumentRequestRepository
from training_llm import document_input

ROOT = Path(os.environ['T044_ROOT'])
URL_ADMIN = URL.create('postgresql+psycopg', host='127.0.0.1', port=int(os.environ['T044_PORT']),
                       username='postgres', database='postgres')
ADMIN = create_engine(URL_ADMIN, hide_parameters=True)
DB = create_engine(URL_ADMIN.set(username='training_migrator', database='ordem_fencing'), hide_parameters=True)
NOW = datetime.now(timezone.utc)
KEY = 'gemini-embedding-2@3072@fmt-v1'
OWNER = 'titular-a'
NEIGHBOR = 'titular-b'
V = 'v-alvo'
DATA = b'Primeiro trecho. Segundo trecho.'
OTHER = b'Conteudo de outro hash.'
HMAC_OWNER = 'a' * 64
HMAC_TARGET = 'b' * 64

CHAT = (
    'chat_generation_attempt', 'chat_generation_call', 'chat_input_audit', 'chat_verdict',
    'chat_citation', 'chat_candidate', 'chat_item', 'chat_retrieval', 'chat_plan',
    'chat_continuation', 'chat_turn',
)
INGESTION = (
    'index_ack', 'effective_chunk_decision', 'reconciliation_job', 'ingestion_reservation',
    'ingestion_audit_event', 'embedding_input', 'chunk_provenance', 'canonical_span',
    'canonical_text', 'document_request', 'chunk', 'document_version',
)
TABLES = CHAT + INGESTION + (
    'chat_rate_event', 'document_request_content', 'auth_access_token', 'app_user', 'erasure_receipt',
)


def sql(c, statement, **params):
    return c.execute(text(statement), params)


def ordered(source, *fragments):
    offset = 0
    for fragment in fragments:
        index = source.find(fragment, offset)
        assert index >= 0, (fragment, source)
        offset = index + len(fragment)


def catalog(c):
    functions = sql(c, """
        SELECT p.proname, oidvectortypes(p.proargtypes) AS args, p.prosrc, p.prosecdef,
               p.prorettype = 'uuid'::regtype AS returns_uuid, p.proconfig,
               pg_get_userbyid(p.proowner) AS owner,
               EXISTS (SELECT 1 FROM aclexplode(p.proacl) a
                         WHERE a.grantee = 0 AND a.privilege_type = 'EXECUTE') AS public_execute
          FROM pg_proc p
         WHERE p.pronamespace = 'public'::regnamespace AND p.proname IN ('erase_document','erase_owner')
    """).mappings().all()
    assert {row['proname'] for row in functions} == {'erase_document', 'erase_owner'}
    assert len(functions) == 2
    for row in functions:
        document = row['proname'] == 'erase_document'
        assert row['args'] == ('text, uuid, text, text' if document else 'text, text')
        assert row['prosecdef'] and row['returns_uuid'] and row['owner'] == 'training_migrator'
        assert row['proconfig'] == ['search_path=pg_catalog, public, pg_temp'] and not row['public_execute']
        body = ' '.join(row['prosrc'].split())
        v = ' AND {a}.document_version_id = target_version' if document else ''
        ordered(body, 'pg_catalog.pg_advisory_xact_lock(28001, pg_catalog.hashtext(p_owner))',
                'ORDER BY r.request_id FOR UPDATE;', "USING ERRCODE = '55006';",
                'FROM public.ingestion_reservation r WHERE r.owner_id = p_owner'
                + v.format(a='r') + ' ORDER BY r.document_version_id FOR UPDATE;',
                'FROM public.document_version v WHERE v.owner_id = p_owner'
                + v.format(a='v') + ' ORDER BY v.document_version_id FOR UPDATE;',
                'FROM public.reconciliation_job j WHERE j.owner_id = p_owner'
                + v.format(a='j') + ' ORDER BY j.job_id FOR UPDATE;',
                'FROM public.chunk c JOIN public.document_version v USING (document_version_id) '
                + 'WHERE v.owner_id = p_owner' + v.format(a='v') + ' ORDER BY c.chunk_id FOR UPDATE OF c;',
                'ORDER BY t.chat_turn_id FOR UPDATE', "set_config('training.erasure', '', true)",
                'SET CONSTRAINTS public.canonical_partition_complete, public.document_request_integrity, '
                'public.document_request_content_integrity IMMEDIATE',
                "set_config('training.erasure', p_owner, true)", 'DELETE FROM public.',
                "set_config('training.erasure', '', true)", 'INSERT INTO public.erasure_receipt')
        expected = CHAT + (() if document else ('chat_rate_event',)) + INGESTION
        assert tuple(re.findall(r'DELETE FROM public\.(\w+) ', body)) == expected + (
            () if document else ('app_user',)
        )
        assert not re.search(r'\b(LOCK TABLE|SKIP LOCKED|NOWAIT)\b', body)
        if document:
            ordered(body, 'SELECT v.sha256 INTO target_sha256 FROM public.document_version v',
                    'r.sha256 = target_sha256', 'ORDER BY r.request_id FOR UPDATE;',
                    'r.sha256 = target_sha256', "USING ERRCODE = '55006';")
            assert re.search(r'DELETE FROM public.document_request r WHERE ([^;]+);', body)[1] == (
                'r.owner_id = p_owner AND (CASE WHEN target_version IS NULL THEN r.request_id = p_request '
                'ELSE r.document_version_id = target_version END)'
            )
    fks = set(sql(c, """
        SELECT conrelid::regclass::text, confrelid::regclass::text
          FROM pg_constraint WHERE contype = 'f' AND NOT condeferrable
    """).all())
    assert {
        ('ingestion_audit_event', 'document_version'), ('ingestion_audit_event', 'chunk'),
        ('canonical_text', 'document_version'), ('chunk', 'document_version'),
        ('reconciliation_job', 'document_version'), ('reconciliation_job', 'chunk'),
        ('reconciliation_job', 'ingestion_reservation'), ('index_ack', 'chunk'),
        ('index_ack', 'ingestion_reservation'), ('chat_candidate', 'chunk'), ('chat_citation', 'chunk'),
    }.issubset(fks)
    ordered(getsource(ChatLineageRepository.save_turn), 'self.lineage.authorize_candidates(',
            'self.connection.execute(t.chat_turn.insert()', 'self.connection.execute(t.chat_candidate.insert()')
    print('Passou — catálogo 0009, ordem das travas e DELETEs, vínculo e SHA do bloqueio R2, FKs e ponto de uso do chat.')


@contextmanager
def observed(c, name, *expected):
    statements = []

    def collect(conn, cursor, statement, parameters, context, executemany):
        statement = ' '.join(statement.split())
        if any(part in statement for part in (' FOR ', 'pg_advisory_xact_lock', 'INSERT INTO', 'UPDATE ')):
            statements.append(statement)

    event.listen(c, 'after_cursor_execute', collect)
    try:
        yield
    finally:
        event.remove(c, 'after_cursor_execute', collect)
        print(name)
        for statement in statements:
            # Sem parâmetros ou dados e sem consultas de descoberta no rastro.
            statement = statement.split(' VALUES ', 1)[0]
            statement = statement.split(' SET ', 1)[0]
            shape = re.search(r'FROM (\w+).*?(FOR (?:NO KEY UPDATE|KEY SHARE|UPDATE|SHARE)(?: OF \w+)?)$', statement)
            print('   ', ' '.join(shape.groups()) if shape else statement)
    offset = 0
    for regex in expected:
        index = next((i for i in range(offset, len(statements)) if re.search(regex, statements[i])), None)
        assert index is not None, (name, regex, statements)
        offset = index + 1


OWNER_LOCK = r'^SELECT pg_advisory_xact_lock\('
RES_LOCK = r'FROM ingestion_reservation WHERE .* FOR UPDATE$'
VER_WRITE_LOCK = r'FROM document_version WHERE .* FOR NO KEY UPDATE$'
VER_FK_LOCK = r'FROM document_version WHERE .* FOR KEY SHARE$'
CHUNK_WRITE_LOCK = r'FROM chunk JOIN .* FOR UPDATE OF chunk$'
JOB_LOCK = r'FROM reconciliation_job WHERE .* FOR UPDATE$'
CHUNK_PROJECTION = r'FROM chunk WHERE .* ORDER BY chunk.chunk_id FOR SHARE$'


@contextmanager
def rejects(error, message):
    try:
        yield
    except error as exc:
        assert message in str(exc), str(exc)
    else:
        raise AssertionError(message)


def digest(value):
    return sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def version(owner, version_id, data):
    return DocumentVersionRecord(document_version_id=version_id, document_id=f'doc-{version_id}',
                                 owner_id=owner, sha256=digest(data), parser_version='parser-v1', created_at=NOW)


def bundle(document, value):
    canon = CanonicalTextRecord(canonical_id=f'can-{V}', document_version_id=document.document_version_id,
        canonical_version='recipe-v1', parser_version=document.parser_version,
        text=value, text_sha256=digest(value), created_at=NOW)
    span = CanonicalSpan(span_id='span-alvo', canonical_id=canon.canonical_id, page=None, section_path=(),
                        h1_id=None, kind='paragraph', provenance='exact', start=0, end=len(value))
    chunks = []
    maps = []
    entries = []
    middle = value.index(' Segundo')
    for index, (start, end) in enumerate(((0, middle), (middle, len(value))), 1):
        item = ChunkRecord(chunk_id=f'chunk-{V}-{index}', document_version_id=document.document_version_id,
            chunker_version='chunker-v1', start_offset=start, end_offset=end, text=value[start:end])
        chunks.append(item)
        maps.append(ChunkProvenanceRecord(chunk_id=item.chunk_id, canonical_id=canon.canonical_id,
            start=start, end=end, span_ids=(span.span_id,), overlap_ranges=(), mapping_status='exact', created_at=NOW))
        formatted = document_input('Documento', [], item.text)
        entries.append(EmbeddingInputRecord(input_id=f'input-{index}', chunk_id=item.chunk_id,
            title='Documento', section_context=(), text_sha256=digest(item.text), format_version='fmt-v1',
            embedding_key=KEY, input_sha256=digest(formatted), created_at=NOW))
    return dict(canonical=canon, spans=[span], chunks=chunks, provenance=maps, embedding_inputs=entries,
                format_input=document_input)


def assessment(item):
    evaluated = document_input('Documento', [], item.text)
    common = dict(attempt_id=f'audit-{item.chunk_id}', owner_id=OWNER, document_version_id=V,
        chunk_id=item.chunk_id, policy_version='policy-v1', input_sha256=digest(evaluated),
        heuristic_version='heuristic-v1', heuristic_rule_ids=(), judge_metadata=None, created_at=NOW)
    triage = IngestionAuditEvent(**common, event_id=f'{item.chunk_id}-triage', sequence=1,
                                stage='triage', outcome='clean', reason_code='no_suspicion')
    decision = IngestionAuditEvent(**common, event_id=f'{item.chunk_id}-decision', sequence=2,
        stage='decision', outcome='allowed', reason_code='no_suspicion', triage_event_id=triage.event_id)
    return [triage, decision], evaluated


def request(c, number, owner, data, state, version_id=None):
    request_id = UUID(int=number)
    repo = DocumentRequestRepository(c)
    repo.lock_owner(owner)
    repo.create(request_id=request_id, owner_id=owner, filename='sintetico.md',
                format='markdown', data=data, job_id=number)
    if state is not EstadoPedido.PENDENTE:
        claimed = repo.claim(request_id, job_id=number)
        assert claimed is not None and claimed.content == data
    if state is EstadoPedido.PRONTO:
        assert repo.finish(request_id, job_id=number, state=state, reason=None, document_version_id=version_id)
    return request_id


def snapshot(c):
    return {table: sql(c, f'SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)), '
                          f"'[]'::jsonb) FROM public.{table} t").scalar_one() for table in TABLES}


assert all(Path(getfile(function)).is_relative_to(ROOT) for function in (
    LineageRepository, ChatLineageRepository, DocumentRequestRepository, migrate, document_input,
))
finish_signature = signature(DocumentRequestRepository.finish)
assert finish_signature.parameters['reason'].annotation == MotivoPedido | None
print('Assinatura real:', finish_signature)

with ADMIN.connect().execution_options(isolation_level='AUTOCOMMIT') as c:
    assert sql(c, 'SHOW server_version_num').scalar_one() == '170011'
    sql(c, 'CREATE ROLE training_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
    sql(c, 'CREATE DATABASE ordem_fencing OWNER training_migrator TEMPLATE template0')
migrate(DB, '0009')
with DB.connect() as c:
    assert sql(c, 'SELECT version_num FROM alembic_version').scalar_one() == '0009'
    assert sql(c, 'SELECT rolsuper FROM pg_roles WHERE rolname=current_user').scalar_one() is False
    print('Passou — PostgreSQL 17.11 descartável em 0009 como training_migrator não superusuário.')
    catalog(c)

document = version(OWNER, V, DATA)
artifacts = bundle(document, DATA.decode())
chunks = artifacts['chunks']
with DB.begin() as c:
    repo = LineageRepository(c)
    repo.insert_document_version(document)
    repo.insert_document_version(version(OWNER, 'v-outro-hash', OTHER))
    repo.insert_document_version(version(NEIGHBOR, 'v-outro-dono', DATA))

with DB.begin() as c:
    repo = LineageRepository(c)
    assert repo.get_reservation_for_version(OWNER, V) is None
    with observed(c, 'begin_reconciliation sem reserva', OWNER_LOCK, r'INSERT INTO ingestion_reservation',
                  RES_LOCK, VER_WRITE_LOCK, r'^UPDATE ingestion_reservation', r'INSERT INTO reconciliation_job'):
        status, reservation, job = repo.begin_reconciliation(OWNER, V, KEY, 'abertura-1')
    assert status == 'acquired' and reservation.generation == job.desired_revision == 1
    assert reservation.phase == 'persisted' and reservation.source_sha256 == digest(DATA)

with DB.begin() as c:
    repo = LineageRepository(c)
    with observed(c, 'begin_reconciliation com reserva ativa', OWNER_LOCK, RES_LOCK, VER_WRITE_LOCK):
        assert repo.begin_reconciliation(OWNER, V, KEY, 'ocupado') == ('busy', reservation, None)
    with observed(c, 'create_reconciliation_job idempotente', RES_LOCK, VER_WRITE_LOCK):
        assert repo.create_reconciliation_job(job, reservation_id=reservation.reservation_id, generation=1) == job
    with rejects(ValueError, 'Identidade de job divergente'):
        repo.create_reconciliation_job(job.model_copy(update={'attempt': 2}),
                                       reservation_id=reservation.reservation_id, generation=1)
    with observed(c, 'commit_parsed com a versão já presente', RES_LOCK, VER_WRITE_LOCK, VER_FK_LOCK,
                  r'INSERT INTO chunk \('):
        repo.commit_parsed(reservation.reservation_id, 1, owner_id=OWNER, document=document, job=job, **artifacts)
    repo.commit_parsed(reservation.reservation_id, 1, owner_id=OWNER, document=document, job=job, **artifacts)
    assert len(repo.list_chunks(V)) == 2
    before_identity = snapshot(c)
    with rejects(ValueError, 'Identidade histórica divergente'):
        repo.commit_parsed(reservation.reservation_id, 1, owner_id=OWNER,
                           document=document.model_copy(update={'document_id': 'identidade-alterada'}),
                           job=job, **artifacts)
    assert before_identity == snapshot(c)
    repo.transition_reservation(reservation.reservation_id, 1, owner_id=OWNER, phase='indexing')

with DB.begin() as c:
    repo = LineageRepository(c)
    for item, name, prefix, fence in (
        (chunks[0], 'auditoria com fence', (RES_LOCK,), dict(reservation_id=reservation.reservation_id, generation=1)),
        (chunks[1], 'auditoria sem reserva na chamada', (), {}),
    ):
        events, evaluated = assessment(item)
        with observed(c, name, *prefix, VER_FK_LOCK, CHUNK_WRITE_LOCK, r'INSERT INTO ingestion_audit_event'):
            decision = repo.append_assessment(events, 0, evaluated_input=evaluated, **fence)
        with rejects(ValueError, 'Revisão obsoleta'):
            repo.append_assessment(events, 0, evaluated_input=evaluated, **fence)
        with observed(c, 'index_ack', RES_LOCK, VER_FK_LOCK, CHUNK_WRITE_LOCK, r'INSERT INTO index_ack'):
            repo.record_index_ack(OWNER, item.chunk_id, KEY, reservation_id=reservation.reservation_id,
                                  generation=1, decision_revision=decision.revision)
    with rejects(ValueError, 'Confirmação obsoleta'):
        repo.record_index_ack(OWNER, chunks[0].chunk_id, KEY, reservation_id=reservation.reservation_id,
                              generation=1, decision_revision=1)

with DB.begin() as c:
    repo = LineageRepository(c)
    done = job.model_copy(update={'state': 'complete', 'cursor': chunks[-1].chunk_id})
    with observed(c, 'checkpoint com cursor e projeção completa', RES_LOCK, VER_FK_LOCK, JOB_LOCK,
                  CHUNK_PROJECTION, r'^UPDATE reconciliation_job'):
        assert repo.checkpoint_job(done, expected_attempt=1, expected_cursor=None,
                                   reservation_id=reservation.reservation_id, generation=1) == done
    with observed(c, 'publish_ready', RES_LOCK, CHUNK_PROJECTION, r'^UPDATE ingestion_reservation'):
        assert repo.publish_ready(reservation.reservation_id, 1, owner_id=OWNER, embedding_key=KEY).phase == 'ready'

with DB.begin() as c:
    repo = LineageRepository(c)
    ids = [item.chunk_id for item in reversed(chunks)]
    with observed(c, 'barreira do chat', r'FROM ingestion_reservation .* ORDER BY .* FOR SHARE$',
                  r'FROM chunk JOIN .* ORDER BY chunk.chunk_id FOR SHARE OF chunk$', CHUNK_PROJECTION):
        assert set(repo.authorize_candidates(OWNER, ids)) == set(ids)
    assert repo.authorize_candidates(NEIGHBOR, ids) == {}
    assert repo.authorize_candidates(OWNER, ids, {ids[0]: 1, ids[1]: 1}) == {}

with DB.begin() as c:
    repo = LineageRepository(c)
    with observed(c, 'begin_reconciliation com reserva pronta', OWNER_LOCK, RES_LOCK, VER_WRITE_LOCK,
                  r'^UPDATE ingestion_reservation', r'INSERT INTO reconciliation_job'):
        status, newer, second_job = repo.begin_reconciliation(OWNER, V, KEY, 'abertura-2')
    assert status == 'acquired' and newer.generation == second_job.desired_revision == 2
    assert newer.reservation_id == reservation.reservation_id and newer.phase == 'persisted'
    before_rejections = snapshot(c)
    with rejects(ValueError, 'Reserva obsoleta ou expirada'):
        repo.create_reconciliation_job(job, reservation_id=reservation.reservation_id, generation=1)
    with rejects(ValueError, 'Revisão de job obsoleta'):
        repo.create_reconciliation_job(job.model_copy(update={'job_id': 'novo-id-revisao-antiga'}),
                                       reservation_id=newer.reservation_id, generation=2)
    for method in (
        lambda: repo.record_index_ack(OWNER, chunks[0].chunk_id, KEY, reservation_id=newer.reservation_id,
                                      generation=1, decision_revision=2),
        lambda: repo.checkpoint_job(done, expected_attempt=1, expected_cursor=done.cursor,
                                    reservation_id=newer.reservation_id, generation=1),
    ):
        with rejects(ValueError, 'Reserva obsoleta ou expirada'):
            method()
    for owner, version_id in ((NEIGHBOR, V), (OWNER, 'v-ausente')):
        with rejects(PermissionError, 'Versão inacessível'):
            repo.begin_reconciliation(owner, version_id, KEY, 'sem-efeito')
    assert before_rejections == snapshot(c)
print('Passou — slots presente e ausente, busy, ready, geração antiga, idempotência, CAS e revisão monotônica.')

with DB.begin() as c:
    repo = LineageRepository(c)
    changed = sql(c, """
        UPDATE ingestion_reservation SET lease_until=clock_timestamp()-interval '1 second'
         WHERE reservation_id=:rid
    """, rid=newer.reservation_id)
    assert changed.rowcount == 1
    with rejects(ValueError, 'Reserva obsoleta ou expirada'):
        repo.create_reconciliation_job(second_job, reservation_id=newer.reservation_id, generation=2)
    status, last, third_job = repo.begin_reconciliation(OWNER, V, KEY, 'abertura-apos-lease')
    assert status == 'acquired' and last.generation == third_job.desired_revision == 3
    _, divergent = repo.reserve(OWNER, digest(b'outro slot'), 'slot-preexistente')
    assert divergent.document_version_id != 'v-divergente'
    repo.insert_document_version(version(OWNER, 'v-divergente', b'outro slot'))
with DB.begin() as c:
    repo = LineageRepository(c)
    before_divergence = snapshot(c)
    with rejects(ValueError, 'Versão da reserva divergente'):
        repo.begin_reconciliation(OWNER, 'v-divergente', KEY, 'nao-trocar-slot')
    assert before_divergence == snapshot(c)
print('Passou — lease expirada, dono/versão ausentes e slot divergente sem escrita parcial.')

with DB.begin() as c:
    target = request(c, 1, OWNER, DATA, EstadoPedido.PRONTO, V)
    linked = request(c, 2, OWNER, DATA, EstadoPedido.PRONTO, V)
    active = request(c, 3, OWNER, DATA, EstadoPedido.PROCESSANDO)
    same_hash_pending = request(c, 4, OWNER, DATA, EstadoPedido.PENDENTE)
    other_hash = request(c, 5, OWNER, OTHER, EstadoPedido.PROCESSANDO)
    other_owner = request(c, 6, NEIGHBOR, DATA, EstadoPedido.PROCESSANDO)

with DB.begin() as c:
    assert DocumentRequestRepository(c).finish(active, job_id=3, state=EstadoPedido.FALHOU,
                                                reason=MotivoPedido.ERRO_INTERNO, document_version_id=None)
with DB.connect() as c:
    before = snapshot(c)
    assert before['erasure_receipt'] == []
    finished, = [row for row in before['document_request'] if row['request_id'] == str(active)]
    assert (finished['state'], finished['reason'], finished['document_version_id']) == ('falhou', 'erro_interno', None)
with DB.begin() as c:
    receipt_id = sql(c, 'SELECT public.erase_document(:owner,:request,:owner_hmac,:target_hmac)',
                     owner=OWNER, request=target, owner_hmac=HMAC_OWNER, target_hmac=HMAC_TARGET).scalar_one()
    assert sql(c, "SELECT current_setting('training.erasure')").scalar_one() == ''
with DB.connect() as c:
    after = snapshot(c)
    receipt, = after.pop('erasure_receipt')
    assert receipt['receipt_id'] == str(receipt_id)
    assert (receipt['scope'], receipt['owner_hmac'], receipt['target_hmac']) == ('document', HMAC_OWNER, HMAC_TARGET)
    assert {table: count for table, count in receipt['counts'].items() if count} == {
        'document_request': 2, 'document_version': 1, 'chunk': 2, 'ingestion_reservation': 1,
        'reconciliation_job': 3, 'index_ack': 2, 'effective_chunk_decision': 2, 'ingestion_audit_event': 4,
        'embedding_input': 2, 'chunk_provenance': 2, 'canonical_text': 1, 'canonical_span': 1,
    }
    chunk_ids = {item.chunk_id for item in chunks}
    def in_erased_version(row):
        return (row.get('document_version_id') == V or row.get('chunk_id') in chunk_ids
                or row.get('canonical_id') == f'can-{V}')
    expected = dict(before)
    expected.pop('erasure_receipt')
    for table in set(INGESTION) - {'document_request'}:
        expected[table] = [row for row in before[table] if not in_erased_version(row)]
    expected['document_request'] = [row for row in before['document_request']
                                    if row['request_id'] not in {str(target), str(linked)}]
    assert expected == after
    assert {row['request_id']: row['state'] for row in after['document_request']} == {
        str(active): 'falhou', str(same_hash_pending): 'pendente',
        str(other_hash): 'processando', str(other_owner): 'processando',
    }
    assert {row['request_id'] for row in after['document_request_content']} == {
        str(same_hash_pending), str(other_hash), str(other_owner),
    }

print('Passou — commit versionado em conexão dedicada, recibo e leitura posterior; preservados pedidos e bytes fora do vínculo.')
DB.dispose()
ADMIN.dispose()
