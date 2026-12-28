"""Preflight T-049 sem inferência, sem cliente de modelo e sem POST.

Lê o .env sem exportar credenciais. Consome os GETs públicos já capturados.
Uma nova execução deste arquivo continua incapaz de enviar inferência.
"""
from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json

from dotenv import dotenv_values
from training_contracts import InputVerdict
from training_generation import load_prompts
from training_generation.agents import _strict_json_schema
from training_generation.fallback import provider_policy
from training_generation.settings import GenerationSettings
from evals.runner_ressalvas import EvalJudgeConfig, load_dataset_spec
from evals.runner_geracao import load_generation_dataset, load_verified_artifact

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
CHANGE = OUT.parent.parent.parent
OLD = ROOT / 'governanca/mudancas/2026-11-24-pipeline-chat-rag/evidencias'
RETRIEVAL = ROOT / 'governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-015'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(name, value):
    path = OUT / name
    with path.open('x') as f:
        json.dump(value, f, indent=2, ensure_ascii=False)
        f.write('\n')


def inventory():
    paths = []
    for directory in ('packages', 'apps', 'evals'):
        paths += [p for p in (ROOT / directory).rglob('*')
                  if p.is_file() and p.suffix in {'.py', '.json', '.toml', '.tsx', '.ts'}
                  and not any(x in p.parts for x in ('node_modules', '.next', '__pycache__'))]
    paths += [ROOT / 'uv.lock', ROOT / 'pyproject.toml']
    paths += list((OUT.parent / 'casos-propostos').glob('*'))
    paths += list((OUT.parent / 'proposta-f07-e2-fail-closed').glob('*'))
    paths += [p for p in RETRIEVAL.glob('*.json')]
    paths += [OLD / 'T-022/faithfulness-real-r2.json', OLD / 'T-022/artefato-r2-lineage.json']
    return {str(p.relative_to(ROOT)): digest(p) for p in paths if p.is_file()}


before = inventory()
save('preservados-entrada.json', before)
env = dict(dotenv_values(ROOT / '.env'))
env_digest = digest(ROOT / '.env')  # Somente em memória; não persistir hash de segredos.
versions = {k: version(k) for k in ('ragas', 'litellm', 'google-adk', 'google-genai',
                                  'instructor', 'pydantic', 'httpx')}
schema = _strict_json_schema(InputVerdict)
save('schema-input-verdict.json', schema)
schema_bytes = json.dumps(schema, sort_keys=True, ensure_ascii=False).encode()
prompts = load_prompts()
spec, dataset_hash = load_dataset_spec(ROOT / 'evals/datasets/ressalvas/dataset.json')
generation_spec, generation_hash = load_generation_dataset()
catalog = json.loads((OUT / 'catalogo/modelo.json').read_text())['data']
zdr = json.loads((OUT / 'catalogo/zdr.json').read_text())['data']
model_id = 'google/gemini-3.1-flash-lite'
route = 'google-vertex/global'
matches = [e for e in catalog['endpoints'] if e['model_id'] == model_id and e['tag'] == route]
zdr_matches = [e for e in zdr if e['model_id'] == model_id and e['tag'] == route]
assert len(matches) == len(zdr_matches) == 1
endpoint, privacy = matches[0], zdr_matches[0]
strict_zdr = privacy.get('safety_retention') is False
policy = provider_policy()
assert policy == {'only': [route], 'allow_fallbacks': False, 'require_parameters': True,
                  'data_collection': 'deny', 'zdr': True}
raw_status = 'Passou'
try:
    GenerationSettings.from_mapping(env)
except Exception as exc:
    raw_status = 'Bloqueado'
    raw_error = {'exception_class': type(exc).__name__, 'setting': getattr(exc, 'setting', None)}
isolated = dict(env, PROMPT_SOURCE='offline', GEMINI_OPENROUTER_FALLBACK_ENABLED='true',
                OPENROUTER_FALLBACK_DATA_COLLECTION='deny', OPENROUTER_FALLBACK_REQUIRE_ZDR='true',
                OPENROUTER_FALLBACK_ALLOW_PROVIDERS=route)
settings = GenerationSettings.from_mapping(isolated)
judge = EvalJudgeConfig.from_mapping(env)
assert judge.judge_model == 'openrouter/openai/gpt-6.1-sol' and not judge.is_candidate

