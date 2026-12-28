# T-054 — Matriz de Correção (r6) contra Parecer OpenAI r5 (B02 e B05–B10)

- **Origem:** cada parágrafo `Falhou` de `revisao-openai-suporte-r5.md` (`ctx_ef1f8db7b2e0`), preservando integralmente B01, B03 e B04 (`Passou` por inspeção em r5).
- **Escopo da execução autorizada:** exclusivamente a suíte versionada de repros offline isolados `evals/tests/test_t054_suporte_repros_r6.py` (sem focal congelada, sem CLI-01–08, sem containers/PostgreSQL/Qdrant reais, sem API paga, sem build/lint/formatador/validador).
- **Capturas literais dos repros:**
  - Execução final: `repro-suporte-r6.cmd`, `repro-suporte-r6.txt`, `repro-suporte-r6.exit` (**7 passed, exit 0**).
  - Histórico preservado de falhas próprias de construção (nunca apagadas):
    - `repro-suporte-r6-tentativa1.{cmd,txt,exit}` (`exit 2`: `NameError: name 're' is not defined` em `test_t054_cli_calibracao_r6.py:270`, corrigido com `import re`).
    - `repro-suporte-r6-tentativa2.{cmd,txt,exit}` (`exit 1`, 5 passed / 2 failed: shebang com espaço no dublê `docker` em B02 e nome `migrate_lineage_schema` em vez de `migrate` em B08).
    - `repro-suporte-r6-tentativa3.{cmd,txt,exit}` (`exit 1`, 6 passed / 1 failed: `_capture_during_inventory_safe` buscado em `__closure__` em vez de atributo de módulo `sitecustomize._capture_during_inventory_safe` em B08).
- **Status honestos preservados:** Focal r6: **Não executado** · Infraestrutura real / teardown integrado: **Bloqueado** · Identidade efetiva 22 documento / 6 consulta (A2): **Bloqueado** · G3 r6 / G4: **Pendente**.

| Bloqueante (`Falhou` r5) | Parágrafo `Falhou` em `revisao-openai-suporte-r5.md` | Linhas alteradas (`arquivo:linhas`) | Função de teste repro (`evals/tests/test_t054_suporte_repros_r6.py`) | Status repro observado | Status runtime/infra |
| --- | --- | --- | --- | --- | --- |
| **B02** (A1) | r5:33 — Par daemon ID+versão ausente/opcional antes de sentinelas, rollbacks, `remove_owned_container`, fallback PG destrutivo e `docker rm` do runner real; CLI-04 real sem checagem no filho; autocheck PG sem dublê de verificação. | `evals/tests/t054_postgres_support_r6.py:468-523,647-767,803-1035,1187-1297,1534-1799`; `evals/tests/t054_cli_support_r6.py:3108-3175,3375-3385,3484-3495,4270-4300,4590-4605`; `evals/tests/test_t054_cli_calibracao_r6.py:1151-1275,1475-1520,1913-1955` | `test_repro_b02_daemon_id_and_version_pair_required_everywhere` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Daemon/conexões reais: **Não executado** |
| **B05** (A3) | r5:49 — `_record_wire` convertia método desconhecido (ex.: `OPTIONS`) em `"POST"` sintético, passando pelo oráculo. | `evals/tests/t054_cli_support_r6.py:845-854,3924-3936` | `test_repro_b05_unknown_method_options_never_coerced_to_post` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Causalidade runtime: **Não executado** |
| **B06** (A4) | r5:55 — Falha de bootstrap antes de `yield` descartava rollback do admin sem exportar; bundle descartava `sentinel_db_creation_uncertain` e `sentinel_db_cleanup`. | `evals/tests/t054_postgres_support_r6.py:803-1035,1337-1445,1715-1735`; `evals/tests/t054_cli_support_r6.py:364-380,1470-1515` | `test_repro_b06_bootstrap_failure_exports_rollback_and_preserves_sentinel_schema` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Teardown integrado: **Bloqueado** |
| **B07** (A4) | r5:61 — Fallback ignorava `process_trace` e contador `exit`; `judge_config.from_mapping` provava bootstrap; `{}` aceito no JSONL; listagem Docker sem 4 colunas ignorada; checagem PG pós-DROP tolerava saída não vazia. | `evals/tests/t054_postgres_support_r6.py:1448-1497`; `evals/tests/t054_cli_support_r6.py:593-616,4230-4300,4500-4520,4705-4775` | `test_repro_b07_timeout_cleanup_completeness_and_safe_own_id_attempts` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Timeout/daemon real: **Não executado** |
| **B08** (A5) | r5:67 — 0/25 chamadas a `evidence_export_scope` ligadas a `scenario_requirements`; `has_resource_inventory` aceitava metadados sozinhos; captura `during` só persistia Docker/daemon após PG. | `evals/tests/t054_cli_support_r6.py:381-391,2060-2175,3176-3298`; `evals/tests/test_t054_cli_calibracao_r6.py:306-415` (perfis) + todas as 25/25 chamadas a `evidence_export_scope` | `test_repro_b08_all_25_scopes_real_inventory_phases_and_incremental_during` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Exportação focal: **Não executado** |
| **B09** (A5) | r5:71–73 — Contexto externo ativo em `_run_docker` descoberto; regex permissiva em `case_name`, prefixo daemon, tags admin e OpenRouter temporário; dupla projeção admin colidia digests de nomes distintos. | `evals/tests/t054_postgres_support_r6.py:275-379,382-465,1038-1184`; `evals/tests/t054_cli_support_r6.py:360-465,895-995,1839-1854,2640-2735,3955-3975`; `evals/tests/test_t054_cli_calibracao_r6.py:3540-3565,3840-3960` | `test_repro_b09_external_context_canonical_dir_idempotent_admin_and_openrouter` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Execução focal: **Não executado** |
| **B10** (A5) | r5:77–81 — Exit do pai mascarava ausência do filho e contador inválido no bundle; igualdade JSON total CLI falhava por `run_id`/`manifest_path`; sonda direta usava `deepseek-v3.2`/`cfg.model` sem identidade de objeto nem canal por estágio. | `evals/tests/t054_cli_support_r6.py:1940-2000,2210-2230`; `evals/tests/test_t054_cli_calibracao_r6.py:206-304,2840-2860,3675-3960` | `test_repro_b10_exits_stable_comparison_and_same_object_boundary_identity` | **Passou** (`repro-suporte-r6.txt`, exit `0`) | Execução focal: **Não executado** |

## Comando exato executado (repro offline isolado)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync --offline pytest -vv --tb=short evals/tests/test_t054_suporte_repros_r6.py
```

- **Exit code:** `0` (`repro-suporte-r6.exit`) · **Resultado:** `7 passed, 1 warning in 10.02s` (`repro-suporte-r6.txt`).

## Coleta segura (`--collect-only`)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r6.py
```

- **Exit code:** `0` · **Warnings:** `0` · **Seletores:** `49 tests collected in 0.05s` (49/49 idênticos em ordem a r5).
