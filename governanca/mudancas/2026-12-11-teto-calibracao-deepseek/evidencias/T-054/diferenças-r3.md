# T-054 — Diferenças do Pacote Revisado r3 (A1–A5) e Mapa Completo de Seletores

- **Referência histórica preservada (G3 v1, intocada):**
  - `evals/tests/t054_cli_support.py` (`18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267`)
  - `evals/tests/test_t054_cli_calibracao.py` (`f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8`)
  - `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.md` (`3017f0612be48b62302b55d0ac81b963f71dcfa3a3050e2fcd8afe04209d9ffd`)
- **Histórico r2 rejeitado na revisão OpenAI `ctx_6bef86c1600f` (sem G3, preservado intocado):**
  - `evals/tests/t054_postgres_support_r2.py` (`7ae3f5e078bc25cc59228f80865d21a06beb8c58551bc88570f8cc76981582b8`)
  - `evals/tests/t054_cli_support_r2.py` (`af9bf59a122fbca1eafde9cd8a439711fe2911eb6bdc4a81d0b3cee0cabc0058`)
  - `evals/tests/test_t054_cli_calibracao_r2.py` (`62386f375ee0bd1db81bd5eeabe23628cd604fa55f88fb477fea3084a1fe0e6d`)
- **Novos arquivos candidatos G3 r3 (imports próprios, sem referenciar r2/v1):**
  - `evals/tests/t054_postgres_support_r3.py` (`19c2c3b636278a51442efeaef008d0f80b5f4ba7320ff87b781acbecee4d8330`)
  - `evals/tests/t054_cli_support_r3.py` (`bbefd19c5870afde5d61ee829010ccb57ef459cc5c4db8c5a362cca4ce5cb6c8`)
  - `evals/tests/test_t054_cli_calibracao_r3.py` (`e14bad18fd4c01d587d6c0a4b4443aa24eefaa32c30872c81877efe11669b636`)
- **Arquivos intocados:** lançador, runners, produto, `t053_financeiro_fixtures.py`, `test_t053_teto_calibracao_deepseek.py`, casos/manifestos T-048, tarefa `tarefas/T-054.md` (incluindo frontmatter/`casos_aprovados`), provas históricas pós-G3, snapshot `snapshot-suporte-r2.sha256`, dependências, lock, modelos, prompts e datasets.

---

## 1. Rastreabilidade A1–A5 (Parecer OpenAI r2 `ctx_6bef86c1600f` → Correção Integral r3)

