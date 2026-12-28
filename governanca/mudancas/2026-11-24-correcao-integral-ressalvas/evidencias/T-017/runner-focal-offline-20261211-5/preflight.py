"""Prepared online preflight; never run by the default offline plan.

No inference, no retries, no alternate API-version fallback. Must run with the
same ExclusiveSession and harness that will own the later inference ledger.
"""
from hashlib import sha256
import json
import signal
import threading
import httpx
from financial_harness import (AdmissionError, ExecutionDeadline, HOST, MODEL, INPUT_TOKEN_CEILING,
                               PRICE_INPUT, PRICE_OUTPUT, LIMIT)

API_BASE = f'https://{HOST}/v1alpha/models/{MODEL}'


def verify_metadata(info):
    if (info.get('name') != f'models/{MODEL}'
            or type(info.get('inputTokenLimit')) is not int
            or info['inputTokenLimit'] != INPUT_TOKEN_CEILING
            or type(info.get('outputTokenLimit')) is not int
            or info['outputTokenLimit'] != 65536
            or 'generateContent' not in info.get('supportedGenerationMethods', ())):
        raise AdmissionError('provider_limits_changed_or_unavailable')


def prepare_plan(expected_spec):
    return {'status': 'Não executado', 'network_executed': False,
            'metadata_get': API_BASE, 'count_tokens_post': API_BASE + ':countTokens',
            'inference_during_preflight': False, 'attempts_per_request': 1,
            'redirects': False, 'metadata_timeout_seconds': 20,
            'input_token_ceiling': INPUT_TOKEN_CEILING, 'output_token_ceiling': 65536,
            'input_price_usd_per_token': str(PRICE_INPUT),
            'output_price_usd_per_token_including_thinking': str(PRICE_OUTPUT),
            'cumulative_ceiling_usd': str(LIMIT), 'expected_judge_spec': expected_spec,
            'count_body': 'native snapshot Gemini body plus duplicated JSON, measured through harness._count',
            'prerequisites': ['independent runner review', 'ExclusiveSession held',
                              'all ledgers reconciled', 'provider limits confirmed',
                              'countTokens v1alpha successful', 'single probe HTTP 200 before focal']}


def run_preflight(harness, body):
    if threading.current_thread() is not threading.main_thread() or signal.getitimer(signal.ITIMER_REAL)[0]:
        raise AdmissionError('exclusive_preflight_timer_required')
    previous = signal.getsignal(signal.SIGALRM)
    def expire(signum, frame):
        raise ExecutionDeadline()
    signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, 45)
    try:
        return _run_preflight(harness, body)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def _run_preflight(harness, body):
    if harness.installed or harness.limits_verified or harness.sequence:
        raise AdmissionError('preflight_order_invalid')
    harness._balance()
    reserve = INPUT_TOKEN_CEILING * PRICE_INPUT + 65536 * PRICE_OUTPUT
    if harness.charged + reserve > LIMIT:
        raise AdmissionError('preflight_budget_exhausted')
    harness._remaining(40)
    # Transport is the original HTTPX send with zero retries; no guard bypass
    # for inference: this function has only an exact metadata GET and _count.
    with httpx.Client(timeout=20, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as client:
        request = client.build_request('GET', API_BASE, headers={'x-goog-api-key': harness.api_key})
        response = harness.original(client, request, follow_redirects=False)
    harness.record({'event': 'preflight_metadata', 'http_status': response.status_code})
    if response.status_code != 200:
        raise AdmissionError('preflight_metadata_unavailable')
    verify_metadata(response.json())
    count = harness._count(body, 'v1alpha')
    if count > INPUT_TOKEN_CEILING:
        raise AdmissionError('input_window_exceeded')
    harness._balance()
    if harness.charged + reserve > LIMIT:
        raise AdmissionError('preflight_budget_exhausted')
    proof = {'status': 'Passou', 'model': MODEL, 'api_version': 'v1alpha',
             'inputTokenLimit': INPUT_TOKEN_CEILING, 'outputTokenLimit': 65536,
             'count_tokens': count, 'request_sha256': sha256(json.dumps(body, sort_keys=True).encode()).hexdigest(),
             'inference_calls': 0, 'charged_usd_before_inference': str(harness.charged)}
    harness.record({'event': 'preflight_verified', **proof})
    harness.limits_verified = True
    return proof
