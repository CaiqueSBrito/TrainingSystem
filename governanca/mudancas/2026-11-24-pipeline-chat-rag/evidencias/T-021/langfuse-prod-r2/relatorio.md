# Prova do Langfuse na pilha de produção — R2 (`OBS-TRC-001` / `DEP-OBS-001`)

- **Data (UTC)**: 2026-12-03
- **Papel**: `avaliacao-observabilidade` (provedor `google`)
- **Dispatch Orca**: `ctx_74f896a97f88` (`task_e1e6ea52e9a4`)
- **Commit (HEAD)**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`
- **Imagens reconstruídas no HEAD**:
  - `ghcr.io/caiquesbrito/training-system/api:t033-local-test` (`49dc6067dcb4`)
  - `ghcr.io/caiquesbrito/training-system/worker:t033-local-test` (`e3981a36b304`)
  - `ghcr.io/caiquesbrito/training-system/web:t033-local-test` (`39e683e3cad9`)
- **Status da prova de leitura de trace e mascaramento (`OBS-TRC-001` / `DEP-OBS-001`)**: **`Falhou`** (erro na sonda de consulta sem captura de status/corpo; **nenhum segundo turno pago foi executado**, conforme orientação do coordenador em `msg_14ef5e008fc8`)

---

## 1. Status por etapa da execução real (`t021-lf-r2-764b072b`)

| Etapa | Status | Evidência / Observação |
| --- | --- | --- |
| Build de `api` e `worker` no HEAD (`6c1df76`) | `Passou` | `docker build` direto a partir dos Dockerfiles (`api`: `49dc6067dcb4`, `worker`: `e3981a36b304`; `infra/compose.prod.yaml` usa digests e o overlay local `infra/compose.dev.yaml` mapeia `:${IMAGE_TAG}`). |
| Subida da pilha completa com perfil `langfuse` (`up -d --wait`) | `Passou` | `42.01 s`, exit `0`; todos os **12 serviços contínuos** (`app-postgres`, `qdrant`, `api`, `worker`, `web`, `caddy`, `langfuse-postgres`, `clickhouse`, `redis`, `minio`, `langfuse-worker`, `langfuse-web`) em estado `running`/`healthy`, `RestartCount=0`, `OOMKilled=false` (`resultado.json`, `docker-stats.jsonl`). |
| Jornada real pelo Caddy + turno único de chat SSE | `Passou` | Cadastro (`201`), login (`200`, `user_id=799e7c5b-3ce8-42c4-8857-5a6c5fd5ebcb`, `session_id=sess-t021-a75da00f62`), upload (`202`, `pedido_id=f6eff3f1-8be4-43c9-a2cc-eb180a45b175`), ingestão pelo `worker` até `pronto` (`document_version_id=37aeb1f2-1e7c-4a05-975c-4487764d49c2`), e **1 único turno real de chat SSE** (`POST /api/chat`, HTTP `200`, `87.16 s`, 12 eventos `progress` + `final`, `chat_turn_id=1e77584c27384453a00ca2bd88317dde`, `status=ok`, `items_count=2`). |
| Leitura do trace `chat_turn`, conferência E1–E12 e mascaramento | `Falhou` | A sonda executada dentro de `langfuse-web` consultou `GET /api/public/traces?name=chat_turn&limit=10` e saiu com `exit 1` lançando `RuntimeError` sem imprimir status/corpo, interrompendo a coleta antes da auditoria do trace. |
| Varredura de canários nos logs dos 13 serviços | `Não executado` | Não alcançada na execução real porque a exceção não tratada da sonda de leitura disparou diretamente o bloco `finally:` (teardown). |
| Teardown e limpeza completa | `Passou` | `down -v --remove-orphans` + remoção do diretório temporário; verificados `0` contêineres, `0` volumes, `0` redes remanescentes e `tmp_dir_exists=false` (`resultado.json`). |

---

## 2. Memória medida com os 12 serviços no ar (`docker-stats.jsonl`)

Amostra capturada imediatamente após o turno real de chat SSE (`t021-lf-r2-764b072b`):

| Serviço | Uso / Limite | % do limite |
| --- | --- | --- |
| `api` | `1.137 GiB / 4 GiB` | `28.43%` |
| `worker` | `46.05 MiB / 5 GiB` | `0.90%` |
| `web` | `50.46 MiB / 512 MiB` | `9.85%` |
| `caddy` | `17.4 MiB / 256 MiB` | `6.80%` |
| `app-postgres` | `50.36 MiB / 2 GiB` | `2.46%` |
| `qdrant` | `66.25 MiB / 2 GiB` | `3.23%` |
| `langfuse-web` | `706.7 MiB / 3 GiB` | `23.01%` |
| `langfuse-worker` | `369.2 MiB / 2 GiB` | `18.03%` |
| `clickhouse` | `340.6 MiB / 4 GiB` | `8.32%` |
| `langfuse-postgres` | `78.13 MiB / 1 GiB` | `7.63%` |
| `minio` | `84.41 MiB / 512 MiB` | `16.49%` |
| `redis` | `7.57 MiB / 512 MiB` | `1.48%` |

---

## 3. Pré-validação da consulta autenticada sem chamada a modelo (`prevalidacao-consulta-langfuse.json`)

Para diagnosticar a falha da sonda **sem executar novo turno pago** (`llm_calls=0`) e sem atribuir causa ao Langfuse sem evidência, foi subida apenas a pilha do perfil `langfuse` em projeto descartável (`t021-preval-f52bfa21`, teardown verificado com `0` recursos remanescentes) e executadas três consultas autenticadas dentro de `langfuse-web` (lendo `LANGFUSE_INIT_PROJECT_PUBLIC_KEY`/`SECRET_KEY` do ambiente interno, com saída sanitizada):

| Rota consultada | HTTP Status | Resultado observado |
| --- | --- | --- |
| `GET /api/public/projects` | `200` | Retornou JSON com `data` contendo o projeto e a organização provisionados. |
| `GET /api/public/traces?name=chat_turn&limit=10` | `404` | `{"message":"This endpoint is not available on deployments running in Langfuse v4 events_only mode. Upgrade to the latest Langfuse SDKs, which send traces via OpenTelemetry, or send traces directly to ..."}` |
| `GET /api/public/observations?limit=5` | `404` | Mesma mensagem (`Langfuse v4 events_only mode`). |

### Conclusão técnica para a próxima rodada (quando autorizada)

- O Langfuse `4.81.0` em modo `events_only` desabilita as rotas v1 `GET /api/public/traces` e `GET /api/public/observations` (HTTP `404`), conforme evidenciado na pré-validação e confirmado na documentação oficial do Langfuse v4.
- Para leitura de spans/observações em Langfuse v4 `events_only`, a API pública suportada é **`GET /api/public/v2/observations`** (além de `GET /api/public/v2/metrics`).
- Na próxima rodada autorizada, a sonda deve: (1) consultar `GET /api/public/v2/observations` (com captura sanitizada de status e corpo em qualquer código HTTP != 200), e (2) executar a varredura de canários nos logs dos 13 serviços dentro de um bloco independente antes do teardown, de modo que uma falha na consulta HTTP nunca impeça a auditoria de logs.

---

## 4. Artefatos gerados (sem segredos)

- `resultado.json` — registro da execução real `t021-lf-r2-764b072b` (12 serviços saudáveis, turno real concluído com `status=ok`, `chat_turn_id=1e77584c27384453a00ca2bd88317dde`, teardown limpo).
- `docker-stats.jsonl` — uso de CPU e memória dos 12 serviços após o turno de chat.
- `prevalidacao-consulta-langfuse.json` — pré-validação das consultas autenticadas sem chamadas a modelo (`llm_calls=0`, teardown limpo).
- `relatorio.md` — este relatório.
