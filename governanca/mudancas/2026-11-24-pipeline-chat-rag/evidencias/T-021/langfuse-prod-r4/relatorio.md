# Prova do Langfuse na pilha de produção — R4 (`OBS-TRC-001` / `DEP-OBS-001`)

- **Data (UTC)**: 2026-12-03
- **Papel**: `avaliacao-observabilidade` (provedor `google`)
- **Dispatch Orca**: `ctx_f530457e8a3a` (`task_cf38803453a1`)
- **Autorização do turno real**: humano ("Sim, aprovo o plano R3 da T-046 e autorizo outro turno do Langfuse, continue em loop")
- **Snapshot fixo (imutável, extraído via `git archive`)**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (sem uso do worktree mutável)
- **Imagens exclusivas construídas do snapshot**: `ghcr.io/caiquesbrito/training-system/{api,worker,web}:t021-r4-6c1df76` (removidas no teardown)
- **Projeto descartável**: `t021-r4-73486600` (volumes e redes exclusivos, `0` remanescentes)
- **Status geral `E1–E12` completo**: **`Falhou`** por indisponibilidade transitória externa do Gemini (**HTTP `503 ServiceUnavailableError`** em `E2_juiz_entrada` após 3 tentativas, `status=recusa`, sem repetição da jornada)
- **Status de exportação OTel → Langfuse v4, leitura v2, correlação, mascaramento ADK, ingestão do worker e confidencialidade de logs**: **`Passou`** (no escopo dos spans executados)

---

## 1. Checagem pré-voo de indisponibilidade do Gemini (sem chamada paga)

Executada **antes** de subir a pilha ou consumir qualquer chamada paga:

| Sonda não paga | Resultado |
| --- | --- |
| `GET https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite` (metadados, 0 tokens) | HTTP `200` |
| `GET https://status.cloud.google.com/incidents.json` | HTTP `200`, `0` incidentes ativos |
| Busca web por incidentes/outages oficiais do Gemini em dezembro de 2026 | Nenhum incidente ativo reportado (documentação observa que picos de demanda em variantes Flash podem retornar `503` intermitente mesmo com painel verde) |

Sem sinal ativo de indisponibilidade nas fontes não pagas, a R4 prosseguiu conforme autorizado.

---

## 2. Resumo por etapa (`resultado.json`)

| Etapa | Status | Evidência / Detalhes |
| --- | --- | --- |
| Subida da pilha completa com perfil `langfuse` (`up -d --wait`) | `Passou` | Exit `0`; **12/12** serviços contínuos `running`/`healthy`, `RestartCount=0`, `OOMKilled=false`. |
| Pré-validação da sonda v2 antes de qualquer chamada paga | `Passou` | Span explícito de diagnóstico `diagnostic_preval_r4_probe` (`diagnostic.only=true`, `traceId=7315939aa36deb01af85d4b663553784`) ingerido via `POST /api/public/otel/v1/traces` (`200`) e lido via `GET /api/public/v2/observations` (`200`, `total_items=1`, 2 tentativas). |
| Cadastro, login, upload e ingestão real pelo `worker` | `Passou` | Cadastro (`201`), login (`200`, `user_id=4baed7cb-8744-47a2-a343-8b5091286f9d`, `session_id=sess-t021r4-87b141cf4e`), upload (`202`, `pedido_id=8b96959f-2244-4c70-9a9f-3707b00ae778`) e ingestão concluída até `pronto` (`document_version_id=920bd425-e819-418a-9352-23a5293819bd`). |
| Leitura do trace de ingestão real do `worker` via API v2 | `Passou` | `GET /api/public/v2/observations?traceId=c452c5ee86ff50df7a2fcc2510037b79&fields=core,basic,io,trace_context,metadata` → HTTP `200`, 1 observação raiz `worker_ingestion` (`type=SPAN`, `environment=production`, `attributes.training.job.id=2`, `attributes.training.job.attempt=0`, `forbidden_attr_hits=[]`, `content_leak_hits=[]`). |
| Turno único real de chat SSE (`POST /api/chat`) | `Falhou` (503 externo) | HTTP `200` (SSE, `8.99 s`, 4 `progress` + `final`), `chat_turn_id=ec4674d227d24f5c9e89c361a42a6d45`, `status=recusa` (`"Não foi possível verificar a entrada."`, `items_count=0`). Causa registrada no trace: **`HTTP 503 ServiceUnavailableError`** do Gemini em `E2_juiz_entrada` após 3 tentativas. Jornada não repetida. |
| Leitura do trace `chat_turn` via API v2 + correlação | `Passou` (parcial E1–E3, E12) | `GET /api/public/v2/observations?traceId=b759165001711e3c2cdcafc73b249e0d&fields=core,basic,io,trace_context,metadata` → HTTP `200`, **10 observações** (`chat_turn`, `E1`, `E2`, `E2_juiz_entrada`, `E3`, `E3_classificador`, `invocation [training_generation]`, `agent_run [classificador]`, `call_llm`, `E12`). Correlação confirmada: `user_id=4baed7cb-8744-47a2-a343-8b5091286f9d`, `session_id=sess-t021r4-87b141cf4e`, `chat_turn_id=ec4674d227d24f5c9e89c361a42a6d45`, `attributes.training.provider.attempts=3` em `E2_juiz_entrada` e `2` em `E3_classificador`. **Faltantes por recusa em E2**: `E4–E11`. |
| Mascaramento nos spans do ADK e manuais | `Passou` | `forbidden_attr_hits=[]` e `content_leak_hits=[]` em todas as 10 observações do `chat_turn` (incluindo `call_llm`, `agent_run [classificador]` e `invocation [training_generation]`) e em `worker_ingestion`. |
| Auditoria independente de logs (13 serviços + saída `up`) | `Passou` | Todos os 13 serviços + saída do `up -d --wait` auditados antes do teardown: **`total_leaks=0`** contra todos os canários. |
| Teardown e preservação de R2/R3 | `Passou` | `0` contêineres, `0` volumes, `0` redes, `0` tags `t021-r4-*` remanescentes; `tmp_dir_exists=false`; `snap_dir_exists=false`; `langfuse-prod-r2/` e `langfuse-prod-r3/` preservadas intactas. |

---

## 3. Artefatos gerados (sem segredos)

- `resultado.json` — registro sanitizado completo da R4.
- `docker-stats.jsonl` — uso de CPU e memória dos 12 serviços contínuos.
- `relatorio.md` — este relatório.
