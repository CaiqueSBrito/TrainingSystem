"""T-044/G3: fila durável real, recuperação e Qdrant real; não executado."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from importlib import import_module
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4

import httpx
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

s = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().parents[3] /
    'packages/lineage/tests/erasure_support_t044.py')))
erasure_database_t044 = s.erasure_database_t044
erasure_qdrant_t044 = s.erasure_qdrant_t044


def job_row(r, job_id):
    return next(row for row in s.rows(r.migrator, 'procrastinate_jobs') if row['id'] == job_id)


def cleanup_job(r, *, owner=None, version=None, kind=None):
    owner = owner or s.user(r.migrator)
    with r.app.begin() as c:
        # Recibo de conta real: a obrigação continua após desaparecimento do titular.
        receipt = s.erase(c, owner)
        value = s.payload(receipt, None if kind == 'none' else owner, version, kind=kind)
        job = s.enqueue(c, value)
    return job, value


def due_now(r, job_id):
    with r.migrator.begin() as c:
        c.execute(text('UPDATE procrastinate_jobs SET scheduled_at=clock_timestamp() WHERE id=:id'), {'id': job_id})


def test_DEP_LGPD_001_FIL05_account_gone_worker_finishes_without_session(erasure_database_t044, erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner, other, version = s.user(r.migrator), s.user(r.migrator), str(uuid4())
    target, keep = s.put_point(q, owner, version), s.put_point(q, other, version)
    job, value = cleanup_job(r, owner=owner)
    assert not any(str(row['id']) == owner for row in s.rows(r.migrator, 'app_user'))
    asyncio.run(s.drain(s.worker(r, q)))
    assert job_row(r, job)['status'] == 'succeeded'
    assert s.point_ids(q) == {keep}
    assert target not in s.point_ids(q)
    module = import_module('training_worker.erasure')
    assert module.purge_completed_erasure_jobs(r.app) >= 1
    assert not any(row['id'] == job for row in s.rows(r.migrator, 'procrastinate_jobs'))
    assert not any(row['job_id'] == job for row in s.rows(r.migrator, 'procrastinate_events'))
    assert s.rows(r.migrator, 'erasure_receipt')


def test_DEP_LGPD_001_R2_05_none_does_not_access_qdrant(erasure_database_t044, erasure_qdrant_t044, monkeypatch):
    r, q = erasure_database_t044, erasure_qdrant_t044
    keep = s.put_point(q, 'owner-keep', 'version-keep')
    job, value = cleanup_job(r, kind='none')
    assert set(value) == {'schema_version', 'receipt_id', 'cleanup_kind'}
    def forbidden(*args, **kwargs):
        raise AssertionError('none nao deve chamar Qdrant')
    monkeypatch.setattr(q.client, 'delete', forbidden)
    asyncio.run(s.drain(s.worker(r, q)))
    assert job_row(r, job)['status'] == 'succeeded'
    assert s.point_ids(q) == {keep}


@pytest.mark.parametrize('response_lost', [False, True])
def test_DEP_LGPD_001_FIL06_FIL07_post_commit_network_failure_is_durable(erasure_database_t044,
        erasure_qdrant_t044, monkeypatch, capsys, response_lost):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner, other = s.user(r.migrator), s.user(r.migrator)
    version = str(uuid4())
    target, keep = s.put_point(q, owner, version), s.put_point(q, other, version)
    job, value = cleanup_job(r, owner=owner, version=version)
    real_delete = q.client.delete
    observed = []
    def fail(*args, **kwargs):
        observed.append(kwargs.get('wait'))
        if response_lost:
            real_delete(*args, **kwargs)  # A remoção real foi aplicada antes da perda de resposta.
        raise httpx.ReadTimeout('external-sensitive-message')
    monkeypatch.setattr(q.client, 'delete', fail)
    capsys.readouterr()
    before = datetime.now(timezone.utc)
    asyncio.run(s.drain(s.worker(r, q)))
    row = job_row(r, job)
    assert row['status'] == 'todo'
    assert row['args'] == value
    assert row['attempts'] == 1
    assert 25 <= (row['scheduled_at'] - before).total_seconds() <= 40
    assert observed and all(item is True for item in observed)
    assert keep in s.point_ids(q)
    if response_lost:
        assert target not in s.point_ids(q)
    monkeypatch.setattr(q.client, 'delete', real_delete)
    due_now(r, job)
    asyncio.run(s.drain(s.worker(r, q)))  # Outra instância de worker, sem sessão HTTP.
    assert job_row(r, job)['status'] == 'succeeded'
    assert s.point_ids(q) == {keep}
    captured = capsys.readouterr()
    output = captured.out + captured.err
    for secret in (owner, other, version, 'external-sensitive-message'):
        assert secret not in output


def test_DEP_LGPD_001_FIL10_retry_budget_preserves_failed_for_admin(erasure_database_t044,
        erasure_qdrant_t044, monkeypatch):
    r, q = erasure_database_t044, erasure_qdrant_t044
    job, value = cleanup_job(r)
    def down(*args, **kwargs):
        raise httpx.ConnectError('external-sensitive-message')
    monkeypatch.setattr(q.client, 'delete', down)
    delays = (30, 60, 120, 240)
    for attempt in range(5):
        before = datetime.now(timezone.utc)
        asyncio.run(s.drain(s.worker(r, q)))
        row = job_row(r, job)
        assert row['args'] == value
        if attempt < 4:
            assert row['status'] == 'todo'
            delay = (row['scheduled_at'] - before).total_seconds()
            assert delays[attempt] - 5 <= delay <= delays[attempt] + 10
            due_now(r, job)
        else:
            assert row['status'] == 'failed'
    module = import_module('training_worker.erasure')
    module.purge_completed_erasure_jobs(r.app)
    assert job_row(r, job)['status'] == 'failed'
    assert job_row(r, job)['args'] == value


def test_DEP_LGPD_001_R2_01_late_version_cleanup_preserves_reupload(erasure_database_t044,
        erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner = s.user(r.migrator)
    with r.app.begin() as c:
        old = s.version_graph(c, owner)
        rid, _ = s.request(c, owner, state='pronto', version=old.version)
    old_point = s.put_point(q, owner, old.version)
    with r.app.begin() as c:
        receipt = s.erase(c, owner, rid)
        job = s.enqueue(c, s.payload(receipt, owner, old.version))
    with r.app.begin() as c:
        fresh = s.version_graph(c, owner, source_hash=old.source_hash)
    assert fresh.version != old.version
    fresh_point = s.put_point(q, owner, fresh.version)
    other_point = s.put_point(q, s.user(r.migrator), old.version)
    asyncio.run(s.drain(s.worker(r, q)))
    assert job_row(r, job)['status'] == 'succeeded'
    assert s.point_ids(q) == {fresh_point, other_point}
    assert old_point not in s.point_ids(q)


def test_DEP_LGPD_001_FIL09_purge_only_successful_cleanup(erasure_database_t044, erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    job, value = cleanup_job(r, kind='none')
    with r.migrator.begin() as c:
        keep = [c.scalar(text("INSERT INTO procrastinate_jobs(queue_name,task_name,args,status) "
            "VALUES ('erasure',:task,CAST(:args AS jsonb),:status) RETURNING id"),
            dict(task=task, args=json.dumps(s.payload(uuid4(), kind='none')), status=status))
            for task, status in ((s.TASK, 'failed'), (s.TASK, 'todo'),
                                 ('training.documentos.ingerir_pedido', 'succeeded'))]
    asyncio.run(s.drain(s.worker(r, q)))
    module = import_module('training_worker.erasure')
    module.purge_completed_erasure_jobs(r.app)
    remaining = s.rows(r.migrator, 'procrastinate_jobs')
    assert not any(row['id'] == job for row in remaining)
    # O segundo cleanup todo também pode concluir ao drenar; failed e ingestão não podem ser purgados.
    assert {keep[0], keep[2]} <= {row['id'] for row in remaining}


def failed_job(r):
    job, value = cleanup_job(r, kind='none')
    with r.migrator.begin() as c:
        c.execute(text("UPDATE procrastinate_jobs SET status='failed',attempts=5 WHERE id=:id"), {'id': job})
    return job, value


def test_DEP_LGPD_001_R2_10_admin_replaces_failed_atomically(erasure_database_t044):
    r = erasure_database_t044
    job, value = failed_job(r)
    module = import_module('training_lineage.erasure')
    with r.app.begin() as c:
        new_job = module.requeue_failed_cleanup(c, job_id=job, receipt_id=value['receipt_id'])
        assert job_row(r, job)['status'] == 'failed'
        assert not any(row['id'] == new_job for row in s.rows(r.migrator, 'procrastinate_jobs'))
    rows = s.rows(r.migrator, 'procrastinate_jobs')
    assert not any(row['id'] == job for row in rows)
    new = next(row for row in rows if row['id'] == new_job)
    assert new['args'] == value and new['status'] == 'todo' and new['attempts'] == 0
    assert new['queueing_lock'] == 'erasure:' + value['receipt_id']


def test_DEP_LGPD_001_R2_11_admin_rollback_keeps_original(erasure_database_t044):
    r = erasure_database_t044
    job, value = failed_job(r)
    module = import_module('training_lineage.erasure')
    with r.app.connect() as c:
        new_job = module.requeue_failed_cleanup(c, job_id=job, receipt_id=value['receipt_id'])
        c.rollback()
    assert job_row(r, job)['args'] == value
    assert not any(row['id'] == new_job for row in s.rows(r.migrator, 'procrastinate_jobs'))


@pytest.mark.parametrize('status', ['todo', 'doing', 'succeeded'])
def test_DEP_LGPD_001_R2_12_admin_refuses_nonfailed(erasure_database_t044, status):
    r = erasure_database_t044
    job, value = failed_job(r)
    with r.migrator.begin() as c:
        c.execute(text('UPDATE procrastinate_jobs SET status=:status WHERE id=:id'), {'status': status, 'id': job})
    before = s.rows(r.migrator, 'procrastinate_jobs')
    with pytest.raises(ValueError), r.app.begin() as c:
        import_module('training_lineage.erasure').requeue_failed_cleanup(c, job_id=job, receipt_id=value['receipt_id'])
    assert s.rows(r.migrator, 'procrastinate_jobs') == before


def test_DEP_LGPD_001_R2_11_admin_concurrency_has_one_atomic_winner(erasure_database_t044):
    r = erasure_database_t044
    job, value = failed_job(r)
    module = import_module('training_lineage.erasure')
    def resume():
        try:
            with r.app.begin() as c:
                return module.requeue_failed_cleanup(c, job_id=job, receipt_id=value['receipt_id'])
        except ValueError:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: resume(), range(2)))
    assert len([result for result in results if result is not None]) == 1
    rows = [row for row in s.rows(r.migrator, 'procrastinate_jobs') if row['args'] == value]
    assert len(rows) == 1 and rows[0]['status'] == 'todo'
    assert rows[0]['id'] != job


@pytest.mark.parametrize('fault', ['task', 'receipt', 'payload'])
def test_DEP_LGPD_001_R2_12_admin_refuses_altered_identity(erasure_database_t044, fault):
    r = erasure_database_t044
    job, value = failed_job(r)
    with r.migrator.begin() as c:
        if fault == 'task':
            c.execute(text("UPDATE procrastinate_jobs SET task_name='other.task' WHERE id=:id"), {'id': job})
        elif fault == 'payload':
            c.execute(text("UPDATE procrastinate_jobs SET args='{}'::jsonb WHERE id=:id"), {'id': job})
    before = s.rows(r.migrator, 'procrastinate_jobs')
    with pytest.raises(ValueError), r.app.begin() as c:
        import_module('training_lineage.erasure').requeue_failed_cleanup(c, job_id=job,
            receipt_id=str(uuid4()) if fault == 'receipt' else value['receipt_id'])
    assert s.rows(r.migrator, 'procrastinate_jobs') == before


def test_DEP_LGPD_001_R2_11_admin_queueing_conflict_keeps_failed(erasure_database_t044):
    from procrastinate.exceptions import AlreadyEnqueued
    from sqlalchemy.exc import IntegrityError
    r = erasure_database_t044
    job, value = failed_job(r)
    with r.app.begin() as c:
        existing = s.enqueue(c, value)
    before = s.rows(r.migrator, 'procrastinate_jobs')
    with pytest.raises((ValueError, AlreadyEnqueued, IntegrityError)), r.app.begin() as c:
        import_module('training_lineage.erasure').requeue_failed_cleanup(c, job_id=job,
                                                                       receipt_id=value['receipt_id'])
    assert s.rows(r.migrator, 'procrastinate_jobs') == before
    assert {row['id'] for row in before} >= {job, existing}


def test_DEP_LGPD_001_R2_04_old_ingestion_job_after_erasure_cannot_resurrect(erasure_database_t044,
        erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner = s.user(r.migrator)
    with r.app.begin() as c:
        rid, old_job = s.request(c, owner)
    with r.app.begin() as c:
        receipt = s.erase(c, owner, rid)
        s.enqueue(c, s.payload(receipt, kind='none'))
    # Simula entrega antiga ainda presente: a tarefa real deve terminar sem efeito.
    app = s.worker(r, q)
    async def drain_old():
        async with app.open_async():
            await app.run_worker_async(wait=False, queues=['documentos'], concurrency=1,
                install_signal_handlers=False, listen_notify=False, delete_jobs='never')
    asyncio.run(drain_old())
    assert job_row(r, old_job)['status'] == 'succeeded'
    for table in ('document_request', 'document_request_content', 'document_version', 'chunk'):
        assert not s.rows(r.migrator, table)
    assert not s.point_ids(q)


@pytest.mark.parametrize('invalid', [
    {'cleanup_kind': 'version'},
    {'cleanup_kind': 'owner'},
    {'cleanup_kind': 'none', 'owner_id': 'forbidden'},
    {'cleanup_kind': 'unexpected'},
    {'cleanup_kind': 'owner', 'owner_id': 'owner', 'document_version_id': 'forbidden'},
])
def test_DEP_LGPD_001_R2_06_invalid_envelope_never_enters_queue(erasure_database_t044, invalid):
    r = erasure_database_t044
    before = s.rows(r.migrator, 'procrastinate_jobs')
    value = {'schema_version': 1, 'receipt_id': str(uuid4()), **invalid}
    with pytest.raises(ValueError), r.app.begin() as c:
        s.enqueue(c, value)
    assert s.rows(r.migrator, 'procrastinate_jobs') == before


def test_DEP_LGPD_001_R2_06_worker_revalidates_corrupt_persisted_payload(erasure_database_t044,
        erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    keep = s.put_point(q, 'owner', 'version')
    with r.migrator.begin() as c:
        jid = c.scalar(text("INSERT INTO procrastinate_jobs(queue_name,task_name,args) "
            "VALUES ('erasure',:task,CAST(:args AS jsonb)) RETURNING id"),
            dict(task=s.TASK, args=json.dumps({'schema_version': 1, 'receipt_id': str(uuid4()),
                                              'cleanup_kind': 'version', 'owner_id': 'owner'})))
    asyncio.run(s.drain(s.worker(r, q)))
    assert job_row(r, jid)['status'] == 'failed'
    assert s.point_ids(q) == {keep}


def run_crash_worker(r, q):
    env = os.environ.copy()
    env.update(T044_DATABASE_URL=r.app.url.render_as_string(hide_password=False),
               T044_QDRANT_URL=q.url, T044_COLLECTION=q.collection)
    # Só variáveis de ambiente do processo filho: nenhum segredo nos argumentos/saída.
    return subprocess.run([sys.executable, str(Path(__file__).resolve()), '--crash-after-delete'],
                          env=env, capture_output=True, timeout=45)


def test_DEP_LGPD_001_FIL08_crash_after_qdrant_before_ack_is_recovered(erasure_database_t044,
        erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner = s.user(r.migrator)
    target = s.put_point(q, owner, str(uuid4()))
    job, value = cleanup_job(r, owner=owner)
    result = run_crash_worker(r, q)
    assert result.returncode == 73
    assert owner.encode() not in result.stdout + result.stderr
    assert target not in s.point_ids(q)
    assert job_row(r, job)['status'] == 'doing'
    with r.migrator.begin() as c:
        # Avança só a condição de heartbeat no banco descartável, sem esperar 120 segundos.
        c.execute(text("UPDATE procrastinate_workers SET last_heartbeat=now()-interval '1 day'"))
    app = s.worker(r, q)
    async def resume():
        async with app.open_async():
            await import_module('training_worker.erasure').recover_erasure_jobs(app)
            await app.run_worker_async(wait=False, queues=['erasure'], concurrency=1,
                install_signal_handlers=False, listen_notify=False, delete_jobs='never')
    asyncio.run(resume())
    assert job_row(r, job)['status'] == 'succeeded'
    assert not s.point_ids(q)


if __name__ == '__main__':
    # Runner de teste: crash determinístico na fronteira externa após delete real.
    from qdrant_client import QdrantClient
    engine = create_engine(make_url(os.environ['T044_DATABASE_URL']), hide_parameters=True)
    client = QdrantClient(url=os.environ['T044_QDRANT_URL'], cloud_inference=True)
    box = SimpleNamespace(client=client, collection=os.environ['T044_COLLECTION'])
    original = client.delete
    def exit_after_delete(*args, **kwargs):
        original(*args, **kwargs)
        os._exit(73)
    client.delete = exit_after_delete
    asyncio.run(s.drain(s.worker(SimpleNamespace(app=engine), box)))
