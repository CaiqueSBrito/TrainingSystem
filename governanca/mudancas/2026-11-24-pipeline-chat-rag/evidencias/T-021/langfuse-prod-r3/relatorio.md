# Prova do Langfuse na pilha de produção — R3 (`OBS-TRC-001` / `DEP-OBS-001`)

- **Data (UTC)**: 2026-12-03
- **Papel**: `avaliacao-observabilidade` (provedor `google`)
- **Dispatch Orca**: `ctx_b6e3f85a7aa1` (`task_8fa4e0c3b73e`)
- **Autorização do turno real**: humano ("Sim, aprovo o plano da T-046 e autorizo o turno do Langfuse, continue em loop")
- **Snapshot fixo (imutável, extraído via `git archive`)**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (sem uso do worktree mutável da T-045/T-046)
- **Imagens exclusivas construídas do snapshot**: `ghcr.io/caiquesbrito/training-system/{api,worker,web}:t021-r3-6c1df76` (removidas no teardown)
- **Projeto descartável**: `t021-r3-257640f4` (volumes e redes exclusivos, `0` remanescentes)
- **Status geral `E1–E12` completo**: **`Falhou`** por erro externo do provedor Gemini (**HTTP `503 ServiceUnavailableError`** em `E2_juiz_entrada` após 3 tentativas, `status=recusa`, sem repetição da jornada)
- **Status de exportação OTel → Langfuse v4, leitura v2, mascaramento ADK, ingestão do worker e confidencialidade de logs**: **`Passou`** (no escopo dos spans executados: `worker_ingestion` + `chat_turn` com `E1`, `E2`, `E2_juiz_entrada`, `E3`, `E3_classificador`, `invocation [training_generation]`, `agent_run [classificador]`, `call_llm`, `E12`)

---

## 1. Resumo por etapa (`resultado.json`)

