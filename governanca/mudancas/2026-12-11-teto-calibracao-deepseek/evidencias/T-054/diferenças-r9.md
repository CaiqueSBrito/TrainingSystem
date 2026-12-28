# T-054 — Diferenças r8 → r9 (Somente 5 Remanescentes da Revisão r8, Sem Redesign)

- **Base preservada intacta:** `evals/tests/{t054_postgres_support_r8.py,t054_cli_support_r8.py,test_t054_cli_calibracao_r8.py,test_t054_suporte_repros_r8.py}` e todos os artefatos r8 (16/16 hashes conferidos), r7 (13/13), r6 (19/19), r5 (7/7), r4 (6/6), r3 (5/5), r2 (5/5), v1 (4/4) e `snapshot-suporte-r2.sha256` (268/268).
- **Referência normativa:** `revisao-openai-suporte-r8.md` (`ctx_d774bb4e0396`, parecer `Falhou` substantivo sobre 5 remanescentes pontuais).
- **Preservados sem regressão:** B01, B03–B06, B08 (parcial aprovado), B09, 49/49 seletores CLI-01–08 na mesma ordem, produto, lançador, runners, SDK, modelos, `task_type`/semântica de embedding, tarifas, locks, dependências, T-053, T-048, tarefa `T-054.md`, `casos_aprovados` e bloqueio de identidade efetiva 22/6 (A2).

## 1. Manifesto canônico e vínculo obrigatório de `run_id` + `authorization_id` (`t054_cli_support_r9.py`, linhas 2454–2482 e 2658–2756)

- Em `export_sanitized_evidence_bundle`, adiciona controle explícito `canonical_manifest_present` exigindo arquivo regular próprio `output_dir / "t053-manifest.json"` (`not manifest_file.is_symlink()`), sem aceitar outro JSON que case com `*manifest*.json` como fallback de `require_manifest` ou `require_ledger_opening`.
- Quando `require_manifest` ou `require_ledger_opening` está ativo, passa a exigir presença obrigatória de `run_id` e `authorization_id` (strings não vazias) em **ambos** `stdout_json` **e** no manifesto canônico próprio, com igualdade entre `stdout_run_id` e `manifest_run_id` e igualdade de ambos os `authorization_id` com a autorização esperada (`T-048`), emitindo motivos específicos:
  - `missing_required_canonical_manifest` (e `missing_required_manifest` quando `manifest_count == 0`);
  - `missing_canonical_manifest_run_id`, `missing_canonical_manifest_authorization_id`, `mismatched_canonical_manifest_authorization_id`;
  - `missing_stdout_run_id`, `missing_stdout_authorization_id`, `mismatched_stdout_authorization_id`;
  - `mismatched_stdout_manifest_run_id`, `mismatched_expected_run_id`;
  - `missing_required_ledger_opening` (preservando o `opening` real emitido pelo lançador **sem** `run_id` no evento, vinculado ao caminho exato `history_root / f"run-{attempt_run_id}" / "ledger.jsonl"`).
- `t054_postgres_support_r9.py` e `test_t054_cli_calibracao_r9.py` são variantes próprias r9 (imports/nomes r9 isolados, sem alteração funcional em relação à r8 e mantendo 49/49 seletores idênticos em ordem).

## 2. B02 repro (`test_t054_suporte_repros_r9.py`, linhas 364–572)

- Porta o controle `_CountingCursor` / `_CountingConnection` (r7) para os vetores `docker info` malformados da r8 (`third_col`, `second_line`, `one_col`, `id_mismatch`, `ver_mismatch`, `exit_nonzero`, `timeout_err`, `fnf_err`) e os positivos (`ok`, `ok_delegate_exc`) nas **4 fronteiras** do filho `sitecustomize` real (`docker run`, `docker rm` proxy + `_stop_disposable_qdrant_container`, `CREATE DATABASE` e `DROP DATABASE`), sem descartar a sonda DDL.
- Conta consultas `docker info` separadamente dos eventos de recusa, tentativas (`boundary.jsonl`) e delegações/cursor, exigindo 1 alcance no positivo, 0 após cada recusa e preservação da identidade exata do retorno/erro delegado.

## 3. B07 repro (`test_t054_suporte_repros_r9.py`, linhas 580–730)

- Deriva `trace_integrity` a partir dos JSONLs reais do adaptador (`derive_trace_integrity_from_files`) partindo do controle r7 (`sandbox.create_database_attempt` + `sandbox.migrate` `ok`).
- Aplica `phase` malformado (`[]`, `{"x": 1}`, `" startup "`) e troca APENAS de papel (`in_isolated_child`: `False → True` no mesmo PID), chama o fallback REAL `_cleanup_timed_out_sandbox_resources` (com dublês no teste, sem Docker/PG reais) e exige `status == "inconclusive"`, `conclusive is False`, `trace_process:<motivo>` em `errors`, confirmando que `DROP DATABASE IF EXISTS` + `SELECT` seguros continuaram sendo executados.

## 4. B10-2 comparação pública offline (`test_t054_suporte_repros_r9.py`, linhas 738–892)

- Substitui os pares de duas chamadas limpas por comparação pública offline real (`run_public_cli`) entre **baseline LIMPO** e **braços com injeção PERTINENTE** (`prep_file` e `write_stderr`) nos dois cenários:
  - `divergent_endpoint_slug` (`reconcile_only=False`, injeção em `judge_config.from_mapping`);
  - `reconcile_only=True` (injeção em `process_state.startup`).
- Compara `returncode` + campos estáveis, valida cada manifesto canônico/`run_id` próprios via `_assert_cli_json_stable_equivalence`, afirma estágio e canal (`file` / `stderr_fallback`) atingidos em `observer_errors` e confirma que `_assert_process_isolation_invariants` recusa o braço injetado.

## 5. B10-3 sabotagem no subprocesso instrumentado + canais completos (`test_t054_suporte_repros_r9.py`, linhas 900–1275)

- Exercita as sondas nominais nos 4 modos (`clean`, `prep_file`, `write_file`, `write_stderr`) tanto na sonda principal (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`) quanto em `gemini_timeout` (`httpx.ReadTimeout`), exigindo todos os canais por estágio (`judge_config.from_mapping` e `wire_trace`).
- Executa os 8 braços de sabotagem (`pre_clone` e `post_clone` × 4 tipos) **no SUBPROCESSO instrumentado com `sitecustomize` real**, sabotando o retorno/erro dos wrappers reais (`EvalJudgeConfig.from_mapping` e `httpx.Client.send`), com núcleo real observado exatamente 1 vez por braço (confirmado em `core_calls == 1` e em `boundary.jsonl`/`wire.jsonl`), clones pré-criados via construtor com campos corretos sem chamar o parser/send real segunda vez ou pós-criados com os mesmos dados, e rejeição pelo oráculo compartilhado `test_t054_cli_calibracao_r9._assert_single_created_identity`.