save('preflight.json', {
    'timestamp_utc': datetime.now(timezone.utc).isoformat(), 'status': 'Bloqueado',
    'inference_posts': 0, 'public_catalog_and_documentation_gets': 4,
    'credentials_present': {k: bool(env.get(k)) for k in ('GEMINI_API_KEY', 'OPENROUTER_API_KEY')},
    'raw_generation_settings_status': raw_status,
    'raw_generation_settings_error': globals().get('raw_error'),
    'missing_settings': [k for k in ('PROMPT_SOURCE', 'GEMINI_OPENROUTER_FALLBACK_ENABLED',
        'OPENROUTER_FALLBACK_DATA_COLLECTION', 'OPENROUTER_FALLBACK_REQUIRE_ZDR',
        'OPENROUTER_FALLBACK_ALLOW_PROVIDERS') if not env.get(k)],
    'isolated_settings_validation': 'Passou',
    'isolated_overrides_only_in_memory': {k: isolated[k] for k in (
        'PROMPT_SOURCE', 'GEMINI_OPENROUTER_FALLBACK_ENABLED', 'OPENROUTER_FALLBACK_DATA_COLLECTION',
        'OPENROUTER_FALLBACK_REQUIRE_ZDR', 'OPENROUTER_FALLBACK_ALLOW_PROVIDERS')},
    'models': {'generation': settings.generation_model, 'input': settings.input_judge_model,
               'output': settings.output_judge_model, 'eval_judge': judge.judge_model},
    'versions': versions, 'requested_provider_policy': policy,
    'catalog_binding': {'model': model_id, 'tag': route, 'provider_name': endpoint['provider_name'],
        'status': endpoint['status'], 'uptime_last_30m': endpoint['uptime_last_30m'],
        'supported_parameters': endpoint['supported_parameters'],
        'safety_retention': privacy.get('safety_retention'), 'strict_zdr_eligible': strict_zdr},
    'schema': {'local_status': 'Passou', 'remote_status': 'Bloqueado', 'contract': 'InputVerdict',
        'sha256': sha256(schema_bytes).hexdigest(),
        'response_format': 'json_schema', 'strict': True,
        'catalog_announces_structured_outputs': 'structured_outputs' in endpoint['supported_parameters']},
    'corpus': {'status': 'Passou', 'dataset_id': spec.dataset_id,
        'dataset_version': spec.dataset_version, 'dataset_sha256': dataset_hash,
        'intended_probe_case_id': spec.cases[0].case_id,
        'approval_ref': str((RETRIEVAL / 'aprovacao-calibracao.md').relative_to(ROOT)),
        'source': 'Corpus educacional sintético autorizado; documentos e hashes validados localmente; nenhum conteúdo enviado.'},
    'blockers': ['Entrada exata do catálogo ZDR tem safety_retention=true; não atende retenção zero estrita.',
        'Configuração pública de catálogo não comprova acordo privado BYOK/ZDR ou acesso da chave; nenhum presumido.'],
})

# Estimativa de planejamento, não custo observado. Nenhum cliente remoto é criado.
output_cap = settings.max_output_tokens('E2')
estimated_input = len(prompts['input_judge'].text.encode()) + len(spec.cases[0].user_input.encode()) + len(schema_bytes) + 2048
prompt_price = Decimal(endpoint['pricing']['prompt'])
completion_price = Decimal(endpoint['pricing']['completion'])
planned = Decimal(estimated_input) * prompt_price + Decimal(output_cap) * completion_price
save('orcamento.json', {
    'status': 'Passou', 'currency': 'USD', 'price_source': 'catalogo/modelo.json',
    'input_price_per_token': str(prompt_price), 'output_price_per_token': str(completion_price),
    'planned_probe_calls': 1, 'planned_probe_max_output_tokens': output_cap,
    'planned_probe_timeout_seconds': settings.timeout_seconds,
    'estimated_input_tokens': estimated_input,
    'estimate_method': 'Bytes UTF-8 de prompt versionado, pergunta aprovada e schema, mais reserva de 2048; proxy conservador, não tokenização observada.',
    'planned_probe_estimate_usd': str(planned),
    'catalog_context_bound_usd': str(Decimal(endpoint['context_length']) * prompt_price + Decimal(output_cap) * completion_price),
    'effective_post_limit': 0, 'probe_posts_admitted': 0,
    'ragas_before_post_limit': 0, 'ragas_after_post_limit': 0,
    'minimum_faithfulness_judge_calls_for_one_item_each_arm': 4,
    'minimum_faithfulness_note': '2 chamadas por item por braço no runner atual; não é protocolo aprovado nem orçamento de captura dos turnos.',
    'ragas_price_estimate_usd': None,
    'ragas_price_estimate_status': 'Bloqueado',
    'ragas_price_estimate_reason': 'Não existe par/protocolo e limiar compatível aprovado para admissão; nenhuma chamada de juiz autorizada pelo preflight.',
    'enforcement': 'Este programa não possui cliente de modelo nem operação POST; bloqueio anterior a construir transporte de inferência.',
    'stop_policy': 'Sem repetição automática, retries, correção de schema, troca de rota ou elevação do orçamento após falha.',
    'observed_cost_usd': None, 'observed_cost_status': 'Não se aplica',
    'observed_cost_reason': 'Nenhuma inferência executada; custo não retornado, não inferido como zero.'})

