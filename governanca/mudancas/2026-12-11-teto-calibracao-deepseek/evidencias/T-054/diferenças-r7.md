# T-054 — Diferenças r6 → r7 (Exclusivamente Acordo Escrito Pós-r6, Opção 2)

- **Base:** `evals/tests/{t054_postgres_support_r6.py,t054_cli_support_r6.py,test_t054_cli_calibracao_r6.py}` (todos preservados intactos, 19/19 hashes r6 verificados).
- **Referência normativa:** `alinhamento-openai-pos-r6.md` (`ctx_dc14f46f5d16`, opção 2) prevalecendo sobre `alinhamento-google-pos-r6.md` onde houve substituição normativa.
- **Preservados sem regressão:** B01, B03, B04, B05 (`Passou por inspeção` em r6), todos os 49 seletores CLI-01–08 na mesma ordem, produto, lançador, runners, SDK, modelos, prompts, tarifas, locks, dependências, T-053, T-048, tarefa `T-054.md` e todos os históricos/hashes anteriores.

## 1. B02 — Pré-condição de isolamento nas quatro fronteiras do filho (`t054_cli_support_r7.py`)

- `_run_child_docker_info()` extraído no `sitecustomize` e chamado por `_verify_child_daemon_identity_or_raise()` somente após validar o par esperado (`expected_daemon_id`, `expected_daemon_version`), garantindo **zero** consultas Docker sob par inválido/ausente.
- `_verify_child_daemon_identity_or_raise()` captura `(FileNotFoundError, subprocess.TimeoutExpired, OSError)` e converte em `RuntimeError` com mensagem fixa e `sanitized_code="daemon_identity_mismatch"` (sem vazar ID, argv, DSN ou saída Docker).
- `_SubprocessObserverProxy.run()` agora verifica o par daemon antes de `docker run` (`sandbox.docker_run_daemon_verify`) **e** antes de `docker rm` (`sandbox.docker_rm_daemon_verify`), preservando a verificação no wrapper `_stop_disposable_qdrant_container`.
- Em `training_lineage.create_lineage_engine` (`_obs_create_engine`), o listener obrigatório SQLAlchemy `_before_cursor_execute` foi movido **para fora** do `try/except` de telemetria; falha ao instalar o listener descarta o engine (`dispose()`) e levanta `RuntimeError` (nunca devolve engine admin desprotegido).
- `_before_cursor_execute` verifica o par daemon antes de `CREATE DATABASE` (`sandbox.create_database_daemon_verify`) e antes de `DROP DATABASE` (`sandbox.drop_database_daemon_verify`), registrando `sandbox.create_database_attempt` e `sandbox.drop_database_attempt` apenas após verificação positiva.
- Novos estágios incluídos em `_ALLOWED_BOUNDARY_STAGES` e `_ALLOWED_OBSERVER_ERROR_STAGES`.

## 2. B06 — Assinatura exata do dublê admin e identidade no bootstrap (`test_t054_cli_calibracao_r7.py`)

- O `lambda` antigo de `start_private_postgres_admin` em CLI-01 (sem `bootstrap_rollback_out`) foi substituído pela função nomeada `_fake_start_private_postgres_admin` com as 6 keywords idênticas à função real.
- A assinatura real `inspect.signature(pg_mod.start_private_postgres_admin)` é capturada **antes** do monkeypatch e comparada em `(name, kind, default)` com a do dublê; o bloco também verifica o recebimento de `dict` mutável em `bootstrap_rollback_out`, `resolve_calls == 1`, `yield` e JSON `t054-r7-admin-teardown-v1` legível.

## 3. B07 e B10-1 — Helpers puros compartilhados, adaptador JSONL e inventário Docker estrito (`t054_cli_support_r7.py`, `t054_postgres_support_r7.py`, `test_t054_cli_calibracao_r7.py`)

- Criados os helpers puros `evaluate_process_trace_integrity` e `is_valid_boundary_event_structure`, e o adaptador de I/O compartilhado `derive_trace_integrity_from_files` (usado por `run_public_cli` e testado diretamente pelo repro B07 com arquivos JSONL em disco).
- `evaluate_process_trace_integrity` unifica `run_public_cli` / fallback, `export_sanitized_evidence_bundle` e `_assert_process_isolation_invariants`, exigindo `pid` int estrito `> 0`, `in_isolated_child` bool estrito, pareamento exato 1:1 de `(pid, papel)` sem duplicatas, órfãos ou reuso de PID entre papéis, contador `observer_failure_count` int estrito `>= 0` e `== 0`, e perfil explícito de modo proibido (`forbid_child=True`).
- `is_valid_boundary_event_structure` valida estágio + outcome + formatos obrigatórios por estágio (incluindo sufixo não vazio em `eval-disposable-qdrant-<sufixo>` e `eval_ressalvas_<sufixo>`).
- `_cleanup_timed_out_sandbox_resources` passa a exigir `outcome == "ok"` em `sandbox.migrate` para liquidar incerteza de criação de DB (`migrate/exception` mantém `db_creation_uncertain=True` enquanto preserva DROP+SELECT seguro).
- `capture_docker_container_inventory` (pai) e `_capture_during_inventory_safe` (filho) passam a rejeitar `image` ou `state` vazios inclusive após `strip()`, mantendo no filho a gravação parcial de `daemon` e `pg_dbs_during`.

