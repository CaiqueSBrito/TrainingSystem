# T-044 — Prova corretiva única dos casos 3 e 4 ACL R3 (mesmo candidato)

## Identidade e escopo

- **Tarefa / Dispatch Orca:** `task_ec1369202c20` / `ctx_a66ed0419d9c`
- **Papel / Provedor / Modelo:** `avaliacao-observabilidade` / Google / Gemini 4 Neon (Medium) via Antigravity CLI
- **Worktree:** `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate`
- **Data:** 2026-12-14 (UTC−03:00)
- **Política de edição:** Nenhum arquivo de repositório, produto, caso histórico ou evidência anterior foi editado. Todos os artefatos desta execução foram gravados exclusivamente no scratch `/home/caique-brito/.gemini/antigravity-cli/brain/adc64462-09d6-49fa-9d3f-8902866cd32e/scratch/`. A falha histórica original (`exit 1` em `retificacao-r3/1b-a-4/focal_r3_1b_4.raw.log` e `relatorio_r3_1b_4.md`) permanece imutável.
- **Escopo estrito:** Executados somente os casos 3 e 4 (uma única execução, sem retry), com setup legítimo de base (`roles`, `db_main` e `training_lineage.migration.migrate(engine, "head")` como `migrator_user`), sem repetir 1A, 1B, 1C, 2A, 2B nem provas de R1/R2.
- **Ambiente e isolamento:** Contêiner descartável próprio `postgres:17.11-alpine` (`--pull=never`, loopback `127.0.0.1:0:5432`, `--tmpfs /var/lib/postgresql/data:rw,size=256m`), sem dados/credenciais reais, sem rede externa e sem acesso a banco compartilhado. Executado exclusivamente com `"/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python"` e `PYTHONPATH` apontando para as fontes da worktree (`packages/lineage/src:packages/contracts/src`), sem `uv run`, sem `python` via `PATH` e sem instalação de dependências.

## Integridade antes e depois (5/5 OK)

Verificado com `sha256sum --strict -c governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/grants-migrate/retificacao-r3/hashes_r3.sha256` antes (`before_check.log`) e depois (`after_check.log`):

- `infra/migrate/migrar.py`: `903bd7de907282c8fedd9e20889a8aa7ff0da59d3a9c198b6cc4ccb2b19b0c09` — **OK** (antes e depois)
- `infra/postgres/grants.sql`: `f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd` — **OK** (antes e depois)
- `infra/tests/test_dep_lgpd_grants_migrate_t044.py`: `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` — **OK** (antes e depois)
- `infra/tests/test_dep_lgpd_restore_t044.py`: `339f3083818ac1d87cb78f1a62d17e5ca08b44faf9588bf47fd8242965909262` — **OK** (antes e depois)
- `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-infra.md`: `becc7fce8b804e50a6f44c3efa765a37b193620b67a3d24bf3276c64247e2e10` — **OK** (antes e depois)
- `git status --short`: idêntico antes e depois (zero alterações no repositório).

## Diff do oráculo no scratch

- Script histórico preservado (intocado): `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/grants-migrate/retificacao-r3/1b-a-4/focal_r3_1b_4_grants_migrate.py` (`sha256: 7fe4d5204717440d70e2970db1471a3619aecfaa8fa6b57e0225f296f00b54c6`)
- Cópia transitória desta prova no scratch: `focal_r3_3_4_grants_migrate.py` (`sha256: 0476ca43d72d2dc4337bf6a487df936bd0312f59b6c1b762561cf5f8411746cb`)
- Diff completo preservado em `oracle_r3_3_4.diff` (`sha256: 2b059f875e48d4d276d07e4724537679b2bd5ff3ad6b86240b711bedf76db2ca`):
  1. Removidos os roteiros e asserções dos casos 1B, 1C, 2A e 2B (bem como `bad_migrator_user`, `db_other` e `extra_schema_r3`), substituídos apenas pelo setup legítimo de base (`migrator_user`, `app_user`, `db_main`, `REVOKE ALL FROM PUBLIC`, `GRANT CONNECT TO app_user`, `training_lineage.migration.migrate(engine, "head")`).
  2. No Caso 3, substituída a asserção incorreta `assert "pg_largeobject_metadata" in res_lo.stderr` por consulta causal direta ao catálogo PG17 (`pg_catalog.pg_shdepend` filtrado por `dbid = current_db_oid`, `refclassid = 'pg_catalog.pg_authid'::regclass`, `refobjid = app_role_oid` e `deptype = 'o'`, além de conferência em `pg_catalog.pg_largeobject_metadata`), exigindo correspondência exata linha a linha entre a identidade observada no catálogo e o diagnóstico emitido por `migrar.py`.
  3. Preservada a sentinela de ACL (`public.alembic_version` `SELECT` para `app_user` = `False` e `pg_default_acl` do migrador = `0` antes e após rejeição; `True` e `1` após aceitação no Caso 4).

## Identidade causal observada (Caso 3) e ACL observada (Casos 3 e 4)

