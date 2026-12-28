# T-054 — Submissão de Pacote Revisado (r7) ao Gate G3 — Acordo Escrito Pós-r6 (Opção 2, `EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_32e43e0faf4d`, task `task_dc16a3335ed1`)
- **Origem desta rodada r7:** implementação restrita exclusivamente ao acordo escrito pós-r6 (`alinhamento-google-pos-r6.md` + substituições normativas prevalentes de `alinhamento-openai-pos-r6.md`, `ctx_dc14f46f5d16`, opção 2) para fechar os remanescentes B02 e B06–B10 de `revisao-openai-suporte-r6.md`, preservando integralmente B01, B03, B04 e B05 (`Passou por inspeção` em r6) e 100% dos bytes históricos de v1 a r6.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`, escopo A1–A5), com determinação do principal para r7 restrito e repros isolados offline do próprio suporte (não autoriza focal congelada/completa, CLI-01–08, infraestrutura real nem APIs pagas).
- **Gate G3 r7 (aprovação dos novos bytes):** **Pendente de revisão independente OpenAI posterior e aprovação humana** (não declarado pronto para G3 sem revisão independente).
- **Execução focal CLI-01–08, containers/PostgreSQL/Qdrant reais, APIs pagas, build/lint/formatador e validador:** **Não executado**.
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6 (A2), teardown integrado real, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r7 (SHA-256)

Todos os manifestos anteriores foram verificados com `sha256sum -c`:
- `casos-g3.sha256`: **Passou** (4/4)
- `casos-g3-r2.sha256`: **Passou** (5/5)
- `casos-g3-r3.sha256`: **Passou** (5/5)
- `casos-g3-r4.sha256`: **Passou** (6/6)
- `casos-g3-r5.sha256`: **Passou** (7/7)
- `casos-g3-r6.sha256`: **Passou** (19/19)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)

| Arquivo (novo r7) | Papel no pacote G3 r7 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r7.py` | Fixture privada de PostgreSQL administrativo descartável: rejeição de `image`/`state` vazios em `capture_docker_container_inventory` (B07), erro Docker neutro em `_run_docker` com `raise ... from None`, captura local e limpeza `err.__context__ = None` APÓS o primeiro levantamento + relançamento por `raise` sem argumento (receita normativa OpenAI §5.1, B09), e `strip()` antes de `[:12]` em `removal.container_id` garantindo idempotência estrita (B09). | `9a6e3044c1d182c68aa6d18d29d0f331c1a9fe2e79247c6ad6e88b2fe1c5ee85` |
| `evals/tests/t054_cli_support_r7.py` | Suporte CLI r7 independente: pré-condição de isolamento B02 nas quatro fronteiras do filho (`docker run`, `docker rm` proxy + wrapper, `CREATE DATABASE`, `DROP DATABASE`) com listener SQLAlchemy obrigatório fora do tratamento de telemetria e recusa de engine se instalação falhar; helpers puros compartilhados no pai (`evaluate_process_trace_integrity`, `is_valid_boundary_event_structure`, `is_valid_wire_record_structure`) + adaptador de I/O `derive_trace_integrity_from_files` (B07/B10-1); rejeição de `image`/`state` vazios no inventário do filho preservando parcial; checagem ativa `unexpected_present_artifact:*`, abertura `opening` vinculada a `run-<run_id>/ledger.jsonl` e `authorization_id`, distinção entre `[]` válido, `invalid_inventory_phase:*` e `filtered_inventory_phase:*`, e validação estrutural de `wire_trace` (B08); `daemon_id_sha256_prefix` em `private_postgres_admin.daemon` e projeção OpenRouter `only`/`order`/`data_collection` com paridade pai↔filho (B09). | `d8b4f503cc12953c7e800a9cbd43aefd30040ce97b5800a2912e571d9c3bba4d` |
| `evals/tests/test_t054_cli_calibracao_r7.py` | 49 casos executáveis pytest (todos os **49 seletores de r6** preservados na mesma ordem exata): assinatura exata de 6 keywords do dublê `start_private_postgres_admin` comparada via `inspect.signature` capturado antes do monkeypatch (B06); `_assert_process_isolation_invariants` delegando ao helper puro compartilhado (B07/B10-1); perfis de ledger alinhados à ordem real do lançador (incluindo sessão aberta sem admissão, colisão CLI-08 com histórico semeado e variante local `a5_real_cli_fail_oracle`, B08); `_assert_single_attempt_manifest_binding` + `_assert_cli_json_stable_equivalence` simétricos para baseline e actual (B10-2); oráculo compartilhado `_assert_single_created_identity` (`len(created) == 1 and observed is created[0]`), braço `gemini_timeout`/`ReadTimeout` e canais `file`/`stderr_fallback` por estágio (B10-3). | `3a973db6c4924bd514bf9555cd87b6d2441855de1847f5826447246ec6a5bfb6` |
| `evals/tests/test_t054_suporte_repros_r7.py` | Suíte versionada exclusiva de repros offline isolados do acordo pós-r6 (B02, B06–B10), com controles adversariais, paridade pai↔filho e mutação (clone pós-criado e pré-criado), usando apenas dublês restritos a teste. | `6310ff2d0f28dc31a4aa481558fcc7230a125ce6d6ce58ea442646ff2034c0f5` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alteração.

---

## 2. Coleta offline (`pytest --collect-only`) — saída literal e exit code

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r7.py
```

- **Exit code:** `0` · **Warnings:** `0` · **Casos coletados:** `49 tests collected in 0.25s` (49/49 seletores idênticos em ordem a r6; CLI-01 a CLI-08: 2/1/4/13/2/12/2/13).

```text
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r7.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

49 tests collected in 0.25s
```

---

## 3. Verificações realizadas e limitações honestas

1. **Verificações realizadas:**
   - `ast.parse` validado nos 4 módulos r7 e em `_SITECUSTOMIZE_SOURCE`.
   - `sha256sum -c` verde nos manifestos v1 (4/4), r2 (5/5), r3 (5/5), r4 (6/6), r5 (7/7), r6 (19/19) e snapshot (268/268).
   - Comparação programática confirmou 49/49 seletores idênticos em ordem entre `test_t054_cli_calibracao_r6.py` e `test_t054_cli_calibracao_r7.py`.
   - Suíte versionada de repros offline isolados `evals/tests/test_t054_suporte_repros_r7.py` executada com captura literal (`repro-suporte-r7.cmd`, `repro-suporte-r7.txt`, `repro-suporte-r7.exit`): **6 passaram, 1 warning, exit 0** (com a tentativa inicial falha preservada intacta em `repro-suporte-r7-tentativa1.{cmd,txt,exit}`, que inclusive capturou bug real de detecção de `[REDACTED_FORMAT]` em `_sanitize_db_list_with_status`/`_sanitize_docker_list_with_status`).
2. **Limitações honestas (sem falsificar status):**
   - **Revisão independente OpenAI e Gate G3 r7:** **Pendente** (este pacote não é declarado pronto para G3 sem revisão independente posterior).
   - **Focal CLI-01–08 r7:** **Não executado** (aguarda revisão independente OpenAI, G3 humano dos novos bytes e autorização expressa da focal).
   - **Identidade efetiva 22 documento / 6 consulta (A2):** **Bloqueado** (produto não configura `task_type`; CLI-05 falha explicitamente na comprovação A2, sem síntese por prefixo).
   - **Teardown integrado real com Docker/PostgreSQL/Qdrant:** **Bloqueado** (nenhum container/banco real executado nesta rodada).
   - **Build, lint, formatador, validador e APIs pagas:** **Não executado**.
