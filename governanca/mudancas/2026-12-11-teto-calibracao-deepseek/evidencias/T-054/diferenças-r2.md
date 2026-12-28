# T-054 — Diferenças do Pacote Revisado r2 (A1–A5) e Mapa de Seletores

- **Referência histórica preservada (v1, intocada):**
  - `evals/tests/t054_cli_support.py` (`18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267`)
  - `evals/tests/test_t054_cli_calibracao.py` (`f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8`)
  - `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.md` (`3017f0612be48b62302b55d0ac81b963f71dcfa3a3050e2fcd8afe04209d9ffd`)
- **Novos arquivos candidatos G3 r2:**
  - `evals/tests/t054_postgres_support_r2.py` (`7ae3f5e078bc25cc59228f80865d21a06beb8c58551bc88570f8cc76981582b8`)
  - `evals/tests/t054_cli_support_r2.py` (`af9bf59a122fbca1eafde9cd8a439711fe2911eb6bdc4a81d0b3cee0cabc0058`)
  - `evals/tests/test_t054_cli_calibracao_r2.py` (`62386f375ee0bd1db81bd5eeabe23628cd604fa55f88fb477fea3084a1fe0e6d`)
- **Arquivos intocados:** lançador, runners, produto, `t053_financeiro_fixtures.py`, `test_t053_teto_calibracao_deepseek.py`, casos/manifestos T-048, tarefa `tarefas/T-054.md`, provas históricas pós-G3, dependências, lock, modelos, prompts e datasets.

---

## 1. Rastreabilidade A1–A5 (Proposta → Implementação r2)

| Achado | Lacuna original (revisão OpenAI `ctx_c009dfd930c6`) | Correção implementada em r2 (exclusivamente em testes) |
| --- | --- | --- |
| **A1** | Suporte não fornecia `APP_POSTGRES_*` ao ambiente do subprocesso CLI para `create_lineage_engine()`. | `t054_postgres_support_r2.py` provisiona PostgreSQL descartável real `postgres:17.11-alpine` com `--pull=never`, porta dinâmica em `127.0.0.1`, credenciais sintéticas exclusivas, espera pronta TCP (`pg_isready -h 127.0.0.1` + `SELECT 1`) e `docker rm -f` garantido em `finally`. `_build_clean_subprocess_env` em `t054_cli_support_r2.py` remove todas as `APP_POSTGRES_*` herdadas do ambiente pai e injeta somente o mapa loopback validado. Ausência de Docker/imagem falha explicitamente (`BlockedInfrastructureError` / `Bloqueado`), sem pull/skip/fake. |
| **A2** | CLI-05 pulava validação de `wire_task_type` quando `None` e aceitava separação 22/6 por prefixo/ledger. | `t054_cli_support_r2.py` registra `wire_task_type` literal, `wire_task_type_present`, `wire_task_types` e `wire_effective_embedding_kind` separados de `payload_text_kind_diagnostic`. `classify_effective_embedding_observations` exige `RETRIEVAL_DOCUMENT` ou `RETRIEVAL_QUERY` literais e falha explicitamente (`Bloqueado (A2 ...)`) quando `None`, ausente, desconhecido ou divergente. CLI-05 mantém as checagens independentes (3 juízos, 28 embeddings totais, 48 DeepSeek, 79 total, 1-a-1, invariantes DeepSeek, 27 hashes T-048) e falha explicitamente em 22/6 sem produto alterado. Novo caso `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` prova o oráculo. |
| **A3** | `CLI-04[missing_operation_tariff]`, `CLI-08[divergent_pricing_route]` e `CLI-08[divergent_endpoint_slug]` aceitavam `calibration_execution_blocked` genérico sem comprovar causa/estágio; demais negativos CLI-04 não conferiam motivo exato. | Todos os 12 vetores de CLI-04 mapeados ao `reason_code` causal exato do lançador (`_CLI_04_EXPECTED_REASON_CODES`). `missing_operation_tariff` usa Postgres privado, exige `missing_tariff_deepseek_ragas_judge`, chegada comprovada em `guard.classify_external_request`, apenas prefixo Gemini permitido e zero OpenRouter. `divergent_pricing_route` exige `divergent_route_deepseek_ragas_judge` + `guard.classify_external_request` + zero envio na rota proibida. `divergent_endpoint_slug` executa com sandbox real e exige bootstrap Postgres `ok` + recusa causal `EvalConfigError` (`endpoint_slug_mismatch`) em `judge_config.validate_candidate` + zero OpenRouter. CLI-03 também verifica `reason_code` causal por sonda. |
| **A4** | Cleanup focal usava dublês (`install_sandbox_boundary_spy=True`), sem inventários reais antes/durante/depois nem sentinelas reais em sucesso e falha. | Teste focal com dublês (`test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts`) preservado e explicitamente rotulado como prova de sanitização/`finally`, não de infraestrutura real. CLI-01 e CLI-05 complementados com `sentinel_resources_context` (banco Postgres sentinela real + container Qdrant sentinela real fora do namespace do sandbox, removidos apenas no `finally` da fixture) e inventários sanitizados antes/durante/depois de Docker (identidade apenas) e bancos Postgres, sem substituir `start_qdrant`, `stop_qdrant`, `create_lineage_engine`, `migrate`, runner ou guarda por dublês. Novo caso `test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` injeta falha controlada apenas na primeira chamada externa sintética após criação real do sandbox. |
| **A5** | Ausência de presença booleana das chaves `APP_POSTGRES_*`, estágio/classe sanitizados em falhas e dependência de `/tmp`. | `process_trace` registra `admin_postgres_env_presence` exclusivamente booleano (nunca valor/DSN/senha). Observador não invasivo registra `boundary_trace` sob allowlist estrita (`ALLOWED_BOUNDARY_EVENT_KEYS`) e relança exceções intactas. `export_sanitized_evidence_bundle` (acionável explicitamente ou via `T054_R2_EVIDENCE_DIR`) copia traces, resumo, manifesto, ledger e `resource_inventory.json` para diretório durável fora de `/tmp`. Novo caso `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` comprova a allowlist e exportação. |

