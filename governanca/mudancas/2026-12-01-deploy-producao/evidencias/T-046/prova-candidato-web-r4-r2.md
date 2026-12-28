# Prova R2 do Dockerfile web e inspeção `DEP-IMG-001` — Candidato R4 (`T-046`)

Data: 2026-12-04
Prova anterior preservada: `prova-candidato-web-r4.md` (registrava bloqueio `network is unreachable` em 2026-12-03).
Tag exclusiva: `training-web:candidato-t046-r4-r2-20261204115711`
`HEAD` de referência: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (`6c1df76`, com snapshot R4 sincronizado).

> **Aviso de escopo**: esta prova refere-se exclusivamente ao **candidato** em cópia isolada sem os dois casos pré-G3 T-047 não integrados; **não** é prova da árvore compartilhada nem release final.

## 1. Manifesto de conteúdo (cópia isolada antes do build)

| Arquivo | SHA-256 |
| --- | --- |
| `apps/web/Dockerfile` | `f981a95a7cc36ee4a6d8be60e756744c9d26ff9105b68afa28f773f34b58c925` |
| `.dockerignore` | `627c6c0561ff98df3b07ee0aef9dd3533be0fd859564adc90598c0332e0161fd` |
| `pyproject.toml` | `37897ebd23bb65103758c8171579804c6fc1c78c1a64b59ab3f35da4a5c3703c` |
| `uv.lock` | `cfc7564ae1fe14679771202f7ceabc71240356816196842516ca5bbdab3b8cc4` |
| `apps/web/openapi.json` | `e13eda6d13a0f03141ab3f9b316a9faa90710286661f4e0b56c0616b21628cf1` |
| `apps/web/src/api/schema.d.ts` | `1e15255f11be6794e7860dd42c2e5b979a2f902181c21ae500a0f2b0e895ad07` |
| `apps/web/package.json` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` |
| `apps/web/package-lock.json` | `1ef815f4db4278d68371aa253a69bbadb64f07e44891a91b4576e2cdfbd193b6` |
| `apps/web/next.config.ts` | `11b15abeadcaf52fa7e138f773db094874ae0563eecd72ea4de96d6daeb75ab8` |
| `apps/web/tsconfig.json` | `439a7c3a508035fe2580c11f1c9530743b09a957556db9f1bba0bbfb513f2652` |
| `packages/contracts/src/training_contracts/geracao.py` | `5059df2f1ce54092be4fea5cbb910e8317361a1d9d296c997384959e920621a0` |

### Itens excluídos em relação à árvore compartilhada

- Exclusivamente os dois casos pré-G3 T-047 não integrados:
  - `apps/web/tests/exclusao-conta-sessoes-t047.test.tsx`
  - `apps/web/tests/exclusao-documentos-t047.test.tsx`
- O restante da árvore de contexto seguiu a seleção normal do `.dockerignore` (sem `.git`, `.env*`, `.venv`, `node_modules`, `.next`, `governanca`).

## 2. Resultado do Build (`docker build`)

- **Status**: **Passou** (`BUILD_RC=0`, 28 s).
- **Comando**: `docker build -f <tmp>/apps/web/Dockerfile -t training-web:candidato-t046-r4-r2-20261204115711 <tmp>`
- **Log completo**: `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-046/prova-candidato-web-r4-r2-build.txt`
- **Manifest / Image ID**: `sha256:982cfdbcab3aa8c6a66c0758f3f68e90e79ed5bfaa5cce9863ee01927ee4a895` (`422112123` bytes).
- O estágio `builder` executou a guarda `prebuild` (`check-openapi.mjs` via `uv` + `training-api` do snapshot R4) e `next build` (standalone) sem alterar lockfiles, digests, `tsconfig` ou testes.

## 3. Resultado da Inspeção (`DEP-IMG-001`)

- **Status**: **Passou** (`AUDIT_RC=0`).
- `Config.User`: `node`
- `id -u` (`--network none`): `1000` (não-root)
- `Config.Cmd`: `["node","server.js"]`
- `Config.Env`: `["PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin","NODE_VERSION=22.23.5","YARN_VERSION=1.22.22","NODE_ENV=production","PORT=3000","HOSTNAME=0.0.0.0","NEXT_TELEMETRY_DISABLED=1"]` (nenhum segredo em `Config.Env`)
- Auditoria de filesystem (`--network none`):
  - `AUDIT_OK: uid=1000 user=node server.js=ok .next/static=ok no_secrets_tests_or_build_tools=ok`
  - Confirmada ausência de `/app/.env*`, `/app/.git`, `/app/governanca`, `/app/evals`, `test_*.py`, `*.test.ts`, `*.test.tsx`, `gcc`, `g++`, `make`, `uv`, `npm`, `npx`, `yarn`, `corepack`.

## 4. Limpeza

- Imagem temporária removida (`docker rmi training-web:candidato-t046-r4-r2-20261204115711` → `IMAGE_REMOVED=yes`).
- Cópia temporária `/tmp/candidato-web-docker-t046-r2-a1ecu9` removida (`TMP_REMOVED=yes`).
- Sem alteração em código, testes, `tsconfig`, `Dockerfile`, lockfiles ou digests; sem commit, publicação ou deploy.
