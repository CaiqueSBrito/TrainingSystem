# T-054 — Submissão de Pacote Revisado (r6) ao Gate G3 — Remanescentes Exatos da Revisão r5 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_dfed25a6b60e`, task `task_205d763a218f`)
- **Origem desta rodada r6:** correção mínima exclusiva dos remanescentes `Falhou` B02 e B05–B10 registrados em `revisao-openai-suporte-r5.md` (`ctx_ef1f8db7b2e0`), preservando integralmente os subitens `Passou` (incluindo B01, B03 e B04) e 100% dos bytes históricos de v1, r2, r3, r4 e r5.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`, escopo A1–A5), com autorização do principal para r6 e repros offline isolados do próprio suporte (não autoriza focal congelada, CLI-01–08, infraestrutura real nem APIs pagas).
- **Gate G3 r6 (aprovação dos novos bytes):** **Pendente de revisão independente OpenAI e aprovação humana**.
- **Execução focal CLI-01–08, containers/PostgreSQL/Qdrant reais, APIs pagas, build/lint/formatador e validador:** **Não executado**.
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6 (A2), teardown integrado real, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r6 (SHA-256)

Todos os manifestos anteriores foram verificados com `sha256sum -c`:
- `casos-g3.sha256`: **Passou** (4/4)
- `casos-g3-r2.sha256`: **Passou** (5/5)
- `casos-g3-r3.sha256`: **Passou** (5/5)
- `casos-g3-r4.sha256`: **Passou** (6/6)
- `casos-g3-r5.sha256`: **Passou** (7/7)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)

| Arquivo (novo r6) | Papel no pacote G3 r6 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r6.py` | Fixture privada de PostgreSQL administrativo descartável: par daemon ID+versão obrigatório antes de sentinelas/rollbacks/`remove_owned_container`/PG destrutivo (B02), exportação durável de rollback parcial do admin em falha de bootstrap antes de `yield` preservando erro ativo (B06), rejeição de listagem Docker inválida sem 4 colunas (B07), `_run_docker` com semântica real documentada sob contexto externo sem encadear `TimeoutExpired`/`argv`, digest do daemon, tags fechadas e projeção admin idempotente preservando digests distintos (B09) | `8cbdce0461ef6436d466a062729d2f2b18a3dae01dc9486a6327e74dd1796f0c` |
| `evals/tests/t054_cli_support_r6.py` | Suporte CLI r6 independente: par daemon ID+versão obrigatório em `run_public_cli`, fallback e antes de delegar `docker rm` do runner real no filho (B02), método desconhecido projetado para `[UNKNOWN_HTTP_METHOD]` sem coerção para `POST` (B05), preservação de `sentinel_db_creation_uncertain` e `sentinel_db_cleanup` no schema (B06), rejeição de `{}` e registros inválidos + integridade `process_trace`/`exit`/contador + config não prova bootstrap/ausência + consulta PG exata vazia + preservação de tentativas seguras só em ID próprio (B07), fases reais de inventário (`docker_*`/`pg_dbs_*`) e persistência incremental Docker/daemon antes de PG (B08), nomes de diretório canônicos e literais/marcadores fechados OpenRouter no wire temporário (B09), exits pai/filho obrigatórios e contador inteiro válido no bundle (B10) | `2f7ed495a06c96c50c760c0e7c21309a1b34468c65f860745fc5b33e934edb16` |
| `evals/tests/test_t054_cli_calibracao_r6.py` | 49 casos executáveis pytest: todos os **49 seletores de r5** preservados na mesma ordem exata, com identidade do filho exigida na CLI-04 real e dublê da verificação no autocheck PG (B02), todos os 25 escopos `evidence_export_scope` ligados a `scenario_requirements` por fase e cenário (B08), exits pai/filho obrigatórios, comparação estável CLI com validação por tentativa e sonda direta usando literais congelados e campos reais `judge_model`/`provider_model` (B10) | `74fa8711abe2687188870e54297f6b5622313f4a0d011c17b300a1d36d4d64c2` |
| `evals/tests/test_t054_suporte_repros_r6.py` | Suíte versionada exclusiva de repros offline isolados do suporte r6 (B02, B05–B10), invocando funções reais r6 + controles adversariais com dublês restritos ao próprio arquivo (sem infra/focal CLI) | `5acde1b710da10a2d1a1570d5fd19df26f85db82adc3e6986dec9b3b318b2923` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alteração.

---

## 2. Coleta offline (`pytest --collect-only`) — saída literal e exit code

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r6.py
```

- **Exit code:** `0` · **Warnings:** `0` · **Casos coletados:** `49 tests collected in 0.05s` (49/49 seletores idênticos em ordem a r5; CLI-01 a CLI-08: 2/1/4/13/2/12/2/13).

```text
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r6.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

49 tests collected in 0.05s
```

---

## 3. Verificações realizadas e limitações honestas

1. **Verificações realizadas:**
   - `ast.parse` validado nos 4 módulos r6 e em `_SITECUSTOMIZE_SOURCE`.
   - `sha256sum -c` verde nos manifestos v1 (4/4), r2 (5/5), r3 (5/5), r4 (6/6), r5 (7/7) e snapshot (268/268).
   - Suíte versionada de repros offline isolados `evals/tests/test_t054_suporte_repros_r6.py` executada com captura literal (`repro-suporte-r6.cmd`, `repro-suporte-r6.txt`, `repro-suporte-r6.exit`): **7 passaram, exit 0** (com falhas históricas próprias de construção preservadas separadamente em `repro-suporte-r6-tentativa1..3.{cmd,txt,exit}`, nunca apagadas).
2. **Limitações honestas (sem falsificar status):**
   - **Focal CLI-01–08 r6:** **Não executado** (aguarda revisão independente OpenAI, G3 humano dos novos bytes e autorização expressa da focal).
   - **Identidade efetiva 22 documento / 6 consulta (A2):** **Bloqueado** (produto não configura `task_type`; CLI-05 falha explicitamente na comprovação A2).
   - **Teardown integrado real com Docker/PostgreSQL/Qdrant:** **Bloqueado** (nenhum container/banco real executado nesta rodada).
   - **Build, lint, formatador, validador e APIs pagas:** **Não executado**.