---

## 2. Mapa de seletores antigos (`test_t054_cli_calibracao.py`) → novos (`test_t054_cli_calibracao_r2.py`)

Todos os **45 seletores originais** foram preservados com **exatamente o mesmo nome de função e IDs de parametrização**, alterando apenas o caminho do módulo (`test_t054_cli_calibracao.py` → `test_t054_cli_calibracao_r2.py`):

| # | Seletor antigo (`evals/tests/test_t054_cli_calibracao.py::...`) | Seletor novo (`evals/tests/test_t054_cli_calibracao_r2.py::...`) | Mudança |
| --- | --- | --- | --- |
| 1 | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess` | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess` | A1, A4, A5 |
| 2 | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | A5 (export opcional) |
| 3 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]` | A3 (motivo causal) |
| 4 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]` | A3 (motivo causal) |
| 5 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]` | A3 (motivo causal) |
| 6 | `test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | `test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | A5 (presença booleana) |
| 7 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]` | A3 (`missing_pricing_table`) |
| 8 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]` | A3 (`invalid_pricing_table_json`) |
| 9 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]` | A3 (`expired_pricing_table`) |
| 10 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]` | A1, A3 (`missing_tariff_deepseek_ragas_judge` + boundary), A5 |
| 11 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]` | A3 (`non_binding_pricing_ceiling_deepseek_ragas_judge`) |
| 12 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]` | A3 (`unknown_pricing_unit_deepseek_ragas_judge`) |
| 13 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]` | A3 (`missing_run_limits`) |
| 14 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]` | A3 (`invalid_run_limits_json`) |
| 15 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]` | A3 (`run_limits_cap_exceeds_5_usd`) |
| 16 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]` | A3 (`deepseek_retries_forbidden`) |
| 17 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]` | A3 (`external_sandbox_backend_forbidden`) |
| 18 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]` | A3 (`proxy_configuration_forbidden`) |
| 19 | `test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | `test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | A1 (Postgres privado) |
| 20 | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace` | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace` | A1, A2 (oráculo estrito 22/6), A4, A5 |
| 21 | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send` | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send` | A5 (export opcional) |
| 22 | `test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send` | `test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send` | A1 (Postgres privado) |
| 23 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]` | `test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]` | A1 (Postgres privado) |
| 24 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]` | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]` | A1 (Postgres privado) |
| 25 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]` | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]` | A1 (Postgres privado) |
| 26 | `test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]` | `test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]` | A1 (Postgres privado) |
| 27 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]` | A1 (Postgres privado) |
| 28 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]` | A1 (Postgres privado) |
| 29 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]` | A1 (Postgres privado) |
| 30 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]` | A1 (Postgres privado) |
| 31 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]` | A1 (Postgres privado) |
| 32 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | A1 (Postgres privado) |
| 33 | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration` | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration` | A5 (export opcional) |
| 34 | `test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | `test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | A5 (export opcional) |
| 35 | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]` | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]` | Preservado |
| 36 | `test_cli_08_forbidden_modes_rejected_via_cli[diff]` | `test_cli_08_forbidden_modes_rejected_via_cli[diff]` | Preservado |
| 37 | `test_cli_08_forbidden_modes_rejected_via_cli[evaluate]` | `test_cli_08_forbidden_modes_rejected_via_cli[evaluate]` | Preservado |
| 38 | `test_cli_08_forbidden_modes_rejected_via_cli[execute]` | `test_cli_08_forbidden_modes_rejected_via_cli[execute]` | Preservado |
| 39 | `test_cli_08_forbidden_modes_rejected_via_cli[e10]` | `test_cli_08_forbidden_modes_rejected_via_cli[e10]` | Preservado |
| 40 | `test_cli_08_forbidden_modes_rejected_via_cli[promote]` | `test_cli_08_forbidden_modes_rejected_via_cli[promote]` | Preservado |
| 41 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]` | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]` | Preservado (causal `non_candidate_judge_forbidden`) |
| 42 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]` | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]` | A1, A3 (sandbox real + `EvalConfigError`/`endpoint_slug_mismatch` em `validate_candidate`), A5 |
| 43 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]` | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]` | A1, A3 (`divergent_route_deepseek_ragas_judge` + `guard.classify_external_request`), A5 |
| 44 | `test_cli_08_existing_output_dir_refused_without_overwriting_history` | `test_cli_08_existing_output_dir_refused_without_overwriting_history` | Preservado |
| 45 | `test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` | `test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` | A4 (explicitamente rotulado como prova focal de sanitização/`finally` com dublês) |

### Casos adicionais em r2 (3 novos, total 48)

| # | Seletor novo (`evals/tests/test_t054_cli_calibracao_r2.py::...`) | Propósito |
| --- | --- | --- |
| 46 | `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` | Prova unitária do oráculo estrito A2 (rejeita `None`, ausente, desconhecido e inconsistência com prefixo/ledger; aceita somente `RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY` consistentes). |
| 47 | `test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` | Prova real A4 de teardown em falha controlada injetada na primeira chamada externa sintética após criação efetiva do sandbox Postgres + Qdrant, preservando sentinelas reais e containers pré-existentes. |
| 48 | `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` | Prova unitária A5 da allowlist estrita de `boundary_trace` e da exportação durável de evidências sanitizadas fora de `/tmp`. |

---

## 3. Limitações honestas e pendências

1. **Nenhum teste foi executado neste despacho** (apenas `pytest --collect-only`, exit `0`, 48 casos). Nenhuma afirmação de testes verdes, G3 ou G4 é feita.
2. **CLI-05 não ficará verde para 22/6 sem mudança de produto:** como `training_llm` não define `task_type` em `EmbedContentConfig`, a nova asserção estrita A2 falhará explicitamente na verificação final 22/6 (mantendo o status honesto **Bloqueado** para consolidação numérica 22/6), após validar as checagens independentes (3/28/48/79, 1-a-1, DeepSeek, T-048 e cleanup real).
3. **Dependência de infraestrutura local na futura focal:** execução real exige Docker ativo e imagens locais `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` (`--pull=never`); ausência resulta em `Bloqueado`, nunca `skip`/`xfail`.
4. **Limites de auditoria A5:** a checagem de segredos cobre exclusivamente as chaves/artefatos inspecionados; o bloqueio de rede em Python não equivale a firewall global do host ou do daemon Docker.
5. **Gates pendentes:** revisão independente OpenAI, aprovação humana **G3 r2**, autorização humana de nova focal única, revisão OpenAI pós-focal, validador final e **G4** humano.
