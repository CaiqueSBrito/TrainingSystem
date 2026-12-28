# T-044 — Retificação defensiva R2 de `grants.sql` e `migrar.py`

- **Task ID**: `task_c381582fd923` · **Dispatch ID**: `ctx_d901bb7c9b54`
- **Papel**: `avaliacao-observabilidade` (Google) · **Worktree**: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate`
- **Referência de entrada**: parecer OpenAI R1 (`revisao-openai-r1.md`, `ctx_9664d4479f4d`) e ADR-0020 §§1–4 e §6.4.

## Resumo de status (execução focal única pós-diff, sem retry)

| Etapa | Status | Exit | Evidência |
| --- | --- | --- | --- |
| Retificação `infra/postgres/grants.sql` e `infra/migrate/migrar.py` | Concluída no escopo exclusivo | — | Hashes abaixo |
| Parte A — Casos congelados `BD-11`, `BD-12`, `R2-13` no candidato R2 | **Passou** (3/3) | `0` | `pytest_bd11_bd12_r213_r2.raw.log`, `pytest_bd11_bd12_r213_r2.exit` |
| Parte B — Verificação defensiva de rollback ACL/default ACL e savepoint | **Falhou** (erro de preparo de pool no script na linha 134, após passo 1 autônomo passar; parada imediata sem retry) | `1` | `defensive_tx_savepoint_r2.raw.log`, `defensive_tx_savepoint_r2.exit`, `t044_r2_defensive_tx_check.py` |
| Parte C — Prova complementar preservada de LOGIN em R2 | **Não executado** (interrompido após falha na Parte B, sem retry) | — | — |
| Cleanup do contêiner PG 17.11 descartável | **Passou** | `rm=0`, `inspect=1` | `container_setup.log`, `container_and_cleanup.log` |
| Validador offline de governança | **Passou** (10 mudanças, 47 tarefas, 65 requisitos) | `0` | `validator_r2.raw.log`, `validator_r2.exit` |

## Alterações aplicadas (antes → depois)

### 1. `infra/postgres/grants.sql`
- **Antes (R1)**: tabelas e funções da Procrastinate sem qualificação `public.`, funções da Procrastinate sem assinatura de argumentos, e concessão ampla `GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {app_role}`.
- **Depois (R2)**:
  - Todas as tabelas qualificadas como `public.<tabela>` com `ON TABLE`.
  - Removido `GRANT ... ON ALL SEQUENCES IN SCHEMA public`; substituído pela lista explícita das 5 sequências decididas (`public.auth_attempt_id_seq`, `public.procrastinate_workers_id_seq`, `public.procrastinate_jobs_id_seq`, `public.procrastinate_periodic_defers_id_seq`, `public.procrastinate_events_id_seq`).
  - Todas as 10 funções da Procrastinate 3.12.0 qualificadas por esquema `public.` e com assinaturas exatas de argumentos, preservando `public.erase_document(text, uuid, text, text)`, `public.erase_owner(text, text)` e `REVOKE ALL ON TABLE public.erasure_receipt`.
  - Mantidos `ALTER DEFAULT PRIVILEGES FOR ROLE CURRENT_USER REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` e interpolação exclusiva via `psycopg.sql.Identifier`.

### 2. `infra/migrate/migrar.py`
- **Antes (R1)**: `grants.sql` e `ALTER DEFAULT PRIVILEGES` eram executados em um `with conn.transaction():` fechado **antes** da verificação; `alembic_version` não qualificado; ausência de verificação de atributos de papéis, memberships, ownership do banco/esquema/tipos, privilégios de banco (`CONNECT`/`CREATE`/grant options) e `session_replication_role`, `MAINTAIN`, grant options, ACL por coluna, inventário de sequências/outras `relkind` e assinaturas completas de todas as rotinas.
- **Depois (R2)** (assinatura de 3 argumentos `_apply_grants_and_verify(conn, app_user, expected_head)` preservada):
  1. **Transação única + savepoint**: aplicação de `grants.sql` (incluindo `ALTER DEFAULT PRIVILEGES`) e toda a verificação executam dentro de um único `with conn.transaction():` (que usa transação quando a conexão está ociosa e `SAVEPOINT` quando há transação externa aberta), revertendo atomicamente qualquer alteração em caso de rejeição.
  2. **Alembic e catálogo qualificados**: leitura em `public.alembic_version` e consultas de catálogo qualificadas por `pg_catalog.*`.
  3. **Identidade, atributos, memberships e ownership (ADR-0020 §1)**:
     - `current_user == session_user` e distinto de `app_user`;
     - migrador: `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`;
     - execução: `LOGIN`, `NOSUPERUSER`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `NOBYPASSRLS`, `NOINHERIT`, sem pertencer a nenhum outro papel (`pg_catalog.pg_auth_members`);
     - banco atual pertence ao migrador; esquema `public` pertence ao migrador ou `pg_database_owner` (e nunca a `app_user`); `app_user` não possui nenhum esquema, relação, rotina ou tipo no banco; todas as relações, rotinas e tipos em `public` pertencem ao migrador.
  4. **Privilégios efetivos de banco, esquema, parâmetro e default ACL**:
     - banco: `app_user` tem `CONNECT` e não tem `TEMP`, `CREATE` nem `WITH GRANT OPTION`; `PUBLIC` sem `CONNECT`/`TEMP`/`CREATE`;
     - esquema `public`: `app_user` tem `USAGE` e não tem `CREATE` nem `WITH GRANT OPTION`; `PUBLIC` sem `CREATE` nem `WITH GRANT OPTION`;
     - `session_replication_role`: `has_parameter_privilege` negativo para `SET` e `ALTER SYSTEM` em `app_user` e `PUBLIC`;
     - `pg_default_acl`: confirma presença da regra global de funções do migrador e ausência de concessões a `PUBLIC`/`app_user` ou `is_grantable` para não-dono.
  5. **Relações, tabelas, `MAINTAIN`, grant options, ACL por coluna e sequências**:
     - recusa qualquer relação `relkind IN ('v', 'm', 'f')` em `public`;
     - matriz de 34 tabelas (incluindo `erasure_receipt: frozenset()`) verificando os 8 privilégios do PG 17 (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE`, `TRIGGER`, `REFERENCES`, `MAINTAIN`), `WITH GRANT OPTION`, `aclexplode` (`grantee` e `is_grantable`) e ausência total de ACL por coluna (`pg_attribute.attacl` via `aclexplode`);
     - matriz explícita das 5 sequências (`EXPECTED_SEQUENCE_PRIVILEGES`) com dono, `USAGE`/`SELECT`/`UPDATE`, `WITH GRANT OPTION` e `aclexplode`.
  6. **Assinaturas exatas de todas as 39 rotinas em `public`**:
     - verificação independente de `search_path` (`prokind`, `arg_types`, `result_type`, `proretset`, `proargmodes`, `all_arg_types`) para as 10 Procrastinate autorizadas, 2 `erase_*` (`SECURITY DEFINER` + `search_path = pg_catalog, public, pg_temp`) e 27 rotinas negadas, além de `EXECUTE`, `EXECUTE WITH GRANT OPTION` e `aclexplode`.

