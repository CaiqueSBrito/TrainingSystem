"""Somente GETs autenticados de metadados; nunca envia inferência.

Credenciais lidas do .env autorizado; respostas persistidas por lista branca.
Não exporta credenciais, não segue redirects e não repete requisições.
"""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
import json
import os
from pathlib import Path
import sys

import httpx


def main():
    root = Path.cwd()
    out = Path(__file__).resolve().parent
    snap = Path(sys.argv[1]).resolve()
    pre = out.parent / 'preflight-integrada-2026-12-04'
    expected = json.loads((pre / 'inventario.json').read_text())['source_hashes']
    assert len(expected) == 301
    assert all(sha256((snap / p).read_bytes()).hexdigest() == h for p, h in expected.items())
    archive_sha = sha256((pre / 'snapshot-codigo.tar.gz').read_bytes()).hexdigest()
    assert archive_sha == '4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a'
    sys.path[:0] = [str(snap)] + [str(p / 'src') for p in (snap / 'packages').iterdir() if (p / 'src').is_dir()]
    os.environ.update(LLM_RETRY_ATTEMPTS='1', LITELLM_LOG='ERROR')
    import training_llm
    from training_llm import ModelSettings, GeminiModels
    env_before = (root / '.env').read_bytes()
    settings = ModelSettings.from_env(root / '.env')
    assert settings.judge_model == 'gemini/gemini-3.1-flash-lite'
    assert settings.retry.attempts == 1
    model = GeminiModels(settings)
    spec = model.injection_judge_spec()
    model.client.close()
    assert spec == json.loads((pre / 'execucao/manifesto-execucao.json').read_text())['judge_spec']
    result = {'utc': datetime.now(timezone.utc).isoformat(), 'snapshot_sha256': archive_sha,
              'source_hashes_checked': len(expected), 'snapshot_status': 'Passou',
              'judge_model': settings.judge_model, 'judge_spec': spec,
              'retry_attempts': settings.retry.attempts, 'timeout_seconds': settings.timeout_seconds,
              'llm_origin': training_llm.__file__,
              'versions': {p: version(p) for p in ('litellm', 'google-genai', 'pydantic', 'pytest', 'ragas')},
              'metadata_timeout_seconds': 20, 'metadata_retries': 0, 'inference_posts': 0}
    calls = (
        ('gemini', 'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite',
         {'x-goog-api-key': settings.api_key},
         ('name', 'version', 'inputTokenLimit', 'outputTokenLimit', 'supportedGenerationMethods')),
        ('openrouter', 'https://openrouter.ai/api/v1/key',
         {'Authorization': 'Bearer ' + settings.openrouter_api_key},
         ('limit', 'limit_remaining', 'usage', 'usage_daily', 'usage_monthly', 'is_free_tier')),
    )
    with httpx.Client(timeout=20, follow_redirects=False, transport=httpx.HTTPTransport(retries=0)) as client:
        for provider, url, headers, fields in calls:
            entry = {'endpoint': url, 'utc': datetime.now(timezone.utc).isoformat()}
            try:
                response = client.get(url, headers=headers)
                entry['http_status'] = response.status_code
                if response.status_code == 200:
                    payload = response.json()
                    payload = payload.get('data', payload)
                    entry['returned_field_names'] = sorted(payload)
                    entry['metadata'] = {k: payload[k] for k in fields if k in payload}
            except Exception as exc:
                entry['exception_type'] = type(exc).__name__
                entry['http_status'] = None
            result[provider] = entry
    gemini = result['gemini'].get('metadata', {})
    max_input, max_output = gemini.get('inputTokenLimit'), gemini.get('outputTokenLimit')
    # Sem max_tokens explícito na configuração R4: reservar o limite inteiro
    # do modelo preserva a configuração. Não presume 512 tokens da razão como
    # limite do transporte, pois o schema não limita thinking ou JSON inválido.
    worst = (Decimal(max_input) * Decimal('0.25') + Decimal(max_output) * Decimal('1.50')) / 1000000 if max_input and max_output else None
    result['budget'] = {
        'status': 'Bloqueado', 'currency': 'USD', 'cumulative_limit': '5',
        'pricing_source': 'https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite',
        'pricing_checked_utc': result['utc'], 'price_per_million_input_text': '0.25',
        'price_per_million_output_including_thinking': '1.50',
        'reserve_per_judge_call_upper_bound': str(worst) if worst is not None else None,
        'reserve_for_20_calls_if_full_context': str(worst * 20) if worst is not None else None,
        'reserve_method': 'Limites integrais de entrada/saída do GET autenticado; sem alterar parâmetros da R4.',
        'gemini_actual_available_balance_usd': None,
        'openrouter_balance_is_gemini_balance': False,
        'admitted_inference_calls': 0, 'actual_inference_usage': [],
        'observed_inference_cost_usd': '0', 'cumulative_observed_inference_cost_usd': '0',
        'retained_unknown_cost_reserves_usd': '0',
        'zero_cost_reason': 'Nenhuma inferência ou sonda enviada; somente os dois GETs de metadados documentados.',
        'reason': 'O GET Gemini consultado não informa saldo financeiro da chave; saldo OpenRouter não financia o juiz Gemini fixado. Falta evidência do limite financeiro disponível no provedor efetivo antes de admitir a sonda.'}
    result['preservation'] = {
        'env_unchanged': env_before == (root / '.env').read_bytes(),
        'source_drift': [p for p, h in expected.items() if sha256((snap / p).read_bytes()).hexdigest() != h]}
    assert result['preservation'] == {'env_unchanged': True, 'source_drift': []}
    with (out / 'preflight-metadata.json').open('x') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
        stream.write('\n')
    print(json.dumps({'snapshot': result['snapshot_status'],
                      'metadata_http': {p: result[p]['http_status'] for p in ('gemini', 'openrouter')},
                      'budget': result['budget']['status'], 'inference_posts': 0}))


if __name__ == '__main__':
    main()
