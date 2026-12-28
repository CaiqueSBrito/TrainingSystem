# T-054 — Submissão de Pacote Revisado (r3) ao Gate G3 — Correções Integrais A1–A5 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_e5686b3ab479`, task `task_313793cccd2b`)
- **Origem desta rodada r3:** correção integral de todos os achados A1–A5 e ressalvas do parecer independente OpenAI `revisao-openai-suporte-r2.md` (`ctx_6bef86c1600f`) sobre r2 (`ctx_9cf4b6f48cf9`). O pacote r2 foi **rejeitado**, não possui G3 e teve todos os seus bytes preservados integralmente como histórico.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`). Esta autorização cobre a preparação corretiva r3, **não aprova os novos bytes (G3 r3)** e **não autoriza nova execução focal**.
- **Gate G3 r3 (aprovação deste pacote revisado):** **Pendente de revisão independente OpenAI e aprovação humana**.
- **Execução focal dos casos r3, testes, containers, build/lint/formatador e `uv run validar-governanca`:** **Não executado** (proibidos antes de revisão independente, novo G3 e autorização expressa).
- **Gate G4 T-054, pacote numérico operacional (79 envios / 84 min), identidade efetiva 22/6, corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r3 (SHA-256)

Os arquivos do pacote G3 v1 (`evals/tests/t054_cli_support.py`, `evals/tests/test_t054_cli_calibracao.py`, `casos-g3.md`, `casos-g3.sha256`), os arquivos históricos r2 rejeitados (`t054_postgres_support_r2.py`, `t054_cli_support_r2.py`, `test_t054_cli_calibracao_r2.py`, `casos-g3-r2.md`, `diferenças-r2.md`, `casos-g3-r2.sha256`), a tarefa canônica `tarefas/T-054.md`, as provas históricas pós-G3, o snapshot `snapshot-suporte-r2.sha256`, o lançador, os runners, os casos T-053/T-048 e todo o código de produto permaneceram **intocados**.

| Arquivo (novo r3) | Papel no pacote G3 r3 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r3.py` | Fixture privada de PostgreSQL administrativo descartável com daemon Docker local verificado uniforme e despoisoning (`DOCKER_*`/proxies), verificação local de ambas as imagens (`postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2`, `--pull=never`), rótulos de propriedade e cleanup desde tentativa/timeout de criação, sentinelas reais e relatório de teardown pós-fixture (A1/A4) | `19c2c3b636278a51442efeaef008d0f80b5f4ba7320ff87b781acbecee4d8330` |
| `evals/tests/t054_cli_support_r3.py` | Suporte CLI r3 independente: `cwd` privado vazio sem `.env` real; precedência absoluta de `APP_POSTGRES_*` e `DOCKER_HOST` validados; validação de forma/cardinalidade A2 sem `TypeError`; observador pré-bootstrap `EvalJudgeConfig.from_mapping` (A3); inventário `during` real Docker+PG e encerramento pai/filho por grupo de processos em timeout (A4); observador não invasivo com `observer_errors` separado e `evidence_export_scope` pós-teardown/oráculos (`T054_R3_EVIDENCE_DIR`) com schema e valores sanitizados por artefato sem copiar ledger/manifesto/relatório brutos (A5) | `bbefd19c5870afde5d61ee829010ccb57ef459cc5c4db8c5a362cca4ce5cb6c8` |
| `evals/tests/test_t054_cli_calibracao_r3.py` | 49 casos executáveis pytest: todos os **45 seletores originais v1** + **3 complementos r2** preservados + **1 complemento r3** offline para invariantes A1/A4 (`cwd` privado, precedência de ambiente, daemon local, propriedade de container e timeout pai/filho) | `e14bad18fd4c01d587d6c0a4b4443aa24eefaa32c30872c81877efe11669b636` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alterar esse arquivo. Não aprovam tarifas, cotas, 79 envios, 84 min ou corrida paga.

---

## 2. Matriz Caso CLI → Requisitos `EVAL-FIN` → Seletores pytest r3 (49 casos coletados)

