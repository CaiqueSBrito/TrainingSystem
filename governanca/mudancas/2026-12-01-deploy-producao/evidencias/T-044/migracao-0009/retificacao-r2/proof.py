"""Prova defensiva única da retificação, em PostgreSQL 17 descartável."""
from datetime import datetime, timezone
from hashlib import sha256
from inspect import getfile, getsource
import os
from pathlib import Path
import re
from uuid import UUID

from sqlalchemy import URL, create_engine, text
from sqlalchemy.exc import DBAPIError

from training_contracts.ingestao import ReconciliationJob
from training_contracts.linhagem import ChunkRecord, DocumentVersionRecord
from training_lineage import LineageRepository, migrate
from training_lineage.chat import ChatLineageRepository
from training_lineage.documentos import DocumentRequestRepository

ROOT = Path(os.environ['T044_ROOT'])
ADMIN_URL = URL.create('postgresql+psycopg', host='127.0.0.1', port=int(os.environ['T044_PORT']),
                       username='postgres', database='postgres')
ADMIN = create_engine(ADMIN_URL, hide_parameters=True)
DB = create_engine(ADMIN_URL.set(username='training_migrator', database='retificacao'), hide_parameters=True)
HMAC_OWNER = 'a' * 64
HMAC_TARGET = 'b' * 64
OWNER = 'titular-a'
NEIGHBOR = 'titular-b'
DATA = b'# Conteudo sintetico da versao'
OTHER_DATA = b'# Outro conteudo sintetico'
TABLES = (
    'document_request', 'document_request_content', 'document_version', 'chunk',
    'ingestion_reservation', 'reconciliation_job', 'index_ack', 'effective_chunk_decision',
    'ingestion_audit_event', 'embedding_input', 'chunk_provenance', 'canonical_span',
    'canonical_text', 'chat_generation_attempt', 'chat_generation_call', 'chat_input_audit',
    'chat_verdict', 'chat_citation', 'chat_candidate', 'chat_item', 'chat_retrieval', 'chat_plan',
    'chat_continuation', 'chat_turn', 'chat_rate_event', 'auth_access_token', 'app_user',
    'erasure_receipt',
)


def execute(c, statement, **params):
    return c.execute(text(statement), params)


def ordered(source, *fragments):
    position = 0
    for fragment in fragments:
        found = source.find(fragment, position)
        assert found >= 0, (fragment, source)
        position = found + len(fragment)


