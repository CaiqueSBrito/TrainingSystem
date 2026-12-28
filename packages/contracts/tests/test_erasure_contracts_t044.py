"""T-044 / DEP-LGPD-001 / R2-15 — casos novos propostos para G3.

Contrato HTTP público comum às exclusões de documento e conta. Estes casos não
exercitam autenticação, CSRF, status HTTP ou fila: essas provas pertencem à API.
Os modelos reais serão implementados após G3; não há stub, skip ou fallback.
"""

import json
from uuid import UUID

import pytest
from pydantic import ValidationError


RECEIPT_ID = UUID('ed133cc5-a996-4cc9-8ff5-f3cc77523e5b')
PASSWORD = 'senha-sintetica-de-teste-T044'
PUBLICLY_FORBIDDEN = (
    ('owner_id', 'owner-forjado'),
    ('user_id', 'user-forjado'),
    ('document_version_id', 'version-forjada'),
    ('request_id', 'pedido-forjado'),
    ('email', 'teste@example.invalid'),
    ('schema_version', 1),
    ('cleanup_kind', 'owner'),
    ('queue', 'erasure'),
    ('task_name', 'training.erasure.cleanup'),
    ('job_id', 123),
    ('lock', 'erasure:forjado'),
    ('queueing_lock', 'erasure:forjado'),
    ('payload', {'owner_id': 'owner-forjado'}),
    ('campo_desconhecido', 'valor'),
)


@pytest.fixture
def contracts():
    # Import tardio: produto ausente deve causar erro explícito, nunca skip.
    from training_contracts.erasure import ErasureAccepted, ErasureRequest

    return ErasureRequest, ErasureAccepted


def test_DEP_LGPD_001_R2_15_public_exports_are_the_real_models(contracts):
    import training_contracts

    request, accepted = contracts
    assert training_contracts.ErasureRequest is request
    assert training_contracts.ErasureAccepted is accepted
    assert {'ErasureRequest', 'ErasureAccepted'} <= set(training_contracts.__all__)


def test_DEP_LGPD_001_R2_15_request_accepts_only_current_password(contracts):
    request, _ = contracts
    model = request.model_validate_json(json.dumps({'current_password': PASSWORD}))
    assert model.model_dump(mode='json') == {'current_password': PASSWORD}


@pytest.mark.parametrize('payload', [
    {}, {'current_password': None}, {'current_password': 123},
    {'current_password': True}, {'current_password': []},
    {'current_password': {}},
])
def test_DEP_LGPD_001_R2_15_request_requires_string_password(contracts, payload):
    request, _ = contracts
    with pytest.raises(ValidationError):
        request.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize('field,value', PUBLICLY_FORBIDDEN)
def test_DEP_LGPD_001_R2_15_request_rejects_identity_queue_and_extras(
    contracts, field, value,
):
    request, _ = contracts
    with pytest.raises(ValidationError):
        request.model_validate_json(json.dumps({
            'current_password': PASSWORD, field: value,
        }))


def test_DEP_LGPD_001_R2_15_accepted_roundtrips_uuid_and_pending_literal(contracts):
    _, accepted = contracts
    payload = {'receipt_id': str(RECEIPT_ID), 'status': 'cleanup_pending'}
    model = accepted.model_validate_json(json.dumps(payload))
    assert isinstance(model.receipt_id, UUID)
    assert model.receipt_id == RECEIPT_ID
    assert model.model_dump(mode='json') == payload
    assert json.loads(model.model_dump_json()) == payload


@pytest.mark.parametrize('payload', [
    {}, {'receipt_id': str(RECEIPT_ID)}, {'status': 'cleanup_pending'},
    {'receipt_id': None, 'status': 'cleanup_pending'},
    {'receipt_id': 'nao-e-uuid', 'status': 'cleanup_pending'},
    {'receipt_id': 123, 'status': 'cleanup_pending'},
])
def test_DEP_LGPD_001_R2_15_accepted_requires_uuid_and_status(contracts, payload):
    _, accepted = contracts
    with pytest.raises(ValidationError):
        accepted.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize('status', [
    None, '', 'completed', 'succeeded', 'deleted', 'accepted', 'pending',
    'CLEANUP_PENDING', 202, True,
])
def test_DEP_LGPD_001_R2_15_accepted_rejects_completion_or_other_status(
    contracts, status,
):
    _, accepted = contracts
    with pytest.raises(ValidationError):
        accepted.model_validate_json(json.dumps({
            'receipt_id': str(RECEIPT_ID), 'status': status,
        }))


@pytest.mark.parametrize('field,value', PUBLICLY_FORBIDDEN + (
    ('current_password', PASSWORD), ('completed', True),
))
def test_DEP_LGPD_001_R2_15_accepted_rejects_identity_queue_and_extras(
    contracts, field, value,
):
    _, accepted = contracts
    with pytest.raises(ValidationError):
        accepted.model_validate_json(json.dumps({
            'receipt_id': str(RECEIPT_ID), 'status': 'cleanup_pending',
            field: value,
        }))


def test_DEP_LGPD_001_R2_15_exported_json_schemas_are_closed(contracts):
    request, accepted = contracts
    request_schema = request.model_json_schema()
    assert request_schema['type'] == 'object'
    assert request_schema['additionalProperties'] is False
    assert set(request_schema['properties']) == {'current_password'}
    assert set(request_schema['required']) == {'current_password'}
    assert request_schema['properties']['current_password']['type'] == 'string'

    response_schema = accepted.model_json_schema()
    assert response_schema['type'] == 'object'
    assert response_schema['additionalProperties'] is False
    assert set(response_schema['properties']) == {'receipt_id', 'status'}
    assert set(response_schema['required']) == {'receipt_id', 'status'}
    assert response_schema['properties']['receipt_id']['type'] == 'string'
    assert response_schema['properties']['receipt_id']['format'] == 'uuid'
    status_schema = response_schema['properties']['status']
    assert status_schema['type'] == 'string'
    assert (
        status_schema.get('const') == 'cleanup_pending'
        or status_schema.get('enum') == ['cleanup_pending']
    )
