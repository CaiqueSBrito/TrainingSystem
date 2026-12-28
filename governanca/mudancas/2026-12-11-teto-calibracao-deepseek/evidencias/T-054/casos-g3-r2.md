# T-054 — Submissão de Pacote Revisado (r2) ao Gate G3 — Correções A1–A5 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_9cf4b6f48cf9`, task `task_8996a7e0ce1f`)
- **Autorização humana literal para preparar r2:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`). Esta autorização **não aprova os novos bytes (G3 r2)** e **não autoriza nova execução focal**.
- **Gate G3 r2 (aprovação deste pacote revisado):** **Pendente de aprovação humana**.
- **Execução focal dos casos r2, testes, containers, build/lint/formatador e `uv run validar-governanca`:** **Não executado** (proibidos antes do novo G3 e autorização expressa).
- **Revisão independente OpenAI posterior:** **Pendente** (a cargo do coordenador).
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r2 (SHA-256)

Os arquivos do pacote G3 anterior (`evals/tests/t054_cli_support.py`, `evals/tests/test_t054_cli_calibracao.py`, `casos-g3.md`, `casos-g3.sha256`), a tarefa canônica `tarefas/T-054.md`, as provas históricas pós-G3, o snapshot `snapshot-suporte-r2.sha256`, o lançador, os runners, os casos T-053/T-048 e todo o código de produto permaneceram **intocados** (`sha256sum -c snapshot-suporte-r2.sha256` = OK).

| Arquivo (novo r2) | Papel no pacote G3 r2 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r2.py` | Fixture privada de PostgreSQL administrativo descartável (`postgres:17.11-alpine`, `--pull=never`, loopback `127.0.0.1`, credenciais sintéticas próprias, `finally` garantido) e helpers reais de inventário somente leitura + sentinelas reais (A1/A4) | `7ae3f5e078bc25cc59228f80865d21a06beb8c58551bc88570f8cc76981582b8` |
| `evals/tests/t054_cli_support_r2.py` | Suporte CLI r2 independente: descarte de `APP_POSTGRES_*` herdadas + injeção loopback validada (A1); registro literal `wire_task_type` + classificador efetivo estrito rejeitando `None`/ausente/desconhecido (A2); observador não invasivo de fronteiras reais por allowlist sem substituir bootstrap/cleanup/runner/guarda (A3/A4/A5); presença booleana `admin_postgres_env_presence` e exportação durável fora de `/tmp` (A5) | `af9bf59a122fbca1eafde9cd8a439711fe2911eb6bdc4a81d0b3cee0cabc0058` |
| `evals/tests/test_t054_cli_calibracao_r2.py` | 48 casos executáveis pytest: todos os **45 casos/seletores originais preservados** + **3 complementos** (oráculo estrito A2, cleanup real em falha controlada A4, allowlist/exportação durável A5) | `62386f375ee0bd1db81bd5eeabe23628cd604fa55f88fb477fea3084a1fe0e6d` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alterar esse arquivo. Não aprovam tarifas, cotas, 79 envios, 84 min ou corrida paga.

---

## 2. Matriz Caso CLI → Requisitos `EVAL-FIN` → Seletores pytest r2 (48 casos coletados)

| Caso da Proposta | Requisitos `EVAL-FIN` | Seletores pytest (`evals/tests/test_t054_cli_calibracao_r2.py::...`) | Correções A1–A5 aplicadas | Status |
| --- | --- | --- | --- | --- |
| **CLI-01 — Despacho real** | `EVAL-FIN-001`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess` | A1 (Postgres privado loopback), A4 (inventários reais antes/durante/depois + sentinelas reais), A5 (presença booleana + allowlist + sem vazamento da senha sintética) | `Não executado` (coletado) |
| **CLI-02 — Reconciliação (`--reconcile-only`)** | `EVAL-FIN-007`, `EVAL-FIN-009` | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | Preservado + exportação durável opcional A5 | `Não executado` (coletado) |
| **CLI-03 — Guarda pré-bootstrap e ambiente** | `EVAL-FIN-001`, `EVAL-FIN-008` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]`<br>`test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | A3 (motivo causal por sonda), A5 (presença booleana `admin_postgres_env_presence=False` no filho) | `Não executado` (coletado) |
| **CLI-04 — Parâmetros financeiros via CLI** | `EVAL-FIN-002`, `EVAL-FIN-003`, `EVAL-FIN-008` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]`<br>`test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | A1 (Postgres privado para `missing_operation_tariff` e `fixture_real_httpx`), A3 (todos os 12 vetores exigem `reason_code` causal exato; `missing_operation_tariff` exige `missing_tariff_deepseek_ragas_judge` + chegada comprovada em `guard.classify_external_request` + apenas prefixo Gemini autorizado + zero OpenRouter) | `Não executado` (coletado) |
| **CLI-05 — Fluxo positivo completo + Oráculo estrito A2** | `EVAL-FIN-001`, `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-006`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace`<br>`test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` *(novo complemento A2)* | A1 (Postgres privado), A2 (conferência 22/6 estrita por `wire_task_type` literal; `None`/ausente/desconhecido falha explicitamente `Bloqueado` sem skip/xfail; verificações independentes de 3/28/48/79, 1-a-1, DeepSeek e 27 hashes T-048 preservadas), A4 (inventários reais + sentinelas reais), A5 | `Não executado` (coletado; nota: 22/6 permanece **Bloqueado** no produto atual sem `task_type`) |
| **CLI-06 — Teto, exaustão, prazo e retenção** | `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-005`, `EVAL-FIN-008` | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send`<br>`test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]`<br>`test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | A1 (Postgres privado para envelope, 4 limites por operação e 6 retenções sob incerteza) | `Não executado` (coletado) |
| **CLI-07 — Corrida única e concorrência** | `EVAL-FIN-007` | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration`<br>`test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | Preservado + exportação durável opcional A5 | `Não executado` (coletado) |
| **CLI-08 — Restrições, cleanup real/focal e auditoria A5** | `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[diff]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[evaluate]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[execute]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[e10]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[promote]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]`<br>`test_cli_08_existing_output_dir_refused_without_overwriting_history`<br>`test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` *(focal sanitização/finally com dublês, explicitamente rotulado)*<br>`test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` *(novo complemento A4 — cleanup real em falha externa controlada)*<br>`test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` *(novo complemento A5 — allowlist e exportação durável)* | A1 + A3 (`divergent_pricing_route` exige `divergent_route_deepseek_ragas_judge` + `guard.classify_external_request`; `divergent_endpoint_slug` usa sandbox real e comprova `EvalConfigError` / `endpoint_slug_mismatch` em `judge_config.validate_candidate` com zero envio OpenRouter), A4 (cleanup real em falha + sentinelas reais + inventários), A5 (allowlist + exportação durável) | `Não executado` (coletado) |

