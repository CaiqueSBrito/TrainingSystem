# T-040 / T-021 — Preflight real local do helper de produção sem Google ADK (sem inferência)

**Status:** `Passou` (preflight técnico local do helper real de produção `training_observability.production.production_tracer_provider` na imagem local efetiva do worker sem `google.adk`, com releitura autenticada na API v2 do Langfuse real, auditoria sanitizada de canários nos logs, heartbeat real do processo `training-worker` com overlay Langfuse ligado em banco exclusivo e teardown integral; **não** substitui a prova real de `chat_turn` / `worker_ingestion` com inferência, **não** comprova `OBS-TRC-001` nem `DEP-OBS-001` integrais, e **não** libera G4, commit, push, publicação ou deploy).

- **Data (UTC):** `2026-12-14T10:57:36Z` – `2026-12-14T11:02:35Z`
- **Papel / Provedor:** `avaliacao-observabilidade` (`google`)
- **Task / Dispatch Orca:** `task_658adddc581a` / `ctx_8b7594e894e9`
- **Worktree:** `/home/caique-brito/orca/workspaces/Training System/T-040-adk-opcional-release` (`HEAD` `6c1df76`, sem alteração de código, tarefa ou frontmatter)
- **Daemon Docker:** contexto `default` (Docker `29.9.2`, driver `overlayfs`, zero pulls com `--pull never` / `pull_policy: never`, zero builds, zero portas publicadas, zero leitura de `.env`, credenciais 100% descartáveis em memória/`0700`/`0600`)
- **Chamadas a modelos pagos / inferência / ingestão / chat:** **`0`** (apenas 3 spans explicitamente diagnósticos no helper probe; nenhum `chat_turn` nem `worker_ingestion`)

## 1. Identidade efetiva das imagens locais (sem pull/build)

Verificadas antes da criação e novamente após o cleanup (todas intactas, sem `prune`):

| Papel | Referência local (`--pull never`) | Image ID local verificado | Manifesto OCI `linux/amd64` verificado |
| --- | --- | --- | --- |
| `worker` (alvo sem ADK) | `training-local-t056-remed/worker:20261213-remed` | `sha256:8ec95e4add5f0f243c2affc98ecf0930723e7be17e1f9e3c7c732c92a1879569` | `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993` |
| `migrate` (`api`, usado só na rodada de heartbeat) | `training-local-t056-remed/api:20261213-remed` | `sha256:6370842227f993e4877ecd431ff38bcfc761e52ba148381d8dee370951440fe9` | `sha256:02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` |
| `postgres` (`langfuse-postgres` / `app-postgres`) | `docker.io/postgres:17.11-alpine@sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | `sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | `sha256:4717f90960a225c2d1c5dac50508c401230f693ff626e06e84e6db0a68ded508` |
| `clickhouse` | `docker.io/clickhouse/clickhouse-server:26.3.62.3@sha256:de3e47c64078aa196dae2349e048fc98ba81947f651f5c20e06e46baea8ae40a` | `sha256:de3e47c64078aa196dae2349e048fc98ba81947f651f5c20e06e46baea8ae40a` | `sha256:6eb24df16477b65c87b772a56eb341a9624529491856c103e74c537db59669f1` |
| `redis` | `docker.io/redis:7.4.12-alpine@sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` | `sha256:7f7d30b7fdd09467bac58198a1f166dd69789d348d4fe859cccb20e0cf287fbe` | `sha256:e4ee3e03ce8f75471f40937a7c6b2b0e500390b6812fcdf5cb32c01295ded446` |
| `minio` | `cgr.dev/chainguard/minio@sha256:9f0aab4471ebb181be3cfabea21b719303ec583cd9abdb7779f9e53032b844f7` | `sha256:9f0aab4471ebb181be3cfabea21b719303ec583cd9abdb7779f9e53032b844f7` | `sha256:13fbf0114c59317dd862fa83176cba394f19c301e9a264dac21016ead2ad785c` |
| `langfuse-worker` | `docker.langfuse.com/langfuse/langfuse-worker:4.81.0@sha256:2d975cae7cff6f6426bb04eb2361b9230911cc2b88e609c51ce7708bd77584f9` | `sha256:2d975cae7cff6f6426bb04eb2361b9230911cc2b88e609c51ce7708bd77584f9` | `sha256:6b4538a80b752cdeb70a505f434ab6651d628ced5cf6922a0eb9ce62732a729d` |
| `langfuse-web` | `docker.langfuse.com/langfuse/langfuse:4.81.0@sha256:289074f655e86ec8423ab3cc40b6a2428f0f2d5c827230ee48f7e56b23af35f4` | `sha256:289074f655e86ec8423ab3cc40b6a2428f0f2d5c827230ee48f7e56b23af35f4` | `sha256:bbb04fa609d78dd0560631af2175faaabc82d3bf36fb95702d95f7ece88c565a` |

