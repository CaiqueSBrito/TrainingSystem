"""Apoio NOVO T-044/G3: só declara recursos; importar não abre rede/banco.

Fixtures nunca usam coleção compartilhada. PostgreSQL e Qdrant permanecem reais.
O arquivo integra o manifesto G3; nenhuma função substitui implementação real.
"""
from datetime import datetime, timezone
from hashlib import sha256
import hmac
import json
from pathlib import Path
import runpy
import secrets
import subprocess
import time
from types import SimpleNamespace
from urllib.request import urlopen
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, text
from training_lineage import create_lineage_engine, migrate, LineageRepository
from training_lineage.documentos import DocumentRequestRepository
from training_lineage.fila import enqueue_ingestion

ROOT = Path(__file__).resolve().parents[3]
TASK = 'training.erasure.cleanup'
SECRET = 't044-test-erasure-secret-' + 'x' * 40
CONTENT = b'# Material\n\nConteudo sintetico para exclusao.\n'
NOW = datetime.now(timezone.utc)
TABLES = ('app_user', 'auth_access_token', 'document_request', 'document_request_content',
          'document_version', 'chunk', 'canonical_text', 'canonical_span', 'chunk_provenance',
          'embedding_input', 'ingestion_audit_event', 'effective_chunk_decision', 'index_ack',
          'ingestion_reservation', 'reconciliation_job', 'chat_turn', 'chat_plan',
          'chat_retrieval', 'chat_candidate', 'chat_item', 'chat_citation', 'chat_verdict',
          'chat_input_audit', 'chat_generation_call', 'chat_generation_attempt',
          'chat_continuation', 'chat_rate_event', 'erasure_receipt')


@pytest.fixture
def erasure_database_t044():
    """Papéis exclusivos por caso; execução autentica com LOGIN, não SET ROLE."""
    admin = create_lineage_engine()
    suffix = uuid4().hex
    db, migrator, app_role = ('t044_' + suffix, 't044_m_' + suffix, 't044_a_' + suffix)
    password = secrets.token_hex(24)
    engines = []
    roles_created = []
    database_created = False
    try:
        with admin.connect().execution_options(isolation_level='AUTOCOMMIT') as c:
            for role in (migrator, app_role):
                # Nomes e senha gerados internamente em hexadecimal, jamais entrada externa.
                c.execute(text(f'CREATE ROLE "{role}" LOGIN NOSUPERUSER NOCREATEDB '
                               f"NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD '{password}'"))
                roles_created.append(role)
            c.execute(text(f'CREATE DATABASE "{db}" OWNER "{migrator}" TEMPLATE template0'))
            database_created = True
        m = create_engine(admin.url.set(database=db, username=migrator, password=password), hide_parameters=True)
        a = create_engine(admin.url.set(database=db, username=app_role, password=password), hide_parameters=True)
        engines.extend((m, a))
        with m.begin() as c:
            c.execute(text(f'REVOKE ALL ON DATABASE "{db}" FROM PUBLIC'))
            c.execute(text(f'GRANT CONNECT ON DATABASE "{db}" TO "{app_role}"'))
        migrate(m, 'head')
        # Arquivo real de produção; backend não copia nem amplia grants de infra.
        infra = runpy.run_path(str(ROOT / 'infra/migrate/migrar.py'))
        with m.connect() as c:
            head = c.scalar(text('SELECT version_num FROM alembic_version'))
        raw = m.raw_connection()
        try:
            infra['_apply_grants_and_verify'](raw.driver_connection, app_role, head)
            raw.commit()
        finally:
            raw.close()
        with a.connect() as c:
            assert c.execute(text('SELECT session_user,current_user')).one() == (app_role, app_role)
        yield SimpleNamespace(migrator=m, app=a, app_role=app_role, migrator_role=migrator)
    finally:
        for engine in engines:
            engine.dispose()
        with admin.connect().execution_options(isolation_level='AUTOCOMMIT') as c:
            if database_created:
                c.execute(text(f'DROP DATABASE "{db}" WITH (FORCE)'))
            for role in reversed(roles_created):
                c.execute(text(f'DROP ROLE "{role}"'))
        admin.dispose()