| Caso da Proposta | Requisitos `EVAL-FIN` | Seletores pytest (`evals/tests/test_t054_cli_calibracao_r3.py::...`) | Correções A1–A5 aplicadas em r3 | Status |
| --- | --- | --- | --- | --- |
| **CLI-01 — Despacho real + invariantes A1/A4** | `EVAL-FIN-001`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess`<br>`test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards` *(novo complemento r3 A1/A4)* | A1 (`cwd` privado sem `.env`, daemon local uniforme, precedência de ambiente, verificação de ambas as imagens), A4 (inventários reais antes/durante/depois/pós-fixture com ID Docker/PG e sentinelas simultâneas, propriedade de container e encerramento pai/filho em timeout), A5 (exportação durável pós-teardown) | `Não executado` (coletado) |
| **CLI-02 — Reconciliação (`--reconcile-only`)** | `EVAL-FIN-007`, `EVAL-FIN-009` | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | Preservado + `cwd_has_dotenv=False`, `observer_errors=[]` e `evidence_export_scope` | `Não executado` (coletado) |
| **CLI-03 — Guarda pré-bootstrap e ambiente** | `EVAL-FIN-001`, `EVAL-FIN-008` | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]`<br>`test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]`<br>`test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | A1/A3 (envenenamento efetivo de `APP_POSTGRES_*` no processo pai via `monkeypatch` e `extra_parent_env` descartado em pai e filho; zero admissão no ledger nas sondas), A5 | `Não executado` (coletado) |
| **CLI-04 — Parâmetros financeiros via CLI** | `EVAL-FIN-002`, `EVAL-FIN-003`, `EVAL-FIN-008` | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]`<br>`test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]`<br>`test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | A1 (Postgres privado + daemon local uniforme para `missing_operation_tariff` e `fixture_real_httpx`), A3 (motivo causal em todos os 13 casos + conferência de ledger sem admissão indevida em todos, incluindo `missing_operation_tariff` e `fixture_real_httpx`), A5 | `Não executado` (coletado) |
| **CLI-05 — Fluxo positivo completo + Oráculo estrito A2** | `EVAL-FIN-001`, `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-006`, `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace`<br>`test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` *(complemento A2 reforçado)* | A1, A2 (forma/cardinalidade validadas sem `TypeError` em lista/objeto JSON e rejeição de presença/lote omitidos ou parciais; 22/6 permanece `Bloqueado` no produto atual), A4 (inventários completos antes/durante/depois/pós-fixture), A5 (exportação durável mesmo na falha A2 distinguindo `cli_status="Passou"` de `oracle_outcome="Bloqueado"`) | `Não executado` (coletado; nota: 22/6 permanece **Bloqueado** no produto atual sem `task_type`) |
| **CLI-06 — Teto, exaustão, prazo e retenção** | `EVAL-FIN-002`, `EVAL-FIN-004`, `EVAL-FIN-005`, `EVAL-FIN-008` | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send`<br>`test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]`<br>`test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]`<br>`test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]`<br>`test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | A1 (Postgres privado + daemon local uniforme), A3 (vincula reserva integral exata ao `call_id` da última chamada admitida, exclui liquidação e qualquer envio posterior de qualquer operação nas 6 variantes, incluindo as 3 DeepSeek), A5 | `Não executado` (coletado) |
| **CLI-07 — Corrida única e concorrência** | `EVAL-FIN-007` | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration`<br>`test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | Preservado + invariantes de isolamento e `evidence_export_scope` | `Não executado` (coletado) |
| **CLI-08 — Restrições, cleanup real/focal e auditoria A5** | `EVAL-FIN-008`, `EVAL-FIN-009` | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[diff]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[evaluate]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[execute]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[e10]`<br>`test_cli_08_forbidden_modes_rejected_via_cli[promote]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]`<br>`test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]`<br>`test_cli_08_existing_output_dir_refused_without_overwriting_history`<br>`test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` *(focal sanitização/finally com dublês, explicitamente rotulado)*<br>`test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` *(complemento A4 reforçado)*<br>`test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` *(complemento A5 reforçado)* | A3 (`divergent_endpoint_slug` pré-bootstrap em `EvalJudgeConfig.from_mapping` sem Postgres, com `wire_trace == []`, zero admissões e zero `sandbox.*`; `divergent_pricing_route` exclui `openrouter.ai`, host divergente e admissão DeepSeek; `existing_output_dir` exige `output_dir_already_exists` e integridade de saída+histórico), A4 (falha pós-bootstrap com sinal fixo, `provider_transport_error`, correlação 1-a-1 envio/reserva, inventários antes/durante/depois/pós-fixture), A5 (sanitização de valores sensíveis em campos permitidos, URL sem segredo/query/userinfo, exportação por schema no caminho real da CLI, falha do observador sem alterar exceção/retorno, diagnósticos sem ecoar segredos) | `Não executado` (coletado) |

