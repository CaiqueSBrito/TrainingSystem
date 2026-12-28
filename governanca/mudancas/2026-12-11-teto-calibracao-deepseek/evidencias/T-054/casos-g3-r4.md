# T-054 — Submissão de Pacote Revisado (r4) ao Gate G3 — Correções Restritas B01–B10 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_06ff5552b580`, task `task_78ccc677440c`)
- **Origem desta rodada r4:** correção estritamente restrita aos 10 bloqueantes B01–B10 registrados em `criterios-correcao-r4.md` a partir da revisão independente OpenAI `revisao-openai-suporte-r3.md` (`ctx_25877accd865`) sobre r3 (`ctx_e5686b3ab479`). O pacote r3 foi **rejeitado**, não possui G3 e teve todos os seus bytes preservados integralmente como histórico.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`, escopo A1–A5). Esta autorização cobre a preparação corretiva r4, **não aprova os novos bytes (G3 r4)** e **não autoriza nova execução focal**.
- **Gate G3 r4 (aprovação deste pacote revisado):** **Pendente de revisão independente OpenAI (por item B01–B10 e A1–A5) e aprovação humana**.
- **Execução focal dos casos r4, testes, containers, build/lint/formatador e `uv run validar-governanca`:** **Não executado** (proibidos antes de revisão independente, novo G3 e autorização expressa).
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r4 (SHA-256)

Os arquivos do pacote G3 v1 (`casos-g3.sha256`, 4/4 OK), r2 (`casos-g3-r2.sha256`, 5/5 OK), r3 (`casos-g3-r3.sha256`, 5/5 OK), o snapshot (`snapshot-suporte-r2.sha256`, 268/268 OK), a tarefa canônica `tarefas/T-054.md`, as provas históricas pós-G3, o lançador, os runners, os casos T-053/T-048, dependências, lock e todo o código de produto permaneceram **intocados**.

| Arquivo (novo r4) | Papel no pacote G3 r4 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r4.py` | Fixture privada de PostgreSQL administrativo descartável com ambiente Docker privado uniforme (`DOCKER_HOST`/`DOCKER_CONFIG`/`HOME`), rejeição de daemon `unknown`, remoção exclusiva por ID imutável comprovado (nunca por nome/prefixo), fail-closed em criação incerta, relatório durável de teardown pós-admin, limpeza de banco sentinela desde tentativa (`db_attempted=True`), `cleanup_errors` completo antes da cópia do relatório e exceções Docker sem chain `argv` (B02/B03/B06/B09) | `9506b3678878b85061d55a85190d56d7baf2c5fae77e964058844c272b1d3bbf` |
| `evals/tests/t054_cli_support_r4.py` | Suporte CLI r4 independente: `LITELLM_MODE=PRODUCTION` (sem monkeypatch), remoção de todos `APP_POSTGRES_*`/`DOCKER_*`/`PG*`, confirmação do daemon local na CLI, extrator bruto A2 sem `TypeError`, observador `sys.excepthook` para recusas pré-`try`, observação desde tentativa (`sandbox.docker_run_attempt`/`sandbox.docker_run_result` com ID imutável e `sandbox.create_database_attempt`), leitor JSONL tolerante, cleanup de timeout fail-closed sem remoção por prefixo, captura incremental de inventário, bundles exclusivos por tentativa (`__<attempt_id>`) com `Decimal` finito (`0E-7`), enums estritos por campo, allowlist de URL path, nomes fixos de manifestos, proteção preparação+escrita em observadores e coleta do fallback em `stderr` (B01/B02/B04/B05/B07/B08/B09/B10) | `3f44a8608947f8c2832637782c11cde5772ef2c40454062baf5f6459a343fa4e` |
| `evals/tests/test_t054_cli_calibracao_r4.py` | 49 casos executáveis pytest: todos os **49 seletores de r3** (45 originais v1 + 3 complementos r2 + 1 complemento r3) preservados intactos na mesma ordem, endurecidos com oráculos e autochecks offline para B01–B10 | `1d6243f5ab03c1989e28753589f5bbdcc233641b7f8bada37af49523deebf3c7` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alterar esse arquivo. Não aprovam tarifas, cotas, 79 envios, 84 min ou corrida paga.

---

## 2. Matriz Caso CLI → Requisitos `EVAL-FIN` → Seletores pytest r4 (49 casos coletados)

