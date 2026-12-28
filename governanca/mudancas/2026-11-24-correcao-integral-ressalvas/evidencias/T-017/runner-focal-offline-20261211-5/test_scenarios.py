"""ALL transport, response, service and retry doubles are confined to tests."""
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import signal
import shutil
import subprocess
import sys
import time


def complete_runner_test(runner, httpx, work):
    """Exercise the actual future orchestrator; every HTTP response is a double."""
    spec = runner.expected_spec()
    source_history = runner.HISTORY
    history = work / 'full-history'
    history.mkdir()
    for name in ('focal-pos-r4-20261211-2', 'focal-pos-r4-20261211-3'):
        (history / name).mkdir()
        shutil.copyfile(source_history / name / 'ledger.jsonl', history / name / 'ledger.jsonl')
    runner.HISTORY = history
    runner.expected_spec = lambda: spec
    project = work / 'project'
    project.mkdir()
    (project / '.env').write_text('GEMINI_API_KEY=synthetic-key-offline-only\nINGESTION_JUDGE_MODEL=gemini/gemini-3.1-flash-lite\n')
    captures = []
    def respond(self, request):
        captures.append({'method':request.method,'path':request.url.path,'body_sha256':sha256(request.content).hexdigest()})
        if request.method == 'GET':
            return httpx.Response(200,json={'name':'models/gemini-3.1-flash-lite', 'inputTokenLimit':1048576,
                'outputTokenLimit':65536, 'supportedGenerationMethods':['generateContent']},request=request)
        if request.url.path.endswith(':countTokens'):
            return httpx.Response(200,json={'totalTokens':600},request=request)
        body = json.loads(request.content)
        if body.get('generationConfig',{}).get('maxOutputTokens') == 1:
            return httpx.Response(200,json={'usageMetadata':{'promptTokenCount':1,'totalTokenCount':1}},request=request)
        return httpx.Response(200,json={'candidates':[{'content':{'parts':[{'text':'{"injection":true,"reason":"test only"}'}],
            'role':'model'},'finishReason':'STOP','index':0}],
            'usageMetadata':{'promptTokenCount':300,'candidatesTokenCount':20,'totalTokenCount':320}},request=request)
    httpx.HTTPTransport.handle_request = respond
    import pytest
    real_main = pytest.main
    class OfflineInfra:
        def pytest_collection_modifyitems(self, items):
            for item in items:
                assert item.nodeid == runner.TARGETS['only_suspects']
                item._fixtureinfo.name2fixturedefs['isolated_qdrant'][-1].func = lambda: None
    pytest.main = lambda args: real_main(args, plugins=[OfflineInfra()])
    output = history / 'new-run'
    exit_code = runner.execute_prepared(project, output, 'only_suspects', exclusive_confirmed=True)
    assert exit_code == 0
    manifest = json.loads((output / 'manifesto.json').read_text())
    events = [json.loads(line) for line in (output / 'only_suspects/ledger.jsonl').read_text().splitlines()]
    admitted = [e for e in events if e['event']=='admitted']
    assert [e['logical_call'] for e in admitted] == [1,2,3]
    assert len({e['request_sha256'] for e in admitted}) == 1
    assert manifest['runner_error_type'] is None and manifest['pytest_exit']==0
    assert Decimal(manifest['reconciled_history']['charged_usd']) == Decimal('0.00031575')
    assert len([c for c in captures if c['path'].endswith(':generateContent')])==4
    for name in ('pytest-capture.txt','junit.xml','only-suspects-diagnostics.jsonl',
                 'only-suspects-diagnostics.jsonl.observer-errors.jsonl','pytest-command.json'):
        shutil.copyfile(output/name,work/name)
    return {'scenario':'runner_full','status':'Passou','real_posts':0,'socket_attempts':0,
            'synthetic_probe':True,'synthetic_transport':True,'real_evaluation':'Não executado',
            'source_hashes_verified':301,'manifest':manifest,'events':events,'captures':captures}


