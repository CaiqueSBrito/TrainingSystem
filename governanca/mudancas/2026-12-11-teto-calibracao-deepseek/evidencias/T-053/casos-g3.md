# T-053 — Submissão de casos offline ao Gate G3 (`EVAL-FIN-001`–`EVAL-FIN-009`)

Status do gate G3: **Pendente de aprovação humana** (nenhum gate registrado por este worker).  
Comportamento do lançador externo (`evals.lancador_teto_calibracao_deepseek`): **Não executado** (ainda não implementado; etapa 5 aguarda G3).  
Corrida paga, sonda externa, E10, baseline, diff e promoção: **Bloqueado / Não executado**.  
Validador de governança (`uv run validar-governanca`) e suíte ampla: **Não executado** (integração e validação ficam a cargo do coordenador).

---

## 1. Árvore de referência e isolamento

- **Checkout coordenador (somente leitura):** `/home/caique-brito/Documentos/Caique/Training System` (contém alterações não commitadas de T-048/T-053: `evals/runner_ressalvas.py`, `evals/runner_geracao.py`, `evals/deepseek_judge.py`, `evals/judge_transport.py`, `packages/llm/src/training_llm/retry.py`, além dos artefatos congelados de T-048 e da mudança T-053). Nenhum arquivo do checkout coordenador foi modificado.
- **Worktree filha (entregas):** `/home/caique-brito/orca/workspaces/Training System/T-053` (parte do `HEAD` do Git, sem os arquivos não commitados do coordenador). Somente novos casos/fixtures sob `evals/tests/` e evidências sob `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/` foram gravados aqui.
- **Desvio observado na leitura inicial:** `governanca/specs/avaliacao/spec.md` ainda não existe no checkout coordenador (as specs vivas atuais são `api`, `aplicacao`, `chat`, `documentos`, `infra`, `ingestao` e `web`); o delta `EVAL-FIN-001`–`009` e a T-048 foram lidos diretamente das respectivas pastas de mudança.
- **Espelho seletivo descartável para coleta/prova vermelha:** criado em `/tmp/t053-mirror-XXXXXX` e removido via `trap` ao final, contendo symlinks somente leitura para `AGENTS.md`, `pyproject.toml`, `packages/`, `governanca/` e `evals/` do checkout coordenador + cópia dos dois novos arquivos de teste da worktree filha, **sem `.env` e sem credenciais**.

---

## 2. Candidatos G3 — caminhos e SHA-256

