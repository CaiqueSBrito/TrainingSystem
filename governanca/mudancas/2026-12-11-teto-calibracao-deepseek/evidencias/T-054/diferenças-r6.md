# T-054 — Diferenças Estruturadas (r5 → r6) — Remanescentes Exatos da Revisão r5 (B02 e B05–B10)

- **Base de comparação:** pacote rejeitado r5 (`t054_postgres_support_r5.py`, `t054_cli_support_r5.py`, `test_t054_cli_calibracao_r5.py`) auditado em `revisao-openai-suporte-r5.md` (`ctx_ef1f8db7b2e0`).
- **Política de preservação:** B01, B03 e B04 (já `Passou` por inspeção em r5) preservados intactos; 100% dos bytes de v1 (`4/4`), r2 (`5/5`), r3 (`5/5`), r4 (`6/6`), r5 (`7/7`), snapshot (`268/268`), provas históricas pós-G3, produto, lançador, runners, T-053, T-048, dependências, `uv.lock` e `tarefas/T-054.md` preservados intocados.
- **Arquivos novos exclusivos de r6:**
  1. `evals/tests/t054_postgres_support_r6.py`
  2. `evals/tests/t054_cli_support_r6.py`
  3. `evals/tests/test_t054_cli_calibracao_r6.py`
  4. `evals/tests/test_t054_suporte_repros_r6.py`
  5. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r6.md`
  6. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/diferenças-r6.md`
  7. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/matriz-r6.md`
  8. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r6.{cmd,txt,exit}` (+ histórico separado `repro-suporte-r6-tentativa1..3.{cmd,txt,exit}`)
  9. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r6.sha256`

---

## 1. Alterações pontuais por bloqueante rejeitado em r5

### B02 (A1) — Par daemon ID+versão obrigatório em todo uso, rollback, remove e `docker rm` do runner real
- **r5:** `verify_docker_daemon_identity` aceitava `expected_server_version=None`; `remove_owned_container`, criação das sentinelas e rollbacks de bootstrap não verificavam o par; `_cleanup_timed_out_sandbox_resources` iniciava com `daemon_ok=True`; `_SubprocessObserverProxy.run` delegava `docker rm` do runner real sem verificar identidade; CLI-04 com transporte real omitia `_assert_during_daemon_identity_verified`; autocheck PG não passava ID+versão esperados.
- **r6:** `verify_docker_daemon_identity` e `remove_owned_container` exigem o par obrigatório `(expected_daemon_id, expected_server_version)` não vazio/não `unknown`; `start_private_postgres_admin`, `_start_sentinel_qdrant_container` e `sentinel_resources_context` verificam o par antes de criar e em todo rollback/cleanup (preservando resolução única do daemon em `private_postgres_admin_context`); `run_public_cli` exige o par quando `docker_env is not None`; `_cleanup_timed_out_sandbox_resources` inicia com `daemon_ok=False` e nunca libera caminho destrutivo sem par verificado; `_SubprocessObserverProxy.run` e `_obs_stop_qdrant` chamam `_verify_child_daemon_identity_or_raise` antes de delegar `docker rm` do runner real; `test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport` chama `_assert_during_daemon_identity_verified`; autocheck PG usa dublê de `verify_docker_daemon_identity` com ID+versão esperados.

### B05 (A3) — Método desconhecido nunca vira `POST` sintético
- **r5:** `_record_wire` convertia qualquer método fora da lista prevista para `"POST"`, permitindo que um `OPTIONS` bruto passasse pelo oráculo.
- **r6:** `_record_wire` e `sanitize_wire_record` projetam qualquer método desconhecido para `"[UNKNOWN_HTTP_METHOD]"` (nunca `"POST"`), imediatamente rejeitado por `_assert_gemini_prefix_exclusivity`.

### B06 (A4) — Exportação obrigatória de rollback parcial do admin em falha de bootstrap e schema de sentinelas
- **r5:** falha de bootstrap em `start_private_postgres_admin` antes do `yield` descartava o resultado do rollback e saía antes de `export_admin_teardown_report`; `sanitize_resource_inventory` descartava `sentinel_db_creation_uncertain` e `sentinel_db_cleanup`.
- **r6:** `start_private_postgres_admin` preenche `bootstrap_rollback_out` com relatório sanitizado (`bootstrap_failed=True`) e `private_postgres_admin_context` o exporta via `export_admin_teardown_report(..., require_destination=True)` confirmando escrita e preservando a exceção ativa; `sanitize_resource_inventory` preserva `sentinel_db_creation_uncertain` (booleano) e `sentinel_db_cleanup` (enum fechado).

### B07 (A4) — Integridade de `process_trace`+`exit`/contador, rejeição de `{}` e listagem Docker inválida
- **r5:** fallback ignorava `process_trace_exists` e contador do `exit`; `judge_config.from_mapping` sozinho marcava `bootstrap_proven=True`; `read_jsonl_records_tolerant` aceitava `{}`; `capture_docker_container_inventory` ignorava silenciosamente linhas sem 4 colunas; checagem PG pós-DROP aceitava saída não vazia diferente do nome do banco.
- **r6:** `read_jsonl_records_tolerant` rejeita `{}` como malformado; `run_public_cli` contabiliza registros de fronteira estruturalmente inválidos e computa `process_trace_exists`, `process_exit_present`, `process_exit_counter_valid`, `process_exit_observer_failure_count` e `sandbox_absence_proven` (nunca satisfeito apenas por `judge_config.from_mapping`); `capture_docker_container_inventory` levanta `BlockedInfrastructureError` em linha sem 4 colunas ou campos malformados; `_cleanup_timed_out_sandbox_resources` exige `trace_integrity` completa para `clean`, exige saída exata vazia (`pg_lines == []`) na consulta `pg_database` e preserva tentativas seguras sobre IDs próprios recuperados mesmo quando o status global é `inconclusive`.

### B08 (A5) — Todos os 25 escopos ligados a `scenario_requirements`, fases reais de inventário e captura parcial `during`
- **r5:** nenhuma das 25 chamadas a `evidence_export_scope` passava `scenario_requirements`; `has_resource_inventory=bool(merged_inventory)` aceitava metadados sozinhos; `_capture_during_inventory_safe` gravava `during_inventory.json` apenas após a consulta PG.
- **r6:** todas as 25/25 chamadas a `evidence_export_scope` em `test_t054_cli_calibracao_r6.py` passam `scenario_requirements` explícitos por fase e cenário (incluindo `expected_absent_artifacts` pré-bootstrap e `required_inventory_phases`); `has_resource_inventory` exige ao menos uma fase real (`docker_*` ou `pg_dbs_*`) e registra `present_inventory_phases` no resumo; `_capture_during_inventory_safe` persiste `docker_during` e `daemon` imediatamente em disco antes da consulta PG para nunca perder o parcial.

### B09 (A5) — Contexto externo em `_run_docker`, diretórios canônicos, tags fechadas, daemon digest, projeção admin idempotente e literais OpenRouter
- **r5:** docstring de `_run_docker` prometia `__context__ is None` incondicionalmente sem cobrir exceção externa ativa; `case_name`, `daemon_id_prefix`, `cleanup_errors` e OpenRouter `model`/`provider` usavam regex permissiva; dupla projeção de `sanitize_admin_teardown_report` re-hasheava `""` igualando digests de nomes distintos.
- **r6:** `_run_docker` documenta e comprova semântica real sob contexto externo ativo (sem `TimeoutExpired`/`argv`/segredo na cadeia); `_sanitize_bundle_dir_prefix` usa conjunto fechado `_CANONICAL_CASE_NAMES`; `sanitize_admin_teardown_report` usa `daemon_id_sha256_prefix` (12-hex), tags fechadas (`_sanitize_admin_cleanup_error_tag`) e projeção estritamente idempotente que preserva digests distintos de `name_sha256_prefix`; `_record_wire` e `sanitize_wire_record` restringem OpenRouter `model` e `provider.only`/`order` aos literais da fixture congelada ou marcadores (`[DIVERGENT_OR_INVALID_MODEL]`, `[DIVERGENT_OR_INVALID_PROVIDER]`).

### B10 (A5) — Exits pai/filho obrigatórios, comparação estável CLI e sonda direta com literais congelados e identidade de objeto
- **r5:** um único `exit` do pai satisfazia a guarda mesmo sem `exit` do filho; bundle aceitava `exit` sem contador inteiro válido; comparações CLI usavam `stdout_json ==` (falhando por `run_id`/`manifest_path`); sonda direta usava `deepseek-v3.2` e `cfg.model` (`AttributeError`) sem verificar identidade de objeto nem canal por estágio.
- **r6:** `_assert_process_isolation_invariants` e `export_sanitized_evidence_bundle` exigem `exit` dos processos pai/filho esperados com contador inteiro estrito válido (`invalid_process_exit_observer_counter` / `missing_child_process_exit_event`); `_assert_cli_json_stable_equivalence` compara campos estáveis e valida `run_id`/`manifest_path` contra a própria tentativa; sonda direta usa literais da fixture congelada (`DEEPSEEK_MODEL`, `DEEPSEEK_PROVIDER_MODEL`, `DEEPSEEK_ENDPOINT`), mapa completo e campos reais `judge_model`/`provider_model`, comprovando retorno e exceção original como o **mesmo objeto** na fronteira wrapper (`EvalJudgeConfig.from_mapping`) e wire (`httpx.Client.post`), com `prep` e `write` independentes e verificação de canal (`file` / `stderr_fallback`) por estágio.

---

## 2. Preservação integral dos 49 seletores (r5 → r6)

Todos os **49 seletores** de `evals/tests/test_t054_cli_calibracao_r5.py` foram preservados na mesma ordem e com os mesmos nomes e IDs de parametrização em `evals/tests/test_t054_cli_calibracao_r6.py` (CLI-01 a CLI-08: 2/1/4/13/2/12/2/13; total 49, `pytest --collect-only`, exit `0`, 0 warnings).
