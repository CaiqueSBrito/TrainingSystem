# T-043 — revisão independente Google R2 da emenda factual à ADR-0019 (A1 e A2)

- **Revisor:** Google (`antigravity`, worker Orca, tarefa `task_bbf67dd878f0`, despacho `ctx_d05dfd735d95`)
- **Data:** 2026-12-14
- **Revisão anterior:** `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-043/revisao-adr0019-liveness-google.md` (`ctx_005241977d9d`, veredito R1: Reprovado por A1)
- **Escopo revisado:** reavaliação focal dos achados **A1** e **A2** sobre a única linha modificada em `docs/adr/0019-topologia-producao.md:108` na worktree `T-043-adr0019-liveness` (base `HEAD` `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`), sem alterar ADR, runtime, runbook nem o parecer R1.
- **Autor efetivo:** OpenAI (revisor independente: Google).
- **SHA-256 dos bytes revisados:**
  - `docs/adr/0019-topologia-producao.md`: `da3f5249df84853f055bb51f344330ef57fbbb09d3bffcd8b8e332f9b6cc081c`
  - `git diff docs/adr/0019-topologia-producao.md`: `438aed1a28932c8a9f8c59e5f178e1a26d376fc81d3bf45fe66179c1e594260c`
- **Referências confrontadas:**
  - `docs/adr/0019-topologia-producao.md:66,69,108`
  - `/home/caique-brito/Documentos/Caique/Training System/docs/operacao/deploy.md:112,128-139` (runbook efetivo do checkout principal)
  - `infra/compose.prod.yaml:200,205-216`
  - `infra/Caddyfile:28-44`
  - `apps/api/src/training_api/app.py:55-69,77-80,105-107` e `apps/api/src/training_api/chat_routes.py:61-69,78-91`

**Resultado geral: Passou (Veredito: Aprovado).**

Os achados **A1** (bloqueante em R1) e **A2** (informativo em R1) foram integralmente sanados na linha 108 da `docs/adr/0019-topologia-producao.md`, sem regressão nos demais pontos validados em R1.

## Verificações R2 (A1 e A2)

| Critério | Status | Base |
| --- | --- | --- |
| **A1** — Âncora do link coerente com o cabeçalho 4.4 do runbook no checkout principal | **Passou** | O hunk usa `[runbook](../operacao/deploy.md#44-prova-local-sem-domínio-público-stack-local-com-override-de-desenvolvimento)`. O caminho relativo resolve para `docs/operacao/deploy.md` e o fragmento corresponde exatamente ao slug GFM do cabeçalho efetivo no checkout principal (`docs/operacao/deploy.md:128`: `### 4.4 Prova local sem domínio público (stack local com override de desenvolvimento)`). |
| **A2 (parte 1)** — Healthcheck em loopback dentro do contêiner, sem alegar bloqueio na borda | **Passou** | O texto declara `GET http://127.0.0.1:8000/healthz` dentro do contêiner, em alinhamento exato com `infra/compose.prod.yaml:211` e o runbook principal (`docs/operacao/deploy.md:112`), e não faz afirmação falsa de bloqueio de `/healthz` no `infra/Caddyfile:28-44`. |
| **A2 (parte 2)** — Distinção explícita entre `POST /chat` (API) e `/api/chat` (borda) | **Passou** | O texto explicita `a rota POST /chat da API (/api/chat na borda) responde HTTP 503 se essa composição falhar`, coerente com `chat_routes.py:61-69,78-91`, `infra/Caddyfile:28` (`handle_path /api/*`), `ADR-0019:66,69` e `docs/operacao/deploy.md:139`. |
| Escopo estrito e preservação dos critérios já aprovados em R1 | **Passou** | Apenas a linha 108 de `docs/adr/0019-topologia-producao.md` foi alterada; `API_DOCS_ENABLED=false` (`/openapi.json`, `/docs`, `/redoc`), distinção liveness vs. readiness e melhoria futura no papel `rag-backend` permanecem preservados e coerentes. |
| Testes automatizados, validador e operações de produção/release | Não executado | Explicitamente vedado pelo escopo desta revisão estática ("Sem testes, validador, produção ou operações de release"). |

## Achados

Nenhum achado bloqueante ou pendente em R2. A emenda factual em `docs/adr/0019-topologia-producao.md:108` está pronta para integração e validação final sob condução do humano.
