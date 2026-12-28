# T-043 — revisão independente Google da emenda factual à ADR-0019 (liveness `/healthz`)

- **Revisor:** Google (`antigravity`, worker Orca, tarefa `task_39bcf807aa2a`, despacho `ctx_005241977d9d`)
- **Data:** 2026-12-14
- **Escopo revisado:** exclusivamente o hunk não versionado em `docs/adr/0019-topologia-producao.md:108` na worktree `T-043-adr0019-liveness` (base `HEAD` `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`), sem alteração da ADR nem do runtime.
- **Autor efetivo:** OpenAI (`ctx_14385ad8e030`), em fallback autorizado após indisponibilidade de Claude (`ctx_5ae1c9bb66c4`).
- **Hash do candidato revisado:**
  - `docs/adr/0019-topologia-producao.md` (SHA-256): `ff36b120fc210262459e442959d53345edeb6707635250647fcd11a745e17768`
  - `git diff docs/adr/0019-topologia-producao.md` (SHA-256): `ba5f7dfbaf2c73a40bf01152f509943316be79e2be150f9480f91327955a95fe`
- **Referências confrontadas:** `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/arquiteto.md`, `governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-043.md`, `governanca/mudancas/2026-12-01-deploy-producao/delta.md` (`DEP-AUD-001`), `infra/compose.prod.yaml`, `infra/Caddyfile`, `apps/api/src/training_api/{app.py,chat_routes.py,config.py}` e o runbook efetivo no checkout principal (`/home/caique-brito/Documentos/Caique/Training System/docs/operacao/deploy.md:112` e `:128-139`).

**Veredito: Reprovado.**

O conteúdo técnico sobre `GET /healthz`, `API_DOCS_ENABLED=false`, liveness do processo versus readiness do chat (`POST /chat` → HTTP 503) e escopo futuro de readiness em `rag-backend` está factualmente alinhado com a API, o Compose de produção e o runbook efetivo. Contudo, há **um achado bloqueante (A1)**: o link relativo introduzido no hunk aponta para uma âncora gerada a partir do runbook obsoleto da worktree parcial e fica **quebrado** frente ao cabeçalho real da seção 4.4 no checkout principal. Há ainda um achado informativo/baixo (**A2**) sobre a distinção explícita entre rota interna e borda.

## Verificações estáticas

| Critério | Status | Base |
| --- | --- | --- |
| Healthcheck efetivo da API (`GET /healthz` local) | Passou | `infra/compose.prod.yaml:205-216` verifica `http://127.0.0.1:8000/healthz` esperando status `200`; `apps/api/src/training_api/app.py:105-107` expõe `@app.get('/healthz', include_in_schema=False)` retornando `{'status': 'ok'}`. |
| Desativação de OpenAPI/docs em produção (`API_DOCS_ENABLED=false`) | Passou | `infra/compose.prod.yaml:200` fixa `API_DOCS_ENABLED: "false"`; `config.py:114-126` mapeia para `settings.docs_enabled = False`; `app.py:77-80` define `docs_url`, `redoc_url` e `openapi_url` como `None`. Coerente com o runbook principal (`docs/operacao/deploy.md:112`). |
| Distinção entre liveness do processo e readiness do chat | Passou | `GET /healthz` só prova processo Uvicorn vivo e roteamento HTTP local (não checa banco, Qdrant nem `chat_pipeline_factory`). No `lifespan` (`app.py:55-69`), falha em `ChatRuntime` registra warning e mantém a API de pé sem `chat_pipeline_factory`; `POST /chat` (`chat_routes.py:67-69` e `78-91`) responde HTTP `503` se a composição/configuração do chat falhar. |
| Coerência com a jornada do runbook efetivo | Passou | O runbook principal (`docs/operacao/deploy.md:128-139`, passo 4 na linha 139) exercita cadastro, login, envio de documento, ingestão no `worker`, turno de chat SSE incremental (`/api/chat`) e consulta de linhagem. |
| Link e âncora coerentes com o runbook principal | **Falhou** | Ver **A1**: `#44-prova-local-sem-domínio-público` não corresponde ao cabeçalho atual da seção 4.4 no checkout principal (`docs/operacao/deploy.md:128`). |
| Coerência rota interna versus borda | Passou | O hunk qualifica `GET /healthz` como healthcheck local da API e refere `POST /chat` como rota da API (consistente com `ADR-0019:66,69` e com `/api/chat` na borda no runbook). Ressalva informativa sobre `/api/healthz` na borda registrada em **A2**. |
| Escopo restrito ao hunk da ADR-0019 | Passou | `git status` mostra apenas `docs/adr/0019-topologia-producao.md` modificado, com 1 linha substituída (`:108`). |
| Testes automatizados e `uv run validar-governanca` | Não executado | Explicitamente vedado pelo escopo desta revisão estática ("Sem testes, validador, produção, ações não defensivas ou mudanças em outros arquivos"). |
| Conformidade com eventos/logs de `DEP-AUD-001` no runtime | Não se aplica | A emenda altera somente documentação (`ADR-0019:108`) sem tocar código de auditoria ou runtime da API (cobertos pela implementação e revisão anteriores da T-043). |

