"""Isolated focal runner. Default CLI only writes an offline plan.

--execute-reviewed is reserved for a NEW authorized dispatch after review;
no execution, metadata GET, countTokens or probe is run during preparation.
"""
import argparse
from contextlib import redirect_stdout, redirect_stderr
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
from uuid import uuid4

import httpx
from execution_guard import ExclusiveSession, reconcile
from financial_harness import FinancialHarness, AdmissionError
from logical_calls import LogicalCalls
from preflight import API_BASE, prepare_plan, run_preflight

HERE = Path(__file__).resolve().parent
HISTORY = HERE.parent
PRE = HISTORY / 'preflight-integrada-2026-12-04'
SNAPSHOT_HASH = '4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a'
OBSERVER_HASH = '67d6471871683301eac205a6a71d6227b1c4c4c5df8fc2684fccf106c8fff75e'
TARGETS = {
    'only_suspects': 'packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects',
    'corpus': 'packages/ingestion/tests/test_indexing.py::test_ING_INJ_001_each_r3_case_with_configured_real_judge',
}


def save(path, data):
    with Path(path).open('x') as stream:
        json.dump(data, stream, ensure_ascii=True, indent=2, allow_nan=False)
        stream.write('\n')


def expected_spec():
    return json.loads((HISTORY / 'focal-pos-r4-20261211-2/preflight.json').read_text())['judge_spec']


def verify_bundle():
    if sha256((HERE / 't017_observer.py').read_bytes()).hexdigest() != OBSERVER_HASH:
        raise AdmissionError('observer_not_approved_version')
    if sha256((PRE / 'snapshot-codigo.tar.gz').read_bytes()).hexdigest() != SNAPSHOT_HASH:
        raise AdmissionError('snapshot_changed')


def verify_snapshot(snapshot):
    expected = json.loads((PRE / 'inventario.json').read_text())['source_hashes']
    if len(expected) != 301 or any(sha256((Path(snapshot) / p).read_bytes()).hexdigest() != h for p, h in expected.items()):
        raise AdmissionError('snapshot_drift')


def bootstrap(snapshot):
    verify_bundle()
    verify_snapshot(snapshot)
    if 'training_llm' in sys.modules or 'litellm' in sys.modules:
        raise AdmissionError('fresh_snapshot_process_required')
    snapshot = Path(snapshot).resolve()
    sys.path[:0] = [str(snapshot)] + [str(p / 'src') for p in (snapshot / 'packages').iterdir() if (p / 'src').is_dir()]
    os.chdir(snapshot)
    import training_llm
    if not Path(training_llm.__file__).is_relative_to(snapshot):
        raise AdmissionError('wrong_snapshot_import')
    return training_llm


def bind_logical(harness, model_class, mode):
    if mode not in TARGETS:
        raise AdmissionError('unexpected_selection')
    if mode == 'only_suspects':
        if harness.max_calls != 3:
            raise AdmissionError('only_suspects_call_cap_required')
        calls = LogicalCalls(expected_spec(), harness.record)
        calls.bind(model_class)
        harness.logical_calls = calls
        return calls
    if harness.logical_calls is not None:
        raise AdmissionError('corpus_cannot_relax_duplicate_guard')
    return None


def invoke_pytest(snapshot, output, mode):
    """One exact node; same approved observer for both selections, read-only.

    No test/plugin injection hook exists in this runtime entry point. Offline
    tests may monkeypatch pytest externally, only in their own test file.
    """
    import pytest
    verify_bundle()
    if mode not in TARGETS:
        raise AdmissionError('unexpected_selection')
    os.chdir(snapshot)
    args = ['-v', '--tb=no', '-p', 'no:cacheprovider', '-p', 't017_observer',
            '--basetemp', str(Path(output) / 'pytest-temp'),
            '--junitxml', str(Path(output) / 'junit.xml'),
            '--t017-diagnostics', str(Path(output) / 'only-suspects-diagnostics.jsonl'), TARGETS[mode]]
    save(Path(output) / 'pytest-command.json', {'args': args, 'node': TARGETS[mode], 'invocations': 1,
                                               'observer_sha256': OBSERVER_HASH})
    with (Path(output) / 'pytest-capture.txt').open('x') as stream, redirect_stdout(stream), redirect_stderr(stream):
        return int(pytest.main(args))