def lock_contract(c):
    selection = getsource(LineageRepository.authorize_candidates)
    ordered(selection, 'select(ingestion_reservation)', '.order_by(ingestion_reservation.c.document_version_id)',
            '.with_for_update(read=True)', 'select(chunk).select_from', '.order_by(chunk.c.chunk_id)',
            '.with_for_update(read=True,of=chunk)')
    ordered(getsource(ChatLineageRepository.save_turn), 'self.lineage.authorize_candidates(',
            'self.connection.execute(t.chat_turn.insert()', 'self.connection.execute(t.chat_candidate.insert()')
    ordered(getsource(LineageRepository.checkpoint_job), 'self._active_reservation(', 'select(reconciliation_job)',
            '.with_for_update()', 'self._projection_complete(')
    ordered(getsource(LineageRepository.record_index_ack), 'self._active_reservation(', 'self._owned_chunk(')
    ordered(getsource(LineageRepository.append_assessment), 'self._active_reservation(', 'self._owned_chunk(',
            'ingestion_audit_event.insert()')
    assert execute(c, """
        SELECT EXISTS (SELECT 1 FROM pg_constraint WHERE contype = 'f'
            AND conrelid = 'public.ingestion_audit_event'::regclass
            AND confrelid = 'public.document_version'::regclass AND NOT condeferrable)
    """).scalar_one()
    ordered(getsource(LineageRepository.begin_reconciliation), 'self._owned_version(', 'select(ingestion_reservation)')
    ordered(getsource(LineageRepository.create_reconciliation_job), 'self._active_reservation(', 'self._owned_version(')

    chat_tables = (
        'chat_generation_attempt', 'chat_generation_call', 'chat_input_audit', 'chat_verdict',
        'chat_citation', 'chat_candidate', 'chat_item', 'chat_retrieval', 'chat_plan',
        'chat_continuation', 'chat_turn',
    )
    ingestion_tables = (
        'index_ack', 'effective_chunk_decision', 'reconciliation_job', 'ingestion_reservation',
        'ingestion_audit_event', 'embedding_input', 'chunk_provenance', 'canonical_span',
        'canonical_text', 'document_request', 'chunk', 'document_version',
    )
    bodies = dict(execute(c, """
        SELECT proname, prosrc FROM pg_proc
        WHERE pronamespace = 'public'::regnamespace AND proname IN ('erase_document','erase_owner')
    """).all())
    assert set(bodies) == {'erase_document', 'erase_owner'}
    for name, raw in bodies.items():
        document = name == 'erase_document'
        body = ' '.join(raw.split())
        version = ' AND {alias}.document_version_id = target_version' if document else ''
        turn = ('ORDER BY t.chat_turn_id FOR UPDATE ) INTO target_turns;' if document
                else 'WHERE t.owner_id = p_owner ORDER BY t.chat_turn_id FOR UPDATE;')
        ordered(body, 'pg_catalog.pg_advisory_xact_lock(28001, pg_catalog.hashtext(p_owner))',
                'ORDER BY r.request_id FOR UPDATE;', "USING ERRCODE = '55006';",
                'FROM public.ingestion_reservation r WHERE r.owner_id = p_owner'
                + version.format(alias='r') + ' ORDER BY r.document_version_id FOR UPDATE;',
                'FROM public.reconciliation_job j WHERE j.owner_id = p_owner'
                + version.format(alias='j') + ' ORDER BY j.job_id FOR UPDATE;',
                'FROM public.chunk c JOIN public.document_version v USING (document_version_id) '
                + 'WHERE v.owner_id = p_owner' + version.format(alias='v') + ' ORDER BY c.chunk_id FOR UPDATE OF c;',
                'FROM public.document_version v WHERE v.owner_id = p_owner'
                + version.format(alias='v') + ' ORDER BY v.document_version_id FOR UPDATE;',
                turn, "set_config('training.erasure', '', true)", 'SET CONSTRAINTS ',
                "set_config('training.erasure', p_owner, true)", 'DELETE FROM public.',
                "set_config('training.erasure', '', true)", 'INSERT INTO public.erasure_receipt')
        assert not re.search(r'\b(?:LOCK TABLE|SKIP LOCKED|NOWAIT)\b', body)
        expected = chat_tables + (() if document else ('chat_rate_event',)) + ingestion_tables
        assert tuple(re.findall(r'DELETE FROM public\.(\w+) ', body)) == expected + (
            () if document else ('app_user',)
        )
        if document:
            ordered(body, 'SELECT r.document_version_id INTO target_version', 'IF target_version IS NOT NULL THEN',
                    'SELECT v.sha256 INTO target_sha256 FROM public.document_version v',
                    'r.sha256 = target_sha256', 'ORDER BY r.request_id FOR UPDATE;',
                    'r.sha256 = target_sha256', "USING ERRCODE = '55006';")
            deletion = re.search(r'DELETE FROM public.document_request r WHERE ([^;]+);', body)[1]
            assert deletion == ('r.owner_id = p_owner AND (CASE WHEN target_version IS NULL THEN r.request_id = p_request '
                                'ELSE r.document_version_id = target_version END)'), deletion
    print('Passou — catálogo das duas funções: lock do titular e pedidos, reservas por versão, jobs por ID, '
          'chunks por ID, versões por ID, turnos por ID; ordem dos DELETEs da ADR.')
    print('Bloqueado — contrato global entre begin_reconciliation (versão antes de reserva) '
          'e create_reconciliation_job (reserva antes de versão); confirmado por leitura, sem disputa de locks.')