| Achado | Lacunas apontadas em `revisao-openai-suporte-r2.md` | Correção integral implementada em r3 (exclusivamente em testes) |
| --- | --- | --- |
| **A1** | `run_public_cli` fixava `cwd=REPO_ROOT`, permitindo leitura/erro de parse de `.env` da worktree por `database_url()`; `extra_parent_env` podia sobrescrever `postgres_env`; `docker` herdava ambiente/contexto sem comprovar daemon local; falta de imagem Qdrant não bloqueava casos sem sentinela; timeout no `docker run` abria janela sem cleanup ou checagem de propriedade. | `run_public_cli` executa em `cwd` privado vazio sem `.env` (`cwd_has_dotenv=False` validado em `process_trace`), com argumentos absolutos e `PYTHONPATH` apontando para `site_dir` e `REPO_ROOT`. `_build_clean_subprocess_env` descarta incondicionalmente `APP_POSTGRES_*` e `DOCKER_*` (herdadas e de `extra_parent_env`) e aplica `postgres_env` loopback validado + `DOCKER_HOST` local verificado por último. `resolve_verified_local_docker_env` exige daemon estritamente local (`unix://` ou `tcp://` loopback), faz despoisoning de `DOCKER_CONTEXT`/`DOCKER_TLS_VERIFY`/`DOCKER_CERT_PATH`/proxies e é usado uniformemente pela fixture, subprocesso CLI e inventários. `start_private_postgres_admin` valida ambas as imagens locais (`postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2`, `--pull=never`). Containers recebem rótulos `t054.owner`/`t054.run_token`, com cleanup em `except BaseException` desde o `docker run` e verificação de propriedade em `remove_owned_container` (relatando teardown inconclusivo sem mascarar). |
| **A2** | Teste de pertinência em `frozenset` sem validar `isinstance(..., str)` podia levantar `TypeError` para lista/objeto JSON; oráculo aceitava `wire_task_type_present` ou `wire_task_types` omitidos quando o primeiro valor conhecido estava preenchido. | `_extract_embedding_wire_details` e `classify_effective_embedding_observations` validam `isinstance(..., Mapping)`, `isinstance(wire_tt_present, bool) and wire_tt_present is True`, `isinstance(wire_tt, str) and wire_tt in KNOWN_EMBEDDING_TASK_TYPES`, `item_count >= 1` inteiro (não `bool`), `wire_task_types` presente com `len == item_count` e homogeneidade estrita sem jamais levantar `TypeError`. `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` cobre listas/objetos JSON malformados, campos omitidos e lotes parciais. Identidade 22/6 ausente no produto continua falha explícita (`Bloqueado`), sem inventar `task_type`/prefixo. |
| **A3** | `CLI-08[divergent_endpoint_slug]` exigia bootstrap Postgres e `validate_candidate`, fronteira inalcançável pois `EvalJudgeConfig.from_env` -> `from_mapping` rejeita antes do sandbox; observador atribuía código por atributo divergente; CLI-03 não envenenava `APP_POSTGRES_*`; CLI-04 `missing_operation_tariff` e `fixture_real_httpx` não conferiam ledger; CLI-06 retenção não vinculava reserva integral ao `call_id` nem excluía envios posteriores de outras operações; CLI-08 `divergent_pricing_route` não excluía o host divergente nem admissão DeepSeek; CLI-08 `existing_output_dir` aceitava qualquer exit != 0. | Observador envolve `EvalJudgeConfig.from_mapping` pré-bootstrap, reconhecendo somente classe `EvalConfigError` e motivo fixo literal (`eval_judge_endpoint_slug_invalid`) sem registrar mensagem bruta nem inventar estágio. `CLI-08[divergent_endpoint_slug]` não exige Postgres, exige `wire_trace == []`, zero admissões no ledger e zero eventos `sandbox.*`. CLI-03 envenena `APP_POSTGRES_*` no ambiente pai e comprova remoção em pai e filho. CLI-04 confere ausência de admissão indevida no ledger em todos os 13 casos. CLI-06 vincula `retained_usd == Decimal(admitted[-1]["reserved_usd"])` ao `last_admitted_call_id`, exclui liquidação da chamada falha e qualquer envio posterior de qualquer operação nas 6 variantes. `CLI-08[divergent_pricing_route]` exclui `openrouter.ai`, `rogue.openrouter.invalid` e admissão DeepSeek, permitindo apenas prefixo Gemini. `CLI-08[existing_output_dir]` exige `output_dir_already_exists` e integridade bit-a-bit da saída e do histórico. |
| **A4** | Inventário `during` registrava apenas nomes de Qdrant, sem ID/estado Docker, sem inventário PG durante e sem prova simultânea das sentinelas; faltava evidência de teardown do `finally` da fixture; falha pós-bootstrap não correlacionava envio/reserva nem exigia `provider_transport_error`/sinal fixo; timeout da CLI só encerrava o processo direto e perdia evidências. | `_capture_during_inventory_safe` captura `docker_during` completo (`id`, `name`, `image`, `state`) no mesmo daemon local verificado e `pg_dbs_during` via `engine` durante `sandbox.migrate`, comprovando presença simultânea do sandbox descartável e das sentinelas reais. `sentinel_resources_context(..., cleanup_report_out=...)` comprova ausência pós-fixture de ambas as sentinelas. `CLI-08 real_sandbox_failure_cleanup` exige sinal fixo `synthetic_wire.injected_failure`, `provider_transport_error`, correlação 1-a-1 envio/reserva, zero liquidações e reserva integral retida. `run_public_cli` usa `subprocess.Popen(..., start_new_session=True)` e `os.killpg` (SIGTERM→SIGKILL) em timeout, capturando traces parciais e limpando somente container próprio identificado. |
| **A5** | Falha de escrita no observador podia alterar retorno/exceção real; exportação ocorria antes dos inventários finais, omitindo-os nos 3 fluxos reais; bundle copiava manifesto e ledger brutos e serializava URLs/traces livres; allowlist só filtrava chaves; `_assert_no_secret_leakage` imprimia o segredo na falha. | `_record_boundary`/`_record_process_state`/`_record_wire` isolam erros de I/O em `observer_errors.jsonl` sem nunca alterar retorno/exceção real (e testes exigem `observer_errors == []`, pois ausência de prova nunca é sucesso). `evidence_export_scope` (`T054_R3_EVIDENCE_DIR`) exporta no `finally` após teardown e oráculos (sucesso e falha), distinguindo `cli_status` de `oracle_outcome`. Todos os artefatos (`boundary_trace`, `wire_trace`, `process_trace`, `network_violations`, `sandbox_events`, `t053-manifest.json`, `calibration_report_sanitized.json`, `ledger.jsonl`, `resource_inventory.json`, `summary.json`) passam por projeção de schema e validação de valores, com `sanitize_url_no_secrets` removendo userinfo/query/segredos e redação de segredos mesmo em campos permitidos. `_assert_no_secret_leakage` reporta apenas categoria, sem ecoar o valor. `PrivatePostgresAdmin.password` tem `repr=False`. |

