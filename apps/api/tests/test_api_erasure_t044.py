"""DEP-LGPD-001 R2: rotas reais, banco com role de execução e Qdrant isolado.

Arquivo novo para G3; nenhum caso é ignorado se a implementação estiver ausente.
"""
import asyncio
import json
from pathlib import Path
import runpy
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from api_auth_support import PASSWORD, SESSION_COOKIE

s = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().parents[3] /
    'packages/lineage/tests/erasure_support_t044.py')))
erasure_database_t044 = s.erasure_database_t044
erasure_qdrant_t044 = s.erasure_qdrant_t044


@pytest.fixture
def database(erasure_database_t044):
    return erasure_database_t044.app


@pytest.fixture
def app(database, erasure_qdrant_t044):
    from training_api.config import ApiSettings
    from training_api.app import create_app
    instance = create_app(ApiSettings(database_url=database.url, attempt_key_secret=s.SECRET,
        csrf_secret='t044-csrf-' + 'c'*64, login_max_failures_per_account=10,
        login_max_failures_per_origin=30, register_max_per_origin=10))
    instance.state.erasure_index = s.index(erasure_qdrant_t044)
    def forbidden_chat(**kwargs):
        raise AssertionError('Teste de exclusao nao pode chamar chat ou modelo externo')
    instance.state.chat_pipeline_factory = forbidden_chat
    return instance


def remove(api, session, path, *, password=PASSWORD, csrf=True, **kwargs):
    return api.request('DELETE', path, session=session,
        csrf=session.csrf if csrf is True else csrf,
        json={'current_password': password}, **kwargs)


def accepted(response):
    assert response.status_code == 202, response.text
    assert set(response.json()) == {'receipt_id', 'status'}
    assert response.json()['status'] == 'cleanup_pending'
    assert 'no-store' in response.headers['cache-control']
    return str(UUID(response.json()['receipt_id']))


@pytest.mark.parametrize('state', ['pendente', 'recusado', 'falhou'])
def test_DEP_LGPD_001_R2_05_no_version_202_no_broad_qdrant_delete(api, alice,
        erasure_database_t044, erasure_qdrant_t044, state):
    r, q = erasure_database_t044, erasure_qdrant_t044
    session = api.login(alice['email'])
    owner = str(alice['id'])
    point = s.put_point(q, owner, str(uuid4()))
    with r.migrator.begin() as c:
        rid, old_job = s.request(c, owner, state=state)
    receipt = accepted(remove(api, session, f'/documents/{rid}'))
    assert s.point_ids(q) == {point}
    assert not s.rows(r.migrator, 'document_request')
    assert not s.rows(r.migrator, 'document_request_content')
    jobs = s.rows(r.migrator, 'procrastinate_jobs')
    cleanup = [row for row in jobs if row['task_name'] == s.TASK]
    assert len(cleanup) == 1
    assert cleanup[0]['args'] == s.payload(receipt, kind='none')
    assert not any(row['id'] == old_job for row in jobs)
    assert cleanup[0]['status'] == 'todo'