## 4. B08 — Perfis de ledger, abertura vinculada, contradição, fases e wire (`t054_cli_support_r7.py`, `test_t054_cli_calibracao_r7.py`)

- Separados os perfis conforme a ordem real do lançador:
  - `_SCENARIO_REQ_SESSION_OPEN_PREBOOTSTRAP_NO_ADMISSION` (CLI-03 probes);
  - `_SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION` (CLI-08 `sol_model` / `divergent_endpoint_slug`);
  - `_SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE` atualizado com `require_ledger=True`, `require_ledger_opening=True`, `forbid_ledger_admitted=True` (CLI-04 `fixture_real_httpx`, CLI-06 `envelope` / `limit_gemini_ingestion_judge`);
  - `_SCENARIO_REQ_OUTPUT_DIR_COLLISION_SEEDED_HISTORY` (CLI-08 colisão de saída com histórico semeado);
  - `_SCENARIO_REQ_PREBOOTSTRAP_NO_MANIFEST_PARENT_ONLY` com `forbid_child_process=True`;
  - variante local em `a5_real_cli_fail_oracle` aceitando o inventário parcial previsto no autocheck.
- `export_sanitized_evidence_bundle` aplica `unexpected_present_artifact:<nome>` sobre presença real de origem, exige `opening` válido no caminho `run-<run_id>/ledger.jsonl` vinculado ao `run_id` da própria tentativa e `authorization_id` (`missing_required_ledger_opening`), rejeita `admitted` quando proibido (`unexpected_ledger_admitted`), distingue `[]` válido de não-lista (`invalid_inventory_phase:<fase>`) e lista com descarte/campo inválido (`filtered_inventory_phase:<fase>`, preservando projeção parcial), e aplica `is_valid_wire_record_structure` (`invalid_wire_trace_records`).

## 5. B09 — Erro Docker neutro pós-levantamento e projeções (`t054_postgres_support_r7.py`, `t054_cli_support_r7.py`)

- `_run_docker` implementa a receita normativa OpenAI §5.1: sanitiza `subcmd` para conjunto fechado, levanta `BlockedInfrastructureError(blocked_message) from None`, captura localmente, executa `neutral_err.__context__ = None` **após** o primeiro levantamento e relança a mesma instância com `raise` sem argumento.
- `sanitize_admin_teardown_report` aplica `strip()` antes de `[:12]` em `removal.container_id`, tornando a projeção estritamente idempotente inclusive após exportação/releitura em disco.
- `sanitize_resource_inventory` substitui `private_postgres_admin.daemon.daemon_id_prefix` por `daemon_id_sha256_prefix` (12 hex minúsculas, fallback determinístico SHA-256[:12] de `daemon_id` válido, ou `[REDACTED_DAEMON_DIGEST]`).
- `_project_provider_policy_local` (filho) e `sanitize_wire_record` (pai) passam a emitir `[INVALID_PROVIDER_LIST_FORMAT]` para `only`/`order` presentes não-lista, verificam `isinstance(dc, str)` antes de checar enum em `data_collection` (evitando `TypeError` em lista) e emitem `[NON_STRING:<tipo>]` com tipos fechados, mantendo paridade exata filho→disco→pai vs pai direto.

## 6. B10-2 e B10-3 — Vínculo simétrico de manifesto e identidade de objeto (`test_t054_cli_calibracao_r7.py`)

- Criado `_assert_single_attempt_manifest_binding` e atualizado `_assert_cli_json_stable_equivalence` para validar simetricamente `actual` e `baseline` contra `output_dir / "t053-manifest.json"` (nome canônico, sem symlink, arquivo regular, JSON legível, igualdade de `run_id`, `authorization_id`, `status`, `reason_code` e `authorization_id == "T-048"`), exigindo diretórios e `run_id` distintos entre tentativas.
- Criado o oráculo compartilhado `_assert_single_created_identity` (`len(created) == 1 and observed is created[0]`) e alinhada a sonda direta em CLI-08 para verificar identidade única nos 4 tipos (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`) e canais `file`/`stderr_fallback` separadamente para `prep_file`, `write_file` e `write_stderr` em `calibration_e2e` e `gemini_timeout`.
