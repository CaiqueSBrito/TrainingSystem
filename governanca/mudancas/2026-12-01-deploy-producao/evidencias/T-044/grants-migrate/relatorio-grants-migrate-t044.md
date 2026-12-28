# T-044 / DEP-LGPD-001 e DEP-BD-001 — Relatório de grants/migrate da candidata 0009 R3

- **Task ID**: `task_e9be1702bea5` · **Dispatch ID**: `ctx_5628723d501e`
- **Papel**: `avaliacao-observabilidade` (Google) · **Worktree**: `/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate`
- **Status do recorte**:
  - Implementação (`infra/postgres/grants.sql` e `infra/migrate/migrar.py`): concluída no escopo exclusivo.
  - Focal parte 1 (`BD-11`, `BD-12`, `R2-13` em `infra/tests/test_dep_lgpd_grants_migrate_t044.py`): **Passou** (3/3, exit `0`).
  - Focal parte 2 (prova observada independente e mínima de commit como LOGIN `training_app` descartável): **Falhou** (exit `1`) na preparação sintética (`NotNullViolation` em `auth_access_token.csrf_token`), interrompida sem repetição conforme regra de parada.
  - Validador local de governança (sem sync): **Passou** (exit `0` — 10 mudanças, 47 tarefas, 65 requisitos).
  - Cleanup do PG 17.11 descartável: **Passou** (`docker rm -f` exit `0`, `docker inspect` posterior exit `1`).

## Alterações de produto (escopo exclusivo)

1. `infra/postgres/grants.sql`
   - Mantém revogação geral (`ALL ON ALL TABLES/SEQUENCES`, `EXECUTE ON ALL FUNCTIONS` de `PUBLIC` e `{app_role}`), `ALTER DEFAULT PRIVILEGES`, matriz de tabelas original e as 10 funções da Procrastinate 3.12.0 sem alteração.
   - Explicita `REVOKE ALL ON TABLE public.erasure_receipt FROM PUBLIC` e `FROM {app_role}` (sem privilégio para execução ou `PUBLIC`).
   - Concede `GRANT EXECUTE ON FUNCTION public.erase_document(text, uuid, text, text), public.erase_owner(text, text) TO {app_role}` com identidades/assinaturas exatas; nenhum outro privilégio ou `DELETE` de domínio adicionado.
   - Preserva interpolação exclusiva de `{app_role}` via `psycopg.sql.Identifier`.

2. `infra/migrate/migrar.py`
   - Preserva assinatura exata `_apply_grants_and_verify(conn: psycopg.Connection, app_user: str, expected_head: str) -> None`, nomenclatura/uso da Procrastinate 3.12.0 e `sql.Identifier(app_user)`, sem exposição de segredos ou novas dependências.
   - Verifica fail-closed:
     - `expected_head` não vazio e igual à única linha de `alembic_version`;
     - papel migrador autenticado dinâmico (`current_user`, nunca literal `training_migrator`), distinto de `app_user`, dono de todas as tabelas e funções em `public`;
     - `app_user` não possui objetos em `pg_class` nem funções em `pg_proc` no esquema `public`, sem `CREATE` em `public`, com `USAGE` em `public`, sem `TEMP` no banco e sem `TRUNCATE`/`TRIGGER`/`REFERENCES`;
     - matriz explícita `EXPECTED_TABLE_PRIVILEGES` para todas as 34 tabelas de `public` (incluindo `erasure_receipt` com conjunto vazio `frozenset()`), sem exceção genérica de `SELECT`: tabelas desconhecidas ou ausentes falham fechado; todos os 7 privilégios verificados para `app_user` e `PUBLIC`, além de conferência via `aclexplode` contra concessões efetivas indevidas a outros papéis;
     - matriz explícita `KNOWN_FUNCTIONS` (10 Procrastinate autorizadas + 2 `erase_*` + 27 funções internas/gatilhos negadas): funções desconhecidas, ausentes ou sobrecarregadas falham fechado; `PUBLIC` sem `EXECUTE` em toda função; `aclexplode` sem concessões efetivas indevidas;
     - `SECURITY DEFINER` (`prosecdef=true`) **somente** em `public.erase_document(text, uuid, text, text) -> uuid` e `public.erase_owner(text, text) -> uuid` (`prokind='f'`, `proretset=false`, `proargmodes IS NULL`), com `proconfig` fixando exatamente `search_path=pg_catalog, public, pg_temp`.

## Hashes SHA-256 (candidatos novos e integridade preservada)