## 2. Proteções verificadas ANTES de qualquer `start`

Em todas as execuções, os manifests reais `infra/compose.prod.yaml` e `infra/compose.langfuse.yaml` foram usados sem edição com um override efêmero restrito à rodada (dentro de diretório temporário `0700`, arquivos `0600`) e `up --no-start --no-build --pull never` antes de iniciar qualquer contêiner:

- Todas as redes do projeto verificadas com `Internal: true` via `docker network inspect` **antes** do start (`backend` e `observability` em `t021-preflight-d58cd418`; `observability` em `t021-helper-01f3978d`; rede `egress` removida de `worker` e forçada `internal: true`).
- Zero `PortBindings` (`{}`) em todos os contêineres antes do start.
- Zero bind mounts fora do esperado (apenas `./infra/postgres/initdb -> /docker-entrypoint-initdb.d:ro` em `app-postgres` na rodada de heartbeat; zero bind mounts na rodada mínima do helper).
- `Image` efetivo dos contêineres `worker` e `migrate` conferido contra os IDs esperados antes do start.

## 3. Resultados verificados (comandos, exit e duração)

### 3.1. Heartbeat real do processo `training-worker` com overlay Langfuse ligado (`t021-preflight-d58cd418`)

Bruto preservado intacto em [evidencia-heartbeat-d58cd418.json](evidencia-heartbeat-d58cd418.json):

| Etapa | Exit | Duração | Evidência observada |
| --- | --- | --- | --- |
| `compose_up_no_start` (9 serviços: Langfuse + `app-postgres` + `migrate` + `worker`) | `0` | `0.237s` | Redes `backend` e `observability` criadas com `internal: true`; `zero_port_bindings: true`. |
| `compose_up_wait` (`up -d --wait --no-build --no-recreate --pull never`) | `0` | `36.459s` | `migrate` concluiu (`exited\|0\|false`); todos os serviços Langfuse + `app-postgres` + `worker` ficaram saudáveis. |
| `worker_heartbeat_oracle` (`exec -T worker`) | `0` | `0.487s` | `uid=10001`, `gid=10001`, PID 1 `/sbin/docker-init -- training-worker`, `LANGFUSE_HOST=http://langfuse-web:3000`, chaves Langfuse descartáveis presentes (`true`), `LANGFUSE_TRACING_ENVIRONMENT=production`, `LANGFUSE_RELEASE=20261213-remed`, `sql_user=ts_app` (`rolsuper=false`), `alembic_version=["0008"]`, `procrastinate_workers=[{id: 1, last_heartbeat: "2026-12-14 10:58:09.769545+00", age_seconds: 4.431}]`, `procrastinate_jobs=[{id: 1, task_name: "training.documentos.reconciliar", queue_name: "documentos", status: "succeeded", attempts: 1}]` (zero jobs de ingestão). |
| `worker_compose_healthcheck_oracle` (oráculo exato de `compose.prod.yaml:273-279`) | `0` | `0.453s` | Heartbeat `< 60s` confirmado como `ts_app`. |
| `stop_worker_cleanly` (`stop -t 15 worker`) | `0` | `0.484s` | `exited\|0\|false\|0` (encerramento limpo, sem OOM, `RestartCount=0`, memória em operação `118.2MiB / 5GiB`). |
| `compose_down_volumes` | `0` | `17.827s` | `remaining_by_project={0,0,0}`, `remaining_by_label={0,0,0}`, `tmp_dir_exists=false`, `prune_executed=false`, imagens intactas. |

