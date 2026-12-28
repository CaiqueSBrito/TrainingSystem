# T-044 — Execução focal única B2/C da ACL R2 (sem alterar candidato, sem retry)

- **Task ID**: `task_c1a5456639c8` · **Dispatch ID**: `ctx_53315eddf689`
- **Papel**: `avaliacao-observabilidade` (Google)
- **Worktree**: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate` (nenhum arquivo do repo alterado)
- **Scratch (fora do repo)**: `/home/caique-brito/.gemini/antigravity-cli/brain/24f2be8c-0239-412d-996e-2f7ef027bafd/scratch`

## Resumo de status (execução única, sem retry)

| Parte | Status | Exit | Causa / Observação | Evidência no scratch |
| --- | --- | --- | --- | --- |
| Preparo do candidato selado (antes) | Concluído | `0` | Hashes idênticos a R2/R3 | `candidate_before.sha256` |
| Subida do PG 17.11 descartável (`--pull=never`, `tmpfs`, loopback) | **Passou** | `0` | `PostgreSQL 17.11` pronto em `127.0.0.1:32803`, `mounts=[]` | `container_setup.log` |
| Parte B2 — Savepoint em transação externa (conexão `psycopg` física dedicada) | **Falhou** | `1` | Erro de invocação do ambiente Python: `uv run --no-sync` criou `.venv` vazio no worktree em vez de usar o `.venv` já instalado em `/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python`, disparando `ModuleNotFoundError: No module named 'psycopg'` na linha 22 antes de conectar ao PG 17.11. Parada imediata sem retry. | `b2_savepoint_r2.raw.log`, `b2_savepoint_r2.exit`, `t044_r2_b2_savepoint_check.py`, `b2_oracle.diff` |
| Parte C — Prova LOGIN preservada (R1) sobre candidato R2 | **Não executado** | `NOT_EXECUTED` | Interrompido após falha na Parte B2, sem retry. | `c_login_commit_r2.exit`, `t044_app_commit_proof_r2.py` |
| Cleanup do contêiner PG 17.11 descartável e `.venv` vazio acidental | **Passou** | `rm=0`, `inspect=1` | Contêiner removido; `.venv` vazio criado por `uv run --no-sync` no worktree removido. | `container_and_cleanup.log` |
| Integridade do candidato selado (depois) | **Passou** | `0` | Todos os hashes inalterados (`sha256sum -c` OK). | `candidate_after.sha256` |

> Nenhuma declaração de requisito integral nem de aprovação individual. Nenhuma falha foi atribuída ao código de produto (`grants.sql`/`migrar.py`).

## Identidade do contêiner descartável e cleanup

- **Container**: `t044-grants-r2-b2c-pg-1797276299-1230329`
- **Image**: `postgres:17.11-alpine` (`sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0`, `--pull=never`)
- **Port**: `127.0.0.1:32803` (loopback)
- **Mounts**: `[]`
- **Tmpfs**: `{"/var/lib/postgresql/data":"rw,size=512m"}`
- **Version**: `PostgreSQL 17.11 on x86_64-pc-linux-musl, compiled by gcc (Alpine 15.2.0) 15.2.0, 64-bit`
- **Cleanup**: `rm_exit=0`, `inspect_after_rm_exit=1`

## Comandos executados

1. Preparação dos oráculos no scratch:
   - Derivação de `t044_r2_b2_savepoint_check.py` (somente B2, sem B1, com `psycopg.connect(..., autocommit=False)` dedicado e `psycopg.connect(..., autocommit=True)` para conferência pós-commit) e diff em `b2_oracle.diff`.
   - Cópia fiel de `t044_app_commit_proof_r2.py` (SHA-256 `a074733af8e4c9761aace0b6c2d5ebf23541c1568abc1cc7e73d3e3064dfdc45`).
2. Execução de B2 (tentativa única):
   ```sh
   uv run --no-sync python "$SCRATCH/t044_r2_b2_savepoint_check.py" > "$SCRATCH/b2_savepoint_r2.raw.log" 2>&1
   ```
   - Exit: `1`
   - Stdout/stderr (`b2_savepoint_r2.raw.log`):
     ```text
     Using CPython 3.13.18
     Creating virtual environment at: .venv
     Traceback (most recent call last):
       File "/home/caique-brito/.gemini/antigravity-cli/brain/24f2be8c-0239-412d-996e-2f7ef027bafd/scratch/t044_r2_b2_savepoint_check.py", line 22, in <module>
         import psycopg
     ModuleNotFoundError: No module named 'psycopg'
     ```
3. Parte C: não executada (`c_login_commit_r2.exit`: `NOT_EXECUTED`).

## Hashes SHA-256

### Candidato selado (antes e depois — idênticos)
- `infra/postgres/grants.sql`: `f599655d1212f05b5ebeba2c931e069d7f24f7ac9bea47068691f8db904cc7dd`
- `infra/migrate/migrar.py`: `36c17f8c025eb883f9c809d30f3126d8bc5511bfed8ef3abb140ea7b0d33ef07`
- `packages/lineage/src/training_lineage/migrations/versions/0009_erasure.py`: `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78`
- `packages/lineage/src/training_lineage/repository.py`: `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46`
- `infra/tests/test_dep_lgpd_grants_migrate_t044.py`: `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92`

### Oráculos e diff no scratch
- `t044_r2_b2_savepoint_check.py`: `491524d44f068e21d1c00a2c93e856d5840110619c9c61757ff3517c4d8ec8e0`
- `b2_oracle.diff`: `7794764e1ad45601ecd11bfdb94dbe271230779345c869703aba99f9f01ed519`
- `t044_app_commit_proof_r2.py`: `a074733af8e4c9761aace0b6c2d5ebf23541c1568abc1cc7e73d3e3064dfdc45`

## Próximo passo necessário

Autorização do coordenador para nova execução única de B2 e C usando o ambiente Python já instalado (`/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python` com `PYTHONPATH` apontando para os pacotes do worktree, ou `UV_PROJECT_ENVIRONMENT`), sem alterar o candidato selado.