- **Objeto sintético criado por `admin_user`:** `lo_create(0)` → `oid = 17148`, `ALTER LARGE OBJECT 17148 OWNER TO app_7cecfa5a6f5f` (usado exclusivamente para verificar recusa defensiva, sem qualquer operação privilegiada posterior).
- **Conferência em `pg_catalog.pg_largeobject_metadata`:** `oid = 17148`, `lomowner = 16385` (`app_7cecfa5a6f5f`).
- **Dependência de owner efetivamente registrada em `pg_catalog.pg_shdepend` (PG17):**
  - `dbid = 16386` (`db_main_7cecfa5a6f5f`)
  - `classid = 2613` (`pg_class.relname = 'pg_largeobject'`)
  - `objid = 17148`, `objsubid = 0`
  - `refclassid = 1260` (`pg_catalog.pg_authid`)
  - `refobjid = 16385` (`app_7cecfa5a6f5f`)
  - `deptype = 'o'`
- **Diagnóstico emitido por `infra/migrate/migrar.py` (Caso 3):**
  - `exit: 1`
  - `stderr` (exato): `migrate FALHOU: RuntimeError: Papel de execução 'app_7cecfa5a6f5f' possui objeto(s) no banco 'db_main_7cecfa5a6f5f': [('pg_largeobject', 17148, 0)]`
- **ACL observada:**
  - Antes do Caso 3: `alembic_version_select_for_app_user = false`, `migrator_pg_default_acl_rows = 0`
  - Após rejeição do Caso 3 (rollback confirmado): `alembic_version_select_for_app_user = false`, `migrator_pg_default_acl_rows = 0`
  - Após `lo_unlink(17148)`: `remaining_shdepend_owner_rows = 0`, `remaining_lo_metadata_rows = 0`
  - Após aceitação do Caso 4 (`exit: 0`, `stdout: migrate OK: alembic=0009, grants verificados para papel de execução`, `stderr: ""`): `alembic_version_select_for_app_user = true`, `migrator_pg_default_acl_rows = 1`

## Comando executado

```sh
PYTHONPATH="/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/lineage/src:/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/contracts/src" \
  "/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python" \
  "/home/caique-brito/.gemini/antigravity-cli/brain/adc64462-09d6-49fa-9d3f-8902866cd32e/scratch/focal_r3_3_4_grants_migrate.py" \
  > "/home/caique-brito/.gemini/antigravity-cli/brain/adc64462-09d6-49fa-9d3f-8902866cd32e/scratch/focal_r3_3_4.raw.log" 2>&1
```

- **Exit code:** `0` (`focal_r3_3_4.exit`).

## Status exatos das verificações

| Verificação | Status | Observação / Evidência |
| --- | --- | --- |
| Pré-voo offline (Python absoluto provisionado, `psycopg 3.3.9`, `libpq 180007`, `SQLAlchemy 2.0.58`, `training_lineage` na worktree, `_apply_grants_and_verify` com 3 args, imagem `postgres:17.11-alpine` cacheada) | **Passou** | `before_check.log`, `focal_r3_3_4.raw.log` |
| Integridade R3 antes e depois (5/5 `hashes_r3.sha256`, `migrar.py` `903bd7de...`, `grants.sql` `f599655d...`, `git status` inalterado) | **Passou** | `before_check.log`, `after_check.log` |
| Caso 3 — Rejeição causal via `pg_shdepend` (`classid=2613` / `pg_largeobject`, `objid=17148`, `dbid=16386`, `refobjid=16385`, `deptype='o'`) + rollback de ACL | **Passou** | `exit: 1`, diagnóstico exato, sentinela `alembic_version` (`false`) e `pg_default_acl` (`0`) preservadas (`focal_r3_3_4.raw.log`) |
| Caso 4 — Aceitação da configuração legítima após `lo_unlink(17148)` | **Passou** | `exit: 0`, `migrate OK: alembic=0009, grants verificados para papel de execução`, sentinela `alembic_version` (`true`) e `pg_default_acl` (`1`) aplicadas (`focal_r3_3_4.raw.log`) |
| Cleanup do contêiner descartável (`t044-r3-c34-7cecfa5a6f5f`) | **Passou** | `cleanup_r3_3_4.json` (`removed: true`, `rm_returncode: 0`, `remaining_containers: ""`) e `after_check.log` |
| Falha histórica original de `1b-a-4` (`exit 1`) | **Preservada** | Imutável em `retificacao-r3/1b-a-4/` |
| Revisão independente OpenAI antes da integração | **Não executado** | Pendente de despacho pelo coordenador; nenhuma integração, commit, publicação ou aprovação humana individual realizada nesta tarefa |

## Artefatos no scratch

Todos em `/home/caique-brito/.gemini/antigravity-cli/brain/adc64462-09d6-49fa-9d3f-8902866cd32e/scratch/`:

- `before_check.log` e `after_check.log`
- `focal_r3_3_4_grants_migrate.py`
- `oracle_r3_3_4.diff` e `oracles_r3_3_4.sha256`
- `focal_r3_3_4.raw.log` e `focal_r3_3_4.exit`
- `cleanup_r3_3_4.json`
- `relatorio_r3_3_4.md` (este relatório)
