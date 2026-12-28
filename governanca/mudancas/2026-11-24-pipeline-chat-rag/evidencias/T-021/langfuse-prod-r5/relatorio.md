# Prova do Langfuse na pilha de produção — R5 (`OBS-TRC-001` / `DEP-OBS-001`)

- **Data (UTC)**: 2026-12-04
- **Papel**: `avaliacao-observabilidade` (provedor `google`)
- **Dispatch Orca**: `ctx_8dca24fb8b92` (`task_7610c7a36487`)
- **Ordem humana**: "Resolva" (registrada na T-040)
- **Snapshot fixo (imutável, extraído via `git archive`)**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`
- **Imagens exclusivas construídas do snapshot**: `ghcr.io/caiquesbrito/training-system/{api,worker,web}:t021-r5-6c1df76` (removidas no teardown)
- **Projeto descartável**: `t021-r5-f7014c86` (volumes e redes exclusivos, `0` remanescentes)
- **Status geral `E1–E12` completo**: **`Falhou`** por indisponibilidade intermitente externa do Gemini (**HTTP `503 UNAVAILABLE`** em `E3_classificador` após 3 tentativas, `status=erro`, sem repetição da jornada)
- **Status de microsonda, subida 12/12, pré-validação v2, `E2_juiz_entrada`, `worker_ingestion`, leitura v2, mascaramento ADK e confidencialidade de logs**: **`Passou`**

---

## 1. Pré-condição: microsonda direta ao Gemini 3.1 Flash-Lite (`micro-sonda-gemini-r5.json`)

- **Endpoint**: `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent`
- **Configuração**: `maxOutputTokens=1`, `retries=0`, `follow_redirects=false`, `timeout_seconds=30.0`, `request_count=1`
- **Resultado**: **`http_status=200`**, `latency_ms=3689.31` (`2026-12-04T16:01:51.469730Z` → `16:01:55.159054Z`)

Com a pré-condição verde, a jornada única R5 foi iniciada.

---

## 2. Resumo por etapa (`resultado.json`)

| Etapa | Status | Evidência / Detalhes |
| --- | --- | --- |
| Subida da pilha completa com perfil `langfuse` (`up -d --wait`) | `Passou` | Exit `0`; **12/12** serviços contínuos `running`/`healthy`, `RestartCount=0`, `OOMKilled=false`. |
| Pré-validação da sonda v2 antes de qualquer chamada paga | `Passou` | Span explícito de diagnóstico `diagnostic_preval_r5_probe` (`traceId=ec066d3e90b9de11a84429b7a0c30ca7`) ingerido via `POST /api/public/otel/v1/traces` (`200`) e lido via `GET /api/public/v2/observations` (`200`, `total_items=1`, 2 tentativas). |
| Cadastro, login, upload e ingestão real pelo `worker` | `Passou` | Cadastro (`201`), login (`200`, `user_id=be9ae76b-a361-4fbf-9aa0-41ea3e98b2d8`, `session_id=sess-t021r5-5cc052c141`), upload (`202`, `pedido_id=77f9c334-3fb3-48b9-b2db-ab32a24ca7ba`) e ingestão até `pronto` (`document_version_id=52ef9696-2ecc-4958-94ee-d6e9a6839d97`). |
| Leitura do trace de ingestão real do `worker` via API v2 | `Passou` | `GET /api/public/v2/observations?traceId=e9eb87fc93f461bc68816666fd412d7e&fields=core,basic,io,trace_context,metadata` → HTTP `200`, 1 observação raiz `worker_ingestion` (`type=SPAN`, `environment=production`, `forbidden_attr_hits=[]`, `content_leak_hits=[]`). |
| Turno único real de chat SSE (`POST /api/chat`) | `Falhou` (503 externo em E3) | HTTP `200` (SSE, `28.53 s`, 4 `progress` + `final`), `chat_turn_id=1248fa2ea8d8462fa9b544db380ec268`, `status=erro` (`"Não foi possível concluir o turno."`, `items_count=0`). `E2_juiz_entrada` **passou na 1ª tentativa** (`attempts=1`, `level=DEFAULT`), mas `E3_classificador` falhou com **`HTTP 503 UNAVAILABLE`** (`kind=provider`, `attempts=3`). Jornada não repetida. |
| Leitura do trace `chat_turn` via API v2 + correlação | `Passou` (parcial E1–E3, E12) | `GET /api/public/v2/observations?traceId=9fc2806c4e7367ee832bec83cb30bf10&fields=core,basic,io,trace_context,metadata` → HTTP `200`, **10 observações** (`chat_turn`, `E1`, `E2`, `E2_juiz_entrada`, `E3`, `E3_classificador`, `invocation [training_generation]`, `agent_run [classificador]`, `call_llm`, `E12`). Correlação confirmada: `user_id=be9ae76b-a361-4fbf-9aa0-41ea3e98b2d8`, `session_id=sess-t021r5-5cc052c141`, `chat_turn_id=1248fa2ea8d8462fa9b544db380ec268`, `training.provider.attempts=1` (E2) e `3` (E3). **Faltantes por 503 em E3**: `E4–E11`. |
| Mascaramento nos spans do ADK e manuais | `Passou` | `forbidden_attr_hits=[]` e `content_leak_hits=[]` em todas as 10 observações do `chat_turn` (incluindo `call_llm`, `agent_run [classificador]` e `invocation [training_generation]`) e em `worker_ingestion`. |
| Auditoria independente de logs (13 serviços + saída `up`) | `Passou` | Todos os 13 serviços + saída do `up -d --wait` auditados antes do teardown: **`total_leaks=0`** contra todos os canários. |
| Teardown e preservação da R4 | `Passou` | `0` contêineres, `0` volumes, `0` redes, `0` tags `t021-r5-*` remanescentes; `tmp_dir_exists=false`; `snap_dir_exists=false`; `langfuse-prod-r4/` preservada intacta. |

---

## 3. Artefatos gerados (sem segredos)

- `micro-sonda-gemini-r5.json` — pré-condição de 1 requisição direta ao Gemini 3.1 Flash-Lite (`200 OK`, `3689.31 ms`).
- `resultado.json` — registro sanitizado completo da R5.
- `docker-stats.jsonl` — uso de CPU e memória dos 12 serviços contínuos.
- `relatorio.md` — este relatório.