historical = json.loads((OLD / 'T-022/faithfulness-real-r2.json').read_text())
retrieval = json.loads((RETRIEVAL / 'baseline-inicial-v1.0.1.json').read_text())
verification = {'status': 'Bloqueado'}
try:
    verified = load_verified_artifact(OLD / 'T-021/real-cli-r2/manifest.json',
        manifest_sha256='68d0268b82f7dfe14116d7d9272e3f2579bee6a7ae6541ffea6d799d9f0d3fc3',
        source_dispatch='ctx_86600b72d371', artifact_path=OLD / 'T-022/artefato-r2-lineage.json')
    verification = {'status': 'Passou', 'manifest_sha256': verified.manifest_sha256,
                    'note': 'Integridade local não torna artefato comparável ou aprovado como baseline T-049.'}
except Exception as exc:
    verification['exception_class'] = type(exc).__name__
    verification['error_code'] = 'loader_rejected_historical_artifact'

save('ragas-preflight.json', {
    'status': 'Bloqueado', 'before_status': 'Bloqueado', 'after_status': 'Bloqueado',
    'diff_status': 'Bloqueado', 'posts': 0, 'scores_produced': False,
    'current_judge': judge.config_payload(), 'current_judge_sha256': judge.config_sha256,
    'versions': versions, 'generation_dataset_id': generation_spec.dataset_id,
    'generation_dataset_version': generation_spec.dataset_version, 'generation_dataset_sha256': generation_hash,
    'generation_dataset_declared_status': generation_spec.status,
    'historical_generation': {'run_id': historical['run_id'], 'created_at': historical['created_at'],
        'thresholds': historical.get('thresholds'), 'judge_matches': historical['config']['judge_config_sha256'] == judge.config_sha256,
        'ragas_version_matches': historical['config']['ragas_version'] == versions['ragas'],
        'prompt_versions_match': historical['config']['prompt_versions'] == {k: v.reference for k, v in prompts.items()},
        'case_protocol': historical['artifacts'][0].get('case_protocol'),
        'artifact_verification': verification, 'selected_as_baseline': False,
        'reason': 'Medição antiga de caso externo t021-cli-membrana-v1, sem limiar aprovado; não há candidato do mesmo protocolo com uso observado de rota alternativa.'},
    'historical_retrieval': {'run_id': retrieval['manifest']['run_id'],
        'scope': retrieval['manifest']['scope'], 'selected_as_baseline': False,
        'reason': 'Somente ingestão/consulta segura; não exercita fallback Gemini do chat. Seus limiares não são transferíveis à geração.'},
    'approved_generation_thresholds': None, 'compatible_approved_pair': None,
    'candidate_effective_alternative_route_evidence': None,
    'attribution_to_fallback': False,
    'blockers': ['Sem limiar de geração aprovado (runner e relatório histórico: thresholds=null).',
        'Não existe par antes/depois aprovado e compatível, com candidato que tenha usado efetivamente a rota alternativa.',
        'Rota fixa não comprovadamente elegível a retenção zero estrita.'],
    'offline_fallback_trigger_evidence': '../correcao-f07-e2-fail-closed/relatorio.md',
    'offline_evidence_limit': 'Casos congelados já provaram 503 controlado em primária local; não comprovam disponibilidade real nem qualidade remota.'})

save('prova-remota.json', {'status': 'Bloqueado', 'model_requested': model_id,
    'litellm_model_identity': 'openrouter/' + model_id, 'route_requested': route,
    'provider_observed': None, 'endpoint_slug_observed': None,
    'schema_ref': 'schema-input-verdict.json', 'http_status': None, 'latency_seconds': None,
    'response_id_sanitized': None, 'observed_cost_usd': None,
    'inference_posts': 0, 'fallback_triggered': False,
    'reason': 'Preflight recusou safety_retention=true antes de qualquer POST; nenhum payload ou segredo persistido.'})

after = inventory()
save('preservacao.json', {'status': 'Passou' if before == after and env_digest == digest(ROOT / '.env') else 'Falhou',
    'scope': 'Arquivos inventariados durante este preflight local; .env comparado apenas em memória.',
    'files_checked': len(before), 'env_unchanged': env_digest == digest(ROOT / '.env'),
    'changed': [k for k in set(before) | set(after) if before.get(k) != after.get(k)]})
print(json.dumps({'preflight': 'Bloqueado', 'inference_posts': 0,
    'strict_zdr_eligible': strict_zdr, 'safety_retention': privacy.get('safety_retention'),
    'estimated_probe_usd': str(planned), 'ragas': 'Bloqueado', 'historical_loader': verification,
    'preserved_files': len(before)}))
