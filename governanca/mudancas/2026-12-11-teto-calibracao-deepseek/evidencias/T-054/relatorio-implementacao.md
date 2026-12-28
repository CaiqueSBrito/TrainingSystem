# T-054 — Relatório de Implementação Mínima Pós-G3 e Prova Offline Única

- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`)
- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Dispatch / Task Orca:** `ctx_93c34428bb75` / `task_bd0d02465e78`
- **Data:** `2026-12-12`
- **Gates humanos registrados antes desta execução:** G1/G2 («autorizo a correção da CLI e a preparação dos casos, pode continuar») e G3 («aprovo os casos G3 da T-054, pode continuar»).
- **Resultado global da prova focal única pós-G3:** **`Falhou`** (`14 failed, 31 passed, 1 warning in 59.66s`, exit code `1`). Nenhuma repetição executada; nenhuma asserção, caso aprovado ou código fora do diff mínimo alterado.

---

## 1. Verificação do snapshot de entrada e diff mínimo aplicado

- Conferência do snapshot de entrada: `sha256sum -c governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/snapshot-pos-g3.sha256` retornou **exit code `0`** (250/250 arquivos conferidos, sem `.env`, credenciais ou `.venv` copiados).
- Única alteração de produto aplicada: `evals/lancador_teto_calibracao_deepseek.py` (remoção do bloco temporário `if not args.reconcile_only:` que devolvia `paid_run_not_authorized_under_t053` e substituição de `reconcile_only=True` por `reconcile_only=args.reconcile_only` em `main`). Nenhuma outra lógica alterada.

### Diff exato aplicado em `evals/lancador_teto_calibracao_deepseek.py`

```diff
--- a/evals/lancador_teto_calibracao_deepseek.py
+++ b/evals/lancador_teto_calibracao_deepseek.py
@@ -1815,28 +1815,10 @@
         completed = subprocess.run(cmd, env=_clean_operational_env(), check=False)
         return completed.returncode
 
-    if not args.reconcile_only:
-        # Sob a tarefa T-053 (pré-G4 e sem autorização específica de corrida paga), o caminho
-        # operacional recusa habilitar despesas reais.
-        pricing = _load_and_validate_pricing_table(args.pricing_table)
-        result = _blocked_result(
-            output_dir=args.output_dir,
-            reason_code="paid_run_not_authorized_under_t053",
-            budget_cap_usd=CAP_USD,
-            charged_usd=Decimal("0"),
-            actual_usd=Decimal("0"),
-            retained_usd=Decimal("0"),
-            pricing_table=pricing,
-            mode="calibrate",
-            run_id=f"t053-{uuid4().hex[:12]}",
-        )
-        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
-        return 2
-
     result = run_guarded_calibration(
         env_file=args.env_file,
         dataset_path=args.dataset,
         output_dir=args.output_dir,
         history_root=args.history_root,
         approval_ref=args.approval_ref,
         pricing_table_path=args.pricing_table,
         run_limits_path=args.run_limits,
         deadline_seconds=args.deadline_seconds,
         mode=args.mode,
-        reconcile_only=True,
+        reconcile_only=args.reconcile_only,
     )
