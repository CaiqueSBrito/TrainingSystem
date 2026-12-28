"""Focal subprocesses, no real service, credentials, or network."""
from hashlib import sha256
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tarfile
import pytest

HERE = Path(__file__).resolve().parent
PRE = HERE.parent / 'preflight-integrada-2026-12-04'
SCENARIOS = ['native_three', 'fourth_denied', 'hidden_retry', 'changed_body_retry',
             'retry_attempt_two', 'missing_scope', 'corpus_duplicate', 'logical_concurrent',
             'process_lock', 'history_balance', 'history_truncated', 'history_changed',
             'preflight_ok', 'preflight_wrong_limits', 'preflight_bad_count', 'preflight_http_error',
             'observer_failure', 'observer_existing_file', 'offline_plan', 'default_disabled',
             'runner_full', 'runner_lock_before_credentials', 'preflight_timeout',
             'retry_after_503', 'retry_after_count_error']

@pytest.fixture(scope='session')
def snapshot(tmp_path_factory):
    snapshot = tmp_path_factory.mktemp('snapshot')
    archive = PRE / 'snapshot-codigo.tar.gz'
    assert sha256(archive.read_bytes()).hexdigest() == '4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a'
    with tarfile.open(archive) as stream:
        stream.extractall(snapshot, filter='data')
    expected = json.loads((PRE / 'inventario.json').read_text())['source_hashes']
    assert len(expected) == 301
    assert not (snapshot / '.env').exists()
    assert all(sha256((snapshot / p).read_bytes()).hexdigest() == h for p, h in expected.items())
    yield snapshot
    assert all(sha256((snapshot / p).read_bytes()).hexdigest() == h for p, h in expected.items())

@pytest.mark.parametrize('scenario', SCENARIOS)
def test_runner_snapshot(snapshot, tmp_path, scenario):
    report = tmp_path / 'result.json'
    env = {'PATH': str(Path(sys.executable).parent), 'HOME': str(tmp_path), 'LANG': 'C.UTF-8',
           'PYTEST_DISABLE_PLUGIN_AUTOLOAD': '1', 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1',
           'LITELLM_LOG': 'ERROR'}
    child = subprocess.run([sys.executable, '-B', str(HERE / 'test_scenarios.py'), scenario,
                            str(snapshot), str(tmp_path), str(report)], cwd=tmp_path,
                           env=env, capture_output=True, timeout=45)
    assert child.returncode == 0, child.stdout.decode() + child.stderr.decode()
    data = json.loads(report.read_text())
    assert data['status'] == 'Passou' and data['socket_attempts'] == 0 and data['real_posts'] == 0
    result = Path(os.environ['T017_RUNNER_RESULTS'])
    result.mkdir(exist_ok=True)
    with (result / (scenario + '.json')).open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
    for name in ('pytest-capture.txt', 'junit.xml', 'only-suspects-diagnostics.jsonl',
                 'only-suspects-diagnostics.jsonl.observer-errors.jsonl', 'pytest-command.json'):
        if (tmp_path / name).exists():
            shutil.copyfile(tmp_path / name, result / (scenario + '-' + name))
