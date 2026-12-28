# T-054 — Diferenças Estruturadas (r3 → r4) — Correções Restritas B01–B10

- **Base de comparação:** pacote rejeitado r3 (`t054_postgres_support_r3.py`, `t054_cli_support_r3.py`, `test_t054_cli_calibracao_r3.py`) auditado em `revisao-openai-suporte-r3.md` (`ctx_25877accd865`) e critérios mínimos em `criterios-correcao-r4.md`.
- **Política de preservação:** 100% dos bytes de v1 (`casos-g3.sha256`), r2 (`casos-g3-r2.sha256`), r3 (`casos-g3-r3.sha256`), snapshot (`snapshot-suporte-r2.sha256`), provas históricas, produto, lançador, runners, T-053, T-048, dependências, lock e `tarefas/T-054.md` foram preservados intocados.
- **Arquivos novos exclusivos de r4:**
  1. `evals/tests/t054_postgres_support_r4.py`
  2. `evals/tests/t054_cli_support_r4.py`
  3. `evals/tests/test_t054_cli_calibracao_r4.py`
  4. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/checklist-r4.md`
  5. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/diferenças-r4.md`
  6. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r4.md`
  7. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r4.sha256`

---

## 1. Resumo das alterações restritas por bloqueante (B01–B10)

### B01 (A1) — Busca implícita de `.env` pelo LiteLLM em modo `DEV`
- **r3:** deixava `LITELLM_MODE` ausente (padrão `DEV`), permitindo que `litellm/_process_defaults.py:23` chamasse `dotenv.load_dotenv()` nos diretórios ancestrais.
- **r4:** `_build_clean_subprocess_env` fixa `LITELLM_MODE=PRODUCTION` e remove `LITELLM_DEV_ENV_HOT_RELOAD` após `extra_parent_env` (mecanismo oficial suportado na dependência instalada, sem monkeypatch); `_record_process_state` e `_assert_process_isolation_invariants` registram e exigem esse estado; `test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards` adiciona sonda com `.env` sintético ancestral cobrindo `import litellm` real.

### B02 (A1) — Ambiente Docker/libpq uniforme e identidade do daemon local
- **r3:** preservava `DOCKER_CONFIG`, `HOME`, demais `DOCKER_*` e `PGHOSTADDR`/`PG*`; aceitava `ID`/`ServerVersion` vazios como `"unknown"` e não confirmava daemon na CLI.
- **r4:** `_clean_docker_subprocess_env` e `_build_clean_subprocess_env` descartam todos `DOCKER_*`, `APP_POSTGRES_*`, `PG*` e proxies e isolam `DOCKER_CONFIG`/`HOME` em diretório privado uniforme; `resolve_verified_local_docker_env` exige `ID` e `ServerVersion` não vazios; `_capture_during_inventory_safe` confirma `daemon.matches_fixture` via `docker info` dentro do subprocesso CLI; autochecks envenenados adicionados em CLI-01 e CLI-03.

### B03 (A1/A4) — Propriedade por ID imutável e janela de criação incerta em timeout
- **r3:** inspecionava rótulos por nome e removia por nome em outra chamada; ausência única após timeout de `docker run` encerrava como `"absent"`.
- **r4:** `_inspect_container_ownership` devolve atomicamente `(existed, cid, owner, token)`; `remove_owned_container` executa `docker rm -f <cid>` exclusivamente pelo ID imutável verificado, confirma ausência por ID e nome, e sob `creation_uncertain=True` falha explicitamente como `Teardown inconclusivo` quando o container não é observado após a janela de acomodação.

### B04 (A2) — Robustez da extração do payload bruto de embeddings
- **r3:** `content.parts` inválido ou `text` não-string podiam lançar `TypeError`; autocheck exercitava apenas observações já construídas.
- **r4:** `extract_embedding_wire_details` / `extract_embedding_wire_observation` (e espelho em `_SITECUSTOMIZE_SOURCE`) validam integralmente `body`, `requests`, `content`, `content.parts`, `text` e `taskType`, marcando `wire_payload_malformed=True` sem `TypeError` nem síntese; `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` exercita o extrator bruto em 15 vetores malformados + válido sem `taskType` + lote válido. Comprovação 22/6 permanece **Bloqueado**.

### B05 (A3) — Exclusividade do prefixo Gemini, `output_dir` pré-`try` e motivo CLI complementar
- **r3:** `missing_operation_tariff` e `divergent_pricing_route` conferiam apenas rótulo/totais; `existing_output_dir` aceitava substring em stdout/stderr sem motivo no bundle; `divergent_endpoint_slug` aceitava qualquer `reason_code` não vazio.
- **r4:** `_assert_gemini_prefix_exclusivity` exige por pedido `host == "generativelanguage.googleapis.com"`, `call_id` 1-a-1 com `admitted`, `operation` coerente com `path` e `provider` Gemini; observador não invasivo `sys.excepthook` registra `launcher.uncaught_exception` (`FinancialGuardBlockedError` / `output_dir_already_exists`) sem traceback e o exportador preenche `cli_reason_code`/`cli_exception_class` sem JSON; `divergent_endpoint_slug` exige complementarmente `reason_code == "calibration_execution_blocked"`.

