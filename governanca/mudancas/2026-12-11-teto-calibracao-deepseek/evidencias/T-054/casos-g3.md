# T-054 — Submissão de Casos CLI-01–08 ao Gate G3 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_a7f9d505ffd0`, task `task_9103c47ab591`)
- **Gate G1/G2:** registrado literalmente em `tarefas/T-054.md` («autorizo a correção da CLI e a preparação dos casos, pode continuar»).
- **Gate G3 (aprovação destes casos CLI-01–08):** **Pendente de aprovação humana** (nenhum gate aprovado por este worker).
- **Implementação do diff mínimo no lançador (`evals/lancador_teto_calibracao_deepseek.py`):** **Não executado** (aguarda G3 humano).
- **Prova positiva / execução dos casos CLI-01–08 pré-correção:** **Não executado** (recusa temporária `paid_run_not_authorized_under_t053` na CLI atual já é conhecida; execução focal ocorrerá somente após G3 e implementação autorizada).
- **Gate G4, pacote numérico operacional (79 envios / 84 min), corrida paga T-048, baseline, diff e promoção:** **Bloqueado / Não executado**.
- **Validador de governança (`uv run validar-governanca`), build/lint/formatador e suítes amplas:** **Não executado** (integração e validação ficam a cargo do coordenador).

---

## 1. Candidatos G3 — caminhos e SHA-256

