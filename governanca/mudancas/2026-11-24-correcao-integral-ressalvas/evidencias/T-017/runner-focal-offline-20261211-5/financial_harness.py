"""External Gemini admission guard, awaiting independent review; no CLI sends.

The snapshot constructs the request; this guard validates it without rewriting
its API version, body, generation settings, prompt, schema, or timeout.
"""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import signal
import sys
import threading
import time

import httpx
from execution_guard import amount

MODEL = 'gemini-3.1-flash-lite'
HOST = 'generativelanguage.googleapis.com'
BASE = f'https://{HOST}/v1beta/models/{MODEL}'
INFERENCE_PATHS = {f'/{v}/models/{MODEL}:generateContent' for v in ('v1alpha', 'v1beta')}
PRICE_INPUT = Decimal('0.25') / 1000000
PRICE_OUTPUT = Decimal('1.50') / 1000000
LIMIT = Decimal('5')
# Installed LiteLLM 1.109.1 bundled model map; live metadata confirmation and
# independent review are still required before inference is enabled. Reserving
# the WHOLE input window avoids treating a duplicated-body count as a proof
# that the remote tokenizer accounts for every schema/steering token.
INPUT_TOKEN_CEILING = 1048576


def utc():
    return datetime.now(timezone.utc).isoformat()


class AdmissionError(RuntimeError):
    """Reason is a fixed local code, never arbitrary exception/HTTP text."""
    def __init__(self, code):
        self.code = code
        super().__init__(code)


class ExecutionDeadline(BaseException):
    """Cannot be swallowed by the snapshot's ordinary provider-error catch."""