| Arquivo | Papel no pacote G3 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t053_financeiro_fixtures.py` | Fixtures fictícias, bloqueador de rede offline (com pass-through opcional de loopback local), fronteira HTTP sintética sync/async e carregador sob demanda do lançador | `39916207c1887839bac8e2b40bb7e26caf20f402c2ab70968345ef2ca6335c19` |
| `evals/tests/test_t053_teto_calibracao_deepseek.py` | 40 casos executáveis pytest cobrindo `EVAL-FIN-001`–`EVAL-FIN-009` (inclui prova integrada E2E em `runner_ressalvas` e queda abrupta `SIGKILL` em subprocesso) | `03ffe3c41d44091f58024e005dddd88842186a22d26919280e49f67737ec9eee` |

> **Nota sobre fixtures:** todos os valores de tarifas, limites de tokens e cotas em `t053_financeiro_fixtures.py` são **fictícios e exclusivos de teste** (`fixture_only: true`, `not_authorized_tariff_or_default: true`). Não são tarifas oficiais, cotas nem defaults autorizados para a corrida real da T-048.

---

## 3. Mapa `EVAL-FIN` → seletores pytest exatos (40 casos coletados)

| Requisito | Seletores pytest (`evals/tests/test_t053_teto_calibracao_deepseek.py::...`) | Status na prova vermelha offline |
| --- | --- | --- |
| `EVAL-FIN-001` | `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports`<br>`test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved`<br>`test_eval_fin_001_guard_active_before_transport_initialization` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-002` | `test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked`<br>`test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-003` | `test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[missing_tariff]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[expired_tariff]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unknown_unit]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unbounded_reasoning]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unbounded_addon]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[invalid_limit_negative]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[divergent_route_host]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[catalog_estimate_only]`<br>`test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[implicit_zero_rate_missing_input_price]`<br>`test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-004` | `test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations`<br>`test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-005` | `test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[timeout]`<br>`test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[http_429]`<br>`test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[http_503]`<br>`test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[inconclusive_response]`<br>`test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[async_cancellation]`<br>`test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-006` | `test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent`<br>`test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-007` | `test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[missing_expected_history]`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[truncated_ledger]`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[tampered_ledger]`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[ambiguous_duplicate_call]`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[overcap_history]`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[durable_fsync_failure]` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-008` | `test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block`<br>`test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox` | `Falhou` (esperado: lançador ausente) |
| `EVAL-FIN-009` | `test_eval_fin_009_frozen_artifacts_hashes_preserved`<br>`test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[execute]`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[baseline]`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[e10]`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[promote]` | `Passou` (2 casos de integridade/Sol legado)<br>`Falhou` (4 casos de recusa do lançador ausente) |

---

## 4. Fronteiras efetivas verificadas nos SDKs resolvidos

Versões resolvidas no ambiente (Python 3.13.18): `httpx==0.28.1`, `litellm==1.109.1`, `instructor==1.17.0`, `ragas==0.4.4`, `google-genai==2.34.0`, `openai==3.3.0`, `qdrant-client==1.20.0`, `pytest==9.2.0`.

Sondagem estritamente offline (sockets bloqueados, intercepção apenas em `httpx.Client.send` e `httpx.AsyncClient.send`) confirmou as fronteiras físicas exatas:

1. **Bootstrap do LiteLLM (`httpx.Client.send` síncrono):** ao importar/inicializar `litellm` sem `LITELLM_LOCAL_MODEL_COST_MAP=True`, o SDK tenta `GET https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json` (`EVAL-FIN-001`, `EVAL-FIN-008`).
2. **Juiz de ingestão/reconciliação (`GeminiModels.judge_injection` → `litellm.completion`):** `httpx.Client.send` (síncrono) → `POST https://generativelanguage.googleapis.com/v1alpha/models/gemini-3.1-flash-lite:generateContent` com corpo `contents`, `generationConfig`, `system_instruction` (**sem `maxOutputTokens` explícito no payload**, exigindo teto superior documentado em `EVAL-FIN-003`).
3. **Embeddings de documento e consulta (`GeminiModels.embed_document` / `embed_query` → `google.genai.Client.models.embed_content`):** `google.genai._api_client.SyncHttpxClient` (subclasse de `httpx.Client`, interceptada em `httpx.Client.send` síncrono) → `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:batchEmbedContents` com corpo `{"requests": [...]}` e resposta `{"embeddings": [{"values": [...]}]}`.
4. **Juiz RAGAS DeepSeek (`evals.deepseek_judge.build_candidate_client` → `instructor` `JSON_SCHEMA` → `litellm.acompletion`):** `httpx.AsyncClient.send` (assíncrono) → `POST https://openrouter.ai/api/v1/chat/completions` com corpo `max_tokens`, `messages`, `model`, `provider` (política ZDR sem fallback), `response_format` (`json_schema`, `strict: True`), `seed`, `temperature`, `top_p`, `usage`.

---

## 5. Fronteira pública mínima observável do lançador (contrato não normativo)

Para evitar acoplamento a funções privadas, hooks de teste (`sandbox_factory`, `detect_foreign_calibration`, getters em memória) ou layout interno desnecessário, os casos testemunham apenas a fronteira pública mínima abaixo no módulo `evals.lancador_teto_calibracao_deepseek`:

### 5.1 Invocação pública (2 pontos de entrada)
1. **`run_guarded_calibration(*, env_file, dataset_path, output_dir, history_root, approval_ref, pricing_table_path, run_limits_path, deadline_seconds, mode="calibrate", reconcile_only=False) -> dict[str, Any]`**
   - Orquestra a única corrida isolada `executar-avaliacao-ressalvas --calibrate` (ou conciliação idempotente quando `reconcile_only=True`), ativando a guarda antes do bootstrap e recusando qualquer `mode != "calibrate"` (`EVAL-FIN-001`, `EVAL-FIN-007`, `EVAL-FIN-008`, `EVAL-FIN-009`).
2. **`open_guard_session(*, authorization_id, history_root, output_dir, budget_cap_usd, pricing_table_path, run_limits_path, deadline_seconds, env_file, reconcile_only=False)`**
   - Context manager de guarda de transporte sync/async (`httpx.Client.send` e `httpx.AsyncClient.send`) usado nos casos focais de equivalência de requisição, fronteira Decimal, vetores tarifários, tentativas físicas, retenção sob incerteza/queda `SIGKILL`, liquidação e exclusividade entre processos. Expõe apenas `session.ledger_path` (`Path`) para leitura direta do artefato durável em disco.

