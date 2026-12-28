# T-056 — Sonda focal do processo real `training-worker` em isolamento local (`DEP-IMG-003`)

**Status:** `Passou` (sonda focal de startup/execução do processo real `training-worker` para `DEP-IMG-003` no perfil base sem exportação Langfuse; **não** altera o parecer integral reprovado, **não** altera o status `Falhou` das quatro varreduras OSV de `DEP-SUP-005`, **não** comprova o perfil Langfuse ligado, **não** comprova ingestão real nem prontidão operacional, e **não** libera G4, commit, push, publicação ou deploy).

- **Data (UTC):** `2026-12-14T01:15:29Z` – `2026-12-14T01:15:40Z`
- **Identificador exclusivo / rótulo:** `t056-worker-45865c1b` (`label t056_worker_run=t056-worker-45865c1b`)
- **Contexto Docker:** `default` (daemon local `29.9.2`, driver `overlayfs`, zero pulls com `--pull=never`, zero builds, zero portas publicadas, rede `--internal` sem egress, zero acesso a recursos compartilhados ou `.env` real)
- **Evidências brutas exclusivas (preservadas sem edição):**
  - [startup-worker-evidencia.json](startup-worker-evidencia.json) (SHA-256 `52c6ed92c19415d3d396ed2cec2de3747b439c9515b11ff65001f46b1f108f6c`)
  - [startup-worker-logs.txt](startup-worker-logs.txt) (SHA-256 `e6fef1d760bd16e64dda6395d085ed761a4e1591f334b967ed89a057e51e4400`)

## 1. Pré-condições e identidade efetiva (sem pull/build)

Verificadas antes da criação de qualquer recurso Docker, com checagem de não colisão (`containers=0`, `networks=0`, `volumes=0`):

| Papel | Referência usada (`--pull=never`) | Índice / Image ID local verificado | Manifesto OCI `linux/amd64` verificado |
| --- | --- | --- | --- |
| `worker` | `training-local-t056-remed/worker:20261213-remed` | `sha256:8ec95e4add5f0f243c2affc98ecf0930723e7be17e1f9e3c7c732c92a1879569` | `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993` |
| `api` / `migrate` | `training-local-t056-remed/api:20261213-remed` | `sha256:6370842227f993e4877ecd431ff38bcfc761e52ba148381d8dee370951440fe9` | `sha256:02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` |
| `app-postgres` | `docker.io/postgres:17.11-alpine@sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | `sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | Pin de `infra/compose.prod.yaml:30` |

- **SHA-256 dos insumos reais de runtime reutilizados na worktree (sem edição):**
  - `infra/postgres/initdb/10-papeis.sh`: `3a88dbafe558d0a84fed8fc565420e93e9639fe63910f88e5a2405d93adfa67f`
  - `infra/migrate/migrar.py`: `14cd4f58b8548da4d057944840d4dd61d20c53c7877d190ff42fe42407b1a474`

> **Registro de ajustes operacionais do roteiro efêmero (fora do repositório, sem alterar código de produto):** antes da coleta limpa `t056-worker-45865c1b`, houve (a) falha de pré-condição em `t056-worker-b9347b78` sem criar recursos porque `docker image ls --tree --no-trunc` não é suportado no Docker 29.9.2 (substituído por `docker image inspect --platform linux/amd64 --format '{{.Descriptor.Digest}}'`); e (b) execução `t056-worker-a5b568c3` que também passou no oráculo do Compose em `2.005s` e encerrou com `exit 0` (cleanup completo de 3 contêineres/1 rede/1 volume), mas cujo comando auxiliar embutido de inspeção `/proc` teve `SyntaxError` e não detalhava `task_name`/`status` de `procrastinate_jobs`.

## 2. Preparação isolada, migração e oráculo pré-startup

Ambiente do processo host reduzido a `PATH` e `HOME`; credenciais sintéticas geradas apenas em memória e nunca gravadas em relatórios ou logs. Sem dependência de Qdrant no startup (o processo `training-worker` só aciona o cliente de ingestão ao processar pedido real).

| # | Etapa | Exit | Evidência observada |
| --- | --- | --- | --- |
| 1 | `create_isolated_network_and_volume` | `0` | Rede `--internal` `t056-worker-45865c1b-net` (sem egress/portas) e volume exclusivo `t056-worker-45865c1b-pg-data`, rotulados com `t056_worker_run=t056-worker-45865c1b`. |
| 2 | `postgres_ready_and_roles_initialized` | `0` | `t056-worker-45865c1b-pg` (`postgres:17.11-alpine`) inicializado com `infra/postgres/initdb/10-papeis.sh` (`ts_admin`, `ts_migrator`, `ts_app`, `ts_backup`, `pg_hba.conf` B7) e pronto via TCP como `ts_migrator`. |
| 3 | `migrate_candidate_api_alembic_0008` | `0` | `training-local-t056-remed/api:20261213-remed` (`10001:10001`, `--read-only`, `/tmp:size=64m`, `--cap-drop ALL`, `no-new-privileges:true`): `migrate OK: alembic=0008, grants verificados para papel de execução`. |
| 4 | `pre_startup_oracle_as_ts_app` | `0` | Consultado como papel da aplicação `ts_app` (`rolsuper=false`): `alembic_version=0008`, `procrastinate_workers=0` (nenhum heartbeat prévio), `procrastinate_jobs=0` (fila vazia). |