## Limites da ADR-0020 registrados (sem extrapolar norma)

- `CONNECTION LIMIT` (`rolconnlimit`): citado operacionalmente na ADR-0020 §1 e configurado em `10-papeis.sh`, mas omitido nos papéis descartáveis dos casos congelados (`infra/tests/test_dep_lgpd_grants_migrate_t044.py`, onde `rolconnlimit = -1`) e fora do escopo do item §4.2.3. Não foi imposto em `_apply_grants_and_verify` para não inventar regra incompatível com os casos congelados.
- `rolinherit` do migrador: ADR-0020 §1 exige `NOINHERIT` apenas para `training_app` (`10-papeis.sh` deixa `INHERIT` no migrador; casos congelados criam `NOINHERIT`). Mantido sem restrição no migrador.
- Papel operacional de backup (`bkp_user` em `10-papeis.sh`): `CONNECT` no banco é verificado especificamente para `PUBLIC` e `app_user`, sem rejeitar terceiros papéis operacionais já configurados por `10-papeis.sh`.

## Hashes SHA-256 (antes → depois e integridade preservada)

| Arquivo | Antes (R1) | Depois (R2) | Situação |
| --- | --- | --- | --- |
| `infra/postgres/grants.sql` | `920c80adef621e6fc6e2ca3c6d63e8b0ff99d093d9269e77d2541e32302300d3` | `f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd` | Retificado (R2) |
| `infra/migrate/migrar.py` | `4011cda587afb80b7f065910e9fd6ab23ded58fc6f15e8b50acc3154b74b1e0e` | `36c17f8c025eb883f9c809d30f3126d8bc5511bfed8ef3abb140ea7b0d33ef07` | Retificado (R2) |
| `infra/tests/test_dep_lgpd_grants_migrate_t044.py` | `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` | `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` | Intocado |
| `packages/lineage/src/training_lineage/migrations/versions/0009_erasure.py` | `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78` | `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78` | Intocado |
| `packages/lineage/src/training_lineage/repository.py` | `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46` | `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46` | Intocado |
| `evidencias/T-044/grants-migrate/commit-training-app/t044_app_commit_proof_r2.py` | `a074733af8e4c9761aace0b6c2d5ebf23541c1568abc1cc7e73d3e3064dfdc45` | `a074733af8e4c9761aace0b6c2d5ebf23541c1568abc1cc7e73d3e3064dfdc45` | Intocado |

## Detalhe da falha na Parte B (sem retry)

- No script defensivo transitório (`t044_r2_defensive_tx_check.py`), o passo 1 (transação autônoma com `expected_head="0008"` sobre banco `0009`) executou e **passou**, confirmando rollback de ACL e de `pg_default_acl`.
- Antes do passo 2, `raw1.close()` devolveu a conexão ao pool do SQLAlchemy com `driver_connection.autocommit = True` (mutado diretamente no passo 1). Ao abrir `raw2 = mig_engine.raw_connection()`, o pool reutilizou a mesma conexão, disparando `AssertionError` na linha 134 (`assert pg_conn2.autocommit is False`) **antes** de exercitar o savepoint em transação externa.
- Não houve falha do código de produto (`grants.sql` ou `migrar.py`). Seguindo a regra estrita de parada sem retry, a execução foi encerrada preservando logs, exit codes e executando cleanup completo do contêiner (`rm_exit=0`, `inspect_after_rm_exit=1`).

## Pendências

- Autorização para execução focal corretiva única da Parte B (corrigindo o isolamento de conexão no script de teste, sem alterar `grants.sql`/`migrar.py`) e Parte C (prova LOGIN preservada sobre R2), seguida de revisão independente OpenAI.
- Nenhuma integração, commit, push, CI, Dockerfile, publicação ou deploy realizados.