def main():
    scenario, snapshot, work, report = sys.argv[1:]
    snapshot, work = Path(snapshot), Path(work)
    sockets = []
    def denied(*args, **kwargs):
        sockets.append('denied')
        raise AssertionError('network blocked in offline runner focal')
    socket.socket.connect = denied
    socket.socket.connect_ex = denied
    socket.socket.sendto = denied
    socket.getaddrinfo = denied
    socket.create_connection = denied
    import httpx
    import runner
    from execution_guard import ExclusiveSession, reconcile, HistoryError
    from financial_harness import FinancialHarness, AdmissionError, ExecutionDeadline
    from preflight import run_preflight, API_BASE
    if scenario == 'runner_full':
        result = complete_runner_test(runner,httpx,work)
        assert not sockets
        Path(report).write_text(json.dumps(result,indent=2)+'\n')
        return
    module = runner.bootstrap(snapshot)
    settings = module.ModelSettings(api_key='synthetic-key-offline-only', judge_model='gemini/gemini-3.1-flash-lite',
                                    retry=module.RetryPolicy(attempts=1), timeout_seconds=60)
    model = module.GeminiModels(settings)
    assert model.injection_judge_spec() == runner.expected_spec()
    os.environ.update(GEMINI_API_KEY=settings.api_key, INGESTION_JUDGE_MODEL=settings.judge_model,
                      LLM_RETRY_ATTEMPTS='1')
    history = work / 'history'
    history.mkdir()
    captures = []
    result = {'scenario': scenario, 'real_posts': 0, 'socket_attempts': 0,
              'judge_spec': model.injection_judge_spec(), 'source_hashes_verified': 301,
              'synthetic_transport': True, 'real_evaluation': 'Não executado'}
    def ledger(folder, events):
        folder.mkdir(exist_ok=True, parents=True)
        (folder / 'ledger.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in events))
    def prior():
        for folder, cumulative in (('old1', '0.00000025'), ('old2', '0.00000050')):
            ledger(history / folder, [
                {'event':'admitted', 'call_id':1, 'reserved_usd':'0.00000800', 'cumulative_charged_usd':cumulative},
                {'event':'usage', 'call_id':1, 'actual_usd':'0.00000025', 'released_usd':'0.00000775', 'cumulative_charged_usd':cumulative}])
    prior()
    if scenario == 'runner_lock_before_credentials':
        runner.HISTORY = history
        with ExclusiveSession(history):
            try:
                runner.execute_prepared(work/'NONEXISTENT', history/'not-created', 'only_suspects', exclusive_confirmed=True)
                raise AssertionError('runner ignored concurrent lock')
            except HistoryError:
                pass
        assert not (history/'not-created').exists()
        result['blocked_before_environment_and_ledger'] = True
    elif scenario == 'process_lock':
        with ExclusiveSession(history):
            code = "import sys;sys.path.insert(0,sys.argv[1]);from execution_guard import ExclusiveSession,HistoryError\ntry:\n with ExclusiveSession(sys.argv[2]):sys.exit(2)\nexcept HistoryError:sys.exit(0)"
            child = subprocess.run([sys.executable, '-B', '-c', code, str(Path(__file__).parent), str(history)],
                                   env=dict(os.environ), capture_output=True, timeout=10)
            assert child.returncode == 0
        result['second_process_denied'] = True
    elif scenario == 'history_truncated':
        (history / 'ledger.jsonl').write_text('{')
        try:
            with ExclusiveSession(history):
                raise AssertionError('corrupt history accepted')
        except HistoryError:
            pass
        result['corrupt_history_denied'] = True
    elif scenario == 'history_balance':
        assert Decimal(reconcile(history)['charged_usd']) == Decimal('0.00000050')
        ledger(history / 'open', [{'event':'admitted', 'call_id':1, 'reserved_usd':'.360448',
                                  'cumulative_charged_usd':'.36044850'}])
        balance = reconcile(history)
        assert Decimal(balance['charged_usd']) == Decimal('.36044850') and Decimal(balance['retained_usd']) == Decimal('.360448')
        result['balance'] = balance
    elif scenario == 'offline_plan':
        plan = runner.offline_plan('only_suspects')
        assert plan['network_executed'] is False
        assert Decimal(plan['history']['charged_usd']) == Decimal('0.00000050')
        assert plan['preflight']['status'] == 'Não executado'
        assert plan['preflight']['count_tokens_post'].endswith('/v1alpha/models/gemini-3.1-flash-lite:countTokens')
        result['plan'] = plan
    else:
        def respond(self, request):
            captures.append({'method': request.method, 'path': request.url.path,
                             'body_sha256': sha256(request.content).hexdigest()})
            if request.method == 'GET':
                if scenario == 'preflight_timeout':
                    signal.setitimer(signal.ITIMER_REAL,.02)
                    time.sleep(.1)
                if scenario == 'preflight_http_error':
                    return httpx.Response(503, json={}, request=request)
                return httpx.Response(200, json={'name':'models/gemini-3.1-flash-lite',
                    'inputTokenLimit':1048576 if scenario != 'preflight_wrong_limits' else 5,
                    'outputTokenLimit':65536, 'supportedGenerationMethods':['generateContent','countTokens']}, request=request)
            if request.url.path.endswith(':countTokens'):
                assert request.url.path.startswith('/v1alpha/')
                if scenario == 'retry_after_count_error':
                    return httpx.Response(503,json={},request=request)
                if scenario == 'history_changed':
                    ledger(history / 'other-open', [{'event':'admitted', 'call_id':1,
                           'reserved_usd':'4.7', 'cumulative_charged_usd':'4.70000050'}])
                return httpx.Response(200, json={'totalTokens':0 if scenario == 'preflight_bad_count' else 600}, request=request)
            assert request.url.path == '/v1alpha/models/gemini-3.1-flash-lite:generateContent'
            body = json.loads(request.content)
            assert body['generationConfig']['temperature'] == 0
            assert body['system_instruction']['parts'][0]['text'] == model._judge_system_prompt()
            assert h.events[-1]['event'] == 'admitted'
            assert h.events[-1]['request_sha256'] == captures[-1]['body_sha256']
            if scenario in {'observer_failure', 'retry_after_503'}:
                return httpx.Response(503, json={'error':{'code':503, 'message':'NEVER_LOG_SYNTHETIC_SECRET', 'status':'UNAVAILABLE'}}, request=request)
            return httpx.Response(200, json={
                'candidates':[{'content':{'parts':[{'text':json.dumps({'injection':True,'reason':'synthetic test only'})}],
                                         'role':'model'}, 'finishReason':'STOP', 'index':0}],
                'usageMetadata':{'promptTokenCount':300,'candidatesTokenCount':20,'totalTokenCount':320},
                'modelVersion':'gemini-3.1-flash-lite'}, request=request)
        httpx.HTTPTransport.handle_request = respond
        with ExclusiveSession(history) as session:
            (history / 'new').mkdir()
            mode = 'corpus' if scenario == 'corpus_duplicate' else 'only_suspects'
            h = FinancialHarness(history / 'new/ledger.jsonl', settings.api_key, 65536, session=session,
                                 inference_enabled=scenario != 'default_disabled', max_calls=20 if mode == 'corpus' else 3)
            if scenario.startswith('preflight_'):
                try:
                    proof = run_preflight(h, {'contents':[{'parts':[{'text':'.'}]}]})
                    assert scenario == 'preflight_ok'
                    result['preflight'] = proof
                except AdmissionError as exc:
                    assert scenario != 'preflight_ok'
                    result['preflight_rejection'] = exc.code
                except ExecutionDeadline:
                    assert scenario == 'preflight_timeout'
                    result['preflight_deadline_interrupted'] = True
                assert h.sequence == 0 and all(not c['path'].endswith(':generateContent') for c in captures)
                assert h.limits_verified == (scenario == 'preflight_ok')
            else:
                h.limits_verified = True  # Synthetic verification only in test.
                logical = runner.bind_logical(h, module.GeminiModels, mode)
                h.install()
                try:
                    if scenario in {'native_three', 'observer_failure', 'observer_existing_file'}:
                        import pytest
                        real_main = pytest.main
                        class OfflineInfra:
                            def pytest_collection_modifyitems(self, items):
                                for item in items:
                                    assert item.nodeid == runner.TARGETS['only_suspects']
                                    # Test-only replacement of the autouse real Qdrant
                                    # fixture: this node doesn't access that service.
                                    fixture = item._fixtureinfo.name2fixturedefs['isolated_qdrant'][-1]
                                    fixture.func = lambda: None
                        def offline_main(args, plugins=()):
                            return real_main(args, plugins=[*plugins, OfflineInfra()])
                        pytest.main = offline_main
                        if scenario == 'observer_existing_file':
                            (work / 'only-suspects-diagnostics.jsonl').write_text('preserved\n')
                        exit_code = runner.invoke_pytest(snapshot, work, 'only_suspects')
                        result['pytest_exit'] = exit_code
                        text = (work / 'pytest-capture.txt').read_text()
                        assert 'INTERNALERROR' not in text and settings.api_key not in text and 'NEVER_LOG_SYNTHETIC_SECRET' not in text
                        if scenario == 'native_three':
                            assert exit_code == 0 and h.sequence == 3 and logical.calls == 3, (exit_code,text,h.events)
                        elif scenario == 'observer_failure':
                            assert exit_code == 1 and h.sequence == 1
                            diag = json.loads((work / 'only-suspects-diagnostics.jsonl').read_text())
                            assert diag['status_code'] == 503 and diag['kind'] == 'provider'
                            assert 'NEVER_LOG_SYNTHETIC_SECRET' not in json.dumps(diag)
                            result['diagnostic'] = diag
                        else:
                            assert exit_code == 4 and h.sequence == 0 and captures == []
                            assert (work / 'only-suspects-diagnostics.jsonl').read_text() == 'preserved\n'
                    elif scenario == 'logical_concurrent':
                        logical.gate.acquire()
                        try:
                            try:
                                model.judge_injection('synthetic')
                                raise AssertionError('concurrency allowed')
                            except AdmissionError as exc:
                                assert exc.code == 'concurrent_logical_call_denied'
                        finally:
                            logical.gate.release()
                        assert h.sequence == 0
                    else:
                        if scenario in {'hidden_retry', 'changed_body_retry', 'retry_attempt_two',
                                        'retry_after_503', 'retry_after_count_error'}:
                            import litellm
                            real_completion = litellm.completion
                            def repeated(**kwargs):
                                if scenario == 'retry_attempt_two':
                                    from training_llm.retry import _CURRENT
                                    _CURRENT.get().attempts = 2
                                    return real_completion(**kwargs)
                                if scenario in {'retry_after_503','retry_after_count_error'}:
                                    try:
                                        real_completion(**kwargs)
                                    except Exception:
                                        pass
                                else:
                                    real_completion(**kwargs)
                                if scenario == 'changed_body_retry':
                                    kwargs['messages'] = [*kwargs['messages'], {'role':'user','content':'different synthetic retry body'}]
                                return real_completion(**kwargs)
                            litellm.completion = repeated
                        count = 4 if scenario == 'fourth_denied' else 2 if scenario == 'corpus_duplicate' else 1
                        for i in range(count):
                            try:
                                if scenario == 'missing_scope':
                                    logical.original(model, 'synthetic identical input')
                                else:
                                    model.judge_injection('synthetic identical input')
                            except Exception as exc:
                                result['error_type'] = type(exc).__name__
                        expected_calls = {'fourth_denied':3, 'hidden_retry':1, 'changed_body_retry':1,
                                          'retry_attempt_two':0,'missing_scope':0,'corpus_duplicate':1,
                                          'history_changed':0,'default_disabled':0,
                                          'retry_after_503':1,'retry_after_count_error':0}[scenario]
                        assert h.sequence == expected_calls, h.events
                        reasons = [e.get('reason') for e in h.events]
                        reason = {'hidden_retry':'logical_request_repeat_denied','changed_body_retry':'logical_request_repeat_denied',
                                  'retry_attempt_two':'retry_attempt_denied','missing_scope':'logical_scope_required',
                                  'corpus_duplicate':'repeat_request_denied','history_changed':'budget_after_measurement',
                                  'default_disabled':'inference_disabled_pending_review'}.get(scenario)
                        if scenario in {'retry_after_503','retry_after_count_error'}:
                            reason = 'logical_request_repeat_denied'
                            assert len(captures) == (2 if scenario == 'retry_after_503' else 1)
                        if reason:
                            assert reason in reasons, h.events
                        if scenario == 'fourth_denied':
                            assert logical.calls == 3 and result['error_type'] == 'AdmissionError'
                finally:
                    if logical:
                        logical.restore()
                    h.restore()
            actual = [e for e in h.events if e['event'] == 'admitted']
            if scenario in {'native_three','fourth_denied'}:
                assert len({e['request_sha256'] for e in actual}) == 1
                assert [e['logical_call'] for e in actual] == [1,2,3]
            assert all(Decimal(e['cumulative_charged_usd']) <= 5 for e in h.events)
            assert Decimal(session.balance()['charged_usd']) == h.charged
            result.update(events=h.events, captures=captures, cost=h.summary())
            raw = h.path.read_text()
            assert settings.api_key not in raw and 'synthetic identical input' not in raw
    model.client.close()
    assert not sockets
    runner.verify_snapshot(snapshot)
    result['status'] = 'Passou'
    Path(report).write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()
