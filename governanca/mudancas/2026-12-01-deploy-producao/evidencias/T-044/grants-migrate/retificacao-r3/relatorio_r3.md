# T-044 — Relatório da correção defensiva ACL R3 (`infra/migrate/migrar.py`)

## Escopo e integridade

- Único arquivo do repositório editado nesta rodada: `infra/migrate/migrar.py` (R2 `36c17f8c025eb883f9c809d30f3126d8bc5511bfed8ef3abb140ea7b0d33ef07` → R3 `903bd7de907282c8fedd9e20889a8aa7ff0da59d3a9c198b6cc4ccb2b19b0c09`).
- `infra/postgres/grants.sql` preservado sem alteração (`f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd`), pois nenhum dos três achados R2 exigiu alteração em grants.
- Casos congelados e manifestos preservados (`infra-g3.sha256`: 3/3 OK). Assinatura pública `_apply_grants_and_verify(conn, app_user, expected_head)` preservada (3 parâmetros). Sem dependências novas, sem integração, sem commit/push/deploy.

## Mudanças implementadas em `infra/migrate/migrar.py`

1. **Validação pré-migração na mesma conexão física (sem duplicação)**: extraída `_verify_roles_and_database_identity(cur, app_user)` e `_verify_pre_migration_identity(conn, app_user)`. Em `main()`, abre-se uma única `psycopg.Connection`, valida-se identidade autenticada, atributos/memberships dos papéis e ownership do banco/`public` **antes** de criar o `Engine` (`StaticPool` com `creator=lambda: conn`) e chamar `migrate(engine, "head")`. Em seguida, `_apply_grants_and_verify(conn, app_user, expected_head)` revalida a mesma política no início da transação antes de executar `grants.sql`.
2. **`CREATE` efetivo em todos os esquemas do banco**: além das guardas de `public`, `_apply_grants_and_verify` consulta `pg_catalog.pg_namespace` com `pg_catalog.has_schema_privilege(app_user, n.oid, 'CREATE')` e `'CREATE WITH GRANT OPTION'`, recusando `CREATE` efetivo (direto ou via `PUBLIC`) em qualquer esquema do banco atual.
3. **Negativa de ownership via `pg_catalog.pg_shdepend`**: substituídas as 4 contagens parciais por consulta em `pg_catalog.pg_shdepend` filtrada por `sd.dbid = current_db_oid`, `sd.refclassid = 'pg_catalog.pg_authid'::regclass`, `sd.refobjid = app_role_oid` e `sd.deptype = 'o'`, cobrindo todas as classes de objetos no banco atual (inclusive large objects em `pg_largeobject_metadata`) sem varrer outros bancos.

## Status exatos das verificações

| Verificação | Status | Observação / Evidência |
| --- | --- | --- |
| Pré-voo offline (Python provisionado, `psycopg 3.3.9`, `libpq 180007`, `SQLAlchemy 2.0.58`, origem `training_lineage` no worktree, assinatura 3 args, imagem `postgres:17.11-alpine` cacheada) | **Passou** | `focal_r3.raw.log` |
| Caso 1A da focal — recusa de superuser antes de Alembic/escritas (`db_main` zerado) | **Passou** | `exit 1`, `Atributos do papel de migração`, 0 tabelas, 0 funções, 0 `pg_default_acl` (`focal_r3.raw.log`) |
| Prova focal única R3 (`focal_r3_grants_migrate.py`) — falha no Caso 1B | **Falhou** | Exit `1` (`focal_r3.exit`), sem retry conforme regra. Causa: no preparo da fixture do Caso 1B, `bad_migrator` (`CREATEDB`) não recebeu `GRANT CONNECT ON DATABASE db_main`, sendo rejeitado pelo próprio Postgres no handshake (`FATAL: permission denied for database ... User does not have CONNECT privilege`) antes de `migrar.py` validar atributos. |
| Casos 1C (migração legítima + isolamento de `db_other`), 2A/2B (`CREATE` em outro esquema + rollback ACL), 3 (`large object` em `pg_shdepend` + rollback ACL) e 4 (revalidação legítima) | **Não executado** | Processo encerrado no Caso 1B; sem retry conforme regra. |
| Cleanup do contêiner descartável PG 17.11 (`t044-r3-focal-4fc56ef21e4e`) | **Passou** | `cleanup_r3.json` (`removed: true`, `remaining_containers: ""`) |
| Validador local de governança (Python provisionado, sem `uv run`) | **Passou** | `validador_r3.txt` (`governança OK: 10 mudança(s), 47 tarefa(s), 65 requisito(s) na spec viva`, exit `0`) |
| Revisão independente OpenAI antes de integração | **Não executado** | Pendente de nova contraprova focal dos casos 1B–4 (corrigindo `GRANT CONNECT` na fixture do Caso 1B) e despacho ao revisor OpenAI. |

## Artefatos preservados

- Script focal: `/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch/focal_r3_grants_migrate.py`
- Log bruto e exit: `/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch/focal_r3.raw.log`, `focal_r3.exit`
- Cleanup: `/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch/cleanup_r3.json`
- Diff e hashes: `/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch/migrar_r3.diff`, `hashes_r3.sha256`, `infra_g3_check.txt`
- Validador: `/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch/validador_r3.txt`, `validador_r3.exit`

Não se afirma `DEP-LGPD-001` integral nem gate `G4`.
