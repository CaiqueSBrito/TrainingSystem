# T-054 — Alinhamento escrito de oráculos pós-r6 (Construtor Google → Revisor OpenAI)

2026-12-13 · Autor: Google (papel `avaliacao-observabilidade`, construtor de r6 `ctx_dfed25a6b60e`) · Destinatário: OpenAI (revisor independente de r6 `ctx_ccd7e73bbdc9`) · Despacho: `ctx_1a003a12b83b`.

## 1. Escopo, preservação e estado dos gates

- **Natureza deste documento:** alinhamento escrito pré-código para concordância ou rejeição pontual do revisor OpenAI **antes** de versionar qualquer nova rodada (`r7`). Nenhum arquivo de teste, suporte, lançador ou produto foi editado; nenhuma rodada `r7` foi criada; nenhum commit foi feito.
- **Execução:** testes, repros, focal, infraestrutura, validador, API paga e leitura do `.env` real ficaram **Não executado** por determinação expressa do despacho. Nenhuma alegação de `Passou` em runtime é feita aqui.
- **Preservação obrigatória:**
  - **B01, B03, B04 e B05** (que obtiveram `Passou por inspeção` em `revisao-openai-suporte-r6.md`) serão preservados intactos, sem regressão de contratos, seletores ou guardas.
  - **Históricos e hashes** (v1, r2–r6, `snapshot-suporte-r2.sha256`, T-053 `casos-g3.sha256`, T-048 `SHA256SUMS`/`preservados.sha256`, focal pós-G3 31/14) permanecem intactos.
  - **Identidade efetiva 22 documento / 6 consulta:** continua **Bloqueado** (`packages/llm/src/training_llm/__init__.py:200–225` não envia `task_type`); nenhuma síntese de `task_type` nem alteração de modelos ou produto.
  - **Gates pendentes (humano):** G3 revisado, autorização expressa de nova focal, pacote numérico operacional, corrida paga T-048, G4 e promoção permanecem pendentes/**Bloqueado**.

---

## 2. Catálogo de contratos reais (`arquivo:linha`)

### 2.1 Lançador, runner e fixtures congeladas (imutáveis nesta unidade)

| Contrato real | Localização (`arquivo:linha`) | Comportamento efetivo |
| --- | --- | --- |
| Geração de `run_id` e recusa de `mode`/`output_dir` | `evals/lancador_teto_calibracao_deepseek.py:1493–1501` | Recusa `mode != "calibrate"` e `output_dir.exists()` por exceção antes de `run_id` / manifesto / sessão; gera `run_id = f"t053-{uuid4().hex[:12]}"`. |
| Recusas pré-sessão (com manifesto, **sem** `GuardSession`) | `evals/lancador_teto_calibracao_deepseek.py:1506–1588` | Valida `pricing_table`, `deadline_seconds`, `run_limits`, `env_file`/`_validate_local_sandbox_env` e `_detect_foreign_calibration_process()`. Em falha, retorna `_blocked_result(...)` que grava `output_dir / "t053-manifest.json"` sem criar `run-<run_id>/ledger.jsonl`. |
| Escrita do manifesto sanitizado e retorno CLI | `evals/lancador_teto_calibracao_deepseek.py:1415–1434, 1463–1474, 1604–1630` | Manifesto gravado exclusivamente em `output_dir / "t053-manifest.json"` com `"run_id": run_id`, `"authorization_id": AUTHORIZATION_ID`, `"status"`, `"reason_code"`. Retorno JSON repete esses campos e `"manifest_path": str(manifest_path)`. |
| Abertura da sessão, `opening` no ledger e instalação de guardas | `evals/lancador_teto_calibracao_deepseek.py:1270–1316` | Sob lock exclusivo, valida histórico; em `reconcile_only=False`, cria `history_root / f"run-{self.run_id}" / "ledger.jsonl"`, grava `{"event": "opening", ...}` + `manifest.json` de run, e **só depois** chama `self._install_guards()`. |
| Import do runner, `EvalJudgeConfig` e execução da calibração | `evals/lancador_teto_calibracao_deepseek.py:1647–1675` | Executa **dentro** de `with session as active:` (ou seja, **após** `opening` já persistido no ledger): importa `evals.runner_ressalvas`, chama `EvalJudgeConfig.from_env`, checa `judge_config.is_candidate` (Sol → `non_candidate_judge_forbidden`), valida `thresholds`/`api_key` e chama `execute_isolated_evaluation_or_calibration`. |
| Criação e remoção de Qdrant descartável no runner | `evals/runner_ressalvas.py:1744–1792` | `_start_disposable_qdrant_container` chama `subprocess.run(["docker", "run", ..., "--name", container_name, ...])` e `docker port`; `_stop_disposable_qdrant_container` chama `subprocess.run(["docker", "rm", "-f", container_name])`. |
| Criação e `DROP DATABASE` descartável no runner | `evals/runner_ressalvas.py:1823–1831, 1860–1873` | `_disposable_evaluation_sandbox` chama `_start_disposable_qdrant_container()`, `admin = create_lineage_engine()`, `CREATE DATABASE "{temp_db}" TEMPLATE template0`, `migrate(engine, "head")`, e no `finally` executa `DROP DATABASE IF EXISTS "{temp_db}" WITH (FORCE)` e `_stop_disposable_qdrant_container(container_name)`. |
| Dataclass e parser `EvalJudgeConfig` | `evals/runner_ressalvas.py:270–290, 351–403` | Campos reais `judge_model`, `provider`, `provider_model`, `endpoint_slug`, `max_tokens`, `max_calls`, `timeout_seconds`. `from_mapping` constrói `cls(...)` ou levanta `EvalConfigError`. |
| Constantes e env isolado da fixture congelada T-053 | `evals/tests/t053_financeiro_fixtures.py:43–57, 164–195` | Literais canônicos `DEEPSEEK_MODEL`, `DEEPSEEK_PROVIDER_MODEL`, `DEEPSEEK_ENDPOINT`, `DEEPSEEK_POLICY`, `SOL_MODEL`, `write_isolated_env_file`. |

### 2.2 Suporte e testes r6 afetados por B02 e B06–B10

| Achado | Arquivo e linhas em r6 | Defeito exato observado na revisão r6 |
| --- | --- | --- |
| **B02** | `evals/tests/t054_cli_support_r6.py:3110–3174, 3383–3424, 3611–3639` | `_SubprocessObserverProxy.run` verifica o par daemon apenas em `docker rm` (`:3389–3395`), deixando `docker run` (`:3398–3422`) delegar sem verificar o par. `_before_cursor_execute` (`:3614–3636`) só observa `CREATE DATABASE` e não verifica o par daemon antes de `CREATE DATABASE` nem antes de `DROP DATABASE`. |
| **B02** (repro) | `evals/tests/test_t054_suporte_repros_r6.py:109–280` | As duas primeiras recusas de versão chamam `verify_docker_daemon_identity` real sem interceptar `_run_docker`; `docker run`, `CREATE DATABASE` e `DROP DATABASE` no filho ficaram sem controle adversarial no repro. |
| **B06** | `evals/tests/t054_postgres_support_r6.py:803–811, 948–1035, 1357–1401`; `evals/tests/test_t054_cli_calibracao_r6.py:1383–1422` | `private_postgres_admin_context` chama `start_private_postgres_admin(..., bootstrap_rollback_out=bootstrap_rollback)`, mas o dublê lambda em CLI-01 (`:1386`) omitiu `bootstrap_rollback_out=None`, disparando `TypeError` antes do `yield` e tornando inalcançáveis a resolução única, a exportação nominal e a preservação por identidade. Falta também repro de identidade da exceção de bootstrap quando a exportação do rollback falha. |
| **B07** | `evals/tests/t054_cli_support_r6.py:813–822, 4214–4294, 4520–4545, 4692–4778`; `evals/tests/t054_postgres_support_r6.py:1474–1496` | (1) `run_public_cli` aceita qualquer `phase=exit` com contador inteiro, sem checar PID, role (`in_isolated_child`) nem correspondência com startups pai/filho; (2) filtro de `sanitized_boundary` (`:4720–4724`) valida só `stage` e `outcome`, deixando `sandbox.docker_run_attempt` sem `container_name` válido passar com `boundary_invalid_records=0` e sumir em `attempts_by_name`; (3) `capture_docker_container_inventory` (`:1484`) valida só ID e nome, aceitando `image` e `state` vazios; (4) repro injeta `trace_integrity` pronto em vez de testar a derivação a partir dos JSONL. |
| **B08** | `evals/tests/test_t054_cli_calibracao_r6.py:355–398, 1625, 1927, 2461, 2546, 2945`; `evals/tests/t054_cli_support_r6.py:830–838, 1354–1383, 1466–1472, 1898–1902, 2076–2166` | (1) CLI-03 (sondas de import), CLI-08 (Sol e slug divergente), CLI-04 real (`fixture_real_httpx`) e CLI-06 (`envelope`, `limit_gemini_ingestion_judge`) declaram `"ledger"` em `expected_absent_artifacts`, contradizendo o lançador que grava `opening` antes de instalar guardas/importar runner; (2) `expected_absent_artifacts` é só copiado no resumo sem acusar contradição quando o artefato está presente; (3) `_sanitize_docker_list`/`_sanitize_db_list` convertem `None`/string/lista filtrada em `[]`, passando na checagem de presença de fase; (4) `require_wire_trace` conta `len(wire_rows)`, aceitando `{}` projetado de chaves alheias. |
| **B09** | `evals/tests/t054_postgres_support_r6.py:343–379, 459, 1089–1094`; `evals/tests/t054_cli_support_r6.py:975–998, 1417–1425, 2707–2727, 3923–3953` | (1) `_run_docker` levanta `BlockedInfrastructureError` mantendo `__context__` externo arbitrário (que pode conter segredo ou `TimeoutExpired` com `argv`); (2) `removal.container_id` valida `rem_cid_raw.strip()` mas fatia `str(rem_cid_raw)[:12]`, quebrando idempotência com espaço inicial (`" abcdef123456"` → `" abcdef12345"` → `None`); (3) `sanitize_resource_inventory` ainda usa `private_postgres_admin.daemon.daemon_id_prefix` com regex permissiva e descarta `daemon_id_sha256_prefix`; (4) `_project_provider_policy_local` e `sanitize_wire_record` silenciam `only`/`order` escalar inválido (indistinguível de omissão) e `dc in {"deny", "allow"}` levanta `TypeError` quando `data_collection` é `list` (unhashable), derrubando a observação inteira do wire. |
| **B10** | `evals/tests/t054_cli_support_r6.py:1952–1999, 3541–3576, 3955–4003`; `evals/tests/test_t054_cli_calibracao_r6.py:206–305, 3705–3783, 3816–3960`; `evals/tests/test_t054_suporte_repros_r6.py:835–1115` | (1) Matching de startup/exit no bundle ignora PID dos startups e o oráculo aceita exit sem PID quando faltam startups; repro não cobre PID divergente nem pai ausente; (2) `_assert_cli_json_stable_equivalence` não valida baselines nem liga `run_id` ao conteúdo de `output_dir / "t053-manifest.json"` da própria tentativa; (3) spies de identidade (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`) comparam `is created[-1]`, permitindo que um substituto criado pelo wrapper vire o último `__init__` e passe; braço `ReadTimeout` não valida canal por estágio; sonda do caso candidato (`:3853–3959`) não verifica identidade nem exceção de wire. |

---

## 3. Confronto detalhado e oráculos mínimos propostos (B02, B06–B10)

### 3.1 B02 — Par daemon (ID + versão) antes de `docker run`, `CREATE DATABASE` e `DROP DATABASE` no filho

**Causa no caminho real:** no filho, `runner_ressalvas._disposable_evaluation_sandbox` cria o container Qdrant (`docker run`), abre conexão admin (`create_lineage_engine`), cria o banco (`CREATE DATABASE`), roda `migrate`, e no `finally` executa `DROP DATABASE` e `docker rm`. O inventário `during` só roda após `migrate`, tarde demais para impedir criação ou `DROP` sob daemon divergente.

**Oráculo mínimo proposto (fronteira do suporte/filho, runners intactos):**
1. **Unificar e ampliar a verificação no filho** (`_verify_child_daemon_identity_or_raise(stage_label)`):
   - Em `_SubprocessObserverProxy.run` (`t054_cli_support_r6.py:3387`): antes de delegar `_orig_sub_run`, chamar `_verify_child_daemon_identity_or_raise(...)` para **ambos** os subcomandos mutáveis do sandbox:
     - `cmd[:2] == ["docker", "run"]` → estágio `"sandbox.docker_run_daemon_verify"` (ANTES de gravar `sandbox.docker_run_attempt` e ANTES de chamar `_orig_sub_run`);
     - `cmd[:2] == ["docker", "rm"]` → estágio `"sandbox.docker_rm_daemon_verify"` (mantido).
   - Em `_before_cursor_execute` (`t054_cli_support_r6.py:3614`, listener SQLAlchemy no engine admin):
     - Ao detectar `_CREATE_EVAL_DB_RE` (`CREATE DATABASE "eval_ressalvas_..."`): chamar `_verify_child_daemon_identity_or_raise("sandbox.create_database_daemon_verify")` **ANTES** de gravar `sandbox.create_database_attempt` e antes de permitir o cursor executar (como `before_cursor_execute` propaga exceção, a SQL não é enviada ao Postgres);
     - Ao detectar `_DROP_EVAL_DB_RE` (`DROP DATABASE IF EXISTS "eval_ressalvas_..."`): chamar `_verify_child_daemon_identity_or_raise("sandbox.drop_database_daemon_verify")` **ANTES** de permitir o cursor executar, registrando `sandbox.drop_database_attempt` apenas após verificação positiva.
   - Regra de erro no listener: qualquer `RuntimeError` levantada por `_verify_child_daemon_identity_or_raise` **NÃO** pode ser engolida pelo `try/except` do observador (`_record_observer_error`); ela **deve** propagar e abortar a operação no filho antes de qualquer I/O mutável! (Atenção crítica: no r6, `_before_cursor_execute` envolvia todo o corpo em `try ... except Exception: _record_observer_error`, o que silenciaria a recusa se a verificação ficasse dentro do mesmo `try`.)
2. **Alinhamento de `_ALLOWED_BOUNDARY_STAGES`**: incluir `"sandbox.docker_run_daemon_verify"`, `"sandbox.create_database_daemon_verify"`, `"sandbox.drop_database_daemon_verify"`, `"sandbox.drop_database_attempt"` no conjunto fechado de estágios aceitos.
3. **Proteção do repro de versão (sem risco de tocar socket real):** nos vetores de recusa de `expected_daemon_id`/`expected_server_version` inválidos em `verify_docker_daemon_identity`, instalar `monkeypatch.setattr(pg_mod, "_run_docker", _forbid_docker_call)` que falha imediatamente se `_run_docker` for chamado.

---

### 3.2 B06 — Assinatura do dublê admin (`bootstrap_rollback_out`) e captura/identidade no bootstrap admin

**Causa no caminho real:** `start_private_postgres_admin` (`t054_postgres_support_r6.py:803–811`) tem assinatura exata:
```python
def start_private_postgres_admin(
    *,
    image: str = PRIVATE_POSTGRES_IMAGE,
    ready_timeout_seconds: float = 30.0,
    docker_config_dir: Path | None = None,
    docker_env: Mapping[str, str] | None = None,
    daemon_meta: Mapping[str, str] | None = None,
    bootstrap_rollback_out: dict[str, Any] | None = None,
) -> PrivatePostgresAdmin:
```
O dublê em `test_t054_cli_calibracao_r6.py:1386` omitiu `bootstrap_rollback_out=None`, causando `TypeError` antes do `yield`.

**Oráculo mínimo proposto:**
1. **Assinatura exata no dublê CLI-01** (`test_t054_cli_calibracao_r6.py:1383–1387`):
   - Substituir o `lambda` por função nomeada `_fake_start_private_postgres_admin` com assinatura idêntica à real (incluindo `bootstrap_rollback_out: dict[str, Any] | None = None`), validada por `inspect.signature(pg_mod.start_private_postgres_admin)` no próprio teste/repro para impedir novo drift!
   - Verificar que `bootstrap_rollback_out` recebido é um `dict` mutável.
2. **Identidade da exceção de bootstrap sob falha de escrita do rollback** (`t054_postgres_support_r6.py:1365–1401`):
   - Cenário: `start_private_postgres_admin` popula `bootstrap_rollback_out` (simulando falha após tentativa de criar o admin) e levanta uma instância específica `bootstrap_exc = BlockedInfrastructureError("bootstrap_sentinel_err")`, enquanto `teardown_evidence_dir=None` (ou diretório bloqueado por arquivo/OSError) faz `export_admin_teardown_report` falhar.
   - Oráculo exigido:
     - A exceção propagada pelo `with private_postgres_admin_context(...)` é **`caught.value is bootstrap_exc`** (mesma identidade de objeto);
     - `teardown_report_out["bootstrap_failed"] is True`;
     - `teardown_report_out["durable_export_confirmed"] is False`;
     - `teardown_report_out["conclusive"] is False`;
     - `any(e.startswith("admin_teardown_export:") for e in teardown_report_out["cleanup_errors"])` (com tag fechada em `sanitize_admin_teardown_report`).

---

### 3.3 B07 — Estrutura de recurso, inventário Docker e derivação de `trace_integrity`

**Causas no caminho real:**
1. `run_public_cli` (`:4716–4768`) filtra `boundary_trace` apenas por `stage`/`outcome`, deixando `sandbox.docker_run_attempt` sem `container_name` utilizável passar com `boundary_invalid_records=0` e sumir em `attempts_by_name`.
2. `run_public_cli` (`:4730–4742`) aceita qualquer `phase == "exit"` com contador inteiro, sem validar `pid`, `in_isolated_child`, nem pareamento pai+filho por `(pid, in_isolated_child)`.
3. `capture_docker_container_inventory` (`t054_postgres_support_r6.py:1483–1487`) aceita `image == ""` ou `state == ""`.
4. O repro testa `_cleanup_timed_out_sandbox_resources` passando `trace_integrity` pronto em vez de exercitar a derivação real a partir dos arquivos JSONL.

**Oráculo mínimo proposto:**
1. **Validação estrutural por estágio de recurso** (função pura `_is_valid_boundary_event_structure(clean_ev: Mapping[str, Any]) -> bool`):
   - Sempre exige `stage in _ALLOWED_BOUNDARY_STAGES` e `outcome in _ALLOWED_BOUNDARY_OUTCOMES`.
   - Regras adicionais obrigatórias por estágio:
     - `sandbox.docker_run_attempt` (`outcome == "attempt"`): exige `isinstance(container_name, str)` e `container_name.startswith("eval-disposable-qdrant-")`.
     - `sandbox.docker_run_result`: exige `container_name` válido (`eval-disposable-qdrant-...`); se `outcome == "ok"`, exige `container_id` válido (`_SAFE_DOCKER_ID_RE`) ou marca como recurso sem ID (que impede `clean` no cleanup).
     - `sandbox.start_qdrant` (`outcome == "ok"`): exige `container_name` válido (`eval-disposable-qdrant-...`).
     - `sandbox.create_database_attempt` (`outcome == "attempt"`), `sandbox.drop_database_attempt` (`outcome == "attempt"`), `sandbox.migrate` (`outcome == "ok"`): exige `isinstance(database_name, str)` e `database_name.startswith("eval_ressalvas_")`.
   - Qualquer registro que viole a regra estrutural do seu estágio incrementa `boundary_invalid_records` (e `malformed_lines["boundary_trace"]`) e **impede** `status == "clean"` no fallback de cleanup, preservando ainda as tentativas seguras sobre os demais IDs/DBs conferidos.
2. **Validação de processos pai+filho por `(pid, role, counter)` unificada** (função pura `evaluate_process_trace_integrity(process_trace, *, expect_parent=True, expect_child=None) -> dict[str, Any]` usada em **todos os 3 lugares**: `run_public_cli` / `trace_integrity`, `export_sanitized_evidence_bundle` e `_assert_process_isolation_invariants`):
   - Cada registro `startup` e `exit` deve ter `pid` inteiro estrito (`isinstance(pid, int) and not isinstance(pid, bool) and pid > 0`) e `in_isolated_child` booleano estrito (`isinstance(..., bool)`). Registro sem `pid` ou sem `in_isolated_child` é marcado inválido (`invalid_process_records > 0`).
   - Conjunto de identidades `startup_identities = {(r["pid"], r["in_isolated_child"]) for r in startups_valid}` e `exit_identities = {(r["pid"], r["in_isolated_child"]) for r in exits_valid}`.
   - Exigências para `process_integrity_ok`:
     - `invalid_process_records == 0`;
     - `len(startups_valid) > 0` e `len(exits_valid) > 0`;
     - Todo `(pid, role)` observado em `startup` tem correspondente exato em `exit` (`startup_identities <= exit_identities`), e nenhum `exit` órfão sem `startup` correspondente quando validando completude (`exit_identities == startup_identities`);
     - Se `expect_parent`: existe pelo menos um par `(pid, False)` em `startup_identities & exit_identities`;
     - Se `expect_child` (ou se algum `(pid, True)` apareceu em `startup_identities`): existe pelo menos um par `(pid, True)` em `startup_identities & exit_identities`;
     - Todo `exit` tem `observer_failure_count` inteiro `>= 0` (não bool) e soma `== 0`.
   - **Estágio `timeout` (`timed_out=True`):** a função acima relata fielmente `missing_child_exit` / `unmatched_startup_pids` se o filho foi encerrado por `SIGTERM`/`SIGKILL` antes do `atexit`, levando `_cleanup_timed_out_sandbox_resources` a `conclusive=False` (`status="inconclusive"`) **mesmo que** outro alvo PG tenha sido removido com `DROP` + `SELECT` vazio, enquanto ainda executa remoção segura nos IDs/DBs conferidos.
3. **Inventário Docker estrito** (`capture_docker_container_inventory`, `t054_postgres_support_r6.py:1483–1487`):
   - Rejeitar com `BlockedInfrastructureError` se `not _DOCKER_ID_RE.fullmatch(cid) or not name or not image or not state`.
4. **Extração de helper puro de derivação a partir dos JSONL** (`derive_trace_integrity_from_files(boundary_trace_path, process_trace_path, ..., stderr=...)`):
   - Chamado por `run_public_cli` e testado diretamente no repro com arquivos JSONL reais em `tmp_path` (sem injetar booleanos prontos).

---

### 3.4 B08 — Perfis de ledger conforme ordem real do lançador, contradição de ausência e validação de fases/wire

**Confronto exato com a ordem real do lançador (`evals/lancador_teto_calibracao_deepseek.py`):**

| Estágio real no lançador | Linhas reais | Manifesto (`t053-manifest.json`)? | Ledger (`run-<id>/ledger.jsonl`)? | Eventos esperados no ledger | Cenários T-054 reais |
| --- | --- | --- | --- | --- | --- |
| **Fase 0 — Recusa no pai antes do filho** (`mode` proibido) | `:1493–1494` / CLI parser | **Não** | **Não** | — | CLI-08 modos proibidos (`baseline`, `diff`, `evaluate`, `execute`, `e10`, `promote`). |
| **Fase 1 — Exceção não capturada no filho pré-sessão** (`output_dir` já existe) | `:1496–1498` | **Não** | **Não** | — | CLI-07 `output_dir_already_exists`, CLI-08 `output_dir_collision`. |
| **Fase 2 — Recusa pré-sessão com manifesto** (`pricing_table`, `deadline_seconds <= 0`, `run_limits`, `env_file`/backend remoto, processo externo) | `:1506–1588` | **Sim** | **Não** | — | CLI-04 (`missing_pricing`, `expired_pricing`, `invalid_limits`, `remote_qdrant`, `remote_postgres`, etc.), CLI-06 (`deadline_seconds=0`). |
| **Fase 3 — Reconciliação (`reconcile_only=True`)** | `:1592–1630` | **Sim** | **Depende do histórico** (`vazio` → Não; `pré-existente` → Sim) | Sem novo `opening` nem `admitted` | CLI-02 (`reconcile_only` pós-corrida vs histórico vazio), CLI-07 (reconciliações). |
| **Fase 4 — Sessão aberta (`opening` gravado), recusa pós-guardas / pré-wire** (import probes, `EvalJudgeConfig`, Sol, slug divergente, `fixture_real_httpx`, envelope insuficiente, limite `gemini_ingestion_judge=0`) | `:1287–1316, 1649–1675` | **Sim** | **Sim (`opening` obrigatório, 0 `admitted`)** | `opening >= 1`, `admitted == 0` | **CLI-03** (`httpx_get`, `urllib_get`, `socket_dns`), **CLI-08** (`sol_model`, `divergent_endpoint_slug`), **CLI-04** (`fixture_real_httpx`), **CLI-06** (`envelope`, `limit_gemini_ingestion_judge`). |
| **Fase 5 — Sessão aberta com envios no wire** (recusa após envios parciais, falha real, positivo completo) | `:1666+` | **Sim** | **Sim (`opening >= 1` e `admitted >= 1`)** | `opening >= 1`, `admitted >= 1` | CLI-01, CLI-04 (`missing_operation_tariff`), CLI-05, CLI-06 (outros limites/falhas), CLI-08 (`divergent_pricing_route`, falha real com cleanup). |

**Oráculos mínimos propostos para B08:**
1. **Separar explicitamente perfis pré-sessão vs sessão aberta sem admissão:**
   - Manter `_SCENARIO_REQ_PRE_SESSION_MANIFEST_ONLY` (`expected_absent_artifacts: ["ledger", ...]`) **exclusivamente** para Fase 2 (ex.: `cli06_deadline`, recusas de `pricing_table`/`run_limits`/`env_file` pré-sessão).
   - Criar dois novos perfis explícitos para Fase 4:
     - `_SCENARIO_REQ_SESSION_OPEN_PREBOOTSTRAP_NO_ADMISSION`: `require_ledger: True`, `require_ledger_opening: True`, `forbid_ledger_admitted: True`, `require_manifest: True`, `expected_absent_artifacts: ["calibration_report", "resource_inventory", "wire_trace"]` (com `require_boundary_trace: True` na variante de `divergent_endpoint_slug`; sem `"ledger"` em `expected_absent_artifacts`!). Aplicado a **CLI-03** (`httpx_get`, `urllib_get`, `socket_dns`) e **CLI-08** (`sol_model`, `divergent_endpoint_slug`).
     - `_SCENARIO_REQ_SANDBOX_REFUSAL_SESSION_OPEN_BEFORE_WIRE`: `require_ledger: True`, `require_ledger_opening: True`, `forbid_ledger_admitted: True`, `require_manifest: True`, `require_boundary_trace: True`, `require_resource_inventory: True`, `required_inventory_phases: ["docker_during", "pg_dbs_during"]`, `expected_absent_artifacts: ["calibration_report", "wire_trace"]` (sem `"ledger"` em `expected_absent_artifacts`!). Aplicado a **CLI-04** (`fixture_real_httpx`), **CLI-06** (`envelope`) e **CLI-06** (`limit_gemini_ingestion_judge`).
2. **Checagem ativa de contradição em `expected_absent_artifacts`** (`export_sanitized_evidence_bundle`, `t054_cli_support_r6.py:2125–2166`):
   - Mapear presença real de cada artefato: `{"ledger": len(sanitized_ledger_rows) > 0, "manifest": manifest_count > 0, "calibration_report": has_calibration_report, "resource_inventory": has_resource_inventory, "wire_trace": valid_wire_count > 0, "boundary_trace": valid_boundary_count > 0}`.
   - Se um artefato estiver em `expected_absent_artifacts` **e** estiver presente → adicionar `f"unexpected_present_artifact:{name}"` em `incomplete_reasons` (e `bundle_complete = False`)!
   - Se `require_ledger_opening` e nenhum evento `event == "opening"` em `sanitized_ledger_rows` → adicionar `"missing_required_ledger_opening"`.
   - Se `forbid_ledger_admitted` e algum evento `event == "admitted"` em `sanitized_ledger_rows` → adicionar `"unexpected_ledger_admitted"`.
3. **Validação estrita de fases de inventário e descarte** (`sanitize_resource_inventory` e `export_sanitized_evidence_bundle`, `t054_cli_support_r6.py:1354–1383, 1466–1472, 2086–2108`):
   - Distinguir **lista vazia válida** (`[]`) de **valor inválido** (`None`, `str`, `int`, `dict`) e de **lista com itens descartados/malformados**:
     - Para `docker_*`: se `raw[key]` não for `list`, **NÃO** incluir `key` em `clean` e registrar `invalid_inventory_phases.append(key)` (refletido em `incomplete_reasons.append(f"invalid_inventory_phase:{key}")`). Se for `list`, cada item deve ser `Mapping` com `id` (`_SAFE_DOCKER_ID_RE`), `name` (`_SAFE_CONTAINER_NAME_RE`), `image` (`_SAFE_IMAGE_RE`) e `state` (`_ALLOWED_DOCKER_STATES`) não vazios; se algum item for descartado ou tiver campo obrigatório inválido, registrar `f"filtered_inventory_phase:{key}"` em `incomplete_reasons` (impedindo `bundle_complete=True`).
     - Para `pg_dbs_*`: mesma regra — não-`list` não entra em `clean` e gera `invalid_inventory_phase:{key}`; item que não casa `_SAFE_DB_NAME_RE` gera `filtered_inventory_phase:{key}`.
4. **Validação estrutural de `wire_trace` em `require_wire_trace`** (`t054_cli_support_r6.py:830–838, 1898–1902, 2163`):
   - Um registro projetado por `sanitize_wire_record` só conta como `valid_wire_row` se for não vazio **e** contiver os campos estruturais mínimos obrigatórios (`transport in {"sync", "async"}`, `method` string não vazia, `host` string não vazia, `path` string não vazia).
   - Registros que projetam para `{}` ou sem esses campos incrementam `invalid_wire_records`, adicionam `"invalid_wire_trace_records"` em `incomplete_reasons` e **não** satisfazem `require_wire_trace`.

---

### 3.5 B09 — Contexto externo em `_run_docker`, idempotência de `removal.container_id`, schema do inventário durável e formatos OpenRouter

**Oráculos mínimos propostos (com ponto de decisão explícito no item 1):**

1. **Contexto externo arbitrário em `_run_docker`** (`t054_postgres_support_r6.py:343–379`):
   - **Problema real:** em Python, levantar `BlockedInfrastructureError(msg)` dentro de um handler externo (ex.: rollback) associa automaticamente a exceção externa em `err.__context__`, mesmo com `raise ... from None` (que apenas define `__suppress_context__ = True`, mantendo a referência viva em `err.__context__`). Se a exceção externa contiver segredo ou for `subprocess.TimeoutExpired` com `cmd`/`argv`, uma inspeção de cadeia (`__context__`) encontra o segredo/argv.
   - **Solução mínima proposta (submetida para concordância OpenAI):**
     - **Opção B09-1 (recomendada):** em `_run_docker`, ao falhar por `FileNotFoundError` ou `subprocess.TimeoutExpired`, construir:
       ```python
       err = BlockedInfrastructureError(blocked_message)
       err.__context__ = None
       raise err from None
       ```
       Assim, **tanto** `__cause__ is None` **quanto** `__context__ is None`, independentemente de qual exceção externa estava ativa! Nos callers de rollback (`start_private_postgres_admin:962`, `stop_private_postgres_admin`), `_run_docker` é capturado em `except Exception as dv_exc:` e a exceção externa original continua sendo propagada intacta pelo `raise` do bloco externo (`:1035`). Ou seja, não perdemos o erro original do caller e garantimos invariante absoluta de zero segredo/argv na cadeia de `BlockedInfrastructureError`.
     - **Opção B09-2 (alternativa, apenas se o revisor exigir preservar `__context__` externo):** restringir contratualmente a garantia apenas à não-propagação do `TimeoutExpired` interno (aceitando que contexto externo pré-existente não é responsabilidade de `_run_docker`). **Não recomendada**, pois contraria o achado explícito de r6 ("Falhou para a garantia sem segredo em contexto externo arbitrário").
2. **Idempotência estrita em `removal.container_id`** (`t054_postgres_support_r6.py:1089–1094`):
   - Alterar de `str(rem_cid_raw)[:12]` após validar `rem_cid_raw.strip()` para:
     ```python
     rem_cid_stripped = rem_cid_raw.strip() if isinstance(rem_cid_raw, str) else ""
     rem_cid = rem_cid_stripped[:12] if _DOCKER_ID_RE.fullmatch(rem_cid_stripped) else None
     ```
   - Oráculo: para `container_id = " abcdef1234567890"` (espaço inicial + 16 hex), `p1 = sanitize_admin_teardown_report(raw)`, `p2 = sanitize_admin_teardown_report(p1)` satisfazem `p1["removal"]["container_id"] == "abcdef123456"` e `p2 == p1` (idempotência bit-a-bit), inclusive após `export_admin_teardown_report` → leitura do arquivo JSON em disco → `sanitize_admin_teardown_report(parsed) == parsed`.
3. **Alinhamento do schema do inventário durável** (`t054_cli_support_r6.py:1417–1426`):
   - Substituir `daemon_id_prefix` (regex permissiva `_SAFE_RUN_OR_CALL_ID_RE`) por `daemon_id_sha256_prefix`:
     - Aceitar `d.get("daemon_id_sha256_prefix")` se casar `^[0-9a-f]{12}$` (case-insensitive normalizado para lowercase);
     - Caso contrário, se houver `d.get("daemon_id")` válido (fora de `_INVALID_DAEMON_TOKENS`), computar `hashlib.sha256(raw_id.encode("utf-8")).hexdigest()[:12]`;
     - Caso contrário, `"[REDACTED_DAEMON_DIGEST]"` (nunca emitir `daemon_id` bruto nem `daemon_id_prefix`).
   - Exercer no repro o ciclo completo: `export_sanitized_evidence_bundle(...)` → ler `resource_inventory.json` do disco → validar presença de `private_postgres_admin.daemon.daemon_id_sha256_prefix`, ausência de `daemon_id_prefix` e ausência do `daemon_id` bruto.
4. **OpenRouter `only`/`order` escalar inválido e `data_collection` unhashable** (`t054_cli_support_r6.py:975–999, 2707–2727`):
   - Em `_project_provider_policy_local` (no filho) **e** em `sanitize_wire_record` (no pai):
     - Para `list_k in ("only", "order")`:
       - Se `list_k in prov`:
         - Se `isinstance(prov[list_k], list)`: projetar elementos como hoje (`_ALLOWED_OPENROUTER_PROVIDERS` ou `"[DIVERGENT_OR_INVALID_PROVIDER]"`).
         - Se **não** for `list` (ex.: string escalar `"other/prov"`, `int`, `dict`, `None`): emitir marcador explícito `"[INVALID_PROVIDER_LIST_FORMAT]"` (em vez de omitir a chave!), distinguindo formato inválido de ausência da chave.
     - Para `data_collection`:
       - Checar `isinstance(dc, str)` **antes** de `dc in {"deny", "allow"}`!
       - Se `isinstance(dc, str)` e `dc in {"deny", "allow"}`: preservar `dc`;
       - Se `isinstance(dc, str)` fora do enum: `"[REDACTED_INVALID_ENUM]"`;
       - Se não-string (ex.: `["deny"]`, `123`, `None`): `f"[NON_STRING:{type(dc).__name__}]"` (ou `"[REDACTED_INVALID_ENUM]"`), **nunca** levantando `TypeError` nem descartando a linha do wire!

---

### 3.6 B10 — Pareamento pai+filho, vínculo `run_id`→manifesto por tentativa e identidade do objeto original

1. **Pareamento startup/exit pai+filho por `(pid, role, counter)`:**
   - Unificado com o helper `evaluate_process_trace_integrity` descrito em B07 (§3.3.2), usado em `export_sanitized_evidence_bundle` (`t054_cli_support_r6.py:1952–1999`), `_assert_process_isolation_invariants` (`test_t054_cli_calibracao_r6.py:206–268`) e `run_public_cli` (`:4730–4768`).
   - Fecha todos os buracos apontados em r6:
     - Filho com startup PID `A` + exit PID `B` (`in_isolated_child=True`) → **reprovado** (`unmatched_startup_pids` / `orphan_exit_pids`);
     - Exit sem `pid` mesmo quando faltam startups → **reprovado** (`invalid_process_records > 0`);
     - Pai ausente com filho presente → **reprovado** (`missing_parent_process_exit_event` / `AssertionError`).
2. **Vínculo `run_id` → manifesto da própria tentativa (incluindo baseline)** (`test_t054_cli_calibracao_r6.py:274–305, 3705–3777, 3816–3845`):
   - Novo contrato de `_assert_cli_json_stable_equivalence`:
     ```python
     def _assert_cli_json_stable_equivalence(
         actual_json: dict[str, Any] | None,
         baseline_json: dict[str, Any] | None,
         *,
         actual_output_dir: Path,
         baseline_output_dir: Path,
         require_distinct_attempts: bool = True,
     ) -> None:
     ```
   - Validação simétrica via helper `_assert_single_attempt_manifest_binding(result_json, output_dir)`:
     1. `run_id` presente e casa `_CLI_RUN_ID_RE` (`^t053-[0-9a-f]{12}$`).
     2. `manifest_path` presente e `Path(str(result_json["manifest_path"])).resolve() == (output_dir / "t053-manifest.json").resolve()` (rejeita arquivo de nome arbitrário no diretório!).
     3. Ler JSON de `manifest_path` em disco e exigir:
        - `manifest["run_id"] == result_json["run_id"]`;
        - `manifest["authorization_id"] == result_json["authorization_id"]`;
        - `manifest["status"] == result_json["status"]`;
        - `manifest["reason_code"] == result_json["reason_code"]`.
   - Na comparação entre tentativas (`actual` vs `baseline`):
     - Aplicar `_assert_single_attempt_manifest_binding` a **ambos** (`actual` com `actual_output_dir` e `baseline` com `baseline_output_dir`);
     - Comparar campos estáveis (`k not in {"run_id", "manifest_path"}`);
     - Se `require_distinct_attempts`: exigir `actual_json["run_id"] != baseline_json["run_id"]` e `actual_output_dir.resolve() != baseline_output_dir.resolve()`.
3. **Identidade do objeto original retida ANTES do wrapper (não último `__init__`), canal em `ReadTimeout` e sonda candidata** (`test_t054_cli_calibracao_r6.py:3847–3960`, `test_t054_suporte_repros_r6.py:916–1115`):
   - **Por que `created[-1]` falha:** se o wrapper observador construir e retornar/levantar uma *segunda* instância do mesmo tipo (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`), essa segunda instância vira `created[-1]` e o oráculo dá falso positivo!
   - **Mecanismo concreto proposto (retenção da referência ANTES do wrapper):**
     - Em vez de `created[-1]` em `__init__`, capturar a referência **no primeiro ponto de criação do núcleo original** e exigir **contagem == 1** (ou capturar via closure/hook instalado *abaixo* do wrapper):
       - **Para `EvalJudgeConfig.from_mapping` (retorno e exceção):** no probe subprocess, antes de chamar `EvalJudgeConfig.from_mapping`, inspecionar o wrapper instalado em `EvalJudgeConfig.from_mapping` e capturar a **primeira** instância construída (`created[0]`) **E** exigir `len(created) == 1` (`assert len(created_cfgs) == 1 and cfg is created_cfgs[0]`; `assert len(created_excs) == 1 and exc is created_excs[0]`). Mais forte ainda: para o caso de substituição por objeto já existente ou construído depois, se o wrapper construir um substituto, `len(created) == 2` e `returned is not created[0]` → **ambas** as asserções reprovam imediatamente!
       - **Para `httpx.Response` e `httpx.ReadTimeout` na fronteira wire:** mesma dupla garantia — capturar `created_resps` / `created_timeouts` em ordem cronológica, exigir `len(created) == 1 and observed is created[0]` (para `Response` da chamada sob teste e `ReadTimeout` levantado em `gemini_timeout`).
       - **Teste negativo (controle de mutação) no repro B10:** construir explicitamente um wrapper sabotado que chama a função original (criando `orig_obj = created[0]`) e depois instancia/retorna (ou levanta) um **segundo objeto do mesmo tipo** (`clone_obj = created[1]`) com campos idênticos — e provar que o oráculo **reprova** (`AssertionError`) para `EvalJudgeConfig`, `EvalConfigError`, `httpx.Response` e `httpx.ReadTimeout`!
     - **Canal por estágio no braço `ReadTimeout`:** no loop `clean` / `prep_file` / `write_file` / `write_stderr` do braço `gemini_timeout`, exigir `("wire_trace", expected_channel)` nos erros capturados (arquivo para `prep_file`/`write_file`, `stderr_fallback` para `write_stderr`) — idêntico ao braço combinado.
     - **Alinhamento da sonda no caso candidato (`test_t054_cli_calibracao_r6.py:3847–3960`):** levar a mesma verificação de identidade (`len(created) == 1 and obj is created[0]`), o braço de exceção de wire (`gemini_timeout` → `httpx.ReadTimeout`) e a conferência de canal `file` + `stderr_fallback` para o caso candidato, não apenas para o repro isolado.

---

## 4. Tabela consolidada: Entrada adversarial → Resultado esperado → Função candidata → Repro a criar

| ID | Entrada adversarial concreta | Resultado esperado (oráculo mínimo) | Função candidata a ajustar | Repro isolado a criar/atualizar |
| --- | --- | --- | --- | --- |
| **B02-1** | No filho (`sitecustomize`), `runner_ressalvas.subprocess.run(["docker", "run", ..., "--name", "eval-disposable-qdrant-x", ...])` com daemon ID ou versão divergente no `docker info`. | Levanta `RuntimeError` (`daemon_identity_mismatch`), grava `sandbox.docker_run_daemon_verify` (`outcome="exception"`), **0** delegações ao `_orig_sub_run` e **0** `sandbox.docker_run_attempt`. | `_SubprocessObserverProxy.run` + `_verify_child_daemon_identity_or_raise` (`t054_cli_support_r6.py:3110–3174, 3383–3424`) | `test_repro_b02_...`: subprograma com `sitecustomize` + stub `docker` divergente em `info`; assert `docker run` não delegado e evento `sandbox.docker_run_daemon_verify` presente. |
| **B02-2** | No filho, listener SQLAlchemy do engine admin recebe `CREATE DATABASE "eval_ressalvas_abc" TEMPLATE template0` sob daemon divergente. | Levanta `RuntimeError` (`daemon_identity_mismatch`) propagando fora do listener (não engolida por `_record_observer_error`), cursor **não** executa SQL, grava `sandbox.create_database_daemon_verify`. | `_before_cursor_execute` (`t054_cli_support_r6.py:3614–3639`) | `test_repro_b02_...`: engine SQLAlchemy SQLite/stub com listener real instalado + `docker info` divergente; assert `CREATE DATABASE` aborta antes do cursor. |
| **B02-3** | No filho, listener SQLAlchemy recebe `DROP DATABASE IF EXISTS "eval_ressalvas_abc" WITH (FORCE)` sob daemon divergente. | Levanta `RuntimeError` (`daemon_identity_mismatch`), cursor **não** executa `DROP`, grava `sandbox.drop_database_daemon_verify`. | `_before_cursor_execute` (`t054_cli_support_r6.py:3614–3639`) | `test_repro_b02_...`: mesmo engine + `DROP DATABASE`; assert cursor não executado sob daemon divergente e executado sob daemon válido (gravando `sandbox.drop_database_attempt`). |
| **B02-4** | `verify_docker_daemon_identity(..., expected_daemon_id="", expected_server_version="27.0.1")` e `(..., expected_server_version="unknown")` com `_run_docker` interceptado para falhar se chamado. | Levanta `BlockedInfrastructureError` sem jamais chamar `_run_docker` (0 acesso ao socket real). | `verify_docker_daemon_identity` (já aborta antes; reforçar repro) | `test_repro_b02_...`: monkeypatch `_run_docker` → `AssertionError("must not call docker")` nas duas recusas de versão/ID. |
| **B06-1** | Invocar bloco CLI-01 de `private_postgres_admin_context` com dublê de `start_private_postgres_admin`. | Zero `TypeError`; assinatura do dublê coincide com `inspect.signature(start_private_postgres_admin)` (incluindo `bootstrap_rollback_out=None`); `resolve_calls == 1`, exportação nominal confirmada e identidade de erro ativo preservada. | Dublê em `test_t054_cli_calibracao_r6.py:1383–1387` | `test_repro_b06_...`: valida `inspect.signature` do dublê contra `start_private_postgres_admin` e executa o caminho completo do `private_postgres_admin_context` com esse dublê. |
| **B06-2** | `start_private_postgres_admin` falha após tentativa de criar admin levantando instância `bootstrap_exc`, preenche `bootstrap_rollback_out`, e `export_admin_teardown_report` falha (`teardown_evidence_dir=None` ou `OSError`). | Exceção propagada satisfaz `caught.value is bootstrap_exc` (identidade), `teardown_report_out["durable_export_confirmed"] is False`, `conclusive is False`, tag `admin_teardown_export:*` registrada. | `private_postgres_admin_context` (`t054_postgres_support_r6.py:1365–1401`) | `test_repro_b06_...`: injeta `bootstrap_exc` + destino bloqueado/ausente e valida `caught.value is bootstrap_exc` + campos do `teardown_report_out`. |
| **B07-1** | `process_trace.jsonl` contendo startup pai (PID 10) + startup filho (PID 20) + exit apenas do pai (PID 10), ou exit sem `pid`/`in_isolated_child`, combinado com DB PG dropado + SELECT vazio. | Derivação real a partir dos JSONL retorna `process_exit_present=False` / `unmatched_startup_pids=[20]` / `invalid_process_records>0`; `_cleanup_timed_out_sandbox_resources` retorna `status="inconclusive"`, `conclusive=False` (mesmo com DB dropado), mantendo tentativas seguras nos alvos conferidos. | Nova função pura `derive_trace_integrity_from_files` + `evaluate_process_trace_integrity` em `t054_cli_support_r6.py:4252–4294, 4692–4778` | `test_repro_b07_...`: grava JSONLs reais em `tmp_path`, chama `derive_trace_integrity_from_files` → `_cleanup_timed_out_sandbox_resources`, assert `status == "inconclusive"` e remoção segura executada. |
| **B07-2** | `boundary_trace.jsonl` contendo `{"stage": "sandbox.docker_run_attempt", "outcome": "attempt", "container_name": "invalido"}` (ou sem `container_name`) + outro alvo PG limpo. | `_is_valid_boundary_event_structure` rejeita o registro, `boundary_invalid_records == 1`, fallback retorna `status="inconclusive"`, `conclusive=False` (nunca `clean`). | `_is_valid_boundary_event_structure` + `run_public_cli` (`t054_cli_support_r6.py:4716–4729`) | `test_repro_b07_...`: grava `boundary_trace.jsonl` com `docker_run_attempt` sem nome válido + `create_database_attempt` válido; assert `boundary_invalid_records == 1` e `status == "inconclusive"`. |
| **B07-3** | Saída `docker ps` com 4 colunas separadas por `\t` onde `image` é `""` ou `state` é `""` (`"abcdef123456\tname\t\trunning"` ou `"abcdef123456\tname\timg\t"`). | `capture_docker_container_inventory` levanta `BlockedInfrastructureError` (fail-closed). | `capture_docker_container_inventory` (`t054_postgres_support_r6.py:1483–1488`) | `test_repro_b07_...`: mock `_run_docker` com `image=""` e com `state=""`; ambos levantam `BlockedInfrastructureError`. |
| **B08-1** | Perfis CLI-03 (`httpx_get`, `urllib_get`, `socket_dns`), CLI-08 (`sol_model`, `divergent_endpoint_slug`), CLI-04 (`fixture_real_httpx`), CLI-06 (`envelope`, `limit_gemini_ingestion_judge`) recebendo ledger com `opening` (0 `admitted`) vs ledger ausente vs ledger com `admitted`. | Com `opening` e 0 `admitted`: `bundle_complete=True`. Sem ledger: `missing_required_ledger`. Com `admitted`: `unexpected_ledger_admitted`. Em perfil pré-sessão (`cli06_deadline`) com ledger presente: `unexpected_present_artifact:ledger`. | Perfis em `test_t054_cli_calibracao_r6.py:355–398` + usos (`:1625, 1927, 2461, 2546, 2945`) + `export_sanitized_evidence_bundle` (`t054_cli_support_r6.py:2124–2166`) | `test_repro_b08_...`: testa matriz real de perfis (pré-sessão vs sessão aberta sem admissão vs com admissão) + contradição de `expected_absent_artifacts`. |
| **B08-2** | `resource_inventory` com `docker_before=None`, `pg_dbs_before="postgres"`, ou `docker_before=[{"bad": 1}]` / `pg_dbs_before=["nome invalido!"]`. | Não-lista não entra em `present_inventory_phases` e gera `invalid_inventory_phase:<k>`; lista com itens filtrados gera `filtered_inventory_phase:<k>`; ambos deixam `bundle_complete=False`. Lista vazia `[]` válida continua aceita. | `_sanitize_docker_list`, `_sanitize_db_list`, `sanitize_resource_inventory`, `export_sanitized_evidence_bundle` (`t054_cli_support_r6.py:1354–1383, 1466–1473, 2086–2108`) | `test_repro_b08_...`: testa os 4 vetores (`None`, `str`, lista filtrada, `[]` válida) diretamente via `export_sanitized_evidence_bundle`. |
| **B08-3** | `wire_trace` contendo `[{"chave_alheia": "valor"}]` (que projeta para `{}`) com `require_wire_trace=True`. | `invalid_wire_trace_records` e `missing_required_wire_trace` em `incomplete_reasons`; `bundle_complete=False`. | `export_sanitized_evidence_bundle` (`t054_cli_support_r6.py:1898–1902, 2163`) | `test_repro_b08_...`: passa `wire_trace=[{"unrelated": 1}]` com `require_wire_trace=True`; assert `bundle_complete is False` e razões exatas. |
| **B09-1** | `_run_docker(["ps", "-q"])` disparando `TimeoutExpired` interno enquanto já existe exceção externa ativa contendo segredo (`RuntimeError("SEGREDO_EXT")` ou `TimeoutExpired(cmd=["docker", "SEGREDO_EXT"], timeout=1)`). | `BlockedInfrastructureError` levantado tem `__cause__ is None`, `__context__ is None`, e nenhum texto/argv sensível em `str(exc)` nem em qualquer elo da cadeia. | `_run_docker` (`t054_postgres_support_r6.py:343–379`) | `test_repro_b09_...`: executa `_run_docker` dentro de `except RuntimeError("SEGREDO_EXT")` e dentro de `except TimeoutExpired(cmd=["docker", "SEGREDO_EXT"], timeout=1)`; assert `exc.__context__ is None` e sentinela ausente na cadeia inteira. |
| **B09-2** | `sanitize_admin_teardown_report({"removal": {"status": "removed", "container_id": " abcdef1234567890"}})` + exportação em disco e releitura. | 1ª projeção produz `container_id == "abcdef123456"`; 2ª projeção é estritamente igual (`p2 == p1`); JSON lido do arquivo tem o mesmo valor e reaplicação é idempotente. | `sanitize_admin_teardown_report` (`t054_postgres_support_r6.py:1089–1094`) | `test_repro_b09_...`: testa espaço inicial + `export_admin_teardown_report` + leitura do arquivo + re-sanitização `==`. |
| **B09-3** | `export_sanitized_evidence_bundle` recebendo `resource_inventory={"private_postgres_admin": {"daemon": {"daemon_id": "RAW_DAEMON_ID_XYZ", "daemon_id_sha256_prefix": "<12hex>", "server_version": "27.0.1", ...}}}`. | Arquivo `resource_inventory.json` em disco contém `daemon_id_sha256_prefix` (12 hex), **não** contém `daemon_id_prefix` nem `RAW_DAEMON_ID_XYZ`. | `sanitize_resource_inventory` (`t054_cli_support_r6.py:1417–1426`) | `test_repro_b09_...`: grava bundle em disco, lê `resource_inventory.json` e confere schema projetado + ausência do ID bruto. |
| **B09-4** | Payload OpenRouter no wire com `provider={"only": "prov-escalar", "order": 123, "data_collection": ["deny"]}`. | **Sem** `TypeError`; linha é persistida no `wire_trace`; `only` e `order` recebem `"[INVALID_PROVIDER_LIST_FORMAT]"` (distinto de omissão); `data_collection` recebe `"[NON_STRING:list]"` (sem segredo bruto). | `_project_provider_policy_local` + `sanitize_wire_record` (`t054_cli_support_r6.py:975–999, 2707–2727`) | `test_repro_b09_...`: envia POST sintético no filho com `only` escalar, `order` int e `data_collection` lista; lê `wire_trace.jsonl` em disco + passa por `sanitize_wire_record`; assert linha presente, zero `observer_errors` e marcadores exatos. |
| **B10-1** | `process_trace` com: (a) startup filho PID 200 + exit filho PID 999; (b) exit sem `pid` e sem startup; (c) filho presente e pai ausente. | Todos os 3 casos são reprovados tanto em `export_sanitized_evidence_bundle` (`bundle_complete=False`) quanto em `_assert_process_isolation_invariants` (`AssertionError`). | `evaluate_process_trace_integrity` + `export_sanitized_evidence_bundle` (`:1952–1999`) + `_assert_process_isolation_invariants` (`:206–268`) | `test_repro_b10_...`: exercita (a), (b) e (c) em ambas as funções. |
| **B10-2** | Comparação CLI onde: (a) `manifest_path` aponta para arquivo arbitrário `out/fake.json`; (b) `t053-manifest.json` tem `run_id` diferente do `stdout_json["run_id"]`; (c) baseline inválido/sem manifesto ou `run_id` repetido entre tentativas. | `_assert_cli_json_stable_equivalence` falha (`AssertionError`) em (a), (b) e (c), e passa apenas quando baseline e actual apontam cada um para seu `output_dir/t053-manifest.json` com `run_id`/`status`/`reason_code` coerentes e `run_id` distintos. | `_assert_cli_json_stable_equivalence` + chamadas (`test_t054_cli_calibracao_r6.py:274–305, 3705–3777, 3816–3845`) | `test_repro_b10_...`: testa (a), (b), (c) negativos e caso positivo com manifestos reais `t053-manifest.json`. |
| **B10-3** | (a) Wrapper sabotado que constrói e retorna/lança uma **2ª instância** do mesmo tipo (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`); (b) braço `gemini_timeout` (`ReadTimeout`) com `prep_file`, `write_file` e `write_stderr`; (c) sonda do caso candidato (`:3847–3960`). | Em (a), oráculo `len(created) == 1 and obj is created[0]` **reprova** a substituição de mesmo tipo nos 4 tipos. Em (b), verifica identidade + `("wire_trace", expected_channel)` por estágio (`file` e `stderr_fallback`). Em (c), o caso candidato aplica o mesmo oráculo de identidade e o braço de exceção de wire. | Sonda em `test_t054_cli_calibracao_r6.py:3847–3960` e repro `test_t054_suporte_repros_r6.py:916–1115` | `test_repro_b10_...`: inclui controle de mutação (wrapper substituto que deve falhar o oráculo), braço `ReadTimeout` com verificação de canal por estágio, e valida equivalência com a sonda candidata. |

---

## 5. Avaliação arquitetural: a arquitetura atual impede correção pontual?

### 5.1 Diagnóstico concreto das causas dos ciclos r2 → r6

A arquitetura atual do suporte de teste **não impede tecnicamente** correções pontuais — cada defeito B02/B06–B10 tem correção localizada em `evals/tests/`. **Porém**, três características estruturais do suporte atual explicam objetivamente por que defeitos similares reincidiram entre r2 e r6:

1. **Espelho de código em string gigante (`_SITECUSTOMIZE_SOURCE` dentro de `t054_cli_support_r6.py`, ~1.500 linhas):**
   - Funções de sanitização e projeção (ex.: `_project_provider_policy_local` vs `sanitize_wire_record`, `_project_wire_task_type_local` vs `sanitize_wire_record`, `_extract_embedding_wire_details`, regras de daemon) existem em **duas cópias independentes** (uma em Python normal no pai, outra em string literal escrita em `sitecustomize.py` no filho).
   - Efeito concreto observado em r6: corrigir um lado não garante o outro (B09 `only`/`order`/`data_collection`; B02 verificação daemon no pai vs `docker run`/`DROP` no filho); além disso, `sitecustomize` não é facilmente importável para testes unitários diretos sem spawn de subprocesso.
2. **Duplicação de regras de integridade em 3 locais separados (`run_public_cli`, `export_sanitized_evidence_bundle` e `_assert_process_isolation_invariants`):**
   - Efeito concreto observado em r6: B07 e B10 divergiram exatamente porque cada um dos 3 pontos reimplementava a checagem de `process_trace` (`phase == "exit"`, `pid`, `in_isolated_child`, `observer_failure_count`) com critérios diferentes!
3. **Versionamento por cópia integral de arquivos gigantes (`*_r2.py` … `*_r6.py`, >10.000 linhas somadas) + perfis compartilhados sem validação ativa:**
   - Dublês inline em `test_t054_cli_calibracao_r6.py` (como o `lambda` de `start_private_postgres_admin` em B06) não tinham guarda de assinatura contra a função real, sofrendo drift silencioso quando `bootstrap_rollback_out` foi adicionado em `t054_postgres_support_r6.py`.
   - Perfis `_SCENARIO_REQ_*` declaravam `expected_absent_artifacts` sem enforcement no exportador, permitindo contradição silenciosa com o comportamento real do lançador (B08).

### 5.2 Opções mínimas (sem redesign amplo nem alteração de produto)

| Opção | Descrição | Prós | Contras / Riscos |
| --- | --- | --- | --- |
| **Opção 1 — Correção pontual pura (mantendo 100% da estrutura atual)** | Corrigir cada um dos 6 achados (B02, B06–B10) diretamente no novo pacote `r7`, mantendo `_SITECUSTOMIZE_SOURCE` como string literal duplicada e os 3 blocos de checagem separados. | Menor diff estrutural; zero mudança de organização de módulos. | Alto risco de novo drift entre pai e filho, entre `run_public_cli`/`export`/`assert`, e entre dublês e assinaturas reais. |
| **Opção 2 — Correção pontual com extração mínima de helpers puros de integridade/projeção (RECOMENDADA)** | Sem alterar produto, runners ou lançador e sem redesign amplo: **(a)** unificar a validação de `process_trace` e de estrutura de `boundary_trace` em **dois helpers puros** no módulo de suporte (usados por `run_public_cli`, `export_sanitized_evidence_bundle` e `_assert_process_isolation_invariants`); **(b)** adicionar no `sitecustomize` import direto ou validação de paridade em repro para as projeções espelhadas (ou manter o espelho mínimo coberto por repro de paridade pai↔filho com as mesmas entradas adversariais); **(c)** guardar assinaturas de dublês com `inspect.signature` e aplicar testes negativos/mutação nos repros B06/B07/B08/B09/B10. | Elimina a causa-raiz das divergências B07/B10 (3 implementações → 1 helper puro), previne drift de dublê (B06) e prova paridade pai↔filho (B02/B09) com diff pequeno e auditável, preservando integralmente B01/B03/B04/B05 e todos os 49 seletores. | Exige cuidado para que o `sitecustomize` continue isolado (sem importar módulos que tragam side-effects antes de instalar o bloqueador de rede) — por isso a paridade por repro ou import apenas de um micro-módulo puro sem side-effects é preferível a importar `t054_cli_support` inteiro no filho. |
| **Opção 3 — Redesign do harness de testes** | Reescrever toda a suíte CLI e substituir o mecanismo de `sitecustomize`. | Limparia dívida histórica. | **Descartada:** fora do escopo autorizado, alto risco de regressão em B01/B03/B04/B05 e nos 49 seletores congelados. |

**Recomendação:** **Opção 2** (correção pontual + unificação mínima dos helpers puros de integridade no pai + guarda de assinatura/mutação + testes de paridade pai↔filho para projeções no `sitecustomize`, mantendo o `sitecustomize` livre de imports pesados).

---

## 6. Pontos explícitos para concordância ou rejeição escrita da OpenAI (antes de qualquer `r7`)

Solicita-se parecer escrito da OpenAI (concordância ou contraproposta pontual) nos itens abaixo antes de autorizar código:

1. **B02 (filho):** aprova verificar o par daemon em `_SubprocessObserverProxy.run` antes de `docker run` **e** `docker rm`, e no listener SQLAlchemy antes de `CREATE DATABASE` **e** `DROP DATABASE` (propagando `RuntimeError` fora do `try` do observador), mantendo runners intactos?
2. **B06 (dublê e identidade):** aprova substituir o `lambda` de CLI-01 por função com assinatura validada via `inspect.signature(start_private_postgres_admin)` (incluindo `bootstrap_rollback_out=None`) e exigir `caught.value is bootstrap_exc` no repro sob falha de escrita do rollback?
3. **B07/B10 (integridade de processo e recurso):** aprova o helper único `evaluate_process_trace_integrity` (exigindo `pid` int > 0, `in_isolated_child` bool, `startup_identities == exit_identities` sem órfãos nem divergência de PID, e falha explícita para pai ou filho ausente) + `_is_valid_boundary_event_structure` por estágio de recurso + rejeição de `image`/`state` vazios em `capture_docker_container_inventory` + extração de `derive_trace_integrity_from_files` para o repro?
4. **B08 (perfis de ledger e contradição):** aprova a divisão entre fase pré-sessão (sem ledger) e fase sessão aberta sem admissão (`opening >= 1`, `admitted == 0`, sem `"ledger"` em `expected_absent_artifacts`) para CLI-03, CLI-08 (Sol/slug), CLI-04 (`fixture_real_httpx`) e CLI-06 (`envelope`/`limit_gemini_ingestion_judge`), mais erro `unexpected_present_artifact:*`, `invalid_inventory_phase:*`, `filtered_inventory_phase:*` e `invalid_wire_trace_records`?
5. **B09 (contexto externo, idempotência, schema e OpenRouter):**
   - Aprova **Opção B09-1** em `_run_docker` (`err = BlockedInfrastructureError(...); err.__context__ = None; raise err from None`) para garantir ausência de segredo/argv mesmo sob contexto externo arbitrário?
   - Aprova `strip()` antes de `[:12]` em `removal.container_id`, migração de `private_postgres_admin.daemon` no inventário durável para `daemon_id_sha256_prefix` (removendo `daemon_id_prefix`), e marcadores `"[INVALID_PROVIDER_LIST_FORMAT]"` / `"[NON_STRING:<type>]"` para `only`/`order` escalares e `data_collection` não-string?
6. **B10 (`run_id`→manifesto e identidade de objeto):**
   - Aprova validar `output_dir / "t053-manifest.json"` + `manifest["run_id"] == result["run_id"]` (e `status`/`reason_code`/`authorization_id`) tanto para `baseline` quanto para `actual` (com `run_id` distintos entre tentativas)?
   - Aprova o critério `len(created) == 1 and observed is created[0]` acompanhado de controle de mutação (wrapper substituto do mesmo tipo que deve falhar o oráculo) nos 4 tipos (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`), com verificação de canal por estágio no braço `ReadTimeout` e espelhamento no caso candidato?
7. **Arquitetura (§5.2):** aprova seguir pela **Opção 2** (correção pontual + extração mínima de helpers puros de integridade no pai + testes de paridade/assinatura/mutação, sem redesign nem alteração de produto)?