### 3.2. Sonda do helper real de produção sem ADK + releitura autenticada API v2 + auditoria (`t021-helper-01f3978d`)

Executada em pilha mínima (apenas os 6 serviços Langfuse + `compose run --rm --no-deps --pull never --entrypoint python worker`, sem repetir heartbeat). Bruto preservado intacto em [evidencia-helper-v2.json](evidencia-helper-v2.json):

| Etapa | Exit | Duração | Evidência observada |
| --- | --- | --- | --- |
| `compose_up_no_start` (6 serviços Langfuse) | `0` | `0.291s` | Rede `observability` verificada `internal: true`, `zero_port_bindings: true`, `zero_bind_mounts: true`. |
| `compose_up_wait_langfuse` (`up -d --wait --no-build --no-recreate --pull never`) | `0` | `24.672s` | Todos os 6 serviços Langfuse saudáveis com provisionamento declarativo descartável. |
| `worker_production_helper_probe` (`training_observability.production.production_tracer_provider`) | `0` | `1.481s` | Verificado dentro do contêiner `worker` (`uid=10001`, `gid=10001`): `setup.py` instalado em `/app/.venv/lib/python3.13/site-packages/training_observability/setup.py` com SHA-256 exato **`b119fc82c15441f915f22dbe4af0eee0162549b5cb87ba90d812991855fae057`**; `production.py` SHA-256 `ec2e9b168828b306570c086a43f3ce45e1330155ccb337d7a8c6812966651b3b`; ausência efetiva de `google.adk` (`find_spec("google.adk") is None` e `ModuleNotFoundError: No module named 'google.adk'`); `production_tracer_provider()` configurou `TracerProvider` (`service.name=training-system`, `deployment.environment=production`), emitiu 3 spans diagnósticos no trace `5e5754d0f2c50b921e01be4df8ca4deb` (`diagnostic_preflight_helper_root`, `diagnostic_preflight_helper_child_1`, `diagnostic_preflight_helper_child_2`) e encerrou limpo (`shutdown_completed_cleanly=true`, `global_handle_after_exit_is_none=true`, `stderr=""`). |
| `langfuse_v2_observations_readback` (`GET /api/public/v2/observations` via `$HOSTNAME:3000`, `fields=core,basic,io,trace_context,metadata`, `limit=2`) | `0` | `2.249s` | **Página 1:** HTTP `200`, `count=2`, `has_cursor=true`; **Página 2 (com `cursor`):** HTTP `200`, `count=1`, `has_cursor=false`; **`total_items=3` (`2+1`)**. Todas as 3 observações com `traceId=5e5754d0f2c50b921e01be4df8ca4deb`, `environment="production"`, `has_metadata=true`, `attributes.diagnostic.only=true`, `attributes.preflight.run_id="t021-helper-01f3978d"`, `scope.name="training_observability.preflight_diagnostic"`. Raiz `diagnostic_preflight_helper_root` (`id=72fe51343b238433`, `parentObservationId=null`, `isRootObservation=true`, `userId="synthetic-preflight-user"`, `sessionId="synthetic-preflight-session"`); filhos `diagnostic_preflight_helper_child_1` (`a7a8c5c3ed0657d3`) e `diagnostic_preflight_helper_child_2` (`20f60c67e71e2c62`) ambos com `parentObservationId="72fe51343b238433"`. Zero `chat_turn` ou `worker_ingestion`. |
| `log_canary_audit` (antes do teardown) | `0` | — | Varredura contra **21 canários** (chaves descartáveis Langfuse, `pk:sk`, `base64(pk:sk)`, senhas Postgres/ClickHouse/Redis/MinIO/user e dummies) em todos os 6 serviços Langfuse + saída `compose up` + saída `helper_probe` + saída `v2_readback`: **`total_leaks=0`**. |
| `compose_down_volumes` | `0` | `17.635s` | `remaining_by_project={0,0,0}`, `remaining_by_label={0,0,0}`, `tmp_dir_exists=false`, `prune_executed=false`, todas as imagens locais intactas. |

