# T-054 — Diferenças Estruturadas (r4 → r5) — Remanescentes Exatos da Revisão r4 (B01–B10)

- **Base de comparação:** pacote rejeitado r4 (`t054_postgres_support_r4.py`, `t054_cli_support_r4.py`, `test_t054_cli_calibracao_r4.py`) auditado em `revisao-openai-suporte-r4.md` (`ctx_1b63a52c7a4f`).
- **Política de preservação:** 100% dos bytes de v1 (`casos-g3.sha256`, 4/4), r2 (`casos-g3-r2.sha256`, 5/5), r3 (`casos-g3-r3.sha256`, 5/5), r4 (`casos-g3-r4.sha256`, 6/6), snapshot (`snapshot-suporte-r2.sha256`, 268/268), provas históricas pós-G3, produto, lançador, runners, T-053, T-048, dependências, `uv.lock` e `tarefas/T-054.md` foram preservados intocados.
- **Arquivos novos exclusivos de r5:**
  1. `evals/tests/t054_postgres_support_r5.py`
  2. `evals/tests/t054_cli_support_r5.py`
  3. `evals/tests/test_t054_cli_calibracao_r5.py`
  4. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/matriz-r5.md`
  5. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/diferenças-r5.md`
  6. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r5.md`
  7. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r5.json`
  8. `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3-r5.sha256`

---

## 1. Alterações pontuais por bloqueante (B01–B10)

### B01 (A1) — Cobertura da busca ancestral `.env` pelo LiteLLM
- **r4:** sonda executava arquivo `.py` com `__main__.__file__` definido, fazendo `python-dotenv` iniciar em `site-packages/litellm/_process_defaults.py` fora da cadeia sintética.
- **r5:** sonda executa subprocesso `python -c` com `cwd` sintético sob guarda offline (`sitecustomize.py`), comparando controle positivo `LITELLM_MODE=DEV` (que efetivamente carrega a sentinela ancestral) contra `LITELLM_MODE=PRODUCTION` (que a mantém `None`).

### B02 (A1) — Identidade uniforme do daemon e limpeza de proxies
- **r4:** `private_postgres_admin_context` resolvia o daemon duas vezes; `resolve_verified_local_docker_env` aceitava literal `"unknown"`; CLI checava apenas ID em um subconjunto dos casos; `extra_parent_env` reintroduzia proxies após limpeza.
- **r5:** `resolve_verified_local_docker_env` rejeita `""`/`"unknown"`/`"none"`/`"n/a"` para ID e `ServerVersion`; `private_postgres_admin_context` resolve uma única vez e propaga `(docker_env, daemon_meta)` para `start_private_postgres_admin`; `verify_docker_daemon_identity` valida ID e versão antes do uso em `run_public_cli` e antes do cleanup em `stop_private_postgres_admin`, `sentinel_resources_context` e `_cleanup_timed_out_sandbox_resources`; `_assert_during_daemon_identity_verified` é chamado em todos os casos admin; `_build_clean_subprocess_env` reaplica limpeza de `_PROXY_ENV_KEYS` após `extra_parent_env` quando `docker_env is not None`.

### B03 (A1/A4) — Incerteza desde a invocação e verificação conjunta de ID e nome
- **r4:** retorno não zero de `docker run` sem ID mantinha `creation_uncertain=False`; `remove_owned_container` retornava `absent` quando o ID estava ausente sem inspecionar o nome exato.
- **r5:** `start_private_postgres_admin` e `_start_sentinel_qdrant_container` inicializam `creation_uncertain=True` antes de `_run_docker(["run", ...])` e só limpam após `rc==0` + ID imutável válido; `remove_owned_container` verifica tanto ID quanto nome exato, recusando divergência de ID/propriedade quando o ID falta mas o nome existe, e nunca tratando erro de comunicação como ausência.

### B04 (A2) — Omissão estrutural em lote de embeddings
- **r4:** omissão de `content` ou `parts` retornava `("", False)` em `_extract_item_text`, permitindo classificar lote parcialmente malformado como homogêneo.
- **r5:** `extract_embedding_wire_details` e o espelho `_extract_embedding_wire_details` exigem `content`, `parts` não vazio e `text` string em todos os itens do lote, marcando omissão como `wire_payload_malformed=True` e `effective_kind=None`, enquanto preservam `wire_payload_malformed=False` para estrutura válida com `taskType` ausente.

### B05 (A3) — Exclusividade literal do prefixo Gemini e classificação financeira de embeddings
- **r4:** `_assert_gemini_prefix_exclusivity` aceitava substring `generateContent`/`embed` e confiava na operação da admissão para distinguir embeddings.
- **r5:** exige `method == "POST"`, prefixo `https://generativelanguage.googleapis.com/`, caminho literal da tabela fixture por operação (`LITERAL_GEMINI_INGESTION_PATHS` / `LITERAL_GEMINI_EMBEDDING_PATHS`) e `payload_text_kind_diagnostic` coerente com `gemini_embedding_document`/`gemini_embedding_query`, mantendo a identidade efetiva A2 estritamente separada.

