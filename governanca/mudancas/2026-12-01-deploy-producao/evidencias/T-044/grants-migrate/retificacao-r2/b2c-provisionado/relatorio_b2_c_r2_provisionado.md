# T-044 — Execução corretiva única das partes B2 e C com ambiente Python explícito

- **Task ID**: `task_1dd229f2c5ca` · **Dispatch ID**: `ctx_9f94058d757d`
- **Papel**: `avaliacao-observabilidade` (Google)
- **Worktree**: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate` (nenhum arquivo do repositório alterado; sem `.venv` criado no worktree)
- **Scratch (fora do repo)**: `/home/caique-brito/.gemini/antigravity-cli/brain/871f43d4-1e0b-4876-b554-214e03a1d59a/scratch`

## Resumo de status (execução única, sem retry)

| Parte | Status | Exit | Observação | Evidência no scratch |
| --- | --- | --- | --- | --- |
| Integridade do candidato selado (antes) | **Passou** | `0` | `sha256sum --strict -c` OK para os 5 arquivos | `candidate_before_check.log` |
| Pré-voo Python explícito (sem banco) | **Passou** | `0` | Python 3.13.18 em `.venv` explícito, `psycopg 3.3.9`, `libpq 180007`, `SQLAlchemy 2.0.58`, pacotes resolvidos dentro do worktree | `preflight.raw.log`, `preflight.exit` |
| Subida do PG 17.11 descartável (`--pull=never`, `tmpfs`, loopback) | **Passou** | `0` | `PostgreSQL 17.11` em `127.0.0.1:32804`, `mounts=[]`, `tmpfs` 512m | `container_setup.log` |
| Parte B2 — Savepoint em transação externa (`psycopg` física dedicada `autocommit=False`) | **Passou** | `0` | Cabeça divergente e sequência não decidida falham fechado via savepoint sem vazar ACL/default ACL, preservando transação externa `INTRANS`; commit válido persiste ACL e 1 linha em `pg_default_acl` | `b2_savepoint_r2.raw.log`, `b2_savepoint_r2.exit`, `t044_r2_b2_savepoint_check.py` |
| Parte C — Prova LOGIN restrito preservada (R1) sobre candidata R2 | **Passou** | `0` | `session_user == current_user == app_role`, `rolcanlogin=true`, sem superuser/ownership/SET ROLE; recusas `42501`/`P0002` confirmadas; commits reais de `erase_document` e `erase_owner` com recibos conferidos pelo migrador, titular A zerado e titular B integralmente preservado | `c_login_commit_r2.raw.log`, `c_login_commit_r2.exit`, `t044_app_commit_proof_r2.py` |
| Cleanup do contêiner PG 17.11 descartável | **Passou** | `rm=0`, `inspect=1` | Contêiner removido e inexistente na inspeção posterior | `container_and_cleanup.log` |
| Integridade do candidato selado (depois) | **Passou** | `0` | `sha256sum --strict -c` OK; todos os 5 arquivos inalterados | `candidate_after_check.log` |

> Escopo e limites: somente as partes B2 e C foram executadas, uma vez cada, sem repetir A, B1, provas históricas ou suítes amplas e sem reclassificar falhas anteriores. Revisão independente OpenAI segue obrigatória após estas evidências; não há aprovação humana individual nem prova integral de exclusão (`DEP-LGPD-001`).

## Ambiente Python explícito (pré-voo sem banco)

- **Executável**: `"/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python"` (sem `uv run`, sem `python` via `PATH`, sem `.venv` no worktree)
- **`PYTHONDONTWRITEBYTECODE`**: `1`
- **`PYTHONPATH`**: caminhos absolutos para `packages/{lineage,contracts,llm,ingestion,retrieval,generation,observability}/src` em `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate`
- **Versões confirmadas (`preflight.raw.log`, exit `0`)**:
  - `python_version`: `3.13.18`
  - `psycopg_version`: `3.3.9` (`pq.version() == 180007`, `pq.__impl__ == "python"`)
  - `sqlalchemy_version`: `2.0.58`
  - `training_lineage.__file__`: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/lineage/src/training_lineage/__init__.py`
  - `training_contracts.__file__`: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/contracts/src/training_contracts/__init__.py`
  - `training_llm.__file__`: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate/packages/llm/src/training_llm/__init__.py`

## Identidade do contêiner PG 17.11 descartável e cleanup

- **Container**: `t044-grants-r2-b2c-pg-1797276481-1233770`
- **Image**: `postgres:17.11-alpine` (`sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0`, `--pull=never`)
- **Port**: `127.0.0.1:32804` (loopback)
- **Mounts**: `[]`
- **Tmpfs**: `{"/var/lib/postgresql/data":"rw,size=512m"}`
- **PG Version**: `PostgreSQL 17.11 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit`
- **Cleanup**: `rm_exit=0`, `inspect_after_rm_exit=1`

## Comandos de prova (caminhos absolutos, sem fallback a `uv`)

- **B2**:
  ```sh
  "/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python" "/home/caique-brito/.gemini/antigravity-cli/brain/871f43d4-1e0b-4876-b554-214e03a1d59a/scratch/t044_r2_b2_savepoint_check.py"
  ```
  Exit: `0`. Evidências: `outer_head_error` (`Revisão do Alembic divergente: esperado 0008, obtido [('0009',)]`), `outer_seq_error` (`Sequências em public divergentes da matriz de grants (desconhecidas=['seq_nao_decidida_r2'], ausentes=[])`), `outer_tx_preserved_intrans=true`, `after_outer_head_fail` e `after_outer_seq_fail` idênticos a `before_outer`, e `after_valid_commit` confirmando `app_select_app_user=true`, `app_exec_erase_owner=true` e `migrator_default_acl_rows=1`.

- **C**:
  ```sh
  "/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python" "/home/caique-brito/.gemini/antigravity-cli/brain/871f43d4-1e0b-4876-b554-214e03a1d59a/scratch/t044_app_commit_proof_r2.py"
  ```
  Exit: `0`. Evidências: `app_role_login_equals_session_user=true`, `rolcanlogin=true`, `set_role_used=false`, `erasure_receipt_direct_select_denied_42501=true`, `direct_delete_with_set_config_denied_42501=true`, `cross_owner_erase_document_denied_P0002=true`, `receipt_document=be8f13d3-60c6-4880-a350-bf0396f34794`, `receipt_owner=dc072b0a-b3a3-4205-9f7d-775fccd199f9`, `owner_a_erased_completely=true`, `owner_b_preserved=true`.

## Hashes SHA-256 conferidos

### Candidato selado (`sha256sum --strict -c` antes e depois — idênticos)
- `infra/postgres/grants.sql`: `f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd`
- `infra/migrate/migrar.py`: `36c17f8c025eb883f9c809d30f3126d8bc5511bfed8ef3abb140ea7b0d33ef07`
- `packages/lineage/src/training_lineage/migrations/versions/0009_erasure.py`: `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78`
- `packages/lineage/src/training_lineage/repository.py`: `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46`
- `infra/tests/test_dep_lgpd_grants_migrate_t044.py`: `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92`

### Oráculos copiados no scratch (`oracles.sha256`)
- `t044_r2_b2_savepoint_check.py`: `491524d44f068e21d1c00a2c93e856d5840110619c9c61757ff3517c4d8ec8e0`
- `t044_app_commit_proof_r2.py`: `a074733af8e4c9761aace0b6c2d5ebf23541c1568abc1cc7e73d3e3064dfdc45`
