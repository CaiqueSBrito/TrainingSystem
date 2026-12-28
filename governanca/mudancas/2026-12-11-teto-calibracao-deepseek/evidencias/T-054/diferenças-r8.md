# T-054 — Diferenças r7 → r8 (Correções Pontuais Pós-r7, Sem Redesign)

- **Base preservada intacta:** `evals/tests/{t054_postgres_support_r7.py,t054_cli_support_r7.py,test_t054_cli_calibracao_r7.py,test_t054_suporte_repros_r7.py,test_t054_repro_contratos_pos_r7.py}` (todos preservados intactos; manifestos v1–r7 e snapshot 268/268 verificados com `sha256sum -c`).
- **Referência normativa:** tabela de 9 remanescentes em `repro-pos-r7.md §Confronto` e `revisao-openai-suporte-r7.md` (`ctx_66bcc6c1bbd5`).
- **Preservados sem regressão:** B01, B03, B04, B05, 49/49 seletores CLI-01–08 na mesma ordem, produto, lançador, runners, SDK, modelos, prompts, tarifas, locks, dependências, T-053, T-048, tarefa `T-054.md`, detector `test_t054_repro_contratos_pos_r7.py` e bloqueio de identidade efetiva 22/6 (A2).

## 1. B08 (alto) — Vínculo real de `opening` sem exigir `run_id` sintético no evento (`t054_cli_support_r8.py`)

- Em `export_sanitized_evidence_bundle`, `require_ledger_opening` deixa de exigir `l_ev.get("run_id") == attempt_run_id` (campo ausente no `opening` emitido pelo lançador real em `evals/lancador_teto_calibracao_deepseek.py:1292-1301`).
- Passa a exigir:
  - Coerência de `attempt_run_id` entre `stdout_json["run_id"]`, `output_dir / "t053-manifest.json"` (`manifest_run_id`) e `expected_run_id` (se informados, devem coincidir);
  - Coerência de `authorization_id` entre `stdout_json`, `t053-manifest.json`, `history_root / f"run-{attempt_run_id}" / "manifest.json"` (se presente) e `expected_auth_id`;
  - Caminho EXATO `l_path.resolve() == (history_root.resolve() / f"run-{attempt_run_id}" / "ledger.jsonl")`, rejeitando diretórios aninhados (`history_root/nested/run-<id>/ledger.jsonl`);
  - Evento `opening` com `authorization_id == expected_auth_id` (e, caso `run_id` esteja opcionalmente presente no evento, exige igualdade com `attempt_run_id`).

## 2. B02 (alto) — Reuso de `during_daemon` em `_assert_real_sandbox_lifecycle_and_sentinels` (`test_t054_cli_calibracao_r8.py`)

- `_assert_during_daemon_identity_verified(...)` passa a retornar o mapa `during_daemon` já validado.
- `_assert_real_sandbox_lifecycle_and_sentinels(...)` captura `during_daemon = _assert_during_daemon_identity_verified(...)` e reutiliza esse mapa em `inventory_payload["during_daemon"]`, eliminando o `NameError` em CLI-01, CLI-05 e CLI-08 real.

## 3. B02 — `docker info` estrito de 1 linha / exatamente 2 colunas no pai e no filho (`t054_postgres_support_r8.py`, `t054_cli_support_r8.py`)

- Pai (`t054_postgres_support_r8.py`): extraído `_parse_strict_docker_info_output` exigindo exatamente 1 linha útil (não vazia) com exatamente 2 colunas separadas por `\t`, ambas válidas fora de `_INVALID_DAEMON_TOKENS`; aplicado em `resolve_verified_local_docker_env` e `verify_docker_daemon_identity`.
- Filho (`t054_cli_support_r8.py`, `_SITECUSTOMIZE_SOURCE`): mesma validação estrita de 1 linha / exatamente 2 colunas em `_verify_child_daemon_identity_or_raise` e `_capture_during_inventory_safe`, rejeitando 3ª coluna, 2ª linha ou 1 coluna.