### 5.2 Saída sanitizada e artefatos persistidos (campos e invariantes ligados ao delta)
| Superfície | Campos / Códigos mínimos observados | Unidade / Tipo | Invariante testemunhado e vínculo ao delta |
| --- | --- | --- | --- |
| Retorno de `run_guarded_calibration` | `status` (`"Passou"` \| `"Bloqueado"`), `reason_code` (string fixa não vazia quando `Bloqueado`), `charged_usd`, `retained_usd`, `actual_usd` (em conciliação) | `Decimal` ou string decimal exata em `USD` | Em falha/recusa: `status == "Bloqueado"`, `reason_code` fixo, ausência de `metrics` fabricadas (`EVAL-FIN-005`, `EVAL-FIN-008`). |
| Manifesto sanitizado em `output_dir` (`*manifest*.json`) | `status`, `reason_code`, `budget_cap_usd`, `pricing_table.{source, captured_at_utc, sha256}` | `USD` decimal; SHA-256 hex | Gravado em diretório novo (sem sobrescrita); zero ocorrência de segredos, `Authorization`, prompt, conteúdo ou traceback bruto (`EVAL-FIN-008`). |
| Ledger durável em `history_root` (`*.jsonl`) | `event` (`"opening"`, `"admitted"`, `"settled"`, e evento/código de discrepância em excesso), `authorization_id` (`"T-048"`), `call_id`, `reserved_usd`, `actual_usd`, `released_usd`, `cumulative_charged_usd` | `Decimal` em `USD` | Evento `admitted` persistido duravelmente (`flush`+`fsync`) **antes** do I/O no transporte (`EVAL-FIN-001`, `EVAL-FIN-007`); `call_id` único por tentativa física sem deduplicação por corpo (`EVAL-FIN-004`); `actual_usd + released_usd == reserved_usd` em liquidação comprovada (`EVAL-FIN-006`); ausência de `settled` conserva `reserved_usd` integral após incerteza ou `SIGKILL` (`EVAL-FIN-005`); excesso de cobrança registra discrepância e bloqueia envios posteriores (`EVAL-FIN-006`). |

---

## 6. Resultado das checagens focais offline (no espelho descartável)

- **Coleta pytest:**
  - Comando: `PYTHONPATH="$MIRROR:..." "$VENV_PY" -m pytest --collect-only -q evals/tests/test_t053_teto_calibracao_deepseek.py`
  - Status: **Passou** (exit code `0`, `40 tests collected`, zero erros de importação/coleta).
- **Prova vermelha focal offline:**
  - Comando: `PYTHONPATH="$MIRROR:..." "$VENV_PY" -m pytest -v --tb=no evals/tests/test_t053_teto_calibracao_deepseek.py`
  - Status: **Falhou** (exit code `1` — **38 failed, 2 passed, 0 skipped, 0 xfailed**).
  - Controles aprovados (`2 passed`): `test_eval_fin_009_frozen_artifacts_hashes_preserved` (27/27 hashes de `SHA256SUMS` e `preservados.sha256` conferidos contra o checkout coordenador) e `test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved` (fingerprint Sol, transporte `Mode.TOOLS` nos dois runners e regras de compatibilidade preservados).
  - Ausência de implementação (`38 failed`): todos falharam exclusivamente em `load_launcher()` com `AssertionError: Comportamento ausente (pré-implementação G3): módulo 'evals.lancador_teto_calibracao_deepseek' ainda não implementado` (`ModuleNotFoundError`).

---

## 7. Lacunas concretas, impactos e decisões reservadas ao humano

1. **Pré-requisito de infraestrutura local para a prova integrada `EVAL-FIN-001` (`test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports`):** para exercitar `runner_ressalvas._disposable_evaluation_sandbox` sem substituir a orquestração sob teste, o caso usa Postgres local em loopback (`127.0.0.1`) e container Docker local `qdrant/qdrant:v1.20.2` (`--pull=never`, loopback). **Impacto:** após a implementação na etapa 5, a execução verde deste caso exige Docker + Postgres locais ativos (zero rede externa); na ausência desses serviços locais, o caso deve ser reportado como `Bloqueado`, nunca `Passou` nem `skip`.
2. **Convenção de "histórico esperado ausente" (`EVAL-FIN-007`):** o caso `missing_expected_history` cria um subdiretório de corrida anterior com `manifest.json` referenciando `ledger.jsonl` ausente. A implementação na etapa 5 precisa validar que toda corrida registrada sob `history_root` possui o respectivo ledger íntegro; caso se adote convenção distinta, alinhar antes do G3.
3. **Rota real de embeddings `google-genai==2.34.0`:** a biblioteca envia `:batchEmbedContents` (com `requests` no corpo) em vez de `:embedContent`. O classificador do lançador e a tabela tarifária oficial devem cobrir `:batchEmbedContents` e contar cada item do lote.
4. **Bootstrap do LiteLLM:** sem `LITELLM_LOCAL_MODEL_COST_MAP=True`, o import de `litellm` tenta `GET` em `raw.githubusercontent.com`. O lançador deve bloquear tráfego externo desde antes do import e fixar `LITELLM_LOCAL_MODEL_COST_MAP=True`.
5. **Decisões reservadas ao humano antes de qualquer corrida paga (em aberto):** aprovação G3 deste pacote, aprovação G4 após implementação e revisão independente OpenAI, registro explícito dos limites numéricos da corrida real (`[ESCLARECER]` da proposta: DeepSeek, Gemini por operação e prazo total) e evidência oficial atual de tarifas, cotas e elegibilidade ZDR.