| Caso da Proposta | Requisitos `EVAL-FIN` | Seletores pytest (`evals/tests/test_t054_cli_calibracao_r4.py::...`) | Correções B01–B10 aplicadas em r4 | Status |
| --- | --- | --- | --- | --- |
| **CLI-01 — Despacho real + invariantes A1/A4** | `EVAL-FIN-001`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess`<br>`test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards` | B01 (`LITELLM_MODE=PRODUCTION` + sonda `.env` ancestral), B02 (Docker/libpq/HOME isolados + confirmação de daemon na CLI), B03 (remoção por ID + criação incerta fail-closed), B06 (teardown admin durável + `db_attempted` + `cleanup_errors`), B07 (leitor tolerante + cleanup sem prefixo + sinal obrigatório de descendente), B08 (inventário incremental antes dos asserts) | `Não executado` (coletado) |
| **CLI-02 — Reconciliação (`--reconcile-only`)** | `EVAL-FIN-007`, `EVAL-FIN-009` | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | B01/B02/B07/B10 via `_assert_process_isolation_invariants` + B08 (`evidence_export_scope` fail-closed exclusivo por tentativa) | `Não executado` (coletado) |
| **CLI-03 — Guarda pré-bootstrap e ambiente** | `EVAL-FIN-001`, `EVAL-FIN-008` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]`<br>`test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | B01/B02 (envenenamento adicional de `PGHOSTADDR` e `DOCKER_CONFIG` descartado; `present_libpq_env_keys == []`; `LITELLM_MODE=PRODUCTION`), B08/B10 | `Não executado` (coletado) |
| **CLI-04 — Parâmetros financeiros via CLI** | `EVAL-FIN-002`, `EVAL-FIN-003`, `EVAL-FIN-008` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]`<br>`test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | B01/B02, B05 (`_assert_gemini_prefix_exclusivity` por host/operação/`call_id`/reserva individual em `missing_operation_tariff`), B08/B10 | `Não executado` (coletado) |
| **CLI-05 — Fluxo positivo completo + Oráculo estrito A2** | `EVAL-FIN-001`, `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-006`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace`<br>`test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` | B01/B02/B03/B06/B07/B08 (inventário incremental antes dos asserts), B04 (extrator bruto sem `TypeError` em `content.parts`/`text`/lote parcial); **22/6 permanece `Bloqueado`** | `Não executado` (coletado; 22/6 **Bloqueado**) |
| **CLI-06 — Teto, exaustão, prazo e retenção** | `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-005`, `EVAL-FIN-008` | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send`<br>`test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]`<br>`test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | B01/B02 (daemon/admin IDs passados ao harness), B08/B10 | `Não executado` (coletado) |
| **CLI-07 — Corrida única e concorrência** | `EVAL-FIN-007` | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration`<br>`test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | B01/B02/B05/B08/B10 | `Não executado` (coletado) |
| **CLI-08 — Restrições, cleanup real/focal e auditoria A5** | `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[diff]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[evaluate]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[execute]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[e10]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[promote]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]`<br>`test_cli_08_existing_output_dir_refused_without_overwriting_history`<br>`test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts`<br>`test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts`<br>`test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` | B05 (`divergent_endpoint_slug` + motivo CLI `calibration_execution_blocked`; `divergent_pricing_route` + `_assert_gemini_prefix_exclusivity`; `existing_output_dir` + `launcher.uncaught_exception`), B08 (inventário incremental, bundles exclusivos, `0E-7`, ledger inválido, sem mascarar exceção ativa), B09 (enums estritos, tokens desconhecidos, URL path, nomes fixos de manifesto, `TimeoutExpired` sem chain `argv`), B10 (proteção preparação+escrita, fallback `stderr`, comparação sucesso/recusa) | `Não executado` (coletado) |

---

## 3. Coleta offline (`pytest --collect-only`) — saída literal e exit code

Comando executado offline reutilizando o ambiente Python somente leitura existente (`UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv"`), sem instalar dependências, sem criar containers e sem executar testes:

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r4.py
```

- **Exit code:** `0`
- **Casos coletados:** `49 tests collected in 0.20s` (todos os 49 seletores r3 preservados intactos)

```text
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r4.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

49 tests collected in 0.20s
```

---

## 4. Revisão estática própria e limitações honestas

1. **Verificação estática realizada:**
   - `ast.parse` validado nos 3 novos módulos Python r4 **e** no código-fonte embutido `_SITECUSTOMIZE_SOURCE` de `t054_cli_support_r4.py`.
   - Zero ocorrências de `TODO`, `FIXME`, `XXX`, `NotImplementedError`, `pytest.skip`, `pytest.xfail` ou imports de r3/r2/v1 nos novos módulos r4.
   - `sha256sum -c` verde em `casos-g3-r3.sha256` (5/5), `casos-g3-r2.sha256` (5/5), `casos-g3.sha256` (4/4) e `snapshot-suporte-r2.sha256` (268/268).
2. **Limitações honestas:**
   - **Execução não realizada antes de revisão independente e G3 r4:** nenhum teste, container Docker, build, lint, formatador ou validador foi executado neste despacho; comportamentos em tempo de execução só serão comprovados após revisão independente OpenAI por item (B01–B10), aprovação G3 r4 e autorização expressa da focal única.
   - **Identidade efetiva 22/6 (A2) permanece `Bloqueado`:** como `packages/llm/src/training_llm/__init__.py` não configura `task_type` no `EmbedContentConfig`, o caso `CLI-05` em r4 **deve falhar explicitamente** na asserção final `classify_effective_embedding_observations`, mantendo o bloqueio honesto de 22/6 até decisão humana separada.
   - **Limite B03/B07 sem alteração de produto:** `evals/runner_ressalvas.py` não aplica rótulos `t054.owner` em seu `docker run`; caso ocorra `SIGKILL` durante `docker run` antes de capturar o ID imutável no stdout, o cleanup de timeout registra `inconclusive_missing_container_id` (`conclusive=False`) e impede falso `Passou`, sem apagar por nome/prefixo e sem ampliar produto.
   - **Pré-condição local Docker:** os casos de sandbox real exigem daemon Docker local verificado (`ID` e `ServerVersion` não vazios) e imagens já presentes `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` (`--pull=never`); ausência implica `Bloqueado` (`BlockedInfrastructureError`).