```

---

## 2. Hashes SHA-256 finais (lançador, casos G3 imutáveis e provas pós-G3)

| Arquivo | Estado | SHA-256 |
| --- | --- | --- |
| `evals/lancador_teto_calibracao_deepseek.py` (pré-patch) | entrada conferida | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` |
| `evals/lancador_teto_calibracao_deepseek.py` (pós-patch) | alterado (diff mínimo) | `8cfb7e2eeb1008222e5cac92ca1c2ba249128a194439db6115feb99e8dc07f09` |
| `evals/tests/t054_cli_support.py` | **imutável** (idêntico ao G3) | `18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267` |
| `evals/tests/test_t054_cli_calibracao.py` | **imutável** (idêntico ao G3) | `f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.md` | **imutável** (idêntico ao G3) | `3017f0612be48b62302b55d0ac81b963f71dcfa3a3050e2fcd8afe04209d9ffd` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/pytest-cli-pos-g3.txt` | prova nova | `b572854967f4928b9aad1dce945682981c9a7f9825331f50ebf8c4d0db7447ac` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/pytest-cli-pos-g3.xml` | prova nova | `b0925095b4669a04780cf82779fc5b7970ed5acb01632fc88e853cb90600a958` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/pytest-cli-pos-g3.exit` | prova nova | `4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865` |

---

## 3. Comando, ambiente e resultado literal da prova única

### Comando executado (uma única vez, sem `-x`, sem repetição)

```bash
EV_DIR="governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054"
export UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv"
export PYTHONPATH="$PWD:$PWD/packages/contracts/src:$PWD/packages/generation/src:$PWD/packages/ingestion/src:$PWD/packages/lineage/src:$PWD/packages/llm/src:$PWD/packages/observability/src:$PWD/packages/retrieval/src:$PWD/apps/api/src:$PWD/apps/worker/src:$PWD/tools/governanca/src"
"$UV_PROJECT_ENVIRONMENT/bin/python" -m pytest -q --junitxml="$EV_DIR/pytest-cli-pos-g3.xml" evals/tests/test_t054_cli_calibracao.py > "$EV_DIR/pytest-cli-pos-g3.txt" 2>&1
EC=$?
printf '%s\n' "$EC" > "$EV_DIR/pytest-cli-pos-g3.exit"
```

### Ambiente observado

- **Worktree:** `/home/caique-brito/orca/workspaces/Training System/T-054-implementar` (sem `.env`, sem `.venv` local, sem dependências instaladas).
- **Interpretador reutilizado:** `/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python` (symlink para CPython 3.13), com `PYTHONPATH` priorizando a worktree e os `src` locais dos pacotes.
- **Serviços locais presentes antes da execução:**
  - `training-system-infra-app-postgres-1` (`postgres:17.11-alpine`, `Up 2 hours (healthy)`, `127.0.0.1:5432`)
  - `training-system-infra-qdrant-1` (`qdrant/qdrant:v1.20.2`, `Up 2 hours (healthy)`, `127.0.0.1:6333`)
  - Imagem local presente no Docker: `qdrant/qdrant:v1.20.2` (nenhum pull realizado).
- **Rede externa / APIs pagas:** zero chamadas externas (`network_violations == []` nos 45 casos); zero inferência real; nenhum `.env` real lido ou copiado.

### Contagem e exit code literais

- **Exit code (`pytest-cli-pos-g3.exit`):** `1`
- **Resumo literal (`pytest-cli-pos-g3.txt`):** `14 failed, 31 passed, 1 warning in 59.66s`
- **JUnit (`pytest-cli-pos-g3.xml`):** `tests="45" failures="14" errors="0" skipped="0" time="59.660"`

### Resumo por grupo CLI-01–08

| Grupo | Passaram | Falharam | Total | Status literal |
| --- | ---: | ---: | ---: | --- |
| CLI-01 (despacho real) | 0 | 1 | 1 | `Falhou` |
| CLI-02 (`--reconcile-only`) | 1 | 0 | 1 | `Passou` |
| CLI-03 (guarda pré-bootstrap / env) | 4 | 0 | 4 | `Passou` |
| CLI-04 (parâmetros financeiros via CLI) | 12 | 1 | 13 | `Falhou` |
| CLI-05 (fluxo positivo completo / 1-a-1 / `taskType` / 79) | 0 | 1 | 1 | `Falhou` |
| CLI-06 (teto, limites, prazo e retenção) | 1 | 11 | 12 | `Falhou` |
| CLI-07 (corrida única e concorrência) | 2 | 0 | 2 | `Passou` |
| CLI-08 (restrições, cleanup e sanitização) | 11 | 0 | 11 | `Passou` |
| **Total** | **31** | **14** | **45** | **`Falhou`** |

---

## 4. Matriz `EVAL-FIN-001`–`EVAL-FIN-009` → Status exato → Provas

| Requisito | Status exato (prova CLI pós-G3) | Casos CLI associados (Passaram / Total) | Provas |
| --- | --- | --- | --- |
| `EVAL-FIN-001` | **`Falhou`** | CLI-01 (0/1), CLI-03 (4/4), CLI-05 (0/1) — **4/6** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-002` | **`Falhou`** | CLI-04 (12/13), CLI-05 (0/1), CLI-06 (1/12) — **13/26** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-003` | **`Falhou`** | CLI-04 (12/13) — **12/13** (`fixture_real_httpx` falhou no sandbox Postgres) | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-004` | **`Falhou`** | CLI-05 (0/1), CLI-06 (1/12) — **1/13** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-005` | **`Falhou`** | CLI-06 retenção (0/6) — **0/6** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-006` | **`Falhou`** | CLI-05 (0/1) — **0/1** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-007` | **`Passou`** | CLI-02 (1/1), CLI-07 (2/2) — **3/3** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-008` | **`Falhou`** | CLI-01 (0/1), CLI-03 (4/4), CLI-04 (12/13), CLI-05 (0/1), CLI-06 (1/12), CLI-08 (11/11) — **28/42** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |
| `EVAL-FIN-009` | **`Falhou`** | CLI-01 (0/1), CLI-02 (1/1), CLI-05 (0/1), CLI-08 (11/11) — **12/14** | `pytest-cli-pos-g3.txt`, `pytest-cli-pos-g3.xml`, `pytest-cli-pos-g3.exit` |

