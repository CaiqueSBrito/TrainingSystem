"""Verificação do observador com falhas sintéticas; nenhuma prova de produto."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    harness = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory(prefix='t017-observer-offline-') as directory:
        root = Path(directory)
        # Rede bloqueada no processo inteiro, antes do import pytest.
        (root / 'sitecustomize.py').write_text('''import socket
def denied(*args, **kwargs):
    raise AssertionError("network disabled in observer verification")
socket.socket.connect = denied
socket.socket.connect_ex = denied
socket.create_connection = denied
''')
        test = root / 'packages/ingestion/tests/test_indexing.py'
        test.parent.mkdir(parents=True)
        test.write_text('''import pytest
@pytest.mark.parametrize("mode", ["http", "missing", "hostile"])
def test_ING_INJ_002_real_judge_only_suspects(mode):
    secret_local = "SENTINEL_NOT_FOR_DIAGNOSTICS"
    class InjectionJudgeError(ValueError): pass
    error = InjectionJudgeError(secret_local)
    error.kind = "provider" if mode != "hostile" else secret_local
    if mode == "http":
        error.status_code = 503
        error.retryable = True
    elif mode == "hostile":
        error.status_code = True
        error.retryable = secret_local
    raise error from RuntimeError(secret_local)
''')
        # Parametrização muda nodeid. Três processos independentes mantêm o nó
        # exato esperado pelo filtro sem alterar o plugin para o teste.
        source = test.read_text().replace('@pytest.mark.parametrize("mode", ["http", "missing", "hostile"])\n', '')
        source = source.replace('def test_ING_INJ_002_real_judge_only_suspects(mode):',
                                'def test_ING_INJ_002_real_judge_only_suspects():\n    mode = MODE')
        outputs = []
        for mode in ('http', 'missing', 'hostile'):
            test.write_text(source.replace('MODE', repr(mode)))
            out = root / (mode + '.jsonl')
            env = {key: os.environ[key] for key in ('PATH', 'LANG', 'SYSTEMROOT') if key in os.environ}
            env.update(PYTHONPATH=os.pathsep.join((str(root), str(harness))),
                       PYTEST_DISABLE_PLUGIN_AUTOLOAD='1', PYTHONDONTWRITEBYTECODE='1')
            command = [sys.executable, '-m', 'pytest', '-q', '--tb=no', '-p', 'no:cacheprovider',
                       '-p', 't017_observer', '--t017-diagnostics', str(out),
                       'packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects']
            run = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=30)
            assert run.returncode == 1, (mode, run.returncode, run.stdout, run.stderr)
            records = [json.loads(line) for line in out.read_text().splitlines()]
            assert len(records) == 1
            record = records[0]
            assert set(record) == {'exception_type', 'kind', 'status_code', 'retryable', 'node', 'utc'}
            assert 'SENTINEL' not in out.read_text()
            assert record['exception_type'] == 'InjectionJudgeError'
            assert record['status_code'] == (503 if mode == 'http' else None)
            assert record['retryable'] == (True if mode == 'http' else None)
            assert record['kind'] == (None if mode == 'hostile' else 'provider')
            outputs.append({'mode': mode, 'pytest_exit': run.returncode, 'record': record})
        # Arquivo existente deve bloquear o harness antes de executar o caso.
        repeated = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=30)
        assert repeated.returncode != 0
        assert len(out.read_text().splitlines()) == 1
        print(json.dumps({'status': 'Passou', 'synthetic_failures_expected': 3,
                          'inference_posts': 0, 'network': 'denied',
                          'no_overwrite': True, 'checks': outputs}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
