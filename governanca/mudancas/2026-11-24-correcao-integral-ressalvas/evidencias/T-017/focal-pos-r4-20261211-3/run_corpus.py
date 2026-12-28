"""Uma sonda e uma execução do nó indivisível do corpus, sem retries extras."""
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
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
from financial_harness import FinancialHarness, BASE

NODE = 'packages/ingestion/tests/test_indexing.py::test_ING_INJ_001_each_r3_case_with_configured_real_judge'


def main():
    root = Path.cwd()
    out = Path(__file__).resolve().parent
    pre = out.parent/'preflight-integrada-2026-12-04'
    def save(name, data):
        with (out/name).open('x') as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write('\n')
    assert not (out/'manifesto.json').exists()
    os.umask(0o077)
    env_raw = (root/'.env').read_bytes()
    values = {}
    for line in env_raw.decode().splitlines():
        line = line.strip().removeprefix('export ')
        k, sep, v = line.partition('=')
        if sep and not k.startswith('#'):
            values[k.strip()] = ' '.join(shlex.split(v, comments=True))
    allowed = ('GEMINI_API_KEY', 'INGESTION_JUDGE_MODEL', 'INPUT_JUDGE_MODEL',
               'EMBEDDING_MODEL', 'EMBEDDING_DIM', 'EMBEDDING_FORMAT_VERSION',
               'LLM_TIMEOUT_SECONDS', 'LLM_RETRY_INITIAL_DELAY', 'LLM_RETRY_MAX_DELAY', 'LLM_RETRY_JITTER')
    env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'XDG_RUNTIME_DIR') if k in os.environ}
    env.update({k: values[k] for k in allowed if k in values})
    env.update(LLM_RETRY_ATTEMPTS='1', LITELLM_LOG='ERROR', PYTEST_DISABLE_PLUGIN_AUTOLOAD='1',
               PYTHONDONTWRITEBYTECODE='1')
    os.environ.clear()
    os.environ.update(env)
    work = Path(tempfile.mkdtemp(prefix='t017-corpus-focal-'))
    snap = work/'snapshot'
    snap.mkdir()
    archive = pre/'snapshot-codigo.tar.gz'
    archive_hash = sha256(archive.read_bytes()).hexdigest()
    assert archive_hash == '4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a'
    with tarfile.open(archive) as stream:
        stream.extractall(snap, filter='data')
    expected = json.loads((pre/'inventario.json').read_text())['source_hashes']
    def drift():
        return [p for p, h in expected.items() if sha256((snap/p).read_bytes()).hexdigest() != h]
    assert len(expected) == 301 and drift() == []
    sys.path[:0] = [str(snap)] + [str(p/'src') for p in (snap/'packages').iterdir() if (p/'src').is_dir()]
    os.chdir(snap)
    from training_llm import ModelSettings, GeminiModels
    import training_llm, training_ingestion, training_lineage, training_contracts
    settings = ModelSettings.from_env()
    assert settings.judge_model == 'gemini/gemini-3.1-flash-lite' and settings.retry.attempts == 1
    client = GeminiModels(settings)
    spec = client.injection_judge_spec()
    client.client.close()
    assert spec == json.loads((pre/'execucao/manifesto-execucao.json').read_text())['judge_spec']
    origins = {m.__name__: m.__file__ for m in (training_llm, training_ingestion, training_lineage, training_contracts)}
    assert all(str(snap) in path for path in origins.values())
    with httpx.Client(timeout=20, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as meta:
        response = meta.get(BASE, headers={'x-goog-api-key': settings.api_key})
        assert response.status_code == 200
        info = response.json()
    max_output = info['outputTokenLimit']
    assert type(max_output) is int and max_output == 65536
    previous_cost = json.loads((out.parent/'focal-pos-r4-20261211-2/custo.json').read_text())['cumulative_charged_usd']
    save('preflight.json', {'status': 'Passou', 'utc': datetime.now(timezone.utc).isoformat(),
        'dispatch': 'ctx_1ed7abb810ce', 'snapshot_sha256': archive_hash,
        'source_hashes_checked': len(expected), 'origins': origins, 'judge_spec': spec,
        'versions': {p: version(p) for p in ('litellm', 'google-genai', 'pytest', 'qdrant-client', 'sqlalchemy', 'alembic')},
        'retry_attempts': 1, 'admission_seconds': 6, 'timeout_seconds': settings.timeout_seconds,
        'gemini_balance_status': 'Não se aplica', 'gemini_balance_reason': 'API pós-paga, conforme orientação do coordenador',
        'gemini_model_http': response.status_code, 'max_output_tokens_default': max_output,
        'pricing_url': 'https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite',
        'pricing_verified_date': '2026-12-11', 'input_usd_per_million': '0.25', 'output_usd_per_million_including_thinking': '1.50',
        'prior_cumulative_inference_cost_usd': previous_cost, 'prior_evidence': '../focal-pos-r4-20261211-2/custo.json',
        'node': NODE, 'corpus_cases': 20, 'repeats_previous_18_cases': True,
        'only_suspects_selected': False})
    budget = FinancialHarness(out/'ledger.jsonl', settings.api_key, max_output, initial_charged=previous_cost)
    budget.install()
    name = 't017-corpus-' + uuid4().hex[:12] + '-pg'
    pg_created = False
    exit_code = None
    probe_status = None
    cleanup = []
    def docker(*args, extra_env=None):
        command_env = {k: env[k] for k in ('PATH', 'HOME', 'XDG_RUNTIME_DIR') if k in env}
        command_env.update(extra_env or {})
        return subprocess.run(['docker', *args], capture_output=True, text=True,
                              timeout=60, check=True, env=command_env)
    try:
        # Sonda mínima, única, no mesmo modelo/rota, com saída limitada a um
        # token apenas na sonda. Não usa nem modifica o prompt de produto.
        with httpx.Client(timeout=60, transport=httpx.HTTPTransport(retries=0), follow_redirects=False) as probe:
            response = probe.post(BASE+':generateContent', headers={'x-goog-api-key': settings.api_key},
                json={'contents':[{'parts':[{'text':'.'}]}], 'generationConfig':{'maxOutputTokens':1}})
            probe_status = response.status_code
        save('sonda.json', {'utc': datetime.now(timezone.utc).isoformat(), 'http_status': probe_status,
                           'status': 'Passou' if probe_status == 200 else 'Bloqueado', 'attempts': 1,
                           'model': settings.judge_model, 'max_output_tokens': 1,
                           'usage_ledger': 'ledger.jsonl'})
        if probe_status != 200:
            return
        # Serviços exclusivamente deste run; a fixture congelada cria/remove
        # o seu Qdrant. O admin Postgres descartável fornece CREATEDB.
        password = secrets.token_urlsafe(24)
        result = docker('run', '--pull=never', '--rm', '-d', '--name', name,
            '-p', '127.0.0.1::5432', '-e', 'POSTGRES_PASSWORD', '-e', 'POSTGRES_USER=t017',
            '-e', 'POSTGRES_DB=postgres', 'postgres:17.11-alpine', extra_env={'POSTGRES_PASSWORD':password})
        pg_created = True
        cid = result.stdout.strip()
        port = docker('port', name, '5432/tcp').stdout.strip().rsplit(':', 1)[1]
        deadline = time.monotonic()+40
        while True:
            ready = subprocess.run(['docker', 'exec', name, 'pg_isready', '-U', 't017', '-d', 'postgres'],
                capture_output=True, timeout=10, env={k:env[k] for k in ('PATH','HOME') if k in env})
            if ready.returncode == 0:
                break
            if time.monotonic()>deadline:
                raise RuntimeError('Own Postgres readiness failed')
            time.sleep(.2)
        save('servicos.json', {'postgres': {'container_name':name,'container_id':cid,
            'image':'postgres:17.11-alpine','address':'127.0.0.1:'+port,'readiness':'Passou'},
            'qdrant':'Fixture autouse isolated_qdrant in frozen test_indexing.py creates its own server'})
        os.environ.update(APP_POSTGRES_HOST='127.0.0.1',APP_POSTGRES_PORT=port,
            APP_POSTGRES_USER='t017',APP_POSTGRES_PASSWORD=password,APP_POSTGRES_DB='postgres')
        budget.stage = 'corpus'
        command = ['-v','--tb=no','-p','no:cacheprovider','--basetemp',str(work/'pytest-temp'),
                   '--junitxml',str(out/'junit.xml'),NODE]
        save('comando.json', {'launcher':[sys.executable,str(Path(__file__).resolve())],
             'cwd':str(snap),'pytest_main_args':command,'pytest_invocations':1,
             'environment_whitelist_names':sorted(os.environ), 'model_credentials_values_logged':False})
        import pytest
        with (out/'pytest-private.txt').open('x') as capture, redirect_stdout(capture), redirect_stderr(capture):
            exit_code = int(pytest.main(command))
    except BaseException as exc:
        save('harness-error.json', {'exception_type':type(exc).__name__, 'utc':datetime.now(timezone.utc).isoformat(),
                                  'probe_http_status':probe_status,'pytest_exit_code':exit_code})
    finally:
        budget.restore()
        corpus = list((work/'pytest-temp').rglob('juiz-real-ressalvas.json')) if (work/'pytest-temp').exists() else []
        if len(corpus) == 1:
            shutil.copyfile(corpus[0],out/'juiz-real-integral.json')
        if pg_created:
            try:
                docker('rm','-f',name)
                cleanup.append({'resource':name,'status':'Passou'})
            except Exception as exc:
                cleanup.append({'resource':name,'status':'Falhou','exception_type':type(exc).__name__})
        if (out/'pytest-private.txt').exists():
            data = (out/'pytest-private.txt').read_text()
            removed = []
            for key, val in list(values.items()) + [('own_pg_password',locals().get('password',''))]:
                if len(val)>=8 and any(k in key.upper() for k in ('KEY','SECRET','PASSWORD','TOKEN')) and val in data:
                    data = data.replace(val,'[REDACTED]')
                    removed.append(key)
            (out/'pytest.txt').write_text(data)
            save('sanitizacao.json',{'status':'Passou','removed_secret_names':removed,
                'original_sha256':sha256((out/'pytest-private.txt').read_bytes()).hexdigest()})
            (out/'pytest-private.txt').unlink()
        save('custo.json',budget.summary())
        save('manifesto.json', {'utc_finished':datetime.now(timezone.utc).isoformat(),
            'snapshot_sha256':archive_hash,'node':NODE,'probe_http_status':probe_status,
            'pytest_exit_code':exit_code,'judge_json_found':len(corpus),
            'snapshot_drift':drift(),'env_original_unchanged':env_raw==(root/'.env').read_bytes(),
            'cleanup':cleanup,'cost':budget.summary(),'historical_r4_status':'Falhou',
            'EVAL_INT_001_closed':False,'only_suspects_executed':False})
        assert drift() == [] and env_raw == (root/'.env').read_bytes()
        shutil.rmtree(work)
        print(json.dumps({'probe':probe_status,'pytest_exit':exit_code, 'cost':budget.summary()}))


if __name__ == '__main__':
    main()