class FinancialHarness:
    def __init__(self, ledger_path, api_key, max_output, *, session,
                 inference_enabled=False, limits_verified=False, total_seconds=1200, max_calls=20):
        self.session = session
        self.path = Path(ledger_path).resolve()
        if self.path.name != 'ledger.jsonl' or not self.path.is_relative_to(session.root):
            raise AdmissionError('ledger_outside_history')
        balance = session.balance()
        self.charged = amount(balance['charged_usd'])
        self.prior = self.charged
        self.actual = Decimal(0)
        self.retained = Decimal(0)
        if not math.isfinite(total_seconds) or not 0 < total_seconds <= 1200:
            raise AdmissionError('invalid_deadline')
        if type(max_output) is not int or not 0 < max_output <= 65536:
            raise AdmissionError('invalid_output_cap')
        if type(max_calls) is not int or not 0 < max_calls <= 20:
            raise AdmissionError('invalid_call_cap')
        self.api_key, self.max_output = api_key, max_output
        self.inference_enabled, self.max_calls = inference_enabled, max_calls
        self.limits_verified = limits_verified
        self.deadline = time.monotonic() + total_seconds
        self.original = httpx.Client.send
        self.original_async = httpx.AsyncClient.send
        self.lock = threading.Lock()
        self.events, self.sequence = [], 0
        self.sent_fingerprints = set()
        self.logical_calls = None
        self.stage = 'corpus'
        self.installed = False
        with self.path.open('x'):
            pass
        self.path.chmod(0o600)
        self.record({'event': 'opening', 'prior_charged_usd': str(self.prior)})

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

    def _balance(self):
        self.charged = amount(self.session.balance()['charged_usd'])

    def _remaining(self, required):
        if time.monotonic() + required > self.deadline:
            raise AdmissionError('finite_deadline')

    def _timeout(self, request):
        timeout = request.extensions.get('timeout', {})
        if set(timeout) != {'connect', 'read', 'write', 'pool'} or not all(
                type(v) in (int, float) and math.isfinite(v) and 0 < v <= 60
                for v in timeout.values()):
            raise AdmissionError('finite_timeout_required')
        return max(timeout.values())

    def _request_identity(self, fingerprint):
        # Corpus default remains the exact previously reviewed hash guard.
        # Only the runner for the ONE frozen only_suspects node binds a scope.
        if self.logical_calls is None:
            return fingerprint
        return self.logical_calls.identity()

    def _count(self, body, api_version):
        # Same conservative measurement as the historical harness: native
        # generateContentRequest plus a duplicated complete body as text.
        # This is a separate measurement request; inference bytes stay intact.
        count_request = dict(body)
        count_request['model'] = f'models/{MODEL}'
        count_request['contents'] = list(body['contents']) + [
            {'role': 'user', 'parts': [{'text': json.dumps(body, ensure_ascii=False, sort_keys=True)}]}]
        with httpx.Client(timeout=20, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as client:
            request = client.build_request('POST', f'https://{HOST}/{api_version}/models/{MODEL}:countTokens',
                headers={'x-goog-api-key': self.api_key},
                json={'generateContentRequest': count_request})
            response = self.original(client, request, follow_redirects=False)
            self.record({'event': 'count_tokens', 'http_status': response.status_code})
            if response.status_code != 200:
                raise AdmissionError('measurement_unavailable')
            count = response.json().get('totalTokens')
            if type(count) is not int or count <= 0:
                raise AdmissionError('measurement_invalid')
            return count

    def _usage(self, response, reserve, call_id):
        try:
            usage = response.json().get('usageMetadata')
            if not isinstance(usage, dict):
                raise ValueError()
            prompt, total = usage.get('promptTokenCount'), usage.get('totalTokenCount')
            candidates, thoughts = usage.get('candidatesTokenCount', 0), usage.get('thoughtsTokenCount', 0)
            if not all(type(v) is int and v >= 0 for v in (prompt, total, candidates, thoughts)) or total < prompt:
                raise ValueError()
            output = max(total - prompt, candidates + thoughts)
            actual = Decimal(prompt) * PRICE_INPUT + Decimal(output) * PRICE_OUTPUT
            if actual > reserve:
                raise ValueError()
        except Exception:
            self.retained += reserve
            self.record({'event': 'retain_unknown', 'call_id': call_id,
                         'http_status': response.status_code, 'retained_usd': str(reserve)})
            return
        self.charged += actual - reserve
        self.actual += actual
        self.record({'event': 'usage', 'call_id': call_id, 'http_status': response.status_code,
                     'charged_input_tokens': prompt, 'charged_output_tokens': output,
                     'actual_usd': str(actual), 'released_usd': str(reserve - actual)})

    def send(self, client, request, **kwargs):
        # No raw URLs, query values, headers, prompts, bodies, response text or
        # exception messages in diagnostics, including all pre-admission paths.
        phase, admitted = 'route', False
        acquired = False
        try:
            if request.url.host in {'127.0.0.1', 'localhost', '::1'}:
                self._remaining(self._timeout(request))
                return self.original(client, request, **{**kwargs, 'follow_redirects': False})
            if (request.url.scheme != 'https' or request.url.host != HOST
                    or request.url.port not in (None, 443) or request.method != 'POST'
                    or request.url.path not in INFERENCE_PATHS
                    or request.url.query or request.url.userinfo):
                raise AdmissionError('external_route_denied')
            if not self.lock.acquire(blocking=False):
                raise AdmissionError('concurrent_inference_denied')
            acquired = True
            phase = 'validation'
            self._balance()
            if not self.inference_enabled:
                raise AdmissionError('inference_disabled_pending_review')
            if not self.limits_verified:
                raise AdmissionError('model_limits_unverified')
            if kwargs.get('stream', False):
                raise AdmissionError('streaming_denied')
            if self.sequence >= self.max_calls:
                raise AdmissionError('call_cap')
            timeout = self._timeout(request)
            self._remaining(20 + timeout)
            original_bytes = request.content
            fingerprint = sha256(original_bytes).hexdigest()
            identity = self._request_identity(fingerprint)
            if identity in self.sent_fingerprints:
                raise AdmissionError('repeat_request_denied')
            body = json.loads(original_bytes)
            cfg = body.get('generationConfig', {})
            if body.get('tools') or body.get('cachedContent') or cfg.get('candidateCount', 1) != 1:
                raise AdmissionError('unsupported_request')
            if not isinstance(body.get('contents'), list) or not body['contents']:
                raise AdmissionError('invalid_contents')
            cap = cfg.get('maxOutputTokens', self.max_output)
            if type(cap) is not int or not 0 < cap <= self.max_output:
                raise AdmissionError('invalid_output_cap')
            reserve = Decimal(INPUT_TOKEN_CEILING) * PRICE_INPUT + Decimal(cap) * PRICE_OUTPUT
            if self.charged + reserve > LIMIT:
                raise AdmissionError('budget_before_measurement')
            phase = 'measurement'
            measured_input = self._count(body, request.url.path.split('/')[1])
            if measured_input > INPUT_TOKEN_CEILING:
                raise AdmissionError('input_window_exceeded')
            self._balance()  # Reconcile again immediately before each send.
            self._remaining(timeout)
            if self.charged + reserve > LIMIT:
                raise AdmissionError('budget_after_measurement')
            if request.content != original_bytes:
                raise AdmissionError('request_mutated')
            self.sequence += 1
            self.sent_fingerprints.add(identity)
            call_id = self.sequence
            self.charged += reserve
            # Persist reserve BEFORE the boundary; no release on uncertain I/O.
            self.record({'event': 'admitted', 'call_id': call_id,
                         'api_version': request.url.path.split('/')[1],
                         'request_sha256': fingerprint,
                         'logical_call': identity[1] if self.logical_calls is not None else None,
                         'input_tokens_measured_conservative': measured_input,
                         'input_tokens_reserved_ceiling': INPUT_TOKEN_CEILING,
                         'max_output_tokens': cap, 'reserved_usd': str(reserve)})
            admitted = True
            try:
                response = self.original(client, request, **{**kwargs, 'follow_redirects': False})
            except BaseException as exc:
                self.retained += reserve
                self.record({'event': 'transport_error', 'call_id': call_id,
                             'exception_type': type(exc).__name__, 'retained_usd': str(reserve)})
                raise
            self._usage(response, reserve, call_id)
            return response
        except BaseException as exc:
            if not admitted:
                self.record({'event': 'pre_admission_error', 'phase': phase,
                             'reason': exc.code if isinstance(exc, AdmissionError) else 'local_exception',
                             'exception_type': type(exc).__name__})
            raise
        finally:
            if acquired:
                self.lock.release()

    def install(self):
        if 'litellm' in sys.modules or self.installed:
            raise AdmissionError('fresh_process_required')
        if threading.current_thread() is not threading.main_thread() or signal.getitimer(signal.ITIMER_REAL)[0]:
            raise AdmissionError('exclusive_main_thread_timer_required')
        self.previous_alarm = signal.getsignal(signal.SIGALRM)
        def expire(signum, frame):
            raise ExecutionDeadline()
        signal.signal(signal.SIGALRM, expire)
        signal.setitimer(signal.ITIMER_REAL, max(.000001, self.deadline - time.monotonic()))
        # Metadata selection is external bootstrap, not judge configuration.
        # Use the installed package's real bundled map, no network fetch/retry.
        self.previous_map = os.environ.get('LITELLM_LOCAL_MODEL_COST_MAP')
        os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
        harness = self
        def guarded_send(client, request, **kwargs):
            return harness.send(client, request, **kwargs)
        async def denied_async(client, request, **kwargs):
            harness.record({'event': 'pre_admission_error', 'phase': 'route',
                            'reason': 'async_transport_denied', 'exception_type': 'AdmissionError'})
            raise AdmissionError('async_transport_denied')
        httpx.Client.send, httpx.AsyncClient.send = guarded_send, denied_async
        self.installed = True

    def restore(self):
        if self.installed:
            httpx.Client.send, httpx.AsyncClient.send = self.original, self.original_async
            if self.previous_map is None:
                os.environ.pop('LITELLM_LOCAL_MODEL_COST_MAP', None)
            else:
                os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = self.previous_map
            self.installed = False
            signal.setitimer(signal.ITIMER_REAL, 0)
            signal.signal(signal.SIGALRM, self.previous_alarm)

    def summary(self):
        return {'currency': 'USD', 'limit_usd': str(LIMIT),
                'prior_charged_usd': str(self.prior), 'cumulative_charged_usd': str(self.charged),
                'observed_actual_usd': str(self.actual), 'retained_unknown_usd': str(self.retained),
                'admitted_inference_calls': self.sequence}