## 3. Sonda causal do processo real `training-worker` (`t056-worker-45865c1b-worker`)

Executado o comando real de produção `["training-worker"]` na imagem candidata, sem chaves Langfuse e sem rede externa:

- **Comando e processos efetivos observados em `/proc`:**
  - PID 1: `/sbin/docker-init -- training-worker` (`Uid: 10001`, `Gid: 10001`)
  - PID 7: `/app/.venv/bin/python /app/.venv/bin/training-worker` (`Uid: 10001`, `Gid: 10001`)
- **Identidade efetiva e privilégios:** `Config.User = "10001:10001"`, `id` = `uid=10001(app) gid=10001(app) groups=10001(app)`, papel SQL `ts_app` com `rolsuper=false`.
- **Endurecimento e limites preservados (`infra/compose.prod.yaml:212-262`):** `init=true`, `read_only_rootfs=true`, `tmpfs={"/tmp": "size=512m"}` (com `/tmp/training-worker-10001` criado automaticamente por `prepare_tmpdir` em modo `0o700`), `memory=5368709120` (5 GiB), `cap_drop=["ALL"]`, `security_opt=["no-new-privileges:true"]`, rede `--internal` exclusiva (`ports={}`).
- **Perfil de observabilidade base (sem exportação Langfuse):** confirmado dentro do contêiner que `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST` e `LANGFUSE_BASE_URL` estão ausentes (`false`), exercitando o ramo base de `production_tracer_provider` (`TracerProvider()` local sem exportação).
- **Heartbeat e permanência em `serve` (oráculo exato do Compose `infra/compose.prod.yaml:263-274`):**
  - **Primeiro heartbeat:** oráculo do Compose passou com **exit `0`** em **`1.992s`** (tentativa 2). Consulta como `ts_app`: `id=1`, `last_heartbeat=2026-12-14 01:15:33.533545+00`, `age=0.700s`.
  - **Verificação sustentada (`7.894s`):** contêiner permaneceu `running=true` (`restarting=false`, `oom_killed=false`), oráculo do Compose repetido com **exit `0`**, heartbeat `id=1` com `age=6.303s` (`< 60s`).
- **Fila e tarefas observadas:**
  - **Zero jobs de ingestão (`training.documentos.ingerir`) semeados ou processados.**
  - Observação factual registrada em `procrastinate_jobs`: `1|training.documentos.reconciliar|documentos|succeeded|1|`. Trata-se da tarefa periódica interna de reconciliação (`@app.periodic(cron='* * * * *')` registrada por `apps/worker/src/training_worker/reconciliation.py:10-12`), que o `PeriodicDeferrer` do Procrastinate enfileira e executa automaticamente uma vez na partida de um banco sem histórico prévio, atuando apenas em SQL local sobre o banco vazio da rodada (sem egress, sem Qdrant, sem provedores externos).
  - *Nota de integridade do bruto:* o campo automático `"status": "Falhou"` no topo de [startup-worker-evidencia.json](startup-worker-evidencia.json) decorre exclusivamente do predicado genérico do roteiro auxiliar (`processed_jobs_sustained == 0`), que não diferenciou a tarefa periódica interna `training.documentos.reconciliar` de jobs de ingestão; o arquivo JSON bruto foi mantido intacto sem edição manual.
- **Encerramento limpo e logs:** `docker stop -t 15 t056-worker-45865c1b-worker` concluiu em **`0.302s`** com `status=exited`, **`exit_code=0`**, `oom_killed=false` e logs vazios (sem erros, tracebacks ou vazamento de segredos).

## 4. Limpeza exclusiva por propriedade

- **Status:** `Passou`.
- **Removidos exclusivamente pelo filtro `label=t056_worker_run=t056-worker-45865c1b`:** 3 contêineres (`t056-worker-45865c1b-worker`, `t056-worker-45865c1b-migrate`, `t056-worker-45865c1b-pg`), 1 rede `--internal` (`t056-worker-45865c1b-net`) e 1 volume (`t056-worker-45865c1b-pg-data`), todos com exit `0`.
- **Verificação pós-cleanup no daemon:** `remaining_containers=0`, `remaining_networks=0`, `remaining_volumes=0` (confirmado também por consulta posterior `docker ps/network/volume --filter name=t056-worker`).
- **Preservação:** nenhum `prune` executado; as imagens locais candidatas e o pin de produção do Postgres permanecem preservados.

## 5. Limites e alcance

- Esta evidência cobre **apenas** a sonda focal de startup e permanência em `serve` do processo real `training-worker` na imagem candidata local (`sha256:8ec95e4add5f0f243c2affc98ecf0930723e7be17e1f9e3c7c732c92a1879569`, manifesto `linux/amd64` `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993`) para `DEP-IMG-003`.
- **Não** comprova saúde do perfil com Langfuse ligado, **não** comprova ingestão real de documentos (Docling/Qdrant/Gemini/OpenRouter), **não** comprova prontidão operacional nem substitui validação no checkout completo.
- **Não** altera o veredito reprovado da revisão independente OpenAI, **não** altera o status `Falhou` dos quatro scans OSV (`DEP-SUP-005`) nem o vínculo histórico do scanner, **não** libera G4 e não autoriza commit, push, merge, publicação no GHCR ou deploy.
