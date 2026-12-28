"""Fresh-process focal tests. Duplicates exist only in these test files."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from hashlib import sha256

import pytest

HERE = Path(__file__).resolve().parent
PRE = HERE.parent / 'preflight-integrada-2026-12-04'
SCENARIOS = [
    'historical_import', 'historical_route', 'corrected_boundary',
    'budget_before_count', 'input_window_exceeded', 'measurement_failure',
    'invalid_timeout', 'unexpected_route', 'default_disabled',
    'missing_usage', 'thinking_usage', 'transport_failure',
    'malformed_history', 'unsettled_history', 'exclusive_lock',
    'async_denied', 'finite_deadline', 'concurrent_call', 'call_cap', 'repeat_denied',
    'hard_deadline', 'limits_unverified', 'history_changed_before_send',
]


@pytest.fixture(scope='session')
def snapshot(tmp_path_factory):
    work = tmp_path_factory.mktemp('snapshot')
    archive = PRE / 'snapshot-codigo.tar.gz'
    assert sha256(archive.read_bytes()).hexdigest() == '4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a'
    with tarfile.open(archive) as stream:
        stream.extractall(work, filter='data')
    expected = json.loads((PRE / 'inventario.json').read_text())['source_hashes']
    assert len(expected) == 301
    assert all(sha256((work / p).read_bytes()).hexdigest() == h for p, h in expected.items())
    assert not (work / '.env').exists()
    yield work
    assert all(sha256((work / p).read_bytes()).hexdigest() == h for p, h in expected.items())


@pytest.mark.parametrize('scenario', SCENARIOS)
def test_real_snapshot_to_send_boundary(snapshot, tmp_path, scenario):
    report = tmp_path / 'result.json'
    env = {'PATH': str(Path(sys.executable).parent), 'HOME': str(tmp_path),
           'LANG': 'C.UTF-8', 'LITELLM_LOG': 'ERROR',
           'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONNOUSERSITE': '1'}
    result = subprocess.run([sys.executable, '-B', str(HERE / 'test_runtime_scenarios.py'),
                             scenario, str(snapshot), str(tmp_path), str(report)],
                            cwd=tmp_path, env=env, capture_output=True, timeout=40)
    assert result.returncode == 0, result.stdout.decode() + result.stderr.decode()
    data = json.loads(report.read_text())
    assert data['status'] == 'Passou'
    assert data['socket_attempts'] == 0
    assert data['paid_calls'] == 0
    results = Path(os.environ['T017_OFFLINE_RESULTS'])
    results.mkdir(exist_ok=True)
    target = results / (scenario + '.json')
    with target.open('x') as stream:
        json.dump(data, stream, indent=2)
        stream.write('\n')
