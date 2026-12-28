# Validação da consulta autenticada `/api/public/v2/observations` (sem chamadas a modelo)

- **Data (UTC)**: 2026-12-03
- **Papel**: `avaliacao-observabilidade` (provedor `google`)
- **Dispatch Orca**: `ctx_1aad3e9bcd87` (`task_5e575f8450de`)
- **Commit (HEAD)**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`
- **Projeto descartável**: `t021-v2preval-c847533e`
- **Chamadas a modelos pagos de LLM**: **`0`** (`diagnostic_only: true`, spans explicitamente rotulados como diagnóstico, nunca `chat_turn`)
- **Status**: **`Passou`** (pré-validação técnica da rota v2; **não** substitui a prova real de `chat_turn` da R2, que permanece preservada em `../langfuse-prod-r2/`)

---

## 1. O que foi validado

Seguindo a documentação primária do Langfuse v4 (`https://langfuse.com/faq/all/deprecated-api-migration#traces`), foi subida apenas a pilha do perfil `langfuse` (`infra/compose.prod.yaml` + `infra/compose.langfuse.yaml`, `up -d --wait` em `34.23 s`, `exit 0`), enviados 3 spans OTLP explicitamente de diagnóstico via `POST /api/public/otel/v1/traces` (`diagnostic_v2_observations_probe`, `diagnostic_child_span_1`, `diagnostic_child_span_2`, `diagnostic.only=true`, `traceId=5347a4aa7d0bfeec39e924ce72b72d5a`, HTTP `200`), e consultada a API pública **`GET /api/public/v2/observations`** de dentro de `langfuse-web` (lendo `LANGFUSE_INIT_PROJECT_PUBLIC_KEY`/`SECRET_KEY` do ambiente interno, sem credenciais em argumentos de subprocesso e com sanitização de diagnósticos mesmo em erro):

| Verificação | Status | Resultado observado (`validacao-v2-observations.json`) |
| --- | --- | --- |
| Ingestão OTLP de diagnóstico (`POST /api/public/otel/v1/traces`) | `Passou` | HTTP `200` (`otel-ingestion-job`), 3 spans de diagnóstico no mesmo `traceId`. |
| `GET /api/public/v2/observations` com `fields=core,basic,io,trace_context`, `traceId`, `fromStartTime`/`toStartTime` e `limit=2` | `Passou` | Página 1: HTTP `200`, `count=2`, `has_cursor=true`; Página 2 (com `cursor`): HTTP `200`, `count=1`, `has_cursor=false`; `total_items=3`. |
| `GET /api/public/v2/observations` com `fields=core,basic,io,trace_context,metadata`, `traceId`, `fromStartTime`/`toStartTime` e `limit=2` | `Passou` | Página 1: HTTP `200`, `count=2`, `has_cursor=true`; Página 2 (com `cursor`): HTTP `200`, `count=1`, `has_cursor=false`; `total_items=3`. Retornou `userId`, `sessionId`, `input`, `output` e `metadata` com os atributos OTel achatados (`attributes.chat_turn_id`, `attributes.training.provider.attempts`, `attributes.user.id`, `attributes.session.id`, `attributes.diagnostic.only`). |
| Auditoria de canários nos logs (isolada da consulta, antes do teardown) | `Passou` | 6 serviços (`langfuse-postgres`, `clickhouse`, `redis`, `minio`, `langfuse-worker`, `langfuse-web`) + saída de `up -d --wait`: **`total_leaks=0`** contra todos os 12 canários (10 segredos/chaves + `pk:sk` + `base64(pk:sk)`). |
| Preservação de `langfuse-prod-r2/` | `Passou` | Nenhum arquivo em `evidencias/T-021/langfuse-prod-r2/` foi alterado. |
| Teardown completo | `Passou` | `0` contêineres, `0` volumes, `0` redes remanescentes; `tmp_dir_exists=false`. |

## 2. Achado importante sobre `fields` para a futura prova real de `chat_turn`

- Com `fields=core,basic,io,trace_context` (sem `metadata`), o Langfuse v4 retorna `id`, `traceId`, `parentObservationId`, `name`, `type`, `userId`, `sessionId`, `input`, `output`, `environment`, `release`, etc., **mas omite o objeto `metadata`** (onde ficam os atributos OTel como `attributes.chat_turn_id`, `attributes.training.provider.attempts` e onde seria detectado qualquer vazamento de `attributes.llm.invocation_parameters` ou `attributes.input.value`).
- Incluindo `metadata` (`fields=core,basic,io,trace_context,metadata`), a mesma rota v2 retorna todos os atributos OTel com paginação por cursor funcionando normalmente (`200 OK`).

## 3. Artefatos (sem segredos)

- `validacao-v2-observations.json` — saída completa sanitizada da validação, paginação por cursor, auditoria de logs e limpeza.
- `relatorio.md` — este relatório.