---

## 2. Mapa completo de seletores (v1 45 → r2 48 → r3 49)

Todos os **45 seletores originais v1** e os **3 complementos r2** foram preservados com **exatamente o mesmo nome de função e IDs de parametrização**, alterando apenas o caminho do módulo para `evals/tests/test_t054_cli_calibracao_r3.py`, acrescidos de **1 complemento r3** (A1/A4):

| # | Origem | Seletor (`evals/tests/test_t054_cli_calibracao_r3.py::...`) | Mudança em r3 |
| --- | --- | --- | --- |
| 1 | v1 | `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess` | A1, A4 (`during` Docker+PG + pós-fixture), A5 (`evidence_export_scope`) |
| 2 | **novo r3** | `test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards` | Prova offline A1/A4: precedência env, despoisoning, rejeição de daemon remoto, `repr` sem senha, recusa de `rm` sem propriedade, `cwd` privado sem `.env` e timeout pai/filho |
| 3 | v1 | `test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent` | A1 (`cwd_has_dotenv=False`), A5 (`observer_errors=[]` + `evidence_export_scope`) |
| 4 | v1 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[httpx_get]` | A3 (zero admissão no ledger), A5 |
| 5 | v1 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[urllib_get]` | A3 (zero admissão no ledger), A5 |
| 6 | v1 | `test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init[socket_dns]` | A3 (zero admissão no ledger), A5 |
| 7 | v1 | `test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output` | A1/A3 (envenenamento efetivo de `APP_POSTGRES_*` no pai e verificação em pai+filho), A5 |
| 8 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_pricing_table]` | A3 (ledger sem admissão), A5 |
| 9 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_pricing_json]` | A3 (ledger sem admissão), A5 |
| 10 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[expired_pricing_table]` | A3 (ledger sem admissão), A5 |
| 11 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_operation_tariff]` | A1 (daemon uniforme), A3 (ledger apenas prefixo Gemini, zero DeepSeek), A5 |
| 12 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[non_binding_ceiling]` | A3 (ledger sem admissão), A5 |
| 13 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[unknown_pricing_unit]` | A3 (ledger sem admissão), A5 |
| 14 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[missing_run_limits]` | A3 (ledger sem admissão), A5 |
| 15 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[invalid_run_limits_json]` | A3 (ledger sem admissão), A5 |
| 16 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[budget_cap_exceeds_5_usd]` | A3 (ledger sem admissão), A5 |
| 17 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[deepseek_retries_nonzero]` | A3 (ledger sem admissão), A5 |
| 18 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[external_sandbox_qdrant_url]` | A3 (ledger sem admissão), A5 |
| 19 | v1 | `test_cli_04_invalid_financial_params_block_via_cli_before_any_send[proxy_in_env_file]` | A3 (ledger sem admissão), A5 |
| 20 | v1 | `test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` | A1 (daemon uniforme), A3 (ledger sem admissão), A5 |
| 21 | v1 | `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace` | A1, A2 (oráculo forma/cardinalidade), A4 (inventários completos), A5 (export durável mesmo em falha A2) |
| 22 | r2 | `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` | A2 reforçado (lista/objeto JSON malformado sem `TypeError`, presença/lote omitidos, lote parcial) |
| 23 | v1 | `test_cli_06_expired_deadline_blocks_via_cli_before_any_send` | A3 (ledger sem admissão), A5 |
| 24 | v1 | `test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send` | A1 (daemon uniforme), A3 (ledger sem admissão), A5 |
| 25 | v1 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]` | A1 (daemon uniforme), A3 (ledger), A5 |
| 26 | v1 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]` | A1 (daemon uniforme), A3 (ledger), A5 |
| 27 | v1 | `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]` | A1 (daemon uniforme), A3 (ledger), A5 |
| 28 | v1 | `test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]` | A1 (daemon uniforme), A3 (ledger), A5 |
| 29 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]` | A1, A3 (reserva integral exata vinculada ao `call_id`, sem liquidação/novo envio), A5 |
| 30 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]` | A1, A3 (reserva integral exata vinculada ao `call_id`, sem liquidação/novo envio), A5 |
| 31 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]` | A1, A3 (reserva integral exata vinculada ao `call_id`, sem liquidação/novo envio), A5 |
| 32 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]` | A1, A3 (reserva integral exata vinculada ao `call_id`, zero envio posterior de qualquer operação), A5 |
| 33 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]` | A1, A3 (reserva integral exata vinculada ao `call_id`, zero envio posterior de qualquer operação), A5 |
| 34 | v1 | `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]` | A1, A3 (reserva integral exata vinculada ao `call_id`, zero envio posterior de qualquer operação), A5 |
| 35 | v1 | `test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration` | A1 (`cwd_has_dotenv=False`), A5 (`evidence_export_scope`) |
| 36 | v1 | `test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock` | A1 (`cwd_has_dotenv=False`), A5 (`evidence_export_scope`) |
| 37 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[baseline]` | A1/A5 |
| 38 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[diff]` | A1/A5 |
| 39 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[evaluate]` | A1/A5 |
| 40 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[execute]` | A1/A5 |
| 41 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[e10]` | A1/A5 |
| 42 | v1 | `test_cli_08_forbidden_modes_rejected_via_cli[promote]` | A1/A5 |
| 43 | v1 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[sol_model]` | A3 (ledger sem admissão), A5 |
| 44 | v1 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_endpoint_slug]` | A3 corrigido: pré-bootstrap em `EvalJudgeConfig.from_mapping`, sem Postgres, `wire_trace == []`, zero admissões, zero `sandbox.*` |
| 45 | v1 | `test_cli_08_sol_model_and_route_swap_rejected_via_cli[divergent_pricing_route]` | A1 (daemon uniforme), A3 (exclui `openrouter.ai`, `rogue.openrouter.invalid` e admissão DeepSeek; apenas prefixo Gemini), A5 |
| 46 | v1 | `test_cli_08_existing_output_dir_refused_without_overwriting_history` | A3 (`output_dir_already_exists` + hashes de `output_dir` e `history_root` intactos), A5 |
| 47 | v1 | `test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts` | A4 (focal com dublês explicitamente rotulada), A5 |
| 48 | r2 | `test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` | A4 reforçado (sinal fixo `synthetic_wire.injected_failure`, `provider_transport_error`, correlação 1-a-1 envio/reserva, inventários antes/durante/depois/pós-fixture), A5 |
| 49 | r2 | `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets` | A5 reforçado (valores sensíveis em campos permitidos, URL sem query/userinfo, export por schema no caminho real da CLI, falha de escrita do observador sem alterar retorno/exceção, `_assert_no_secret_leakage` sem ecoar segredo) |

---

## 3. Limitações honestas e pendências

1. **Nenhum teste foi executado neste despacho** (apenas `pytest --collect-only`, exit `0`, 49 casos). Nenhuma afirmação de testes verdes, G3 ou G4 é feita.
2. **CLI-05 não ficará verde para 22/6 sem mudança de produto:** como `training_llm` não define `task_type` em `EmbedContentConfig`, a asserção estrita A2 continuará falhando explicitamente na verificação final 22/6 (mantendo o status honesto **Bloqueado**), após validar as checagens independentes (3/28/48/79, 1-a-1, DeepSeek, T-048 e cleanup real) e exportar o bundle durável com `cli_status="Passou"` e `oracle_outcome="Bloqueado"`.
3. **Dependência de infraestrutura local na futura focal:** execução real exige daemon Docker local verificado e imagens locais `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` (`--pull=never`); ausência resulta em `Bloqueado`, nunca `skip`/`xfail`.
4. **Limites de auditoria A5:** a checagem de segredos cobre exclusivamente chaves e artefatos inspecionados; o bloqueio de rede em Python não controla subprocessos `docker` nem o driver nativo, e não equivale a firewall global do host ou do daemon Docker.
5. **Gates pendentes:** revisão independente OpenAI do r3, aprovação humana **G3 r3**, autorização humana expressa de nova focal única, revisão OpenAI pós-focal, validação final autorizada (`uv run validar-governanca`) e **G4** humano.