---

## 3. Coleta offline (`pytest --collect-only`) — saída literal e exit code

Comando executado offline reutilizando o ambiente Python somente leitura (`UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv"`), sem instalar dependências, sem criar containers e sem executar testes:

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r2.py
```

- **Exit code:** `0`
- **Casos coletados:** `48 tests collected in 0.11s` (45 preservados + 3 complementos A2/A4/A5)

```text
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r2.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

48 tests collected in 0.11s
```

---

## 4. Revisão estática própria e limitações honestas

1. **Verificação estática realizada:**
   - `ast.parse` validado nos 3 novos módulos Python **e** no código-fonte embutido `_SITECUSTOMIZE_SOURCE` de `t054_cli_support_r2.py`.
   - Verificado que nenhum dos novos arquivos contém `TODO`, `FIXME`, `XXX`, `NotImplementedError`, `pytest.skip` ou `pytest.xfail`.
   - Conferido que `_BoundaryObserverFinder` não intercepta `evals.lancador_teto_calibracao_deepseek` (carregado via `runpy.__main__`), envolvendo `_classify_external_request` em `sys.modules["__main__"]` no import de `evals.runner_ressalvas`, sem interferir em `runpy` nem suprimir exceções.
   - Conferido `sha256sum -c snapshot-suporte-r2.sha256` = OK (zero arquivos do snapshot alterados).
2. **Limitações honestas:**
   - **Execução não realizada antes de G3:** nenhum teste, container Docker ou validador foi executado neste despacho; comportamentos em tempo de execução só serão comprovados após aprovação G3 r2 e autorização expressa da focal única.
   - **Identidade efetiva 22/6 (A2) permanece `Bloqueado`:** como `packages/llm/src/training_llm/__init__.py` não configura `task_type` no `EmbedContentConfig`, o caso `CLI-05` em r2 **deve falhar explicitamente** na asserção final `classify_effective_embedding_observations`, preservando o bloqueio honesto de 22/6 até decisão humana separada.
   - **Pré-condição local Docker:** os casos de sandbox real exigem daemon Docker local e imagens já presentes `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` (`--pull=never`); ausência implica `Bloqueado` (`BlockedInfrastructureError`), nunca pull ou fake.
   - **Alcance de segurança e auditoria (A5):** a verificação de ausência de segredos limita-se às chaves e artefatos efetivamente inspecionados (não é scanner global do host); a negação de rede em Python não substitui firewall global do host nem do daemon Docker.

---

## 5. Gates pendentes

1. Revisão independente OpenAI deste pacote r2 (a cargo do coordenador).
2. Aprovação humana explícita **G3 r2** destes arquivos/hashes novos (preservando os hashes históricos G3 v1).
3. Autorização humana expressa para uma única execução focal completa sobre `test_t054_cli_calibracao_r2.py` (offline, sem API paga, com exportação durável de evidências via `T054_R2_EVIDENCE_DIR`).
4. Revisão independente OpenAI das evidências da nova focal, validação final (`uv run validar-governanca`), **G4** humano da T-054 e decisão separada sobre identidade efetiva 22/6, pacote operacional (79 envios / 84 min), tarifas vinculantes, corrida paga T-048, commit/push/merge/deploy.
