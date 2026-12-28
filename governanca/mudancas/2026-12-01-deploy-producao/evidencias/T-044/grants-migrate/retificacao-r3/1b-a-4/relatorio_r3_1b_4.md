# T-044 — Prova corretiva ACL R3 (casos 1B–4)

## Identidade e escopo

- **Tarefa / Dispatch Orca:** `task_563432f357a6` / `ctx_7b3b7cfdb359`
- **Papel / Provedor / Modelo:** `avaliacao-observabilidade` / Google / Gemini 4 Neon (Medium) via Antigravity CLI
- **Worktree:** `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate`
- **Data:** 2026-12-14 (UTC−03:00)
- **Política de edição:** Nenhuma edição no repositório, produto, casos congelados, script/evidência histórica ou ACL do candidato. Todos os artefatos desta execução foram gravados exclusivamente no diretório scratch `/home/caique-brito/.gemini/antigravity-cli/brain/c1d32b1f-2447-4016-8a79-36fa2f4d3515/scratch/`.
- **Ambiente e isolamento:** Sem operação real, sem dados/credenciais reais, sem acesso a banco compartilhado ou serviço externo. Contêiner descartável próprio `postgres:17.11-alpine` com `--pull=never`, loopback `127.0.0.1:0:5432` e `--tmpfs /var/lib/postgresql/data:rw,size=256m`. Executado exclusivamente com `"/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python"` e `PYTHONPATH` apontando para as fontes da worktree (`packages/lineage/src:packages/contracts/src`), sem `uv` ou `python` via `PATH`.

## Integridade antes e depois (5/5 OK)

Verificado com `sha256sum --strict -c governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/grants-migrate/retificacao-r3/hashes_r3.sha256` antes (`before_check.log`) e depois (`after_check.log`):

- `infra/migrate/migrar.py`: `903bd7de907282c8fedd9e20889a8aa7ff0da59d3a9c198b6cc4ccb2b19b0c09` — **OK** (antes e depois)
- `infra/postgres/grants.sql`: `f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd` — **OK** (antes e depois)
- `infra/tests/test_dep_lgpd_grants_migrate_t044.py`: `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` — **OK** (antes e depois)
- `infra/tests/test_dep_lgpd_restore_t044.py`: `339f3083818ac1d87cb78f1a62d17e5ca08b44faf9588bf47fd8242965909262` — **OK** (antes e depois)
- `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-infra.md`: `becc7fce8b804e50a6f44c3efa765a37b193620b67a3d24bf3276c64247e2e10` — **OK** (antes e depois)
- `git status --short`: idêntico antes e depois (zero alterações no repositório).

## Alteração mínima na cópia do script no scratch (diff do oráculo)

- Script histórico preservado (intocado): `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/grants-migrate/retificacao-r3/focal_r3_grants_migrate.py` (`sha256: fe13e28450cfc8e5240fc2f64602b0d18220d8f5f82b0f4bc10b9d165c8880e4`)
- Cópia desta prova no scratch: `focal_r3_1b_4_grants_migrate.py` (`sha256: 7fe4d5204717440d70e2970db1471a3619aecfaa8fa6b57e0225f296f00b54c6`)
- Diff completo preservado em `oracle_r3_1b_4.diff` (`sha256: 812dacc83adcea5211a748f29f8e9ffde0cb0e05ef272f63b8a7a47020707d4a`):
  1. Redirecionado `SCRATCH_DIR` e `cleanup_r3_1b_4.json` para o scratch desta execução.
  2. Concedido `GRANT CONNECT ON DATABASE {} TO {}` exclusivamente ao papel sintético `bad_migrator_user` (`CREATEDB`) no banco descartável `db_main`, nos mesmos moldes do `app_user`, sem privilégios operacionais e sem torná-lo dono/autor de migração.
  3. Retirado apenas o Caso 1A (não repetido, pois já **Passou** na execução histórica R3).
  4. Todos os oráculos de 1B, 1C, 2A, 2B, 3 e 4 foram preservados integralmente.

## Comando executado

```sh
PYTHONPATH="/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/lineage/src:/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/contracts/src" \
  "/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python" \
  "/home/caique-brito/.gemini/antigravity-cli/brain/c1d32b1f-2447-4016-8a79-36fa2f4d3515/scratch/focal_r3_1b_4_grants_migrate.py" \
  > "/home/caique-brito/.gemini/antigravity-cli/brain/c1d32b1f-2447-4016-8a79-36fa2f4d3515/scratch/focal_r3_1b_4.raw.log" 2>&1
```

- **Exit code:** `1` (`focal_r3_1b_4.exit`). Sem retry após falha, conforme regra.

