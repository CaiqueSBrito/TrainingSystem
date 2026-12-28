# Prova do Dockerfile web em cópia isolada — Candidato R4 (`T-046`)

Data: 2026-12-03
Status: **Bloqueado** (sem acesso à rede externa para o `docker build`).
Tag exclusiva usada: `training-web:candidato-t046-r4-20261203232706`
`HEAD` da árvore de origem: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (`6c1df76`, com `apps/web/openapi.json` sincronizado ao snapshot R4).

> **Aviso de escopo**: esta execução usa cópia temporária isolada do candidato de produto R4 sem casos pré-G3 não integrados e **não** constitui prova da árvore compartilhada.

## Manifesto das entradas copiadas

| Arquivo | SHA-256 |
| --- | --- |
| `apps/web/Dockerfile` | `f981a95a7cc36ee4a6d8be60e756744c9d26ff9105b68afa28f773f34b58c925` |
| `.dockerignore` | `627c6c0561ff98df3b07ee0aef9dd3533be0fd859564adc90598c0332e0161fd` |
| `apps/web/openapi.json` | `e13eda6d13a0f03141ab3f9b316a9faa90710286661f4e0b56c0616b21628cf1` |
| `apps/web/src/api/schema.d.ts` | `1e15255f11be6794e7860dd42c2e5b979a2f902181c21ae500a0f2b0e895ad07` |
| `apps/web/package.json` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` |
| `apps/web/package-lock.json` | `1ef815f4db4278d68371aa253a69bbadb64f07e44891a91b4576e2cdfbd193b6` |
| `apps/web/next.config.ts` | `11b15abeadcaf52fa7e138f773db094874ae0563eecd72ea4de96d6daeb75ab8` |
| `apps/web/tsconfig.json` | `439a7c3a508035fe2580c11f1c9530743b09a957556db9f1bba0bbfb513f2652` |
| `packages/contracts/src/training_contracts/geracao.py` | `5059df2f1ce54092be4fea5cbb910e8317361a1d9d296c997384959e920621a0` |

## Casos propostos não integrados excluídos da cópia isolada

- `apps/web/tests/exclusao-conta-sessoes-t047.test.tsx` (pré-G3 T-047)
- `apps/web/tests/exclusao-documentos-t047.test.tsx` (pré-G3 T-047)
- Demais diretórios de testes (`apps/web/tests/`, `apps/web/e2e/`, `apps/web/e2e-estudo/`, `apps/api/tests/`, `packages/*/tests/`, `infra/tests/`), `.git/`, `.env*`, `governanca/` e `evals/` (exceto `evals/pyproject.toml`).

## Resultado da tentativa única de build e inspeção

- **Build (`docker build -f apps/web/Dockerfile -t training-web:candidato-t046-r4-20261203232706 <tmp>`)**: **Bloqueado** (`BUILD_RC=1`).
- **Erro exato**:
  ```text
  #3 [internal] load metadata for ghcr.io/astral-sh/uv:0.13.5@sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff
  #3 ERROR: failed to do request: Head "https://ghcr.io/v2/astral-sh/uv/manifests/sha256:32a7bb39b496babbd997b0a39a4d66c126bdaf5661b302bf6f06abda8deca6ff": dial tcp 140.82.114.33:443: connect: network is unreachable
  ```
- **Inspeção da imagem (DEP-IMG-001 / T-046)**: **Não executado** (bloqueada pelo `docker build`).
- **Limpeza**: cópia temporária `/tmp/candidato-web-docker-t046-6FaeZb` removida (`TMP_REMOVED=yes`); nenhum arquivo de código, caso, `tsconfig`, `Dockerfile` ou teste foi modificado.

## Condição de desbloqueio

Restabelecer acesso de rede externa no host (ou disponibilidade de cache BuildKit / registry local contendo as imagens base fixadas por digest, pacotes apt `libpq5`, wheels Python do `uv sync` e pacotes npm do `npm ci`) e reexecutar a prova única do `apps/web/Dockerfile`.