@pytest.fixture
def erasure_qdrant_t044():
    """Servidor local novo; --pull=never evita download e provedor externo."""
    from qdrant_client import QdrantClient, models
    name = 'test-t044-' + uuid4().hex
    subprocess.run(['docker', 'run', '--pull=never', '--rm', '-d', '--name', name,
                    '-p', '127.0.0.1::6333', '-e', 'QDRANT__TELEMETRY_DISABLED=true',
                    'qdrant/qdrant:v1.20.2'], check=True, capture_output=True)
    client = None
    try:
        url = 'http://' + subprocess.check_output(['docker', 'port', name, '6333/tcp'], text=True).strip()
        until = time.monotonic() + 30
        while True:
            try:
                with urlopen(url + '/readyz', timeout=1) as response:
                    assert response.status == 200
                break
            except (OSError, AssertionError):
                if time.monotonic() >= until:
                    raise RuntimeError('Bloqueado: servidor Qdrant T-044 indisponivel') from None
                time.sleep(.1)
        client = QdrantClient(url=url, cloud_inference=True)
        collection = 't044_' + uuid4().hex
        client.create_collection(collection, vectors_config=models.VectorParams(size=3, distance=models.Distance.COSINE))
        yield SimpleNamespace(client=client, collection=collection, url=url, container=name)
    finally:
        if client:
            client.close()
        subprocess.run(['docker', 'rm', '-f', name], check=True, capture_output=True)


def digest(label, value):
    return hmac.new(SECRET.encode(), label + str(value).encode(), sha256).hexdigest()


def erase(c, owner, request=None):
    params = {'owner': str(owner), 'oh': digest(b'erasure-owner-v1:', owner)}
    if request is None:
        return c.scalar(text('SELECT public.erase_owner(:owner,:oh)'), params)
    params.update(request=UUID(str(request)), th=digest(b'erasure-target-v1:', request))
    return c.scalar(text('SELECT public.erase_document(:owner,:request,:oh,:th)'), params)


def payload(receipt, owner=None, version=None, *, kind=None):
    value = dict(schema_version=1, receipt_id=str(receipt), cleanup_kind=kind or ('version' if version else 'owner' if owner else 'none'))
    if owner is not None:
        value['owner_id'] = str(owner)
    if version is not None:
        value['document_version_id'] = str(version)
    return value


def enqueue(c, value):
    from training_lineage.erasure import enqueue_cleanup
    return enqueue_cleanup(c, value)


def rows(engine, table):
    assert table in TABLES or table in ('procrastinate_jobs', 'procrastinate_events')
    with engine.connect() as c:
        return [dict(row) for row in c.execute(text(f'SELECT * FROM public.{table} ORDER BY 1')).mappings()]


def snapshot(engine):
    return {table: rows(engine, table) for table in TABLES}


def user(engine, owner=None):
    owner = str(owner or uuid4())
    with engine.begin() as c:
        c.execute(text("INSERT INTO app_user(id,email,hashed_password) VALUES (:id,:email,'$argon2id$fixture-only')"),
                  {'id': UUID(owner), 'email': owner + '@t044.test'})
    return owner


def request(c, owner, *, state='pendente', version=None):
    from training_contracts.documentos import FormatoDocumento, EstadoPedido, MotivoPedido
    rid = uuid4()
    jid = enqueue_ingestion(c, rid)
    repo = DocumentRequestRepository(c)
    repo.create(request_id=rid, owner_id=str(owner), filename='synthetic.md',
                format=FormatoDocumento.MARKDOWN, data=CONTENT, job_id=jid)
    if state != 'pendente':
        repo.claim(rid, job_id=jid)
    if state in ('pronto', 'recusado', 'falhou'):
        reason = {'falhou': MotivoPedido.ERRO_INTERNO, 'recusado': MotivoPedido.INJECAO_DETECTADA}.get(state)
        repo.finish(rid, job_id=jid, state=EstadoPedido(state), reason=reason, document_version_id=version)
    return rid, jid


