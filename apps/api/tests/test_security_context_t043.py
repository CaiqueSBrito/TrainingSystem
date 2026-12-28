"""DEP-AUD-001 / F2/F5: consumidores propostos para G3, não executados.

API e Postgres reais nas fixtures existentes; harness ASGI apenas para consumir
SecurityEvents em respostas controladas, sem implementar rotas de exclusão T-044.
"""
import hashlib
import hmac
import json
import logging
import re
from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import FastAPI, HTTPException, Request
from sqlalchemy import text
from starlette.testclient import TestClient

from api_auth_support import ORIGIN_A, PASSWORD

FIELDS = {'timestamp', 'event', 'action', 'result', 'status', 'user_key', 'origin_key'}


def mac(secret, value):
    return hmac.new(secret.encode(), value.encode(), hashlib.sha256).hexdigest()


def rows(caplog):
    result = [json.loads(r.getMessage()) for r in caplog.records
              if r.name == 'training_api.security']
    for row in result:
        assert set(row) == FIELDS
        assert datetime.fromisoformat(row['timestamp']).utcoffset() == timedelta(0)
        assert row['result'] == ('success' if 200 <= row['status'] < 300 else 'failure')
        for field in ('user_key', 'origin_key'):
            assert row[field] is None or re.fullmatch(r'[0-9a-f]{64}', row[field])
    return result


def one(caplog, action, event, status):
    [row] = rows(caplog)
    assert (row['action'], row['event'], row['status']) == (action, event, status)
    return row


def no_raw(caplog, *secrets):
    records = [r for r in caplog.records if r.name == 'training_api.security']
    dump = '\n'.join(r.getMessage() for r in records)
    for secret in secrets:
        assert secret not in dump
    assert all(r.exc_info is None for r in records)


@pytest.mark.parametrize('scenario,action,event,status,authenticated', [
    ('login_ok', 'login', 'login', 200, True),
    ('login_bad', 'login', 'login', 400, True),
    ('origin_login', 'login', 'origin_rejected', 403, False),
    ('origin_register', 'register', 'origin_rejected', 403, False),
    ('csrf_logout', 'logout', 'csrf_rejected', 403, True),
    ('csrf_read_origin', 'csrf_read', 'origin_rejected', 403, False),
    ('anonymous', 'user_read', 'unauthorized', 401, False),
    ('not_found', 'document_read', 'resource_not_found', 404, True),
    ('logout', 'logout', 'logout', 204, True),
    ('logout_all', 'logout_all', 'logout_all', 204, True),
    ('password_change', 'password_change', 'password_change', 204, True),
])
def test_DEP_AUD_001_F2_http_action_survives_reason(api, alice, app, database,
        caplog, scenario, action, event, status, authenticated):
    session = api.login(alice['email'])
    missing = str(uuid4())
    caplog.set_level(logging.INFO, logger='training_api.security')
    caplog.clear()
    if scenario == 'login_ok':
        response = api.login_response(alice['email'])
    elif scenario == 'login_bad':
        response = api.login_response(alice['email'], 'wrong-private-password')
    elif scenario == 'origin_login':
        response = api.request('POST', '/auth/login',
            headers={'Origin': 'https://private-origin.example'},
            data={'username': alice['email'], 'password': PASSWORD})
    elif scenario == 'origin_register':
        response = api.request('POST', '/auth/register',
            headers={'Origin': 'https://private-origin.example'},
            json={'email': 'new-person@example.com', 'password': PASSWORD})
    elif scenario == 'csrf_logout':
        response = api.request('POST', '/auth/logout', session=session)
    elif scenario == 'csrf_read_origin':
        response = api.request('GET', '/auth/csrf', session=session,
                               headers={'Origin': 'https://private-origin.example'})
    elif scenario == 'anonymous':
        response = api.me()
    elif scenario == 'not_found':
        response = api.request('GET', '/documents/' + missing, session=session)
    elif scenario == 'password_change':
        response = api.request('POST', '/auth/change-password', session=session, csrf=session.csrf,
                               json={'current_password': PASSWORD, 'new_password': 'new-secret-8462!'})
    else:
        path = '/auth/logout-all' if scenario == 'logout_all' else '/auth/logout'
        response = api.request('POST', path, session=session, csrf=session.csrf)
    assert response.status_code == status
    row = one(caplog, action, event, status)
    assert row['origin_key'] == mac(app.state.settings.attempt_key_secret, ORIGIN_A[0] + '/32')
    if authenticated:
        with database.connect() as c:
            normalized = c.scalar(text('SELECT lower(email) FROM app_user WHERE id=:id'),
                                  {'id': alice['id']})
        assert row['user_key'] == mac(app.state.settings.attempt_key_secret, normalized)
    else:
        assert row['user_key'] is None
    no_raw(caplog, alice['email'], PASSWORD, session.token, session.csrf, missing,
           'private-origin.example', 'new-person@example.com', 'wrong-private-password',
           'new-secret-8462!', ORIGIN_A[0])


@pytest.mark.parametrize('password,status', [(PASSWORD, 201), ('short-raw', 400)])
def test_DEP_AUD_001_F2_registration_is_audited(api, app, caplog, password, status):
    caplog.clear()
    response = api.register('new-person@example.com', password)
    assert response.status_code == status
    row = one(caplog, 'register', 'register', status)
    assert row['origin_key'] == mac(app.state.settings.attempt_key_secret, ORIGIN_A[0] + '/32')
    no_raw(caplog, 'new-person@example.com', password, ORIGIN_A[0])