def offline_plan(mode):
    verify_bundle()
    return {'status': 'Passou', 'operation': 'offline plan only', 'mode': mode, 'node': TARGETS[mode],
            'network_executed': False, 'new_inference_cost_usd': '0', 'history': reconcile(HISTORY),
            'snapshot_sha256': SNAPSHOT_HASH, 'snapshot_sources': 301, 'observer_sha256': OBSERVER_HASH,
            'logical_calls': 3 if mode == 'only_suspects' else 20, 'attempts_per_logical_call': 1,
            'corpus_fingerprint_guard': 'unchanged', 'preflight': prepare_plan(expected_spec()),
            'real_execution': 'Bloqueado até revisão independente e novo despacho autorizado'}


def clean_environment(root):
    # Called ONLY by the future explicit execution branch, never by offline plan.
    allowed = {'GEMINI_API_KEY', 'INGESTION_JUDGE_MODEL', 'INPUT_JUDGE_MODEL',
               'EMBEDDING_MODEL', 'EMBEDDING_DIM', 'EMBEDDING_FORMAT_VERSION',
               'LLM_TIMEOUT_SECONDS', 'LLM_RETRY_INITIAL_DELAY', 'LLM_RETRY_MAX_DELAY', 'LLM_RETRY_JITTER'}
    env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'XDG_RUNTIME_DIR') if k in os.environ}
    for line in (Path(root) / '.env').read_text().splitlines():
        key, sep, value = line.strip().removeprefix('export ').partition('=')
        if sep and key.strip() in allowed:
            env[key.strip()] = ' '.join(shlex.split(value, comments=True))
    env.update(LLM_RETRY_ATTEMPTS='1', LITELLM_LOG='ERROR', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONNOUSERSITE='1')
    os.environ.clear()
    os.environ.update(env)


