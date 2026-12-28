"""Evidência técnica F5 da ordem 'Resolva'; não representa G3 dos casos F2/F5.

Somente API/Postgres reais e envelope vigente de seis campos, sem campo action.
O pacote proposto test_security_context_t043.py permanece intacto.
"""
import hashlib
import hmac
import json
from uuid import UUID

import pytest
from sqlalchemy import text

from api_auth_support import PASSWORD, ORIGIN_A


@pytest.mark.parametrize('email', ['CaseSensitive@example.com', 'Vİctim@example.com'])
def test_DEP_AUD_001_F5_same_postgres_hmac_in_login_reservation_and_authenticated_actions(
        api, app, database, caplog, email):
    registered = api.register(email)
    assert registered.status_code == 201
    with database.connect() as connection:
        stored, normalized = connection.execute(
            text('SELECT email, lower(email) FROM app_user WHERE id=:id'),
            {'id': UUID(registered.json()['id'])},
        ).one()
    secret = app.state.settings.attempt_key_secret.encode()
    expected = hmac.new(secret, normalized.encode(), hashlib.sha256).hexdigest()
    origin = hmac.new(secret, (ORIGIN_A[0] + '/32').encode(), hashlib.sha256).hexdigest()
    caplog.set_level('INFO', logger='training_api.security')
    caplog.clear()
    assert api.login_response(stored, 'wrong-private-password').status_code == 400
    session = api.login(stored)
    assert api.request('POST', '/auth/logout', session=session).status_code == 403
    assert api.request('POST', '/auth/logout-all', session=session, csrf=session.csrf).status_code == 204
    assert api.request('POST', '/auth/logout', session=session, csrf=session.csrf).status_code == 204
    events = [json.loads(record.getMessage()) for record in caplog.records
              if record.name == 'training_api.security']
    assert [(row['event'], row['status']) for row in events] == [
        ('login', 400), ('login', 200), ('csrf_rejected', 403),
        ('logout_all', 204), ('logout', 204),
    ]
    assert all(row['user_key'] == expected and row['origin_key'] == origin for row in events)
    assert all(set(row) == {'timestamp', 'event', 'result', 'status', 'user_key', 'origin_key'}
               for row in events)
    with database.connect() as connection:
        reservations = connection.execute(text(
            "SELECT key FROM auth_attempt WHERE scope='account' AND kind='login_failure'"
        )).scalars().all()
    assert reservations == [expected]
    dumped = json.dumps(events)
    for private in (stored, email, PASSWORD, 'wrong-private-password', session.token,
                    session.csrf, ORIGIN_A[0]):
        assert private not in dumped