## Status exatos das verificações

| Verificação | Status | Observação / Evidência |
| --- | --- | --- |
| Pré-voo offline (Python provisionado, `psycopg 3.3.9`, `libpq 180007`, `SQLAlchemy 2.0.58`, origem `training_lineage` na worktree, `_apply_grants_and_verify` com 3 parâmetros, imagem `postgres:17.11-alpine` cacheada) | **Passou** | `before_check.log`, `focal_r3_1b_4.raw.log` |
| Execução histórica R3 — Caso 1A (superuser) e falha anterior de handshake no Caso 1B | **Preservada** | Não repetida; evidência original intocada em `retificacao-r3/relatorio_r3.md` e `focal_r3.raw.log` |
| Caso 1B — Recusa de papel sintético com `CREATEDB` antes de Alembic/escritas (`db_main` zerado) | **Passou** | `exit: 1`, `RuntimeError: Atributos do papel de migração 'badmig_e341b5c3d09c' violam ADR-0020 §1`, 0 tabelas em `public` (`focal_r3_1b_4.raw.log`) |
| Caso 1C — Execução legítima com migrador (mesma conexão física + objeto de `app_user` em `db_other` sem falso positivo) | **Passou** | `exit: 0`, `migrate OK: alembic=0009, grants verificados para papel de execução` (`focal_r3_1b_4.raw.log`) |
| Caso 2A — Rejeição por `CREATE` direto em `extra_schema_r3` + rollback de ACL | **Passou** | `exit: 1`, `Papel de execução possui CREATE efetivo em esquema(s) do banco: ['extra_schema_r3']`, sentinela `alembic_version` preservada (`focal_r3_1b_4.raw.log`) |
| Caso 2B — Rejeição por `CREATE` via `PUBLIC` em `extra_schema_r3` + rollback de ACL | **Passou** | `exit: 1`, `Papel de execução possui CREATE efetivo em esquema(s) do banco: ['extra_schema_r3']`, sentinela `alembic_version` preservada (`focal_r3_1b_4.raw.log`) |
| Caso 3 — Rejeição por ownership de large object via `pg_shdepend` + rollback de ACL | **Falhou** | Processo encerrado com `AssertionError` na linha 405 do script (`assert "pg_largeobject_metadata" in res_lo.stderr`). O candidato `migrar.py` **rejeitou** o large object via `pg_shdepend` (`exit: 1`, `stderr: migrate FALHOU: RuntimeError: Papel de execução 'app_e341b5c3d09c' possui objeto(s) no banco 'db_main_e341b5c3d09c': [('pg_largeobject', 17180, 0)]`), pois no PostgreSQL 17 o `pg_shdepend.classid` de large objects referencia `pg_catalog.pg_largeobject` (e não `pg_largeobject_metadata`). Por causa da `AssertionError` no oráculo preservado, a verificação de rollback de ACL do Caso 3 ficou **Não executado**. |
| Caso 4 — Revalidação da configuração legítima após remoção dos desvios | **Não executado** | Processo interrompido no Caso 3; sem retry conforme regra. |
| Cleanup do contêiner descartável (`t044-r3-focal-e341b5c3d09c`) | **Passou** | `cleanup_r3_1b_4.json` (`removed: true`, `rm_returncode: 0`, `remaining_containers: ""`) e `after_check.log` |

## Artefatos gerados no scratch

Todos em `/home/caique-brito/.gemini/antigravity-cli/brain/c1d32b1f-2447-4016-8a79-36fa2f4d3515/scratch/`:

- `before_check.log` e `after_check.log` (manifesto R3 5/5, hashes de `migrar.py` e `grants.sql`, `git status`, imagem/contêineres Docker)
- `focal_r3_1b_4_grants_migrate.py` (cópia do script sem 1A e com `GRANT CONNECT` no `bad_migrator_user`)
- `oracle_r3_1b_4.diff` e `oracles_r3_1b_4.sha256`
- `focal_r3_1b_4.raw.log` e `focal_r3_1b_4.exit`
- `cleanup_r3_1b_4.json`
- `relatorio_r3_1b_4.md` (este relatório)

## Limites e próximo passo

- Não houve retry após a falha no oráculo do Caso 3 (`pg_largeobject` vs `pg_largeobject_metadata`), nem alteração do candidato `migrar.py` ou do repositório.
- O candidato `migrar.py` (`903bd7de...`) segue pendente de eventual prova complementar autorizada apenas para Caso 3 (rollback de ACL com oráculo ajustado para `pg_largeobject`) e Caso 4, além da revisão independente OpenAI do código e das provas.
- Esta entrega **não** alega `DEP-LGPD-001` integral nem gate `G4`.
