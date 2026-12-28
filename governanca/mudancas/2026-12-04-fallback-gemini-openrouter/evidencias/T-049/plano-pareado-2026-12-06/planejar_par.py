"""Materializa metadados do plano T-049. Somente leituras locais; nenhuma inferência."""
from pathlib import Path
from hashlib import sha256
from decimal import Decimal
from importlib.metadata import version
import json
from dotenv import dotenv_values
from training_generation import load_prompts
from training_generation.settings import GenerationSettings
from evals.runner_geracao import load_generation_dataset, compute_faithfulness_prompt_sha256
from evals.runner_ressalvas import EvalJudgeConfig

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
EVIDENCE = OUT.parent
CAT = EVIDENCE / 'prova-remota-2026-12-06/catalogo'


def h(p):
    return sha256(p.read_bytes()).hexdigest()


def canonical(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def save(name, data):
    with (OUT / name).open('x') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


dataset_path = ROOT / 'evals/datasets/geracao/dataset.json'
spec, dataset_hash = load_generation_dataset(dataset_path)
env = dict(dotenv_values(ROOT / '.env'))
settings = GenerationSettings.from_mapping(dict(env, PROMPT_SOURCE='offline'))
judge = EvalJudgeConfig.from_mapping(env)
thresholds_path = EVIDENCE / 'limiares-faithfulness.md'
text = thresholds_path.read_text()
assert all(v in text for v in ('0,95', '0,85', '−0,02', 'peso igual por item', 'sem arredondar'))
thresholds = {'mean_minimum_both_arms': '0.95', 'item_minimum_both_arms': '0.85',
              'candidate_minus_baseline_mean_minimum': '-0.02',
              'round_before_gate': False, 'item_weights': 'equal'}
documents = {d.doc_id: d for d in spec.documents}
cases = []
for case in spec.chat_cases:
    doc = documents[case.doc_id]
    path = dataset_path.parent / doc.relative_path
    assert h(path) == doc.sha256
    cases.append({'case_id': case.case_id, 'case_spec_sha256': canonical(case.model_dump(mode='json')),
        'request_message_sha256': sha256(case.message.encode()).hexdigest(), 'count': case.count,
        'expected_tipo': case.expected_tipo, 'doc_id': case.doc_id,
        'document_path': str(path.relative_to(ROOT)), 'document_sha256': doc.sha256,
        'paired_slots': [f'{case.case_id}:{i}' for i in range(case.count)],
        'max_remote_chat_posts_each_arm': case.count + 9,
        'max_gemini_calls_each_arm': case.count + 4,
        'max_local_503_candidate': case.count + 4})
assert len(cases) == 3 and sum(c['count'] for c in cases) == 7
save('casos.json', {'status': 'Passou', 'dataset_id': spec.dataset_id,
    'dataset_version': spec.dataset_version, 'dataset_sha256': dataset_hash,
    'authorization': 'Ordem humana de prova/diff T-049 e planejamento do coordenador msg_29cf24533b0b; sem usar os rótulos técnicos como rótulos humanos.',
    'dataset_declared_status_preserved': spec.status, 'label_source': spec.label_source.model_dump(),
    'cases': cases, 'judge_calibration_cases_not_selected': len(spec.judge_cases),
    'scope_note': 'Conjunto completo de 3 chat_cases; 15 judge_cases calibram E10 e não são respostas geradas por Gemini.'})

overlays = {
 'packages/generation/src/training_generation/agents.py': EVIDENCE / 'implementacao/agents.py.before',
 'packages/generation/src/training_generation/settings.py': ROOT / 'governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/correcao-seguranca-r6/antes/packages/generation/src/training_generation/settings.py',
 'packages/llm/src/training_llm/retry.py': EVIDENCE / 'implementacao/retry.py.before'}
new = ['packages/generation/src/training_generation/fallback.py',
       'packages/generation/src/training_generation/input_transport.py',
       'packages/llm/src/training_llm/routing.py']
frozen = {}
for line in (EVIDENCE / 'casos-propostos/preservados.sha256').read_text().splitlines():
    digest, path = line.split(None, 1)
    if path.startswith('packages/'):
        frozen[path] = digest
overlay_data = []
for path, origin in overlays.items():
    assert h(origin) == frozen[path]
    overlay_data.append({'target': path, 'archived_source': str(origin.relative_to(ROOT)), 'sha256': h(origin)})
unexpected = [{'path': p, 'frozen_sha256': d, 'current_sha256': h(ROOT / p)}
              for p, d in frozen.items() if p not in overlays and (ROOT / p).is_file() and h(ROOT / p) != d]
candidate = {p: h(ROOT / p) for p in list(overlays) + new}
save('snapshots.json', {'baseline_status': 'Bloqueado',
    'baseline_reason': 'Bytes pré-T049 localizados e conferidos contra manifesto G3; checkout isolado, verificação integral e corrida ainda não realizados.',
    'baseline_overlays': overlay_data, 'baseline_new_files_to_exclude': new,
    'baseline_metadata_source': 'casos-propostos/preservados.sha256',
    'baseline_source_files_checked': len(frozen), 'non_t049_drift': unexpected,
    'candidate_status': 'Passou', 'candidate_source_hashes': candidate,
    'common_lock_sha256': h(ROOT / 'uv.lock'), 'common_pyproject_sha256': h(ROOT / 'pyproject.toml'),
    'runner_sha256': h(ROOT / 'evals/runner_geracao.py'),
    'thresholds_source_sha256': h(thresholds_path), 'thresholds_status': 'Passou', 'thresholds': thresholds,
    'judge_config': judge.config_payload(), 'judge_config_sha256': judge.config_sha256,
    'faithfulness_prompts_sha256': compute_faithfulness_prompt_sha256(),
    'product_prompts': {k: v.reference for k, v in load_prompts().items()},
    'versions': {k: version(k) for k in ('ragas','litellm','instructor','google-adk','google-genai','pydantic','httpx')},
    'historical_baselines_selected': [], 'executed_baseline_id': None, 'executed_candidate_id': None,
    'baseline_is_not_current_code_with_flag_off': True})

# Limites estruturais: E2/E3/E4=3, E8<=n+1 (alocações mais reparo global),
# E10<=2, consultas de embedding<=3 => n+9 por caso/braço.
gemini = sum(c['max_gemini_calls_each_arm'] for c in cases)
chat = sum(c['max_remote_chat_posts_each_arm'] for c in cases)
judge_calls = 2 * sum(c['count'] for c in cases) * 2
prices = {}
for name in ('modelo','preco-juiz','preco-e10','preco-embedding'):
    data = json.loads((CAT / f'{name}.json').read_text())['data']['endpoints']
    variants = [p for e in data for p in [e['pricing'], *e['pricing'].get('overrides', [])]]
    prices[name] = {'prompt_max': max(Decimal(p['prompt']) for p in variants),
                    'completion_max': max(Decimal(p.get('completion', '0')) for p in variants)}
# Proxy de estimativa, sem mudar parâmetros do juiz vigente: 8192 in/2048 out.
def estimate(n, model, input_tokens=8192, output_tokens=2048):
    p = prices[model]
    return n * (input_tokens * p['prompt_max'] + output_tokens * p['completion_max'])
components = {'gemini_chat_both_arms': estimate(2*gemini, 'modelo'),
    'e10_both_arms': estimate(12, 'preco-e10'),
    'embedding_queries_both_arms': estimate(18, 'preco-embedding', 8192, 0),
    'faithfulness_28_calls': estimate(judge_calls, 'preco-juiz'),
    'setup_reserve_32_judges': estimate(32, 'modelo'),
    'setup_reserve_32_embeddings': estimate(32, 'preco-embedding', 8192, 0),
    'probe_one_call': Decimal(json.loads((EVIDENCE/'prova-remota-2026-12-06/orcamento.json').read_text())['planned_probe_estimate_usd'])}
save('orcamento-pareado.json', {'status': 'Passou', 'execution_status': 'Bloqueado',
    'currency': 'USD', 'planned_setup_remote_posts_limit': 64,
    'setup_conditions': 'Uma ingestão genuína comum aos braços; <=32 chunks e <=1 juiz +1 embedding por chunk, sem retry. Se ultrapassar, parar antes do primeiro POST; não aumentar reserva.',
    'planned_probe_remote_posts_limit': 1, 'planned_baseline_remote_posts_limit': chat,
    'planned_candidate_remote_posts_limit': chat, 'planned_candidate_local_503_limit': gemini,
    'planned_faithfulness_remote_posts_limit': judge_calls,
    'planned_each_arm_faithfulness_limit': judge_calls//2,
    'planned_total_remote_posts_limit': 64+1+2*chat+judge_calls,
    'planned_total_including_local_503': 64+1+2*chat+judge_calls+gemini,
    'current_effective_post_limit': 0, 'posts_admitted': 0,
    'max_output_tokens_existing_product': {s:settings.max_output_tokens(s) for s in ('E2','E3','E4','E8','E10')},
    'estimate_assumptions': '8192 tokens de entrada e 2048 de saída por chamada; embeddings 8192/0; maiores preços públicos das variantes e faixas (conservador). Não é teto de saída imposto, autorização de gasto ou custo observado.',
    'price_source_hashes': {str(p.relative_to(ROOT)):h(p) for p in CAT.glob('*.json') if p.stem in ('modelo','preco-juiz','preco-e10','preco-embedding')},
    'max_catalog_prices_per_token': {k:{x:str(v) for x,v in p.items()} for k,p in prices.items()},
    'estimated_components_usd': {k:str(v) for k,v in components.items()},
    'estimated_total_usd': str(sum(components.values())),
    'finite_natural_judge_ceiling_note': 'Juiz Sol sem max_tokens explícito no runner legado: catálogo limita contexto a 1050000 e saída a 128000. O teto físico estimado de 28 chamadas a preços máximos é US$1028.16; não executar sob pressuposto de que a estimativa média limita cobrança.',
    'runner_budget_gap': 'RequestAdmission limita chamadas lógicas; exige admissão atômica no HTTP de todo protocolo antes de POSTs. Não implementada neste turno.',
    'observed_cost_usd': None, 'observed_cost_status': 'Não se aplica'})
save('status-atualizado.json', {'status': 'Bloqueado', 'thresholds': 'Passou',
    'supersedes': '../prova-remota-2026-12-06/ragas-preflight.json apenas quanto à ausência de limiar; preserva o registro anterior.',
    'threshold_source': '../limiares-faithfulness.md', 'remote_posts': 0,
    'runner_changes_needed': True, 'runner_changes_implemented': False,
    'baseline_reconstruction_ready': not unexpected,
    'remaining': ['Rota fixa elegível a ZDR estrito.', 'Checkout baseline isolado e teste de integridade completo.',
        'Extensão autorizada do runner/harness para trilha de rota, gate de limiares, limites HTTP globais e interrupção em qualquer falha.',
        'Manifesto real do corpus ingerido, mesmo reranker/calibração/índice/identidades documentais nos dois braços.',
        'Prova única da rota, seis turnos completos e 28 chamadas do juiz, somente após todos os preflights passarem.']})
print(json.dumps({'cases':len(cases),'items_each_arm':7,'judge_calls_planned':judge_calls,
    'remote_posts_limit_planned':64+1+2*chat+judge_calls,'effective_posts_limit':0,
    'estimated_usd':str(sum(components.values())),'thresholds':'Passou','non_t049_drift':unexpected}))