def version_graph(c, owner, *, source_hash=None):
    """Protocolos reais; reuse de construtores congelados só de dados de teste."""
    from training_contracts.ingestao import ReconciliationJob
    from training_llm import document_input
    old = runpy.run_path(str(ROOT / 'packages/lineage/tests/test_ressalvas_persistencia.py'))
    repo = LineageRepository(c)
    source_hash = source_hash or sha256(uuid4().bytes).hexdigest()
    attempt = str(uuid4())
    acquired, reservation = repo.reserve(str(owner), source_hash, attempt)
    assert acquired == 'acquired'
    records = list(old['bundle'](reservation.document_version_id, str(owner)))
    records[0] = records[0].model_copy(update={'sha256': source_hash})
    job = ReconciliationJob(job_id=str(uuid4()), owner_id=str(owner),
        document_version_id=reservation.document_version_id, embedding_key=old['KEY'],
        desired_revision=1, cursor=None, attempt=1, state='pending', error_code=None, created_at=NOW)
    repo.transition_reservation(reservation.reservation_id, 1, owner_id=str(owner), phase='parsing')
    repo.commit_parsed(reservation.reservation_id, 1, owner_id=str(owner), document=records[0],
        canonical=records[1], spans=records[2], chunks=[records[3]], provenance=[records[4]],
        embedding_inputs=[records[5]], job=job, format_input=document_input)
    decision = repo.append_assessment(old['events'](records, attempt=attempt), 0,
                                      evaluated_input=old['formatted'](records))
    repo.transition_reservation(reservation.reservation_id, 1, owner_id=str(owner), phase='indexing')
    repo.record_index_ack(str(owner), records[3].chunk_id, old['KEY'], reservation_id=reservation.reservation_id,
                          generation=1, decision_revision=decision.revision)
    repo.checkpoint_job(job.model_copy(update={'state': 'complete'}), expected_attempt=1,
        expected_cursor=None, reservation_id=reservation.reservation_id, generation=1)
    repo.publish_ready(reservation.reservation_id, 1, owner_id=str(owner), embedding_key=old['KEY'])
    return SimpleNamespace(version=records[0].document_version_id, chunk=records[3].chunk_id,
                           records=records, reservation=reservation.reservation_id, source_hash=source_hash)