---

## 3. Coleta offline (`pytest --collect-only`) — saída literal e exit code

Comando executado offline reutilizando o ambiente Python somente leitura (`UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv"`), sem instalar dependências, sem criar containers e sem executar testes:

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r3.py
```

- **Exit code:** `0`
- **Casos coletados:** `49 tests collected in 0.13s` (45 originais preservados + 3 complementos r2 preservados + 1 complemento r3 A1/A4)

```text
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_expired_deadline_blocks_via_cli_before_any_send
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[baseline]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[diff]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[evaluate]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[execute]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[e10]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_forbidden_modes_rejected_via_cli[promote]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_existing_output_dir_refused_without_overwriting_history
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts
evals/tests/test_t054_cli_calibracao_r3.py::test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets

49 tests collected in 0.13s
```

---

## 4. Revisão estática própria e limitações honestas

1. **Verificação estática realizada:**
   - `ast.parse` validado nos 3 novos módulos Python r3 **e** no código-fonte embutido `_SITECUSTOMIZE_SOURCE` de `t054_cli_support_r3.py`.
   - Zero ocorrências de `TODO`, `FIXME`, `XXX`, `NotImplementedError`, `pytest.skip`, `pytest.xfail` ou imports de r2/v1 nos novos módulos r3.
   - `sha256sum -c` verde em `casos-g3-r2.sha256` (5/5), `casos-g3.sha256` (4/4) e `snapshot-suporte-r2.sha256` (268/268).
2. **Limitações honestas:**
   - **Execução não realizada antes de revisão independente e G3 r3:** nenhum teste, container Docker, build, lint, formatador ou validador foi executado neste despacho; comportamentos em tempo de execução só serão comprovados após revisão independente OpenAI, aprovação G3 r3 e autorização expressa da focal única.
   - **Identidade efetiva 22/6 (A2) permanece `Bloqueado`:** como `packages/llm/src/training_llm/__init__.py` não configura `task_type` no `EmbedContentConfig`, o caso `CLI-05` em r3 **deve falhar explicitamente** na asserção final `classify_effective_embedding_observations`, mantendo o bloqueio honesto de 22/6 até decisão humana separada (sem mutar modelos nem inferir por prefixo).
   - **Pré-condição local Docker:** os casos de sandbox real exigem daemon Docker local verificado e imagens já presentes `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` (`--pull=never`); ausência implica `Bloqueado` (`BlockedInfrastructureError`), nunca pull ou fake.
   - **Alcance de segurança e auditoria (A5):** a verificação de ausência de segredos cobre apenas chaves e artefatos efetivamente inspecionados (não é scanner global do host); a negação de rede em Python não controla subprocessos `docker` nem o driver nativo, não substituindo firewall global do host ou do daemon Docker.

---

## 5. Gates pendentes

1. Revisão estática independente OpenAI deste pacote r3 (a cargo do coordenador).
2. Aprovação humana explícita **G3 r3** destes arquivos/hashes novos (preservando os hashes históricos G3 v1 e o histórico rejeitado r2).
3. Autorização humana expressa para uma única execução focal completa sobre `test_t054_cli_calibracao_r3.py` (offline, sem API paga, com exportação durável de evidências via `T054_R3_EVIDENCE_DIR`).
4. Revisão independente OpenAI das evidências da nova focal, validação final autorizada (`uv run validar-governanca`), **G4** humano da T-054 e decisão separada sobre identidade efetiva 22/6, pacote operacional (79 envios / 84 min), tarifas vinculantes, corrida paga T-048, commit/push/merge/deploy.