## 4. B06 — Autocheck de assinatura admin reutilizável (`test_t054_cli_calibracao_r8.py`)

- Extraídos `_build_fake_start_private_postgres_admin` e `_assert_fake_start_admin_signature_matches_real` no módulo candidato `test_t054_cli_calibracao_r8.py`.
- CLI-01 e o repro r8 reutilizam o mesmo helper contra o dublê real do candidato, garantindo que qualquer regressão no dublê do candidato falhe no repro.

## 5. B07 / B10-1 — `phase` com tipo `str` explícito e entrada bruta comum nos 3 consumidores (`t054_cli_support_r8.py`)

- Em `evaluate_process_trace_integrity`, `not isinstance(phase, str) or phase not in {"startup", "exit"}` evita `TypeError` para `"phase": []` ou `{}` e rejeita valores não literais como `" startup "`.
- Em `export_sanitized_evidence_bundle`, `evaluate_process_trace_integrity` agora avalia a **entrada bruta** (`run_result.process_trace`), a mesma avaliada por `derive_trace_integrity_from_files` e `_assert_process_isolation_invariants`; `proc_rows` (sanitizado) continua persistido separadamente em `process_trace.jsonl`.

## 6. B08 — Segunda corrida CLI-07 estrita (`test_t054_cli_calibracao_r8.py`)

- Adicionado `_snapshot_history_tree(history_root)` para capturar caminhos relativos + SHA-256 sob `history_root` (ignorando `.t048.lock`).
- Em `cli07_second_run`, `scenario_requirements` agora exige `"require_boundary_trace": True` e inclui `"manifest"` em `"expected_absent_artifacts"`; as asserções comprovam fronteira causal `second_run_forbidden_for_authorization`, zero manifesto novo em `second_out` e igualdade exata da árvore histórica antes/depois.

## 7. B08 — Validação bruta de `wire_trace` e contagem de linhas malformadas (`t054_cli_support_r8.py`)

- `_sanitize_url_path` retorna `None` para `path=""` ou apenas espaços (nunca vira `/[REDACTED_UNRECOGNIZED_PATH]`).
- Criado `is_valid_raw_wire_record_structure(raw_row)` exigindo `transport` em `{"sync", "async"}` e `method`/`host`/`path` strings não vazias **antes** da projeção, preservando `method="OPTIONS"` → `"[UNKNOWN_HTTP_METHOD]"` (B05).
- Em `export_sanitized_evidence_bundle`, `invalid_wire_count` soma registros inválidos brutos/projetados com `run_result.malformed_trace_lines.get("wire_trace", 0)`, garantindo `"invalid_wire_trace_records"` sempre que houver wire truncado mesmo acompanhado de registro válido.

## 8. B09 — Paridade de `provider.only`/`provider.order` e `max_tokens: None` (`t054_cli_support_r8.py`)

- Em `sanitize_wire_record` (pai) e `_project_provider_policy_local` (filho), todo elemento não autorizado em `provider.only`/`provider.order` (inclusive sentinela conhecida) é reduzido ao mesmo marcador único fechado `"[DIVERGENT_OR_INVALID_PROVIDER]"`, preservando elementos permitidos (`DEEPSEEK_ENDPOINT`) sem vazamento.
- Em `sanitize_wire_record`, `max_tokens: None` passa a ser preservado quando presente no registro bruto, garantindo paridade estrita entre linha temporária, durável e projetada diretamente pelo pai.

## 9. B10-3 — Reuso do oráculo compartilhado `_assert_single_created_identity` na sonda do candidato (`test_t054_cli_calibracao_r8.py`)

- `b10_probe_code` e `b10_timeout_probe_code` em CLI-08 passam a importar e invocar diretamente `evals.tests.test_t054_cli_calibracao_r8._assert_single_created_identity` para os 4 tipos (`EvalConfigError`, `EvalJudgeConfig`, `httpx.Response`, `httpx.ReadTimeout`), eliminando expressões duplicadas.