### 3.3. Notas de integridade e histórico operacional (brutos preservados)

1. **Ajustes operacionais do script efêmero (fora do repositório, zero alteração de código de produto):**
   - Em `t021-preflight-78e102a4`, o helper não chegou a rodar porque `docker compose run` rejeitou a flag `--no-build` (inexistente no subcomando `run`); heartbeat já havia passado e cleanup removeu todos os recursos.
   - Em `t021-preflight-d58cd418` ([evidencia-heartbeat-d58cd418.json](evidencia-heartbeat-d58cd418.json)), o heartbeat com overlay e o cleanup passaram integralmente; o trecho de inspeção da sonda falhou em `AttributeError: setup.get_active_handle` (nome incorreto no script auxiliar; o módulo expõe `get_observability()`).
   - Em `t021-helper-5a093bd6` ([evidencia-helper-econnrefused-5a093bd6.json](evidencia-helper-econnrefused-5a093bd6.json)), já sem repetir heartbeat, o helper probe passou integralmente (`exit 0`, SHA de `setup.py` e ausência de `google.adk` confirmados, 3 spans emitidos, `total_leaks=0`, cleanup `0/0/0`), mas a consulta v2 usou `127.0.0.1:3000` em vez de `$HOSTNAME:3000` dentro de `langfuse-web` (`ECONNREFUSED`), sendo corrigida na rodada limpa `t021-helper-01f3978d`.
2. **Observação factual sobre `release` no bruto `evidencia-helper-v2.json`:** o campo automático `"status": "Falhou"` no topo de `evidencia-helper-v2.json` (mantido intacto sem edição manual) decorre exclusivamente do predicado auxiliar `environment_and_release_match=false`: todas as 3 observações retornaram `environment="production"`, mas `release=""` porque `configure_observability` passa `release` ao cliente `Langfuse(...)` e define `service.name` + `deployment.environment` no `Resource` do `TracerProvider` (sem injetar `langfuse.release` como atributo de recurso nos spans manuais do `TracerProvider`). Todas as 11 demais verificações da releitura v2 (`2+1`, `cursor`, `metadata`, `traceId`, `parentObservationId`, `userId`/`sessionId`, ausência de canários) retornaram `true`.

## 4. Artefatos e hashes SHA-256

Todos os artefatos desta rodada estão confinados a `governanca/mudancas/2026-11-24-pipeline-chat-rag/evidencias/T-021/preflight-local-2026-12-14/` (manifesto em [sha256sums.txt](sha256sums.txt)):

| Arquivo | SHA-256 |
| --- | --- |
| `evidencia-heartbeat-d58cd418.json` | `078f02ba989c553a8b4bafae6ef2edaf60679325b8464d9d6b218e4b6d361b10` |
| `evidencia-helper-econnrefused-5a093bd6.json` | `3c7d99da1fffacdc5147dc7059c66ec5536e96420f7a197d17f6e1b56c9ae940` |
| `evidencia-helper-v2.json` | `970b4c689a96993951162a041e943ee72e5a4ba67e6699b3bb25a5f2d97f528b` |

## 5. Limites e alcance

- Esta rodada prova exclusivamente o preflight local sem inferência do helper real de produção (`production_tracer_provider`) na imagem local efetiva do worker sem `google.adk` (`sha256:8ec95e4add5f0f243c2affc98ecf0930723e7be17e1f9e3c7c732c92a1879569`, `setup.py` `b119fc82...fae057`), com releitura v2 (`2+1`, `metadata`, hierarquia trace/pais), auditoria de canários (`total_leaks=0`), heartbeat real do `training-worker` com overlay ligado e teardown integral.
- Distingue-se explicitamente da pré-validação anterior (`langfuse-v2-preval/`, que emitiu OTLP diretamente sem passar pelo helper de produção da imagem do worker) e **não** equivale a traces reais de `chat_turn` (E1–E12) nem `worker_ingestion`.
- **Não** executou inferência, ingestão, chat, 503, pytest/44 casos, build, pull, acesso remoto/produção ou edição de código/tarefa/frontmatter. Aguarda revisão independente OpenAI.
