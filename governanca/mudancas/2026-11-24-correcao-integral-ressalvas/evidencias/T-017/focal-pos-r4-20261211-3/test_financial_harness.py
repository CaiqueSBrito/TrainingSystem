"""Verificações offline da admissão; dublês restritos a este teste."""
from decimal import Decimal
import json
import tempfile
from pathlib import Path
import httpx
import pytest
from financial_harness import FinancialHarness, AdmissionError, BASE


def test_public_cost_metadata_allowed_without_credential_or_inference(tmp_path):
    h = FinancialHarness(tmp_path/'ledger', 'test-only-key', 65536)
    h.install()
    try:
        with httpx.Client(transport=httpx.MockTransport(lambda req: httpx.Response(200,json={'cost':'test'},request=req)),timeout=10) as client:
            url = 'https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json'
            assert client.get(url).status_code == 200
            with pytest.raises(AdmissionError):
                client.get(url,headers={'x-goog-api-key':'test-only-key'})
        assert h.sequence == 0 and h.charged == 0
        assert h.events[0]['event'] == 'public_metadata_get'
        assert h.events[1]['event'] == 'route_denied'
    finally:
        h.restore()


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    import socket
    def denied(*args, **kwargs):
        raise AssertionError('Network disabled in offline harness tests')
    monkeypatch.setattr(socket.socket, 'connect', denied)


def test_reserve_reconciles_thinking_and_preserves_request(tmp_path, monkeypatch):
    wire = []
    def respond(request):
        wire.append(request.content)
        if request.url.path.endswith(':countTokens'):
            return httpx.Response(200, json={'totalTokens': 600}, request=request)
        return httpx.Response(200, json={'usageMetadata': {'promptTokenCount': 300,
            'candidatesTokenCount': 20, 'thoughtsTokenCount': 40, 'totalTokenCount': 360}}, request=request)
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', lambda self, request: respond(request))
    h = FinancialHarness(tmp_path/'ledger', 'test-only-key', 65536)
    h.install()
    try:
        with httpx.Client(transport=httpx.MockTransport(respond), timeout=60) as client:
            request = client.build_request('POST', BASE+':generateContent', json={'contents':[{'parts':[{'text':'sentinel'}]}]})
            before = request.content
            response = client.send(request)
            assert response.status_code == 200 and request.content == before
            assert wire[-1] == before
            assert h.actual == Decimal('0.000165')
            assert h.charged == h.actual and h.retained == 0
    finally:
        h.restore()


def test_missing_usage_retains_reserve_and_ceiling_denies(tmp_path):
    def respond(request):
        return httpx.Response(503, json={}, request=request)
    h = FinancialHarness(tmp_path/'ledger', 'test-only-key', 65536, initial_charged='4.95')
    h.install()
    try:
        with httpx.Client(transport=httpx.MockTransport(respond), timeout=60) as client:
            with pytest.raises(AdmissionError):
                client.post(BASE+':generateContent', json={'contents':[{'parts':[{'text':'test'}]}]})
        assert h.sequence == 0 and h.charged == Decimal('4.95')
    finally:
        h.restore()
    h = FinancialHarness(tmp_path/'second-ledger', 'test-only-key', 65536)
    h._count = lambda body: 400
    h.install()
    try:
        with httpx.Client(transport=httpx.MockTransport(respond), timeout=60) as client:
            response = client.post(BASE+':generateContent', json={'contents':[{'parts':[{'text':'test'}]}]})
        assert response.status_code == 503
        assert h.charged == h.retained == Decimal('0.098404')
        assert h.actual == 0
    finally:
        h.restore()