def test_DEP_LGPD_001_API01_version_cascade_and_minimal_job(api, alice, bob,
        erasure_database_t044, erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    owner, other = str(alice['id']), str(bob['id'])
    session = api.login(alice['email'])
    with r.migrator.begin() as c:
        graph = s.version_graph(c, owner)
        rid, _ = s.request(c, owner, state='pronto', version=graph.version)
        duplicate, _ = s.request(c, owner, state='pronto', version=graph.version)
        turn = s.chat_graph(c, owner, graph)
        independent = s.version_graph(c, owner)
        s.request(c, owner, state='pronto', version=independent.version)
    target = s.put_point(q, owner, graph.version)
    keep_a = s.put_point(q, owner, independent.version)
    keep_b = s.put_point(q, other, graph.version)
    receipt = accepted(remove(api, session, f'/documents/{rid}'))
    assert s.point_ids(q) == {keep_a, keep_b}
    assert target not in s.point_ids(q)
    assert not any(row['request_id'] in (rid, duplicate) for row in s.rows(r.migrator, 'document_request'))
    assert not any(row['chat_turn_id'] == turn for row in s.rows(r.migrator, 'chat_turn'))
    assert {row['document_version_id'] for row in s.rows(r.migrator, 'document_version')} == {independent.version}
    job = next(row for row in s.rows(r.migrator, 'procrastinate_jobs') if row['task_name'] == s.TASK)
    assert job['args'] == s.payload(receipt, owner, graph.version)
    assert job['lock'] == job['queueing_lock'] == 'erasure:' + receipt
    assert api.request('GET', f'/documents/{rid}', session=session).status_code == 404


def test_DEP_LGPD_001_API03_other_owner_404_preserves_all(api, alice, bob, erasure_database_t044):
    r = erasure_database_t044
    with r.migrator.begin() as c:
        rid, _ = s.request(c, str(alice['id']))
    before = s.snapshot(r.migrator)
    session = api.login(bob['email'])
    # Login adds a token; compare after authentication rather than discarding it.
    before = s.snapshot(r.migrator)
    responses = [remove(api, session, f'/documents/{target}') for target in (rid, uuid4())]
    assert [response.status_code for response in responses] == [404, 404]
    assert responses[0].json() == responses[1].json()
    after = s.snapshot(r.migrator)
    for table in s.TABLES:
        if table != 'auth_access_token':  # last_seen is updated by real auth.
            assert after[table] == before[table], table


@pytest.mark.parametrize('path', ['/users/me', '/documents/{id}'])
@pytest.mark.parametrize('failure', ['anonymous', 'csrf_missing', 'csrf_invalid', 'password', 'body', 'origin'])
def test_DEP_LGPD_001_API04_API06_security_refuses_before_effect(api, alice,
        erasure_database_t044, path, failure):
    r = erasure_database_t044
    with r.migrator.begin() as c:
        rid, _ = s.request(c, str(alice['id']))
    session = api.login(alice['email'])
    before = s.snapshot(r.migrator)
    path = path.replace('{id}', str(rid))
    if failure == 'anonymous':
        response = api.request('DELETE', path, json={'current_password': PASSWORD})
        expected = 401
    elif failure == 'body':
        response = api.request('DELETE', path, session=session, csrf=session.csrf, json={})
        expected = 422
    elif failure == 'password':
        response = remove(api, session, path, password='wrong-password-74499')
        expected = 400
    elif failure == 'origin':
        response = remove(api, session, path, headers={'Origin': 'https://attacker.invalid', 'Sec-Fetch-Site': 'cross-site'})
        expected = 403
    else:
        response = remove(api, session, path, csrf=None if failure == 'csrf_missing' else 'invalid')
        expected = 403
    assert response.status_code == expected, response.text
    after = s.snapshot(r.migrator)
    for table in s.TABLES:
        if table != 'auth_access_token':
            assert after[table] == before[table], table


@pytest.mark.parametrize('path', ['/users/me', '/documents/{id}'])
def test_DEP_LGPD_001_API08_409_processing(api, alice, erasure_database_t044, path):
    r = erasure_database_t044
    session = api.login(alice['email'])
    with r.migrator.begin() as c:
        rid, _ = s.request(c, str(alice['id']), state='processando')
    response = remove(api, session, path.replace('{id}', str(rid)))
    assert response.status_code == 409
    assert not s.rows(r.migrator, 'erasure_receipt')
    assert len(s.rows(r.migrator, 'document_request')) == 1


def test_DEP_LGPD_001_API07_R2_02_account_revocation_and_fresh_uuid(api, alice, bob,
        erasure_database_t044, erasure_qdrant_t044):
    r, q = erasure_database_t044, erasure_qdrant_t044
    first, second, b = api.login(alice['email']), api.login(alice['email']), api.login(bob['email'])
    owner, other = str(alice['id']), str(bob['id'])
    s.put_point(q, owner, str(uuid4()))  # Orphan vector also erased by owner.
    keep = s.put_point(q, other, str(uuid4()))
    with r.migrator.begin() as c:
        s.request(c, owner)
    response = remove(api, first, '/users/me')
    receipt = accepted(response)
    assert SESSION_COOKIE in response.headers['set-cookie']
    assert 'max-age=0' in response.headers['set-cookie'].lower()
    assert api.me(first).status_code == api.me(second).status_code == 401
    assert api.me(b).status_code == 200
    assert api.login_response(alice['email']).status_code == 400
    assert not any(str(row['id']) == owner for row in s.rows(r.migrator, 'app_user'))
    job = next(row for row in s.rows(r.migrator, 'procrastinate_jobs') if row['task_name'] == s.TASK)
    assert job['args'] == s.payload(receipt, owner)
    replacement = api.register(alice['email'])
    assert replacement.status_code == 201
    assert UUID(replacement.json()['id']) != UUID(owner)
    replacement_point = s.put_point(q, replacement.json()['id'], str(uuid4()))
    asyncio.run(s.drain(s.worker(r, q)))  # Cleanup antigo depois de novo cadastro do mesmo e-mail.
    assert s.point_ids(q) == {keep, replacement_point}


def test_DEP_LGPD_001_R2_09_202_audit_is_acceptance_not_completion(api, alice,
        erasure_database_t044, capsys):
    r = erasure_database_t044
    with r.migrator.begin() as c:
        rid, _ = s.request(c, str(alice['id']))
    session = api.login(alice['email'])
    capsys.readouterr()
    receipt = accepted(remove(api, session, f'/documents/{rid}'))
    output = capsys.readouterr()
    combined = output.out + output.err
    events = [json.loads(line) for line in combined.splitlines() if line.startswith('{')]
    accepted_events = [event for event in events if event.get('event') == 'erasure_accepted']
    assert len(accepted_events) == 1
    assert accepted_events[0]['receipt_id'] == receipt
    assert not any(event.get('event') in ('erasure_completed', 'erasure_cleanup_completed') for event in events)
    for secret in (PASSWORD, session.token, session.csrf, alice['email'], str(alice['id']), str(rid)):
        assert secret not in combined
