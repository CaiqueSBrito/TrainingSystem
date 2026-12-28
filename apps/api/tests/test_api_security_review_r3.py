"""T-043 R3: casos novos A2/A3/A4, antes das correções de produto."""
import hashlib
import io
import json
import logging
from importlib.resources import files

import pytest

from api_auth_support import PASSWORD


def test_A2_public_list_size_normalization_and_provenance():
    from training_api.auth import COMMON_PASSWORDS
    data = files('training_api').joinpath('data')
    raw = data.joinpath('common_passwords.txt').read_bytes()
    rows = raw.decode('utf-8').splitlines()
    assert len(rows) == len(set(rows)) == len(COMMON_PASSWORDS)
    assert len(rows) >= 3000
    assert all(len(p) >= 12 and p == p.casefold() for p in rows)
    metadata = json.loads(data.joinpath('common_passwords.provenance.json').read_text())
    assert metadata['output']['entries'] == len(rows)
    assert metadata['output']['sha256'] == hashlib.sha256(raw).hexdigest()
    assert len(metadata['version']) == 40
    assert metadata['license'] == 'MIT'
    assert len(metadata['sources']) == 2
    for source in metadata['sources']:
        assert metadata['version'] in source['url']
        assert source['url'].startswith('https://raw.githubusercontent.com/danielmiessler/SecLists/')
        assert len(source['sha256']) == 64
    assert 'Copyright (c) 2018 Daniel Miessler' in data.joinpath('SecLists.LICENSE').read_text()


@pytest.mark.parametrize('action', ['register', 'change'])
@pytest.mark.parametrize('password', ['123456789012', 'PASSWORD123456', 'qwertyuiop123'])
def test_A2_public_common_passwords_rejected_http(api, action, password):
    email = 'aurora@example.com'
    if action == 'register':
        response = api.register(email, password)
    else:
        assert api.register(email).status_code == 201
        session = api.login(email)
        response = api.request('POST', '/auth/change-password', session=session, csrf=session.csrf,
                               json={'current_password': PASSWORD, 'new_password': password})
        assert api.me(session).status_code == 200
    assert response.status_code == 400
    assert response.json()['detail']['code'] == 'REGISTER_INVALID_PASSWORD'


@pytest.mark.parametrize('action', ['register', 'change'])
@pytest.mark.parametrize('email,password', [
    ('aurora@example.com', 's9-AuRoRa-k7!p2'),
    ('ana.silva+estudos@example.com', 's9-SiLvA-k7!p2'),
    ('ana.silva+estudos@example.com', 's9-EsTuDoS-k7!p2'),
    ('maria-souza_ferreira@example.com', 's9-FeRrEiRa-k7!p2'),
    ('bo@example.com', 's9-Bo-k7!p2x8'),
])
def test_A3_local_email_and_parts_rejected_http(api, action, email, password):
    if action == 'register':
        response = api.register(email, password)
    else:
        assert api.register(email).status_code == 201
        session = api.login(email)
        response = api.request('POST', '/auth/change-password', session=session, csrf=session.csrf,
                               json={'current_password': PASSWORD, 'new_password': password})
        assert api.me(session).status_code == 200
    assert response.status_code == 400
    assert response.json()['detail']['code'] == 'REGISTER_INVALID_PASSWORD'


def test_A3_short_parts_do_not_reject_unrelated_password(api):
    assert api.register('ana.silva@example.com', 'k9!ana-z8w2v7q').status_code == 201


def test_A4_json_own_handler_no_root_duplication(api, alice):
    from training_api.security import log
    assert log.propagate is False
    root_output, own_output = io.StringIO(), io.StringIO()
    root = logging.getLogger()
    root_handler = logging.StreamHandler(root_output)
    root.addHandler(root_handler)
    # Redireciona só o handler de produção, não o caplog ligado diretamente.
    handler = next(h for h in log.handlers if getattr(h, 'name', None) == 'training_api.security.json')
    original = handler.setStream(own_output)
    try:
        api.login(alice['email'])
    finally:
        handler.setStream(original)
        root.removeHandler(root_handler)
    lines = own_output.getvalue().splitlines()
    assert len(lines) == 1
    row = json.loads(lines[0])
    assert row['event'] == 'login' and row['result'] == 'success'
    assert '"event":"login"' not in root_output.getvalue()
    assert set(row) == {'timestamp', 'event', 'result', 'status', 'user_key', 'origin_key'}
    assert alice['email'] not in lines[0] and PASSWORD not in lines[0]
