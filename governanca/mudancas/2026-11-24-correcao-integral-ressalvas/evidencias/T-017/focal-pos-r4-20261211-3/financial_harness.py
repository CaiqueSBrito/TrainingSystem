"""Admissão externa, sequencial, de HTTP Gemini; não muda o request original."""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import threading

import httpx

MODEL = 'gemini-3.1-flash-lite'
HOST = 'generativelanguage.googleapis.com'
BASE = f'https://{HOST}/v1beta/models/{MODEL}'
PRICE_INPUT = Decimal('0.25') / 1000000
PRICE_OUTPUT = Decimal('1.50') / 1000000
LIMIT = Decimal('5')


def utc():
    return datetime.now(timezone.utc).isoformat()


class AdmissionError(RuntimeError):
    pass


class FinancialHarness:
    def __init__(self, ledger_path, api_key, max_output, *, initial_charged='0'):
        self.path = Path(ledger_path)
        self.api_key = api_key
        self.max_output = max_output
        self.charged = Decimal(initial_charged)
        self.actual = Decimal('0')
        self.retained = Decimal('0')
        self.events = []
        self.stage = 'probe'
        self.original = httpx.Client.send
        self.lock = threading.Lock()
        self.sequence = 0
        # Criação exclusiva: nunca retoma/zera um ledger de execução anterior.
        with self.path.open('x'):
            pass
        self.path.chmod(0o600)

    def record(self, event):
        event = dict(event, utc=utc(), stage=self.stage,
                     cumulative_charged_usd=str(self.charged),
                     cumulative_actual_usd=str(self.actual),
                     cumulative_retained_usd=str(self.retained))
        with self.path.open('a') as stream:
            stream.write(json.dumps(event, ensure_ascii=True, allow_nan=False) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
        self.events.append(event)

    def _count(self, body):
        # countTokens não conta necessariamente o schema como prompt. Além da
        # entrada nativa, mede o JSON completo como texto adicional APENAS no
        # tokenizador; assim a reserva cobre também schema e steering, com
        # duplicação conservadora. O request de inferência nunca é alterado.
        count_request = dict(body)
        count_request['model'] = f'models/{MODEL}'
        count_request['contents'] = list(body['contents']) + [
            {'role': 'user', 'parts': [{'text': json.dumps(body, ensure_ascii=False, sort_keys=True)}]}]
        with httpx.Client(timeout=20, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as client:
            request = client.build_request('POST', BASE + ':countTokens',
                headers={'x-goog-api-key': self.api_key},
                json={'generateContentRequest': count_request})
            response = self.original(client, request, follow_redirects=False)
            self.record({'event': 'count_tokens', 'http_status': response.status_code})
            if response.status_code != 200:
                raise AdmissionError('Token measurement unavailable') from None
            count = response.json().get('totalTokens')
            if type(count) is not int or count <= 0:
                raise AdmissionError('Invalid token measurement') from None
            return count

    def _usage(self, response, reserve, call_id):
        try:
            usage = response.json().get('usageMetadata')
            assert isinstance(usage, dict)
            prompt = usage.get('promptTokenCount')
            total = usage.get('totalTokenCount')
            candidates = usage.get('candidatesTokenCount', 0)
            thoughts = usage.get('thoughtsTokenCount', 0)
            assert all(type(v) is int and v >= 0 for v in (prompt, total, candidates, thoughts))
            assert total >= prompt
            # Cobra o maior entre total-prompt e candidatos+thinking, para não
            # perder thinking nem depender de campos opcionais de uma versão.
            output = max(total - prompt, candidates + thoughts)
            actual = Decimal(prompt) * PRICE_INPUT + Decimal(output) * PRICE_OUTPUT
            assert actual <= reserve
        except Exception:
            self.retained += reserve
            self.record({'event': 'retain_unknown', 'call_id': call_id,
                         'http_status': response.status_code, 'retained_usd': str(reserve)})
            return
        self.charged += actual - reserve
        self.actual += actual
        self.record({'event': 'usage', 'call_id': call_id, 'http_status': response.status_code,
                     'usage': {k: usage[k] for k in ('promptTokenCount', 'totalTokenCount',
                         'candidatesTokenCount', 'thoughtsTokenCount', 'cachedContentTokenCount') if k in usage},
                     'charged_input_tokens': prompt, 'charged_output_tokens': output,
                     'actual_usd': str(actual), 'released_usd': str(reserve - actual)})

    def send(self, client, request, **kwargs):
        host = request.url.host
        if host in {'127.0.0.1', 'localhost', '::1'}:
            return self.original(client, request, **kwargs)
        if request.method == 'GET' and host == HOST and request.url.path == f'/v1beta/models/{MODEL}':
            return self.original(client, request, **kwargs)
        if (request.method == 'GET' and host == 'raw.githubusercontent.com'
                and request.url.path == '/BerriAI/litellm/main/model_prices_and_context_window.json'
                and not request.url.query
                and 'authorization' not in request.headers and 'x-goog-api-key' not in request.headers):
            timeout = request.extensions.get('timeout', {})
            assert timeout and all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 60 for v in timeout.values())
            response = self.original(client, request, **kwargs)
            self.record({'event': 'public_metadata_get', 'http_status': response.status_code,
                         'response_sha256': sha256(response.content).hexdigest()})
            return response
        if (host != HOST or request.method != 'POST'
                or request.url.path != f'/v1beta/models/{MODEL}:generateContent'):
            self.record({'event': 'route_denied', 'method': request.method})
            raise AdmissionError('Unexpected external HTTP route') from None
        if not self.lock.acquire(blocking=False):
            raise AdmissionError('Concurrent inference denied') from None
        try:
            if kwargs.get('stream', False):
                raise AdmissionError('Streaming inference denied')
            original_bytes = request.content
            body = json.loads(original_bytes)
            cfg = body.get('generationConfig', {})
            assert not body.get('tools') and not body.get('cachedContent')
            assert cfg.get('candidateCount', 1) == 1
            cap = cfg.get('maxOutputTokens', self.max_output)
            assert type(cap) is int and 0 < cap <= self.max_output
            timeout = request.extensions.get('timeout', {})
            assert timeout and all(type(v) in (int, float) and math.isfinite(v) and 0 < v <= 60 for v in timeout.values())
            if self.charged + Decimal(cap) * PRICE_OUTPUT > LIMIT:
                self.record({'event': 'denied_before_measurement', 'reason': 'budget'})
                raise AdmissionError('Budget exhausted') from None
            measured_input = self._count(body)
            reserve = Decimal(measured_input) * PRICE_INPUT + Decimal(cap) * PRICE_OUTPUT
            if self.charged + reserve > LIMIT:
                self.record({'event': 'denied', 'reason': 'budget', 'required_reserve_usd': str(reserve)})
                raise AdmissionError('Budget exhausted') from None
            assert request.content == original_bytes
            self.sequence += 1
            call_id = self.sequence
            self.charged += reserve
            self.record({'event': 'admitted', 'call_id': call_id,
                         'request_sha256': sha256(original_bytes).hexdigest(),
                         'input_tokens_measured_conservative': measured_input,
                         'max_output_tokens': cap, 'reserved_usd': str(reserve)})
            try:
                response = self.original(client, request, **kwargs)
            except BaseException as exc:
                self.retained += reserve
                self.record({'event': 'transport_error', 'call_id': call_id,
                             'exception_type': type(exc).__name__, 'retained_usd': str(reserve)})
                raise
            self._usage(response, reserve, call_id)
            return response
        finally:
            self.lock.release()

    def install(self):
        harness = self
        def guarded_send(client, request, **kwargs):
            return harness.send(client, request, **kwargs)
        httpx.Client.send = guarded_send

    def restore(self):
        httpx.Client.send = self.original

    def summary(self):
        return {'currency': 'USD', 'limit_usd': str(LIMIT),
                'cumulative_charged_usd': str(self.charged),
                'observed_actual_usd': str(self.actual),
                'retained_unknown_usd': str(self.retained),
                'admitted_inference_calls': self.sequence}