> **Observação:** Os resultados históricos offline de `T-053` não foram reescritos nem apagados; a tabela acima registra estritamente a prova CLI pós-G3 desta unidade `T-054`.

---

## 5. Diagnóstico objetivo das 14 falhas e lacunas abertas

### 5.1 Causa raiz comum das 14 falhas (`calibration_execution_blocked`)

Todas as 14 falhas ocorreram exatamente nos 14 casos que precisam atravessar o sandbox descartável real (`_disposable_evaluation_sandbox` em `evals/runner_ressalvas.py:1796-1880`) para alcançar a primeira tentativa de transporte externo ou concluir o fluxo de calibração:

1. `test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess`
2. `test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport`
3. `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace`
4. `test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send`
5. `test_cli_06_operation_call_limit_blocks_next_send[gemini_ingestion_judge-gemini_ingestion_judge]`
6. `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_document-gemini_embedding_document]`
7. `test_cli_06_operation_call_limit_blocks_next_send[gemini_embedding_query-gemini_embedding_query]`
8. `test_cli_06_operation_call_limit_blocks_next_send[deepseek_ragas_judge-deepseek]`
9. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_timeout-provider_timeout]`
10. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_429-provider_http_429]`
11. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[gemini_http_503-provider_http_503]`
12. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_timeout-provider_timeout]`
13. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_429-provider_http_429]`
14. `test_cli_06_retention_under_uncertainty_without_retry_or_fallback[deepseek_http_503-provider_http_503]`

**Evidência observada no traçado e no código (sem rerodar testes):**
- O diff do lançador **funcionou** para o despacho CLI: o processo pai iniciou o filho isolado (`--_in-isolated-child`), não devolveu mais `paid_run_not_authorized_under_t053`, ativou a `GuardSession` em `run_guarded_calibration(..., reconcile_only=False)`, importou `evals.runner_ressalvas` (`runner_imported: true` em `process_trace.jsonl`), e entrou em `execute_isolated_evaluation_or_calibration` → `_disposable_evaluation_sandbox`.
- Dentro de `_disposable_evaluation_sandbox` (`evals/runner_ressalvas.py:1824-1825`):
  - `_start_disposable_qdrant_container()` subiu o container Qdrant descartável local.
  - Em seguida, `admin = create_lineage_engine()` é chamado **sem argumento `env_file`** (default `".env"`).
  - `training_lineage.config.database_url(env_file=".env")` (`packages/lineage/src/training_lineage/config.py:10-33`) busca `APP_POSTGRES_DB`, `APP_POSTGRES_USER` e `APP_POSTGRES_PASSWORD` no `.env` da raiz da worktree ou em `os.environ`.
  - Como esta worktree isolada **não possui `.env`** (corretamente: `.env` não foi copiado nem lido) e `APP_POSTGRES_*` não estão definidos no ambiente do processo nem em `isolated.env`, `create_lineage_engine()` levanta `ValueError("Defina APP_POSTGRES_DB no ambiente ou no .env")` antes de qualquer envio externo.
  - O `finally` do `_disposable_evaluation_sandbox` desmontou corretamente o container Qdrant descartável recém-criado; `run_guarded_calibration` capturou a exceção em `except Exception:` (`evals/lancador_teto_calibracao_deepseek.py:1690-1704`) e devolveu `status: "Bloqueado"`, `reason_code: "calibration_execution_blocked"`, `charged_usd: "0"`, `actual_usd: "0"`, `retained_usd: "0"`.

**Efeito arquitetural constatado (não contornado neste patch):**
1. Acoplamento no runner legado (`evals/runner_ressalvas.py:1825`): `_disposable_evaluation_sandbox(env_file=...)` recebe `env_file`, mas chama `create_lineage_engine()` com o default `".env"`, ignorando `env_file` (assim a conexão administrativa Postgres depende de `.env` no `cwd` ou de variáveis `APP_POSTGRES_*` herdadas do ambiente).
2. No ambiente da worktree isolada sem `.env` e sem `APP_POSTGRES_*` exportadas, nenhum caso que abre `_disposable_evaluation_sandbox` real alcança a fase de ingestão/embeddings/RAGAS.

### 5.2 Lacuna de `task_type` nos embeddings (hipótese 22 documento / 6 consulta)

- Permanece **`Bloqueado` / não comprovada**:
  1. Em `packages/llm/src/training_llm/__init__.py:200-226`, `EmbedContentConfig` não define `task_type` (`wire_task_type=None`); prefixo textual ou ordem de chamada não substitui identidade efetiva `task_type` para consolidação do pacote numérico `22 documento / 6 consulta`.
  2. Além disso, nesta prova pós-G3, `CLI-05` falhou antes do transporte externo pela ausência de `APP_POSTGRES_*` na worktree sem `.env`, portanto não houve sequer emissão de embeddings no traçado de transporte.

---

## 6. Cleanup observado

Comparação direta do estado local do Docker e do PostgreSQL antes e depois da execução única:

- **Containers Docker (`docker ps -a`):** lista idêntica antes e depois. Os 14 containers Qdrant descartáveis iniciados durante a execução dos 14 casos foram todos encerrados e removidos pelo `finally` do `_disposable_evaluation_sandbox`.
  - Recursos compartilhados preservados intactos: `training-system-infra-app-postgres-1` (`Up 2 hours (healthy)`), `training-system-infra-qdrant-1` (`Up 2 hours (healthy)`), além dos demais containers parados pré-existentes.
- **Bancos de dados no PostgreSQL (`pg_database`):** lista idêntica antes e depois (`postgres`, `training_system` e os 3 bancos pré-existentes `test_indexing_8c81ba9f8cf14f0c8c3501e24249f405`, `test_ingestion_1bd185ecf5a14edba4eb1f306bc0096d`, `test_ingestion_a833c0489ffd4a799cb3323644f074db`). Nenhum banco `eval_ressalvas_*` órfão foi criado ou deixado.
- **Worktree:** nenhum `.venv` ou `.env` criado na worktree; casos G3, snapshot e evidências históricas intactos.

---

## 7. Gates e decisões ainda pendentes

- **Decisão técnica / de ambiente pelo coordenador e humano:** como desbloquear a conexão Postgres local descartável na prova CLI offline sem copiar `.env` real com credenciais de API (ex.: credenciais locais `APP_POSTGRES_*` exclusivamente de loopback no ambiente de teste ou revisão explícita do acoplamento `create_lineage_engine()` em `runner_ressalvas.py`, sujeito à governança e autorização).
- **Revisão independente OpenAI** (papel revisor da T-054): **Pendente / Não executado** (a despachar pelo coordenador).
- **Validador de governança (`uv run validar-governanca`):** **Não executado** por este worker (fica com o coordenador após integração).
- **Gate G4 da T-054:** **Pendente** (não aprovado; prova pós-G3 falhou em 14/45 casos).
- **Pacote numérico operacional (79 envios / 84 min), divisão 22/6 (`task_type`), tarifas/tetos vinculantes, cotas Gemini, corrida paga T-048, baseline, diff e promoção:** **Pendentes / Bloqueados / Não executados**.
- **Commit, push, merge e deploy:** **Não executados** (exclusivos do humano).