| Arquivo | SHA-256 | Observação |
| --- | --- | --- |
| `infra/postgres/grants.sql` | `920c80adef621e6fc6e2ca3c6d63e8b0ff99d093d9269e77d2541e32302300d3` | Candidato novo (antes: `b1aa443b4e11dd59dc37db4c3e7e1388ca5feffed31c06a2421d65535bcbc888`) |
| `infra/migrate/migrar.py` | `4011cda587afb80b7f065910e9fd6ab23ded58fc6f15e8b50acc3154b74b1e0e` | Candidato novo (antes: `14cd4f58b8548da4d057944840d4dd61d20c53c7877d190ff42fe42407b1a474`) |
| `infra/tests/test_dep_lgpd_grants_migrate_t044.py` | `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` | Intocado (inalterado) |
| `packages/lineage/src/training_lineage/migrations/versions/0009_erasure.py` | `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78` | Candidata R3 intocada |
| `packages/lineage/src/training_lineage/repository.py` | `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46` | Candidata R3 intocada |

## Execução focal e fontes

- **Contêiner PostgreSQL descartável**: `postgres:17.11-alpine` (`sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0`), `--pull=never`, `--tmpfs /var/lib/postgresql/data:rw,nosuid`, `Mounts=[]`, porta efêmera em loopback `127.0.0.1:32800`, nome `t044-grants-pg-1797245942-883190`.
- **Ambiente Python**: `/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python` em modo somente leitura (`PYTHONDONTWRITEBYTECODE=1`), `PYTHONPATH` apontando para os diretórios `src/` deste worktree, sem sync, sem rede externa e sem segredos reais.

### Parte 1 — Casos BD-11, BD-12 e R2-13 (`Passou`, exit `0`)
- Comando:
  `"$MAIN_PYTHON" -m pytest -vv --tb=short "$WORKTREE/infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_BD11_grants_e_assinaturas_erase_e_recibo_sem_privilegio" "$WORKTREE/infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_BD12_migrar_falha_fechado_em_definer_extra_search_path_recibo_e_tabela_desconhecida" "$WORKTREE/infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_R2_13_procrastinate_vendorizado_intacto_e_catalogo_real"`
- Resultado: `3 passed in 1.30s` (`exit 0`).
- Artefatos brutos:
  - `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/pytest_bd11_bd12_r213.raw.log`
  - `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/pytest_bd11_bd12_r213.exit`

### Parte 2 — Prova observada independente de commit como LOGIN descartável (`Falhou`, exit `1`)
- Script transitório fora do repositório: `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/t044_app_commit_proof.py`
- Comando: `"$MAIN_PYTHON" "$SCRATCH/t044_app_commit_proof.py"`
- Resultado: **Falhou** (`exit 1`) durante a preparação sintética de dados antes de chamar `erase_document`/`erase_owner`:
  `psycopg.errors.NotNullViolation: null value in column "csrf_token" of relation "auth_access_token" violates not-null constraint`.
- Causa: o `INSERT` sintético em `public.auth_access_token` no script transitório omitiu a coluna obrigatória `csrf_token`. Não houve falha de `grants.sql`, `migrar.py` ou `0009_erasure.py` — a verificação prévia da identidade do `app_role` (`LOGIN`, `rolsuper=false`, `rolinherit=false`, `owned_rels=0`, `42501` em `erasure_receipt`) passou antes do erro de preparação.
- Conforme regra estrita ("Se falhar, preserve saída/bruto/exit e pare; não repetir"), a execução foi encerrada sem repetição.
- Artefatos brutos:
  - `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/app_commit_proof.raw.log`
  - `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/app_commit_proof.exit`

### Cleanup e validador local
- Cleanup: `docker rm -f t044-grants-pg-1797245942-883190` (`exit 0`); `docker inspect t044-grants-pg-1797245942-883190` (`exit 1`, ausente). Log em `/home/caique-brito/.gemini/antigravity-cli/brain/5089e57e-9b47-4f4f-987e-06b2f31260f5/scratch/cleanup.log`.
- Validador local sem sync:
  `PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$WORKTREE/tools/governanca/src" "$MAIN_PYTHON" -c "from training_governanca.validador import main; raise SystemExit(main())"`
  Saída: `governança OK: 10 mudança(s), 47 tarefa(s), 65 requisito(s) na spec viva` (`exit 0`). Logs em `validator.raw.log` / `validator.exit`.

## Limites e pendências

- Sem commit, push, merge, integração, publicação ou deploy.
- Não se atribui `Passou` integral a `DEP-LGPD-001` nem aprovação humana individual.
- Pendências: (1) autorização para execução corretiva única da Parte 2 preenchendo `csrf_token` no preparo de `auth_access_token`; (2) revisão independente OpenAI deste recorte Google (`infra/postgres/grants.sql` e `infra/migrate/migrar.py`).