### B06 (A4) — Destino durável obrigatório do teardown admin e incerteza em `CREATE DATABASE`
- **r4:** `export_admin_teardown_report` retornava `None` sem destino (ignorado pelo contexto); `sentinel_resources_context` podia marcar `conclusive=True` após timeout em `CREATE DATABASE` se `DROP IF EXISTS` + leitura pontual passassem.
- **r5:** `export_admin_teardown_report` exige destino (`require_destination=True`), confirma escrita e releitura JSON; `private_postgres_admin_context` falha sem erro ativo e preserva erro ativo por identidade; `sentinel_resources_context` mantém `db_creation_uncertain=True` até retorno limpo de `_create_sentinel_database`, tentando `DROP` mas mantendo `conclusive=False` (`inconclusive_creation_uncertain`) quando a finalização não é comprovada.

### B07 (A4) — Integridade dos traces e confirmação real no cleanup de timeout
- **r4:** `_cleanup_timed_out_sandbox_resources` ignorava integridade/ausência/linhas parciais/`observer_errors`, aceitava vazio como `clean`, tratava qualquer erro de `inspect` pós-`rm` como ausência e não consultava `pg_database` pós-`DROP`.
- **r5:** recebe `trace_integrity` (ausência, linhas truncadas, `observer_errors`, `bootstrap_proven`), valida identidade do daemon antes de agir, confirma ausência pós-`rm` por inventário válido do daemon (`capture_docker_container_inventory`), executa `SELECT datname FROM pg_database WHERE datname = '<db>'` pós-`DROP` e marca `create_database_attempt` sem `sandbox.migrate` como `inconclusive_db_creation_uncertain` (`conclusive=False`).

### B08 (A5) — Obrigatoriedade de exportação, requisitos por cenário, `{}` inválido e `str(exc)` protegido
- **r4:** `EvidenceExportScope.finalize` retornava `None` sem destino; `bundle_complete` não verificava artefatos obrigatórios por cenário; `{}` no ledger era aceito; Docker antes/depois só ia ao escopo após PG; `str(exc)` não estava protegido.
- **r5:** `finalize` exige destino (`require_destination=True`) fail-closed sem mascarar exceção ativa; `scenario_requirements` valida artefatos obrigatórios e registra `expected_absent_artifacts`; linha sem `event` em `_ALLOWED_LEDGER_EVENTS` (incluindo `{}`) conta como inválida; Docker é gravado no escopo imediatamente antes da leitura PG nos 3 casos reais; `str(exc)` é protegido com fallback e a exceção original é preservada por identidade.

### B09 (A5) — `__context__ is None`, schema admin/diretório, caminhos literais, projeção pré-persistência e enums `discrepancy`
- **r4:** `_run_docker` usava `raise ... from None` dentro de `except TimeoutExpired` (retendo `__context__`); relatório admin exportava `dict(report)` bruto; `case_name` entrava no nome do diretório sem sanitização; URL allowlist aceitava modelos/coleções arbitrários; wire temporário gravava valores crus; `discrepancy`/`actual_cost_exceeds_reservation` eram redactados.
- **r5:** `_run_docker` levanta `BlockedInfrastructureError` fora do bloco `except` (`__context__ is None`, `__cause__ is None`); `sanitize_admin_teardown_report` aplica schema estrito ao relatório admin; `_sanitize_bundle_dir_prefix` sanitiza `case_name` antes de criar o diretório; URL allowlist exige caminhos literais Gemini da fixture e reduz coleções a `[COLLECTION_ID]`; `_record_wire` projeta todos os campos (inclusive `path`, `taskType`, `model`, política `provider`) antes de persistir no arquivo temporário; `_ALLOWED_LEDGER_EVENTS` e `_ALLOWED_REASON_AND_SANITIZED_CODES` incluem `discrepancy`, `actual_cost_exceeds_reservation` e `prior_pricing_discrepancy`.

### B10 (A5) — Contador em memória no evento final `exit` e comparações independentes de preparação/I/O
- **r4:** falha simultânea de arquivo + stderr era descartada; autocheck misturava flags na recusa (impedindo alcançar escrita em `from_mapping`) e só exercitava reconciliação no sucesso sem fronteira direta nem wire externo.
- **r5:** `_OBSERVER_FAILURE_COUNTER` em memória é incrementado antes de arquivo/stderr e gravado no evento final obrigatório `phase="exit"` (rejeitado em `_assert_process_isolation_invariants` e no bundle se `> 0` ou ausente); `inject_observer_failure_stages` e `inject_observer_stderr_failure` permitem testar preparação e escrita separadamente na recusa, no sucesso e na fronteira direta (`EvalJudgeConfig.from_mapping` + `httpx.Client.post` via `_t054_sync_send`), comparando retorno/exceção original e estágio/canal de erro.

---

## 2. Preservação integral dos 49 seletores (r4 → r5)

Todos os **49 seletores** de `evals/tests/test_t054_cli_calibracao_r4.py` foram preservados na mesma ordem e com os mesmos nomes e IDs de parametrização em `evals/tests/test_t054_cli_calibracao_r5.py` (CLI-01 a CLI-08: 2/1/4/13/2/12/2/13; total 49, `pytest --collect-only`, exit `0`, 0 warnings).