def chat_graph(c, owner, graph, *, candidate_only=False):
    """Turno/candidato por SQL real; citação usa o repositório real quando presente."""
    from training_contracts.chat import ChatResponse
    from training_contracts.linhagem import (
        ChatTurnRecord, RetrievalRunRecord, ItemRecord, CitationRecord, VerdictRecord, SearchPlanRecord,
    )
    from training_contracts.ingestao import CitationSpanSelection
    from training_lineage.chat import ChatLineageRepository
    turn_id, item_id, cite_id = (str(uuid4()) for _ in range(3))
    turn = ChatTurnRecord(chat_turn_id=turn_id, session_id=turn_id, user_id=str(owner),
        prompt='material sintetico', status='ok', intencao='gerar_flashcards', modo='consulta',
        input_verdict={'malicioso': False, 'motivo': 'fixture'}, trace_id=turn_id, created_at=NOW)
    run = RetrievalRunRecord(retrieval_run_id=turn_id, chat_turn_id=turn_id, modo='consulta',
                            candidates=[dict(chunk_id=graph.chunk, selected=True)])
    raw = dict(tipo='flashcard', front='Qual?', back='Eco', bloom_level='lembrar',
               citations=[dict(chunk_ref='C1', evidence='Eco')])
    items = [] if candidate_only else [ItemRecord(item_id=item_id, chat_turn_id=turn_id,
        raw_content=raw, content=raw, status='entregue')]
    citations = [] if candidate_only else [CitationRecord(citation_id=cite_id, item_id=item_id,
        chunk_ref='C1', chunk_id=graph.chunk, evidence='Eco')]
    response = ChatResponse(status='ok', chat_turn_id=turn_id, trace_id=turn_id,
        itens=[] if candidate_only else [dict(item_id=item_id, conteudo=raw)],
        fontes=[] if candidate_only else [dict(chunk_ref='C1', chunk_id=graph.chunk,
            document_id=graph.records[0].document_id, document_version_id=graph.version,
            page=3, section_path=['A', 'Detalhes'])])
    provenance = {} if candidate_only else {cite_id: CitationSpanSelection(chunk_id=graph.chunk,
        canonical_id=graph.records[1].canonical_id, start=6, end=9, evidence='Eco')}
    plan = SearchPlanRecord(search_plan_id=turn_id, chat_turn_id=turn_id,
                            objetivos=['Eco'], bloom_level='lembrar', consultas=['Eco'])
    verdicts = [] if candidate_only else [
        VerdictRecord(verdict_id=str(uuid4()), item_id=item_id, origem='E9', aprovado=True, created_at=NOW),
        VerdictRecord(verdict_id=str(uuid4()), item_id=item_id, origem='E10', aprovado=True,
            fundamentado=True, conforme_rubrica=True, judge_model='fixture-model', created_at=NOW),
    ]
    ChatLineageRepository(c).save_turn(turn, plan, run, items, citations, verdicts, response, provenance,
        input_audit={'raw_length': len(turn.prompt), 'stored_length': len(turn.prompt),
                     'raw_sha256': sha256(turn.prompt.encode()).hexdigest()})
    for call_id, kind, status, failure, repairs in (
        (turn_id + '-initial', 'inicial', 'failed', 'invalid_output', None),
        (turn_id + '-repair', 'reparo', 'completed', None, turn_id + '-initial'),
    ):
        c.execute(text('INSERT INTO chat_generation_call VALUES (:id,:turn,:kind,:status,:failure,:repairs,\'{"chunks":[]}\'::jsonb)'),
                  dict(id=call_id, turn=turn_id, kind=kind, status=status, failure=failure, repairs=repairs))
    if not candidate_only:
        c.execute(text('INSERT INTO chat_generation_attempt VALUES (:item,2,:turn,:call,0,CAST(:raw AS jsonb))'),
                  {'item': item_id, 'turn': turn_id, 'call': turn_id + '-repair', 'raw': json.dumps(raw)})
    c.execute(text('INSERT INTO chat_continuation VALUES (:owner,:turn,:turn,\'{}\'::jsonb)'),
              {'owner': str(owner), 'turn': turn_id})
    c.execute(text('INSERT INTO chat_rate_event VALUES (:id,:owner,now())'), {'id': turn_id, 'owner': str(owner)})
    return turn_id


def put_point(box, owner, version):
    from qdrant_client import models
    point_id = str(uuid4())
    box.client.upsert(box.collection, points=[models.PointStruct(id=point_id, vector=[1., 0., 0.],
        payload={'owner_id': str(owner), 'document_version_id': str(version)})], wait=True)
    return point_id


def point_ids(box):
    records, offset = box.client.scroll(box.collection, limit=1000, with_payload=True)
    assert offset is None, 'fixture excedeu limite de inspeção'
    return {str(record.id) for record in records}


def index(box):
    from training_ingestion.erasure import QdrantErasure
    return QdrantErasure(box.client, box.collection)


def worker(runtime, box):
    from training_worker.app import create_worker_app
    from training_worker.config import WorkerSettings
    return create_worker_app(WorkerSettings(database_url=runtime.app.url, env_file='/nonexistent-t044'),
                             engine=runtime.app, erasure_index=index(box))


async def drain(app):
    async with app.open_async():
        await app.run_worker_async(wait=False, queues=['erasure'], concurrency=1,
            install_signal_handlers=False, listen_notify=False, delete_jobs='never')
