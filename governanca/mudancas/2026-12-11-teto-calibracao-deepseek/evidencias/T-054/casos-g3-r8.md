# T-054 — Submissão de Pacote Revisado (r8) ao Gate G3 — Correções Pontuais Pós-r7 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_3ea249987d69`, task `task_0956495209d8`)
- **Origem desta rodada r8:** correção cirúrgica exclusiva dos 9 remanescentes pontuais de `revisao-openai-suporte-r7.md` (`ctx_66bcc6c1bbd5`) e `repro-pos-r7.md §Confronto` após os dois repros reais `ctx_273518dd7a71`, sem redesign e sem ampliar produto.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`, escopo A1–A5), com autorização do principal para correção pontual r8 e repros isolados offline (não autoriza focal congelada/completa, infraestrutura real nem APIs pagas).
- **Gate G3 r8 (aprovação dos novos bytes):** **Pendente de revisão independente OpenAI posterior e aprovação humana**.
- **Execução focal CLI-01–08, containers/PostgreSQL/Qdrant reais, APIs pagas, build/lint/formatador e validador:** **Não executado**.
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6 (A2), teardown integrado real, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r8 (SHA-256)

Todos os manifestos anteriores foram verificados com `sha256sum -c`:
- `casos-g3.sha256`: **Passou** (4/4)
- `casos-g3-r2.sha256`: **Passou** (5/5)
- `casos-g3-r3.sha256`: **Passou** (5/5)
- `casos-g3-r4.sha256`: **Passou** (6/6)
- `casos-g3-r5.sha256`: **Passou** (7/7)
- `casos-g3-r6.sha256`: **Passou** (19/19)
- `casos-g3-r7.sha256`: **Passou** (13/13)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)

| Arquivo (novo r8) | Papel no pacote G3 r8 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r8.py` | Fixture privada de PostgreSQL administrativo descartável: adiciona `_parse_strict_docker_info_output` exigindo exatamente 1 linha útil com exatamente 2 colunas separadas por `\t` em `resolve_verified_local_docker_env` e `verify_docker_daemon_identity` (B02), preservando integralmente B03, B06, B07 e B09. | `4748a5099356a74495b06d1058130053088be295488cb5fe8d73cc52a6510652` |
| `evals/tests/t054_cli_support_r8.py` | Suporte CLI r8 independente: `opening` real vinculado ao caminho exato `history_root/run-<id>/ledger.jsonl` + coerência de stdout/manifestos/autorização sem exigir `run_id` sintético no evento (B08); `docker info` 1 linha / 2 colunas no filho (B02); `evaluate_process_trace_integrity` com checagem de `isinstance(phase, str)` antes da pertinência e entrada bruta comum nos 3 consumidores (B07/B10-1); `is_valid_raw_wire_record_structure` + `_sanitize_url_path` rejeitando `path=""`/espaços + contagem de `malformed_trace_lines["wire_trace"]` em `invalid_wire_trace_records` preservando B05 (B08); marcador único fechado `[DIVERGENT_OR_INVALID_PROVIDER]` em `provider.only/order` filho↔pai e paridade de `max_tokens: None` (B09). | `f77384c79f9a04cb4d95b02515fd8b8cbe16f6c5d10ebf3f47202f3da2d1fa3` |
| `evals/tests/test_t054_cli_calibracao_r8.py` | 49 casos executáveis pytest (**49/49 seletores idênticos em ordem a r7 e r6**): retorno e reuso de `during_daemon` em `_assert_real_sandbox_lifecycle_and_sentinels` eliminando `NameError` (B02); helpers reutilizáveis `_build_fake_start_private_postgres_admin` e `_assert_fake_start_admin_signature_matches_real` (B06); `_snapshot_history_tree`, fronteira causal e ausência de manifesto na segunda corrida CLI-07 (B08); reuso de `_assert_single_created_identity` nas sondas diretas CLI-08 (B10-3). | `2491dc6353d28fd0aee31e26a175c46e962db419a6175abe3407414043fad5dc` |
| `evals/tests/test_t054_suporte_repros_r8.py` | Suíte versionada exclusiva de 9 repros offline isolados cobrindo integralmente todos os remanescentes pós-r7 (entradas públicas offline reais `run_public_cli`, invocação direta do oráculo de lifecycle, `docker info` estrito por braço, autocheck admin + rollback `docker port`, `phase` bruto nos 3 consumidores + CLI real, segunda corrida, wire bruto + perfis faltantes, paridade `provider` com sentinela conhecida, equivalência pública offline slug/`reconciled` + wrappers sabotados pré/pós para os 4 tipos). | `b4981201f30ab040a482ff0cfdc7e6eba225d2cd36ccf274f8d807c29d45a923` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alteração.

---

## 2. Coleta offline (`pytest --collect-only`) — saída literal e exit code

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r8.py
```

- **Exit code:** `0` · **Warnings:** `0` · **Casos coletados:** `49 tests collected in 0.05s` (49/49 seletores idênticos em ordem a r7 e r6; CLI-01 a CLI-08: 2/1/4/13/2/12/2/13).

```text
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r8.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

49 tests collected in 0.05s
```

---

## 3. Verificações realizadas e limitações honestas

1. **Verificações realizadas:**
   - `ast.parse` validado nos 4 módulos r8 e em `_SITECUSTOMIZE_SOURCE`.
   - `sha256sum -c` verde em todos os manifestos históricos (`casos-g3` 4/4, `r2` 5/5, `r3` 5/5, `r4` 6/6, `r5` 7/7, `r6` 19/19, `r7` 13/13, `snapshot-suporte-r2` 268/268) e no manifesto `casos-g3-r8.sha256` (16/16).
   - Comparação programática confirmou 49/49 seletores idênticos em ordem entre `test_t054_cli_calibracao_r7.py` e `test_t054_cli_calibracao_r8.py`.
   - Suíte versionada de repros offline isolados `evals/tests/test_t054_suporte_repros_r8.py` executada com captura literal (`repro-suporte-r8.cmd`, `repro-suporte-r8.txt`, `repro-suporte-r8.exit`): **9 passed, 1 warning, exit 0** (com as tentativas iniciais falhas preservadas intactas em `repro-suporte-r8-tentativa1.{cmd,txt,exit}` e `repro-suporte-r8-tentativa2.{cmd,txt,exit}`).
2. **Limitações honestas (sem falsificar status):**
   - **Revisão independente OpenAI e Gate G3 r8:** **Pendente** (não declarado pronto para G3 sem revisão independente posterior).
   - **Focal CLI-01–08 r8:** **Não executado** (aguarda revisão independente OpenAI, G3 humano dos novos bytes e autorização expressa da focal).
   - **Identidade efetiva 22 documento / 6 consulta (A2):** **Bloqueado** (produto não configura `task_type`; semântica de embedding inalterada).
   - **Teardown integrado real com Docker/PostgreSQL/Qdrant:** **Bloqueado** (nenhum container/banco real executado nesta rodada).
   - **Build, lint, formatador, validador e APIs pagas:** **Não executado**.