### B06 (A4) — Teardown do Postgres administrativo de módulo e ordem de `cleanup_errors`
- **r3:** retorno de `stop_private_postgres_admin` era descartado após fechamento dos bundles; `db_created` permanecia `False` se `_create_sentinel_database` desse timeout; `cleanup_errors` era copiado antes de registrar sentinelas ainda presentes.
- **r4:** `stop_private_postgres_admin` + `export_admin_teardown_report` + `private_postgres_admin_context` geram e exportam relatório durável `admin_postgres_teardown_<id>.json` confirmando ausência do ID admin e preservação dos recursos pré-existentes; `sentinel_resources_context` usa `db_attempted=True` desde antes de `CREATE DATABASE` e registra todos os erros antes da cópia de `cleanup_report_out`.

### B07 (A4) — Timeout da CLI, identidade desde a tentativa e JSONL truncado
- **r3:** Qdrant só era registrado após `/readyz`, cleanup de contingência apagava por nome/prefixo, PG era omitido, JSONL parcial quebrava leitura antes do cleanup e a checagem do descendente em timeout era condicional.
- **r4:** observador de `runner_ressalvas.subprocess.run` grava `sandbox.docker_run_attempt` (com `fsync`) e `sandbox.docker_run_result` (com `container_id` imutável); listener SQLAlchemy `before_cursor_execute` grava `sandbox.create_database_attempt`; `read_jsonl_records_tolerant` tolera linhas truncadas; `_cleanup_timed_out_sandbox_resources` nunca apaga por prefixo/nome (remove somente por ID imutável verificado ou registra `inconclusive_missing_container_id` fail-closed) e trata bancos `eval_ressalvas_*`; `assert child_pid_file.is_file()` é incondicional no autocheck de timeout.

### B08 (A5) — Captura incremental, bundle exclusivo por tentativa e fail-closed sem mascarar exceção
- **r3:** inventário só ia para o escopo após os asserts; `during_inventory`/`timeout_cleanup` eram ignorados; `finally` podia mascarar exceção ativa; diretório era reutilizado; `_SAFE_DECIMAL_RE` rejeitava `0E-7`; ledger pulava linhas inválidas.
- **r4:** `EvidenceExportScope.update_resource_inventory` registra fases antes dos asserts; cada exportação usa `<safe_case>__<attempt_id>` (`exist_ok=False`), mescla `during_inventory` e exporta `timeout_cleanup.json`; `_sanitize_decimal` preserva decimais finitos exatos incluindo `0E-7`; linhas inválidas no ledger geram marcador e `bundle_complete=False` (fail-closed); `evidence_export_scope` nunca mascara exceção original ativa no `finally`.

### B09 (A5) — Enums estritos, caminhos de URL, nomes fixos e exceções Docker sem `argv`
- **r3:** `_SAFE_IDENT_RE` aceitava tokens livres; URL liberava `path` arbitrário; manifestos mantinham nome de origem; `_run_docker` encadeava `TimeoutExpired` com `argv` contendo senha.
- **r4:** enums estritos por campo + detecção de formato de token (`_SECRET_TOKEN_SHAPE_RE`); allowlist `_ALLOWED_URL_PATH_PATTERNS`; nomes fixos `manifest_01_sanitized.json`; `_run_docker` usa `raise BlockedInfrastructureError(...) from None`; autocheck em CLI-08 valida tokens desconhecidos sem `extra_secrets`, caminho livre, nome de manifesto e `TimeoutExpired` sem chain.

### B10 (A5) — Proteção completa do observador e canal de fallback `stderr`
- **r3:** preparação de metadados fora de `try...except` podia alterar resposta/exceção; fallback em `stderr` não era verificado; autocheck não comparava saída/exceção com e sem falha no sucesso e na recusa.
- **r4:** preparação + escrita protegidas em todos os observadores; `_parse_stderr_observer_errors` agrega marcadores `[T054_OBSERVER_ERROR]` em `CliRunResult.observer_errors` (`channel="stderr_fallback"`), verificado fail-closed por `_assert_process_isolation_invariants`; autocheck em CLI-08 compara `returncode`/`status`/`reason_code` com vs sem falha (preparação + escrita + fallback stderr) na recusa e no sucesso.

---

## 2. Preservação integral dos 49 seletores (r3 → r4)

Todos os **49 seletores** de `evals/tests/test_t054_cli_calibracao_r3.py` (45 originais G3 v1 + 3 complementos r2 + 1 complemento r3) foram preservados na mesma ordem e com os mesmos nomes e IDs de parametrização em `evals/tests/test_t054_cli_calibracao_r4.py`, com os novos autochecks B01–B10 integrados nos três complementos offline existentes (`test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards`, `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type` e `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets`).

Contagem por bloco (v1 → r2 → r3 → r4):
- CLI-01: 1 → 1 → 2 → **2**
- CLI-02: 1 → 1 → 1 → **1**
- CLI-03: 4 → 4 → 4 → **4**
- CLI-04: 13 → 13 → 13 → **13**
- CLI-05: 1 → 2 → 2 → **2**
- CLI-06: 12 → 12 → 12 → **12**
- CLI-07: 2 → 2 → 2 → **2**
- CLI-08: 11 → 13 → 13 → **13**
- **Total:** 45 → 48 → 49 → **49** (`pytest --collect-only`, exit `0`).