def request(c, number, owner, data, state, version=None):
    request_id = UUID(int=number)
    repo = DocumentRequestRepository(c)
    repo.lock_owner(owner)
    repo.create(request_id=request_id, owner_id=owner, filename='sintetico.md', format='markdown',
                data=data, job_id=number)
    if state != 'pendente':
        claimed = repo.claim(request_id, job_id=number)
        assert claimed is not None and claimed.content == data
    if state == 'pronto':
        assert repo.finish(request_id, job_id=number, state=state, reason=None, document_version_id=version)
    return request_id


def lineage(c, owner, version, data):
    repo = LineageRepository(c)
    now = datetime.now(timezone.utc)
    digest = sha256(data).hexdigest()
    repo.insert_document_version(DocumentVersionRecord(document_version_id=version, document_id=f'doc-{version}',
                                                         owner_id=owner, sha256=digest, parser_version='prova',
                                                         created_at=now))
    repo.insert_chunk(ChunkRecord(chunk_id=f'chunk-{version}', document_version_id=version, chunker_version='prova',
                                  start_offset=0, end_offset=len(data), text=data.decode()))
    status, reservation = repo.reserve(owner, digest, f'tentativa-{version}')
    assert status == 'acquired' and reservation.document_version_id == version
    repo.create_reconciliation_job(ReconciliationJob(
        job_id=f'job-{version}', owner_id=owner, document_version_id=version, embedding_key='prova',
        desired_revision=1, cursor=None, attempt=1, state='pending', error_code=None, created_at=now,
    ), reservation_id=reservation.reservation_id, generation=reservation.generation)


def snapshot(c):
    return {table: execute(c, f'SELECT coalesce(jsonb_agg(to_jsonb(t) ORDER BY to_jsonb(t)), '
                              f"'[]'::jsonb) FROM public.{table} t").scalar_one() for table in TABLES}


def erase(c, request_id):
    return execute(c, 'SELECT public.erase_document(:owner, :request, :hmac_owner, :hmac_target)',
                   owner=OWNER, request=request_id, hmac_owner=HMAC_OWNER, hmac_target=HMAC_TARGET).scalar_one()


assert all(Path(getfile(repo)).is_relative_to(ROOT) for repo in (
    LineageRepository, ChatLineageRepository, DocumentRequestRepository, migrate,
))
with ADMIN.connect().execution_options(isolation_level='AUTOCOMMIT') as c:
    assert execute(c, 'SHOW server_version_num').scalar_one() == '170011'
    execute(c, 'CREATE ROLE training_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS')
    execute(c, 'CREATE DATABASE retificacao OWNER training_migrator TEMPLATE template0')
migrate(DB, '0009')
with DB.connect() as c:
    assert execute(c, 'SELECT version_num FROM alembic_version').scalar_one() == '0009'
    assert execute(c, 'SELECT rolsuper FROM pg_roles WHERE rolname = current_user').scalar_one() is False
    print('Passou — PostgreSQL 17.11 descartável em 0009 como training_migrator não superusuário.')
    lock_contract(c)

with DB.begin() as c:
    lineage(c, OWNER, 'v-alvo', DATA)
    lineage(c, OWNER, 'v-outro-hash', OTHER_DATA)
    lineage(c, NEIGHBOR, 'v-outro-dono', DATA)
    target = request(c, 1, OWNER, DATA, 'pronto', 'v-alvo')
    linked = request(c, 2, OWNER, DATA, 'pronto', 'v-alvo')
    active = request(c, 3, OWNER, DATA, 'processando')
    same_hash_pending = request(c, 4, OWNER, DATA, 'pendente')
    request(c, 5, OWNER, OTHER_DATA, 'processando')
    request(c, 6, NEIGHBOR, DATA, 'processando')
    unversioned = request(c, 7, OWNER, DATA, 'pendente')