| Etapa | Status | Evidência / Detalhes |
| --- | --- | --- |
| Subida da pilha completa com perfil `langfuse` (`up -d --wait`) | `Passou` | `55.21 s`, exit `0`; **12/12** serviços contínuos `running`/`healthy`, `RestartCount=0`, `OOMKilled=false`. |
| Pré-validação da sonda v2 antes de qualquer chamada paga | `Passou` | Span explícito de diagnóstico `diagnostic_preval_r3_probe` (`diagnostic.only=true`, `traceId=02c9ac0a320ac0b180e8010898e38c13`) ingerido via `POST /api/public/otel/v1/traces` (`200`) e lido de volta via `GET /api/public/v2/observations` (`200`, `total_items=1`, 2 tentativas). |
| Cadastro, login, upload e ingestão real pelo `worker` | `Passou` | Cadastro (`201`), login (`200`, `user_id=59c7c88c-4746-4714-b8a3-8d9284504908`, `session_id=sess-t021r3-2d8e543134`), upload (`202`, `pedido_id=aac5e173-60b8-4ef5-9222-ebafa903de5f`) e ingestão concluída até `pronto` (`document_version_id=a68dcad2-2a70-47cc-9c10-aca0c1d56005`). |
| Leitura do trace de ingestão real do `worker` via API v2 | `Passou` | `GET /api/public/v2/observations?traceId=963a46b92a21c11e9561d829a7b9bf87&fields=core,basic,io,trace_context,metadata` → HTTP `200`, 1 observação raiz `worker_ingestion` (`type=SPAN`, `environment=production`, `attributes.training.job.id=2`, `attributes.training.job.attempt=0`, `has_top_input=false`, `has_top_output=false`, `forbidden_attr_hits=[]`, `content_leak_hits=[]`). |
| Turno único real de chat SSE (`POST /api/chat`) | `Falhou` (503 externo) | HTTP `200` (SSE, `22.38 s`, 4 `progress` + `final`), `chat_turn_id=8a86f309ec18439985148fa0423cde43`, `status=recusa` (`"Não foi possível verificar a entrada."`, `items_count=0`). Causa registrada no próprio trace: **`HTTP 503 ServiceUnavailableError`** do Gemini em `E2_juiz_entrada` após 3 tentativas. Jornada não repetida. |
| Leitura do trace `chat_turn` via API v2 + correlação | `Passou` (parcial E1–E3, E12) | `GET /api/public/v2/observations?traceId=6355e12646e4d9ca1e7b0d4fadc440ec&fields=core,basic,io,trace_context,metadata` → HTTP `200`, **10 observações** (`chat_turn`, `E1`, `E2`, `E2_juiz_entrada`, `E3`, `E3_classificador`, `invocation [training_generation]`, `agent_run [classificador]`, `call_llm`, `E12`). Correlação confirmada em `chat_turn`: `userId=59c7c88c-4746-4714-b8a3-8d9284504908`, `sessionId=sess-t021r3-2d8e543134`, chave `chat_turn_id` presente em `metadata`, e `attributes.training.provider.attempts=3` em `E2_juiz_entrada` e `E3_classificador`. **Faltantes por recusa em E2**: `E4–E11`. |
| Mascaramento nos spans do ADK e manuais | `Passou` | `forbidden_attr_hits=[]` e `content_leak_hits=[]` em todas as 10 observações do `chat_turn` (incluindo os spans ADK `call_llm`, `agent_run [classificador]` e `invocation [training_generation]`) e em `worker_ingestion`: nenhuma ocorrência de `input.value`, `output.value`, `llm.input_messages*`, `llm.output_messages*`, `llm.invocation_parameters`, `gcp.vertex.agent.llm_request/response`, `gen_ai.prompt/completion`, trechos do documento ou prompt do usuário. |
| Auditoria independente de logs (13 serviços + saída `up`) | `Passou` | Todos os 13 serviços (`app-postgres`, `qdrant`, `migrate`, `api`, `worker`, `web`, `caddy`, `langfuse-postgres`, `clickhouse`, `redis`, `minio`, `langfuse-worker`, `langfuse-web`) + saída do `up -d --wait` auditados antes do teardown: **`total_leaks=0`** contra todos os canários (segredos sintéticos + `GEMINI_API_KEY` + `OPENROUTER_API_KEY` + senha da conta de teste + `pk:sk` + `base64(pk:sk)`). |
| Teardown e preservação da R2 | `Passou` | `0` contêineres, `0` volumes, `0` redes remanescentes; `tmp_dir_exists=false`; `snap_dir_exists=false`; tags `t021-r3-6c1df76` removidas; `langfuse-prod-r2/` preservada intacta. |

---

## 2. Detalhe da causa da recusa em E2 (registrada no trace real)

No span `E2_juiz_entrada` (`trace_id=6355e12646e4d9ca1e7b0d4fadc440ec`):
- `attributes.training.erro.status_code`: `503`
- `attributes.training.erro.provider_code`: `"ServiceUnavailableError"`
- `attributes.training.erro.kind`: `"provider"`
- `attributes.training.provider.attempts`: `3`

No span `E2`:
- `attributes.training.error.http_status`: `503`
- `attributes.training.error.kind`: `"provider"`

No span `E3` / `E3_classificador`:
- `attributes.training.provider.attempts`: `3`
- `attributes.training.cancelled`: `true`

O comportamento fail-closed e a política de retry (DEP-RES-001) atuaram conforme especificado, mas a indisponibilidade transitória do Gemini (HTTP 503 em todas as 3 tentativas) impediu o turno de avançar para `E4–E11`.

---

## 3. Artefatos gerados (sem segredos)

- `resultado.json` — registro sanitizado completo da R3 (saúde dos 12 serviços, pré-validação v2, jornada, auditoria de `chat_turn` e `worker_ingestion` via API v2, auditoria de logs dos 13 serviços e teardown).
- `docker-stats.jsonl` — uso de CPU e memória dos 12 serviços contínuos.
- `relatorio.md` — este relatório.
