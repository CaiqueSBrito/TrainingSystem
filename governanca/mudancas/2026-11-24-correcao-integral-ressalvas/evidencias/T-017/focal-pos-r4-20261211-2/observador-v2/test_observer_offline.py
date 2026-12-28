"""Falhas sintéticas do observador, com rede bloqueada e sem credenciais."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def main():
    plugin = Path(__file__).resolve().parent
    results = []
    with tempfile.TemporaryDirectory(prefix='t017-observer-v2-') as directory:
        root = Path(directory)
        (root/'sitecustomize.py').write_text('''import socket
def denied(*args, **kwargs): raise AssertionError("network disabled")
socket.socket.connect = denied
socket.create_connection = denied
''')
        test = root/'packages/ingestion/tests/test_indexing.py'
        test.parent.mkdir(parents=True)
        for mode in ('http', 'missing', 'slots', 'attribute', 'write', 'write_all'):
            test.write_text('''from pathlib import Path
def test_ING_INJ_002_real_judge_only_suspects(monkeypatch):
    mode = MODE
    sentinel = "SENTINEL_NEVER_SERIALIZE"
    class InjectionJudgeError(ValueError):
        __slots__ = ()
        def __getattribute__(self, name):
            if mode == 'slots' and name == '__dict__':
                raise AttributeError(sentinel)
            if mode == 'attribute' and name in ('category', 'kind', 'status_code', 'retryable'):
                raise RuntimeError(sentinel)
            return super().__getattribute__(name)
    error = InjectionJudgeError(sentinel)
    error.kind = 'provider'
    if mode == 'http':
        error.status_code = 503
        error.retryable = True
    if mode in ('write', 'write_all'):
        original = Path.open
        def failed_write(path, *args, **kwargs):
            if args and args[0] == 'a' and (path.name == 'write.jsonl' or mode == 'write_all'):
                raise OSError(sentinel)
            return original(path, *args, **kwargs)
        monkeypatch.setattr(Path, 'open', failed_write)
    raise error from RuntimeError(sentinel)
'''.replace('MODE',repr(mode)))
            env = {k:os.environ[k] for k in ('PATH','LANG') if k in os.environ}
            env.update(PYTHONPATH=os.pathsep.join((str(root),str(plugin))),
                       PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',PYTHONDONTWRITEBYTECODE='1')
            sink = root/(mode+'.jsonl')
            command = [sys.executable,'-m','pytest','-q','--tb=no','-p','no:cacheprovider',
                       '-p','t017_observer','--t017-diagnostics',str(sink),
                       'packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects']
            run = subprocess.run(command,cwd=root,env=env,capture_output=True,text=True,timeout=30)
            assert run.returncode == 1 and '1 failed' in run.stdout, (mode,run.returncode,run.stdout,run.stderr)
            assert 'INTERNALERROR' not in run.stdout+run.stderr
            data = sink.read_text()
            errors = Path(str(sink)+'.observer-errors.jsonl').read_text()
            assert 'SENTINEL' not in data+errors+run.stdout+run.stderr
            record = json.loads(data) if data else None
            if mode in ('write', 'write_all'):
                assert record is None
                if mode == 'write':
                    assert json.loads(errors)['observer_error'] == {'kind':'capture_or_write','exception_type':'OSError'}
                else:
                    assert errors == ''
                assert 't017_observer_errors' in run.stdout
            else:
                assert record['exception_type'] == 'InjectionJudgeError'
                assert record['status_code'] == (503 if mode == 'http' else None)
                assert record['retryable'] == (True if mode == 'http' else None)
                if mode == 'attribute':
                    assert record['observer_error'] and record['kind'] is None
                else:
                    assert record['observer_error'] is None and record['kind'] == 'provider'
            results.append({'mode':mode,'pytest_exit':run.returncode,'internalerror':False,
                            'record':record,'observer_failure':json.loads(errors) if errors else None})
        # Recusar arquivo existente antes do caso, sem sobrescrever o registro.
        existing = sink.read_bytes()
        existing_errors = Path(str(sink)+'.observer-errors.jsonl').read_bytes()
        run = subprocess.run(command,cwd=root,env=env,capture_output=True,text=True,timeout=30)
        assert run.returncode == 4 and sink.read_bytes() == existing
        assert Path(str(sink)+'.observer-errors.jsonl').read_bytes() == existing_errors
        print(json.dumps({'status':'Passou','synthetic_test_failures_expected':len(results),
                          'inference_posts':0,'network':'denied','no_overwrite':True,'checks':results},
                         ensure_ascii=False,indent=2))


if __name__ == '__main__':
    main()