@pytest.mark.parametrize('action', ['login', 'register'])
def test_DEP_AUD_001_F2_rate_limit_retains_action(api, alice, caplog, action):
    caplog.clear()
    for index in range(4):
        if action == 'login':
            response = api.login_response(alice['email'], 'wrong-private-password')
        else:
            response = api.register(f'new-person-{index}@example.com')
    assert response.status_code == 429
    events = rows(caplog)
    assert len(events) == 4
    assert [(r['action'], r['event']) for r in events] == [(action, action)] * 3 + [(action, 'rate_limit')]
    assert all(r['origin_key'] == events[0]['origin_key'] for r in events)
    no_raw(caplog, alice['email'], PASSWORD, 'wrong-private-password', ORIGIN_A[0])


def test_DEP_AUD_001_F2_required_anonymous_events_are_not_sampled(api, caplog):
    caplog.clear()
    for _ in range(12):
        assert api.me().status_code == 401
    events = rows(caplog)
    assert len(events) == 12
    assert all((r['action'], r['event'], r['status'], r['user_key']) ==
               ('user_read', 'unauthorized', 401, None) for r in events)
    assert all(r['origin_key'] is not None for r in events)


@pytest.mark.parametrize('email', ['CaseSensitive@example.com', 'Vİctim@example.com'])
def test_DEP_AUD_001_F5_postgres_identity_across_login_and_session(api, app, database, caplog, email):
    registered = api.register(email)
    assert registered.status_code == 201
    with database.connect() as c:
        stored, normalized = c.execute(text('SELECT email, lower(email) FROM app_user WHERE id=:id'),
                                       {'id': registered.json()['id']}).one()
    expected = mac(app.state.settings.attempt_key_secret, normalized)
    caplog.clear()
    assert api.login_response(stored, 'wrong-private-password').status_code == 400
    session = api.login(stored)
    assert api.request('POST', '/auth/logout', session=session).status_code == 403
    assert api.request('POST', '/auth/logout-all', session=session, csrf=session.csrf).status_code == 204
    assert api.request('POST', '/auth/logout', session=session, csrf=session.csrf).status_code == 204
    events = rows(caplog)
    assert [(r['action'], r['event']) for r in events] == [
        ('login', 'login'), ('login', 'login'), ('logout', 'csrf_rejected'),
        ('logout_all', 'logout_all'), ('logout', 'logout')]
    assert all(r['user_key'] == expected for r in events)
    with database.connect() as c:
        reservations = c.execute(text("SELECT key FROM auth_attempt WHERE scope='account' AND kind='login_failure'")).scalars().all()
    assert reservations == [expected]  # Uma falha real; sucesso não apaga a reserva anterior.
    no_raw(caplog, stored, email, PASSWORD, 'wrong-private-password', session.token, session.csrf)


@pytest.mark.parametrize('client', [('203.0.113.7', 4000), None, ('invalid-private-host', 4000)])
@pytest.mark.parametrize('path,action', [('/users/me', 'account_delete'),
                                        ('/documents/{pedido_id}', 'document_delete')])
def test_DEP_AUD_001_F2_asgi_closed_schema_origin_and_untrusted_reason(caplog, client, path, action):
    from training_api.security import SecurityEvents
    app = FastAPI()
    secret = 'test-only-private-secret-' * 2
    app.state.settings = SimpleNamespace(attempt_key_secret=secret)
    app.add_middleware(SecurityEvents)

    @app.delete(path)
    async def refuse(request: Request):
        request.state.security_user_key = 'a' * 64  # Identidade confiável do harness.
        request.state.security_refusal = 'private-reason\nforged-event'
        request.state.security_action = 'private-action'
        raise HTTPException(403, 'private-detail')

    caplog.clear()
    with TestClient(app, client=client) as http:
        response = http.delete(path.replace('{pedido_id}', 'private-target') + '?q=private-query',
            headers={'Cookie': 'private-cookie', 'Authorization': 'Bearer private-token',
                     'X-CSRF-Token': 'private-csrf', 'X-File-Name': 'private-file',
                     'Origin': 'https://private-origin.example', 'X-Forwarded-For': '198.51.100.99'})
    assert response.status_code == 403
    row = one(caplog, action, 'forbidden', 403)
    assert row['user_key'] == 'a' * 64
    assert row['origin_key'] == (mac(secret, '203.0.113.7/32') if client and client[0] == '203.0.113.7' else None)
    no_raw(caplog, 'private-', '198.51.100.99', '203.0.113.7', secret)


def test_DEP_AUD_001_F2_unknown_action_is_constant_and_body_is_not_read(caplog):
    from training_api.security import SecurityEvents
    app = FastAPI()
    app.state.settings = SimpleNamespace(attempt_key_secret='test-only-secret-' * 3)
    app.add_middleware(SecurityEvents)

    @app.post('/unmapped/{target}')
    async def refuse():
        raise HTTPException(401, 'private-detail')

    # Prova a fronteira ASGI: nenhuma rota/dependência precisa do corpo, portanto
    # ler receive para completar contexto de auditoria é erro observável.
    async def unreadable_body():
        raise AssertionError('O logger tentou ler o corpo')

    messages = []

    async def send(message):
        messages.append(message)

    import asyncio
    caplog.clear()
    asyncio.run(app({'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1',
        'method': 'POST', 'scheme': 'https', 'path': '/unmapped/private-target',
        'raw_path': b'/unmapped/private-target', 'query_string': b'q=private-query',
        'root_path': '', 'headers': [], 'client': ('203.0.113.7', 4000),
        'server': ('testserver', 443)}, unreadable_body, send))
    assert [m['status'] for m in messages if m['type'] == 'http.response.start'] == [401]
    row = one(caplog, 'unknown', 'unauthorized', 401)
    assert row['user_key'] is None
    no_raw(caplog, 'private-target', 'private-query', 'private-detail', '203.0.113.7')
