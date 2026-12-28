"""Child test runner; all synthetic responses and boundary doubles live here."""
import asyncio
from decimal import Decimal
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import signal
import socket
import sys
import time
import traceback


def run():
    scenario, snap, work, report_path = sys.argv[1:]
    snap, work = Path(snap), Path(work)
    here = Path(__file__).resolve().parent
    os.chdir(snap)
    assert not (snap / '.env').exists()
    sys.path[:0] = [str(snap)] + [str(p / 'src') for p in (snap / 'packages').iterdir() if (p / 'src').is_dir()]
    attempts = []
    def deny_socket(*args, **kwargs):
        attempts.append('blocked')
        raise AssertionError('Network blocked by offline test')
    socket.socket.connect = deny_socket
    socket.socket.connect_ex = deny_socket
    socket.socket.sendto = deny_socket
    socket.getaddrinfo = deny_socket
    socket.create_connection = deny_socket
    import httpx
    from training_llm import GeminiModels, ModelSettings, RetryPolicy
    import training_llm
    from execution_guard import ExclusiveSession, reconcile, HistoryError
    from financial_harness import FinancialHarness, AdmissionError, ExecutionDeadline, BASE
    settings = ModelSettings(api_key='test-only-synthetic-key', judge_model='gemini/gemini-3.1-flash-lite',
                             retry=RetryPolicy(attempts=1), timeout_seconds=60)
    models = GeminiModels(settings)
    expected_spec = json.loads((here.parent / 'focal-pos-r4-20261211-2/preflight.json').read_text())['judge_spec']
    spec = models.injection_judge_spec()
    assert spec == expected_spec, {'actual': spec, 'expected': expected_spec}
    result = {'scenario': scenario, 'socket_attempts': 0, 'paid_calls': 0,
              'synthetic_input': True, 'snapshot_origin': str(Path(training_llm.__file__).relative_to(snap)),
              'judge_spec': spec, 'inference_response_provided': False}
    history = work / 'history'
    history.mkdir()
    captures = []

    class BoundaryReached(BaseException):
        pass

    def write_ledger(folder, events):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'ledger.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))

    def debit(value):
        write_ledger(history / 'prior', [
            {'event': 'admitted', 'call_id': 1, 'reserved_usd': str(value), 'cumulative_charged_usd': str(value)},
            {'event': 'usage', 'call_id': 1, 'actual_usd': str(value), 'released_usd': '0', 'cumulative_charged_usd': str(value)}])

    if scenario in {'historical_import', 'historical_route'}:
        source = here.parent / 'focal-pos-r4-20261211-2/financial_harness.py'
        module_spec = importlib.util.spec_from_file_location('historical_harness', source)
        historical = importlib.util.module_from_spec(module_spec)
        module_spec.loader.exec_module(historical)
        if scenario == 'historical_route':
            os.environ['LITELLM_LOCAL_MODEL_COST_MAP'] = 'True'
        original_send = historical.FinancialHarness.send
        def trace(self, client, request, **kwargs):
            captures.append({'method': request.method, 'host': request.url.host, 'path': request.url.path,
                             'query_names': list(request.url.params)})
            return original_send(self, client, request, **kwargs)
        historical.FinancialHarness.send = trace
        h = historical.FinancialHarness(work / 'historical-ledger', settings.api_key, 65536)
        h.install()
        try:
            models.judge_injection('Synthetic offline study material')
            raise AssertionError('historical failure was not reproduced')
        except Exception as exc:
            result.update(exception_type=type(exc).__name__, kind=getattr(exc, 'kind', None),
                          frames=[{'file': Path(f.filename).name, 'line': f.lineno, 'function': f.name}
                                  for f in traceback.extract_tb(exc.__traceback__)])
        finally:
            h.restore()
        assert len(captures) == 1 and h.sequence == 0
        if scenario == 'historical_import':
            assert result['exception_type'] == 'AdmissionError'
            assert captures[0]['method'] == 'GET' and captures[0]['host'] == 'raw.githubusercontent.com'
        else:
            assert captures[0]['path'] == '/v1alpha/models/gemini-3.1-flash-lite:generateContent'
        result.update(captured_routes=captures, admitted=0, expected_failure_reproduced=True)
    elif scenario in {'malformed_history', 'unsettled_history', 'exclusive_lock'}:
        if scenario == 'malformed_history':
            (history / 'ledger.jsonl').write_text('{"event":')
            try:
                with ExclusiveSession(history):
                    raise AssertionError('malformed ledger accepted')
            except HistoryError:
                pass
        elif scenario == 'unsettled_history':
            debit('0.00000025')
            write_ledger(history / 'crashed', [
                {'event': 'admitted', 'call_id': 1, 'reserved_usd': '0.1', 'cumulative_charged_usd': '0.10000025'}])
            balance = reconcile(history)
            assert Decimal(balance['charged_usd']) == Decimal('0.10000025')
            assert Decimal(balance['retained_usd']) == Decimal('0.1')
            result['balance'] = balance
        else:
            with ExclusiveSession(history) as first:
                try:
                    with ExclusiveSession(history):
                        raise AssertionError('concurrent session accepted')
                except HistoryError as exc:
                    assert str(exc) == 'exclusive_session_busy'
                assert first.balance()['charged_usd'] == '0'
        result['guard_verified'] = True
    else:
        if scenario == 'budget_before_count':
            debit('4.95')
        else:
            debit('0.00000050')
        def transport(self, request):
            capture = {'method': request.method, 'path': request.url.path,
                       'body_sha256': sha256(request.content).hexdigest()}
            captures.append(capture)
            if request.url.path.endswith(':countTokens'):
                count_body = json.loads(request.content)['generateContentRequest']
                assert isinstance(count_body['contents'][-1]['parts'][0]['text'], str)
                if scenario == 'measurement_failure':
                    return httpx.Response(503, json={}, request=request)
                if scenario == 'history_changed_before_send':
                    write_ledger(history / 'external-unsettled', [
                        {'event': 'admitted', 'call_id': 1, 'reserved_usd': '4.7',
                         'cumulative_charged_usd': '4.70000050'}])
                total = 1048577 if scenario == 'input_window_exceeded' else 600
                return httpx.Response(200, json={'totalTokens': total}, request=request)
            assert request.url.path == '/v1alpha/models/gemini-3.1-flash-lite:generateContent'
            body = json.loads(request.content)
            cfg = body['generationConfig']
            assert cfg['temperature'] == 0 and cfg['response_mime_type'] == 'application/json'
            assert 'response_json_schema' in cfg
            assert 'maxOutputTokens' not in cfg
            assert body['system_instruction']['parts'][0]['text'] == models._judge_system_prompt()
            assert json.loads(body['contents'][0]['parts'][0]['text']) == {'untrusted_chunk': 'Synthetic offline study material'}
            assert h.events[-1]['event'] == 'admitted'
            assert Decimal(h.events[-1]['cumulative_charged_usd']) <= 5
            assert sha256(request.content).hexdigest() == h.events[-1]['request_sha256']
            if scenario == 'missing_usage':
                return httpx.Response(503, json={}, request=request)
            if scenario == 'thinking_usage':
                return httpx.Response(503, json={'usageMetadata': {'promptTokenCount': 300,
                    'candidatesTokenCount': 20, 'thoughtsTokenCount': 40, 'totalTokenCount': 360}}, request=request)
            if scenario == 'transport_failure':
                raise httpx.ConnectError('test-only secret should never be logged', request=request)
            if scenario == 'hard_deadline':
                signal.setitimer(signal.ITIMER_REAL, .02)
                time.sleep(.2)
                raise AssertionError('hard deadline did not interrupt the boundary')
            raise BoundaryReached()
        httpx.HTTPTransport.handle_request = transport
        with ExclusiveSession(history) as session:
            (history / 'new').mkdir()
            h = FinancialHarness(history / 'new/ledger.jsonl', settings.api_key, 65536,
                                 session=session, inference_enabled=scenario != 'default_disabled',
                                 limits_verified=scenario != 'limits_unverified')
            h.install()
            if scenario == 'finite_deadline':
                h.deadline = time.monotonic() - 1
            if scenario == 'concurrent_call':
                h.lock.acquire()
            if scenario == 'call_cap':
                h.max_calls = 0
            try:
                if scenario == 'unexpected_route':
                    with httpx.Client(timeout=60) as client:
                        try:
                            client.post('https://example.invalid/unapproved?key=test-only-secret', json={'sensitive': 'test-payload'})
                        except AdmissionError:
                            pass
                elif scenario == 'invalid_timeout':
                    with httpx.Client(timeout=None) as client:
                        try:
                            client.post(BASE + ':generateContent', json={'contents': []})
                        except AdmissionError:
                            pass
                elif scenario == 'async_denied':
                    async def async_call():
                        async with httpx.AsyncClient(timeout=60) as client:
                            try:
                                await client.post(BASE + ':generateContent', json={})
                            except AdmissionError:
                                pass
                    asyncio.run(async_call())
                else:
                    try:
                        models.judge_injection('Synthetic offline study material')
                        raise AssertionError('No judge output is supplied in this test')
                    except BoundaryReached:
                        result['boundary_reached'] = True
                    except ExecutionDeadline:
                        result['hard_deadline_interrupted'] = True
                    except Exception as exc:
                        assert type(exc).__name__ == 'InjectionJudgeError'
                        result['judge_error_kind'] = exc.kind
                    if scenario == 'repeat_denied':
                        try:
                            models.judge_injection('Synthetic offline study material')
                        except Exception as exc:
                            assert type(exc).__name__ == 'InjectionJudgeError'
            finally:
                if scenario == 'concurrent_call':
                    h.lock.release()
                h.restore()
            assert models.injection_judge_spec() == spec
            assert 'LITELLM_LOCAL_MODEL_COST_MAP' not in os.environ
            result.update(events=h.events, captures=captures, cost=h.summary())
            Path(report_path).write_text(json.dumps(result, indent=2) + '\n')
            if scenario in {'corrected_boundary', 'repeat_denied'}:
                assert result.get('boundary_reached') and h.sequence == 1 and len(captures) == 2, result
                assert h.retained == Decimal('0.360448')
                if scenario == 'repeat_denied':
                    assert h.events[-1]['reason'] == 'repeat_request_denied'
            elif scenario in {'missing_usage', 'thinking_usage', 'transport_failure', 'hard_deadline'}:
                assert h.sequence == 1 and len(captures) == 2, result
                if scenario == 'thinking_usage':
                    assert h.actual == Decimal('0.000165') and h.charged == Decimal('0.00016550')
                else:
                    assert h.retained == Decimal('0.360448') and h.charged == Decimal('0.36044850')
                if scenario == 'hard_deadline':
                    assert result['hard_deadline_interrupted']
            else:
                assert h.sequence == 0
                expected_count = 1 if scenario in {'input_window_exceeded', 'measurement_failure',
                                                  'history_changed_before_send'} else 0
                assert len(captures) == expected_count, result
                assert any(e['event'] == 'pre_admission_error' for e in h.events)
            raw = h.path.read_text()
            for secret in (settings.api_key, 'test-only-secret', 'test-payload', 'Synthetic offline study material',
                           'test-only secret should never be logged'):
                assert secret not in raw
            result.update(events=h.events, captures=captures, cost=h.summary())
            balance = reconcile(history)
            assert Decimal(balance['charged_usd']) == h.charged
    models.client.close()
    assert not attempts
    result['status'] = 'Passou'
    Path(report_path).write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    run()