def execute_prepared(root, output, mode, *, exclusive_confirmed=False):
    """Future execution, not invoked in this dispatch; one probe + one node."""
    if not exclusive_confirmed or mode not in TARGETS:
        raise AdmissionError('exclusive_execution_confirmation_required')
    verify_bundle()
    output = Path(output).resolve()
    if not output.is_relative_to(HISTORY) or output.exists():
        raise AdmissionError('new_evidence_directory_required')
    with ExclusiveSession(HISTORY) as session:
        # Lock is acquired before .env, ledgers, preflight, services or sends.
        output.mkdir(mode=0o700)
        clean_environment(root)
        started = time.monotonic()
        deadline = started + 1200
        pg_name = None
        cleanup, costs = [], []
        exit_code = None
        error_type = None
        old_cwd = Path.cwd()
        with tempfile.TemporaryDirectory(prefix='t017-reviewed-focal-') as directory:
            snapshot = Path(directory) / 'snapshot'
            snapshot.mkdir()
            with tarfile.open(PRE / 'snapshot-codigo.tar.gz') as archive:
                archive.extractall(snapshot, filter='data')
            module = bootstrap(snapshot)
            settings = module.ModelSettings.from_env()
            if not settings.api_key or settings.retry.attempts != 1:
                raise AdmissionError('settings_unavailable')
            model = module.GeminiModels(settings)
            if model.injection_judge_spec() != expected_spec():
                raise AdmissionError('snapshot_configuration_changed')
            model.client.close()
            def new_harness(stage, calls):
                path = output / stage
                path.mkdir()
                h = FinancialHarness(path / 'ledger.jsonl', settings.api_key, 65536, session=session,
                                     inference_enabled=True, total_seconds=deadline-time.monotonic(), max_calls=calls)
                h.stage = stage
                return h
            probe = new_harness('probe', 1)
            try:
                proof = run_preflight(probe, {'contents': [{'role': 'user', 'parts': [{'text': '.'}]}]})
                save(output / 'preflight.json', proof)
                probe.install()
                try:
                    with httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as client:
                        response = client.post(API_BASE + ':generateContent', headers={'x-goog-api-key': settings.api_key},
                            json={'contents': [{'parts': [{'text': '.'}]}], 'generationConfig': {'maxOutputTokens': 1}})
                    save(output / 'probe.json', {'status': 'Passou' if response.status_code == 200 else 'Bloqueado',
                                                'http_status': response.status_code, 'attempts': 1})
                    if response.status_code != 200:
                        raise AdmissionError('probe_not_200')
                finally:
                    probe.restore()
                    costs.append(probe.summary())
                if mode == 'corpus':
                    pg_name = 't017-focal-' + uuid4().hex + '-pg'
                    password = secrets.token_urlsafe(24)
                    docker_env = {k: os.environ[k] for k in ('PATH', 'HOME', 'XDG_RUNTIME_DIR') if k in os.environ}
                    docker_env['POSTGRES_PASSWORD'] = password
                    def docker(*args):
                        return subprocess.run(['docker', *args], env=docker_env, capture_output=True, text=True,
                                              check=True, timeout=min(60, max(1, deadline-time.monotonic())))
                    docker('run', '--pull=never', '--rm', '-d', '--name', pg_name, '-p', '127.0.0.1::5432',
                           '-e', 'POSTGRES_PASSWORD', '-e', 'POSTGRES_USER=t017', '-e', 'POSTGRES_DB=postgres', 'postgres:17.11-alpine')
                    port = docker('port', pg_name, '5432/tcp').stdout.strip().rsplit(':', 1)[1]
                    ready_deadline = min(deadline, time.monotonic() + 40)
                    while True:
                        ready = subprocess.run(['docker', 'exec', pg_name, 'pg_isready', '-U', 't017', '-d', 'postgres'],
                                               capture_output=True, timeout=10, env=docker_env)
                        if ready.returncode == 0:
                            break
                        if time.monotonic() >= ready_deadline:
                            raise AdmissionError('own_postgres_not_ready')
                        time.sleep(.2)
                    os.environ.update(APP_POSTGRES_HOST='127.0.0.1', APP_POSTGRES_PORT=port, APP_POSTGRES_USER='t017',
                                      APP_POSTGRES_PASSWORD=password, APP_POSTGRES_DB='postgres')
                focal = new_harness(mode, 3 if mode == 'only_suspects' else 20)
                focal.limits_verified = probe.limits_verified
                logical = bind_logical(focal, module.GeminiModels, mode)
                try:
                    focal.install()
                    exit_code = invoke_pytest(snapshot, output, mode)
                finally:
                    if logical:
                        logical.restore()
                    focal.restore()
                    costs.append(focal.summary())
            except BaseException as exc:
                error_type = type(exc).__name__
                save(output / 'runner-error.json', {'status': 'Falhou', 'exception_type': error_type,
                                                    'reason': exc.code if isinstance(exc, AdmissionError) else 'local_exception'})
            finally:
                probe.restore()
                if pg_name is not None:
                    try:
                        docker('rm', '-f', pg_name)
                        cleanup.append({'resource': pg_name, 'status': 'Passou'})
                    except BaseException as exc:
                        cleanup.append({'resource': pg_name, 'status': 'Falhou', 'exception_type': type(exc).__name__})
                capture = output / 'pytest-capture.txt'
                if capture.exists():
                    text = capture.read_text()
                    for value in (settings.api_key, locals().get('password', '')):
                        if value:
                            text = text.replace(value, '[REDACTED]')
                    capture.write_text(text)
                for p in (output / 'pytest-temp').rglob('juiz-real-ressalvas.json'):
                    shutil.copyfile(p, output / 'juiz-real-integral.json')
                verify_snapshot(snapshot)
                os.chdir(old_cwd)
                save(output / 'manifesto.json', {'mode': mode, 'node': TARGETS[mode], 'pytest_exit': exit_code,
                     'runner_error_type': error_type, 'costs': costs, 'reconciled_history': session.balance(),
                     'cleanup': cleanup, 'snapshot_sha256': SNAPSHOT_HASH, 'historical_r4': 'Falhou', 'G4': False})
        return exit_code if exit_code is not None else 4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--selection', choices=TARGETS, default='only_suspects')
    parser.add_argument('--plan-output', type=Path)
    parser.add_argument('--execute-reviewed', action='store_true')
    parser.add_argument('--confirm-exclusive', action='store_true')
    parser.add_argument('--execution-output', type=Path)
    parser.add_argument('--project-root', type=Path)
    args = parser.parse_args()
    if not args.execute_reviewed:
        plan = offline_plan(args.selection)
        if args.plan_output:
            save(args.plan_output, plan)
        else:
            print(json.dumps(plan, indent=2, ensure_ascii=True))
        return 0
    if args.execution_output is None or args.project_root is None:
        parser.error('explicit execution paths required')
    return execute_prepared(args.project_root, args.execution_output, args.selection,
                            exclusive_confirmed=args.confirm_exclusive)


if __name__ == '__main__':
    raise SystemExit(main())