## Achados

### A1 — média (bloqueante): âncora do link para o runbook quebrada em relação ao checkout principal

Na linha 108 da `docs/adr/0019-topologia-producao.md`, o hunk inseriu:

```markdown
A jornada do [runbook](../operacao/deploy.md#44-prova-local-sem-domínio-público) exercita o chat de ponta a ponta.
```

O caminho relativo `../operacao/deploy.md` está correto, mas o fragmento `#44-prova-local-sem-domínio-público` foi derivado do cabeçalho **obsoleto** presente no checkout parcial da worktree (`### 4.4 Prova local sem domínio público`). No checkout principal efetivo (`/home/caique-brito/Documentos/Caique/Training System/docs/operacao/deploy.md:128`), o cabeçalho atual é:

```markdown
### 4.4 Prova local sem domínio público (stack local com override de desenvolvimento)
```

Em Markdown/GFM, o fragmento correspondente ao cabeçalho efetivo é `#44-prova-local-sem-domínio-público-stack-local-com-override-de-desenvolvimento`. Ao integrar esta emenda na árvore principal, o link ficará com a âncora quebrada.

**Correção sugerida:** atualizar o link no hunk para `[runbook](../operacao/deploy.md#44-prova-local-sem-domínio-público-stack-local-com-override-de-desenvolvimento)` — ou, para evitar fragilidade com mudanças de subtítulo, referenciar a seção no texto com link para o arquivo (`a seção 4.4 do [runbook](../operacao/deploy.md)`).

### A2 — baixa (informativa): rota interna versus borda para `/healthz` e `/chat`

O texto do hunk está coerente ao tratar `GET /healthz` como healthcheck local da API (`http://127.0.0.1:8000/healthz` no contêiner) e `POST /chat` como rota interna da API (que a borda expõe em `/api/chat` via `handle_path /api/*` no `infra/Caddyfile:28`, conforme `ADR-0019:66`).

Como nota de clareza entre rota interna e borda: `infra/Caddyfile:28-44` bloqueia explicitamente apenas `@oa path /openapi.json` (HTTP 404), mas **não** bloqueia `/healthz`, de modo que `GET https://<domínio>/api/healthz` é encaminhado pelo Caddy para `api:8000/healthz` (retornando `200 {"status":"ok"}`, sem dados sensíveis). O hunk não faz afirmação falsa sobre bloqueio na borda, mas mencionar explicitamente que `GET /healthz` é rota interna da API usada pelo healthcheck local (e que na borda a API é alcançada sob `/api/*`) elimina qualquer ambiguidade para quem opera o Caddy ou lê a ADR junto ao runbook. Caso `/healthz` deva ser restrito à rede interna, o bloqueio no `Caddyfile` é ajuste fora desta emenda (papel `avaliacao-observabilidade`).

## Observação de governança

- A `governanca/papeis/arquiteto.md` estabelece que ADR aceita normalmente é substituída e não editada sem o humano. Aqui, trata-se de emenda factual estrita na seção de Consequências da `ADR-0019` decorrente do item C9 da `T-043` (desativação de `/openapi.json` e introdução de `/healthz`), executada sob a delegação registrada na `T-043` e com fallback de autoria OpenAI (`ctx_14385ad8e030`) revisado de forma independente por Google (mantendo separação autor/revisor).

## Próximos passos

1. Corrigir **A1** no hunk de `docs/adr/0019-topologia-producao.md:108` (âncora da seção 4.4 coerente com o `docs/operacao/deploy.md` principal; opcionalmente incorporar o esclarecimento de **A2**).
2. Reexecutar revisão focal rápida do hunk atualizado antes da integração/commit pelo humano.