| Arquivo | Papel no pacote G3 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_cli_support.py` | Suporte exclusivo de teste para invocação da entrada pública CLI em subprocesso (`python -m evals.lancador_teto_calibracao_deepseek`), `sitecustomize.py` descartável em `tmp_path` com negação física de rede externa, transporte HTTP sintético apenas na fronteira externa (`httpx`), registro literal do `taskType` de embeddings no payload de transporte e telemetria sanitizada de processo/sandbox | `18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267` |
| `evals/tests/test_t054_cli_calibracao.py` | 45 casos executáveis pytest cobrindo integralmente **CLI-01–08** e **EVAL-FIN-001–009** pela entrada pública operacional em subprocesso | `f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8` |

> **Nota sobre fixtures:** todos os valores de tarifas, limites de tokens e cotas utilizados são herdados de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), estritamente fictícios e exclusivos de teste. Não aprovam tarifas, cotas, 79 envios, 84 min ou corrida paga.

---

## 2. Matriz Caso CLI → Requisitos `EVAL-FIN` → Seletores pytest exatos (45 casos coletados)

| Caso da Proposta | Requisitos `EVAL-FIN` cobertos | Seletores pytest (`evals/tests/test_t054_cli_calibracao.py::...`) | Status pré-G3 |
| --- | --- | --- | --- |
| **CLI-01 — Despacho real** | `EVAL-FIN-001`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess` | `Não executado` (coletado; aguarda G3 e diff do lançador) |
| **CLI-02 — Reconciliação (`--reconcile-only`)** | `EVAL-FIN-007`, `EVAL-FIN-009` | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | `Não executado` (coletado) |
| **CLI-03 — Guarda pré-bootstrap e ambiente** | `EVAL-FIN-001`, `EVAL-FIN-008` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]`<br>`test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | `Não executado` (coletado) |
| **CLI-04 — Parâmetros financeiros via CLI** | `EVAL-FIN-002`, `EVAL-FIN-003`, `EVAL-FIN-008` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]`<br>`test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | `Não executado` (coletado) |
| **CLI-05 — Fluxo positivo completo (sandbox descartável, 1-a-1, `taskType` e hipótese 3/22/6/48)** | `EVAL-FIN-001`, `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-006`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace` | `Não executado` (coletado; exige Postgres + Docker local `qdrant/qdrant:v1.20.2` após G3/implementação) |
| **CLI-06 — Teto, exaustão, prazo e retenção** | `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-005`, `EVAL-FIN-008` | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send`<br>`test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]`<br>`test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | `Não executado` (coletado) |
| **CLI-07 — Corrida única e concorrência** | `EVAL-FIN-007` | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration`<br>`test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | `Não executado` (coletado) |
| **CLI-08 — Restrições, cleanup e sanitização** | `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[diff]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[evaluate]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[execute]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[e10]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[promote]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]`<br>`test_cli_08_existing_output_dir_refused_without_overwriting_history`<br>`test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` | `Não executado` (coletado) |

### Matriz Requisito `EVAL-FIN` → Casos CLI

| Requisito | Casos CLI que o exercitam via entrada pública |
| --- | --- |
| `EVAL-FIN-001` | CLI-01, CLI-03, CLI-05 |
| `EVAL-FIN-002` | CLI-04, CLI-05, CLI-06 |
| `EVAL-FIN-003` | CLI-04 |
| `EVAL-FIN-004` | CLI-05, CLI-06 |
| `EVAL-FIN-005` | CLI-06 |
| `EVAL-FIN-006` | CLI-05 |
| `EVAL-FIN-007` | CLI-02, CLI-07 |
| `EVAL-FIN-008` | CLI-01, CLI-03, CLI-04, CLI-05, CLI-06, CLI-08 |
| `EVAL-FIN-009` | CLI-01, CLI-02, CLI-05, CLI-08 |

---

## 3. Segurança pré-correção e achado de `taskType` em embeddings

1. **Segurança de importação e coleta (`--collect-only`):** `evals/tests/t054_cli_support.py` e `evals/tests/test_t054_cli_calibracao.py` importam exclusivamente biblioteca padrão, `pytest`, `httpx` e constantes/helpers estáticos de `t053_financeiro_fixtures.py`. Nenhum `.env` é lido, nenhum SDK externo (`litellm`, `google.genai`, `ragas`) é importado no tempo de coleta e nenhum socket é aberto.
2. **Negação física de rede externa em todos os subprocessos CLI:** o `sitecustomize.py` gerado por teste em `tmp_path` bloqueia `socket.socket.connect`, `connect_ex`, `socket.getaddrinfo`, `socket.create_connection`, `urllib.request.urlopen`, `http.client.HTTPConnection.connect` e `http.client.HTTPSConnection.connect` para qualquer host não-loopback (e bloqueia até loopback nos testes que não usam sandbox local). O transporte sintético só atua na fronteira externa `httpx` e nunca substitui o runner nem a guarda.
3. **Achado factual sobre `taskType` nos embeddings (`packages/llm/src/training_llm/__init__.py:200-226`):**
   - `GeminiModels._embed()` chama `self.client.models.embed_content(..., config=types.EmbedContentConfig(output_dimensionality=self.settings.embedding_dim, http_options=...))` **sem definir `task_type`**.
   - Consequentemente, no payload JSON enviado no fio (`:batchEmbedContents`), o campo `taskType` é ausente (`None`); a distinção semântica entre documento e consulta na aplicação atual está nos prefixos de texto de `document_input` (`title: ... | text: ...`) e `query_input` (`task: question answering | query: ...`), usados também por `_classify_external_request` (`evals/lancador_teto_calibracao_deepseek.py:695-699`).
   - Em conformidade com a regra de não alterar transporte de aplicação nem mascarar o fato, `t054_cli_support.py` registra literalmente `wire_task_type` (`first.get("taskType")`, inclusive `None` quando ausente) e `payload_text_kind` (`"document"`/`"query"`/`"unknown"` derivado diretamente do payload no fio, jamais por ordem ou rótulo da guarda), cruzando com `last_admitted_operation` no ledger.
   - Em **CLI-05**, a hipótese operacional `(3 juízos, 22 embeddings documento, 6 embeddings consulta, 48 DeepSeek = 79 envios)` é conferida contra o oráculo real da triagem (`DoclingParser` + `Chunker` + `suspicious_reason`/`high_precision_reason`) e contra o traçado no fio; qualquer divergência falha explicitamente bloqueando a consolidação do pacote numérico.

---

## 4. Resultado literal da coleta focal (`--collect-only`)

1. Tentativa direta sem `.venv` local na worktree (`uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao.py`): **Falhou** (exit code `2`: `error: Failed to spawn: pytest / cause: No such file or directory (os error 2)` porque a worktree não possui `.venv` e a instalação de dependências é proibida). O diretório `.venv` vazio criado pelo `uv` foi removido imediatamente (`rm -rf .venv`).
2. Coleta focal reutilizando somente leitura o `.venv` já resolvido do checkout coordenador (`UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv"` com `PYTHONPATH="$PWD"`, sem instalar dependências e sem `.env`): **Passou** (exit code `0`, `45 tests collected in 0.13s`).

Saída literal:

```text
evals/tests/test_t054_cli_calibracao.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts

45 tests collected in 0.13s
```

---

## 5. Pré-condições pós-G3 e gates humanos pendentes

1. **Pré-condição local pós-G3:** os casos que exercitam o sandbox descartável real (`CLI-01`, `CLI-04[missing_operation_tariff]`, `CLI-04[fixture_real_httpx]`, `CLI-05`, `CLI-06[envelope/op-limit/retention]`, `CLI-08[divergent_pricing_route]`) exigem Postgres local em loopback (`127.0.0.1`) e Docker local com `qdrant/qdrant:v1.20.2` (`--pull=never`) na execução verde após implementação. Sem esses serviços locais, devem ser reportados como `Bloqueado`, nunca `Passou` nem `skip`.
2. **Gates humanos pendentes:** aprovação **G3** deste pacote (45 casos CLI-01–08), seguida da implementação mínima no lançador, prova offline única, revisão independente OpenAI, **G4** da T-054 e decisão humana separada sobre pacote numérico operacional (79 envios / 84 min), tarifas vinculantes, cotas Gemini e eventual corrida paga T-048.