with DB.begin() as c:
    before = snapshot(c)
    target_hash = sha256(DATA).hexdigest()
    assert execute(c, 'SELECT owner_id, sha256, state, document_version_id FROM public.document_request '
                      'WHERE request_id = :request', request=active).one() == (
        OWNER, target_hash, 'processando', None,
    )
    assert execute(c, 'SELECT content FROM public.document_request_content WHERE request_id = :request',
                   request=active).scalar_one() == DATA
    execute(c, "SELECT set_config('training.erasure', 'marcador-da-prova', true)")
    try:
        with c.begin_nested():
            erase(c, target)
    except DBAPIError as err:
        assert err.orig.sqlstate == '55006', err
        assert err.orig.diag.message_primary == 'pedido em processamento'
    else:
        raise AssertionError('pedido processando sem versão deveria recusar 55006')
    assert before == snapshot(c)
    assert execute(c, "SELECT current_setting('training.erasure')").scalar_one() == 'marcador-da-prova'
with DB.connect() as c:
    assert before == snapshot(c)
    assert before['erasure_receipt'] == []
print('Passou — 55006 com pedido real processando sem versão e com bytes do SHA-256 da versão; '
      'estado, sinal e ausência de recibo conferidos após a recusa.')

with DB.begin() as c:
    unversioned_receipt = erase(c, unversioned)
with DB.connect() as c:
    after_unversioned = snapshot(c)
    expected = dict(before)
    for table in ('document_request', 'document_request_content'):
        expected[table] = [row for row in before[table] if row['request_id'] != str(unversioned)]
    receipt, = after_unversioned['erasure_receipt']
    assert receipt['receipt_id'] == str(unversioned_receipt)
    assert receipt['counts'] == {'document_request': 1, 'document_request_content': 1}
    expected['erasure_receipt'] = [receipt]
    assert expected == after_unversioned
print('Passou — pedido pendente sem versão removido isoladamente enquanto outro pedido sem versão '
      'do mesmo titular e hash permanecia processando.')

with DB.begin() as c:
    assert DocumentRequestRepository(c).finish(active, job_id=3, state='falhou', reason='erro_interno',
                                               document_version_id=None)
with DB.begin() as c:
    before_success = snapshot(c)
    receipt_id = erase(c, target)
with DB.connect() as c:
    after_success = snapshot(c)
    expected = dict(before_success)
    erased_requests = set(map(str, (target, linked)))
    expected['document_request'] = [row for row in before_success['document_request']
                                    if row['request_id'] not in erased_requests]
    for table in ('document_version', 'chunk', 'ingestion_reservation', 'reconciliation_job'):
        expected[table] = [row for row in before_success[table] if row['document_version_id'] != 'v-alvo']
    receipt, = [row for row in after_success['erasure_receipt'] if row['receipt_id'] == str(receipt_id)]
    assert receipt['owner_hmac'] == HMAC_OWNER and receipt['target_hmac'] == HMAC_TARGET
    assert {table: count for table, count in receipt['counts'].items() if count} == {
        'document_request': 2, 'document_version': 1, 'chunk': 1, 'ingestion_reservation': 1,
        'reconciliation_job': 1,
    }
    assert set(after_success['erasure_receipt'][i]['receipt_id'] for i in range(2)) == {
        str(unversioned_receipt), str(receipt_id),
    }
    assert any(row['request_id'] == str(same_hash_pending) and row['state'] == 'pendente'
               for row in after_success['document_request'])
    assert sum(row['state'] == 'processando' for row in after_success['document_request']) == 2
    expected['erasure_receipt'] = after_unversioned['erasure_receipt']
    after_success['erasure_receipt'].remove(receipt)
    assert expected == after_success
print('Passou — versão e pedidos vinculados eliminados após cessar o processamento do mesmo hash; '
      'os pedidos só por hash, os dois pedidos ativos fora do escopo, seus bytes e sua linhagem foram preservados.')
DB.dispose()
ADMIN.dispose()
