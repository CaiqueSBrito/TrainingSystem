# Análise defensiva dos achados OSV-Scanner (`osv-scan-lockfiles.txt`)

Data da análise: `2026-12-04` (limite da carência de 7 dias da ADR-0007: publicações até `2026-11-27`).
Escopo: somente análise defensiva e consulta a avisos oficiais (OSV API, registro npm, PyPI); sem reprodução de exploits, sem alteração de lockfiles, sem nova varredura, sem CI ou deploy.

## 1. `cross-spawn@7.0.6` (`apps/web/package-lock.json`)

- **Avisos oficiais**:
  - `GHSA-ghv9-86vm-4v8m` (`CVE-2026-137199`, CVSS `9.2`, Critical, publicado `2026-12-01T02:58:48Z`): *Command injection on Windows when spawning batch files*. Corrigido em `7.1.0` (`>=7.0.0 <7.1.0`) e `6.0.7`.
  - `GHSA-m6qr-m48x-3xhh` (`CVE-2026-137198`, CVSS `8.3`, High, publicado `2026-12-04T00:14:09Z`): *Argument injection on Windows via backslashes before a double quote*. Corrigido em `7.1.0` (`>=7.0.4 <7.1.0`) e `6.0.7`.
- **Dependência direta que o traz**:
  - `apps/web/package.json` (`devDependencies`) → `eslint@9.39.5` → `cross-spawn@^7.0.6` (marcado `dev: true` no `package-lock.json`).
- **Inclusão nas imagens vs. CI**:
  - **Não entra em nenhuma imagem runtime de produção.** No `apps/web/Dockerfile`, `npm ci` executa somente no estágio `builder` (Linux `bookworm-slim`); o estágio `runtime` copia apenas `.next/standalone`, `.next/static` e `public`, e remove `npm`/`npx`/`yarn`/`corepack`.
  - Ambas as falhas são específicas de Windows; o CI (`ubuntu-24.04`) e o container `builder` rodam em Linux.
- **Versão corrigida e carência de 7 dias (ADR-0007)**:
  - `cross-spawn@7.1.0` foi publicado em **`2026-11-28T18:48:48.179Z`** (~5 dias e 22 horas em `2026-12-04T16:54Z`). **Ainda não completou 7 dias** (completa em `2026-12-05T18:49Z`).
  - `cross-spawn@8.0.0` foi publicado em `2026-11-29T05:12:21.045Z` (também < 7 dias e major incompatível com `^7.0.6`).
- **Menor correção sem dependência nova**:
  - Aguardar `2026-12-05T18:49Z` (ou decisão humana explícita de exceção emergencial à carência de 7 dias para correção de vulnerabilidade crítica), atualizar `before` em `apps/web/.npmrc` e re-resolver `cross-spawn` para `7.1.0` em `apps/web/package-lock.json` (`eslint@9.39.5` já aceita `^7.0.6`, sem dependência nova).

## 2. `diskcache@5.6.3` (`uv.lock`)

- **Avisos oficiais**:
  - `PYSEC-2026-2447` / `GHSA-w8v5-vhqr-4h9v` (`CVE-2025-69872`, CVSS `5.2`, Medium, publicado `2026-02-11` / `2026-07-13`): *DiskCache has unsafe pickle deserialization*. Afeta `0` até `last_affected: 5.6.3`.
- **Dependência direta que o traz**:
  - `evals/pyproject.toml` (`training-evals`) → `ragas==0.4.4` → `diskcache>=5.6.3`.
  - Nenhum módulo em `packages/`, `apps/` ou `evals/` importa `diskcache` diretamente.
- **Inclusão nas imagens vs. CI**:
  - **Não entra em nenhuma das 4 imagens de produção (`api`, `worker`, `web`, `backup`).** Todos os Dockerfiles Python executam `uv sync --frozen --no-dev --no-editable --package ...` listando apenas pacotes de aplicação, excluindo `training-evals`.
  - Aparece no `uv.lock` raiz apenas porque `evals` é membro do workspace uv (usado em avaliação local/CI com `uv sync --all-packages`).
- **Versão corrigida e carência de 7 dias (ADR-0007)**:
  - **Não existe versão corrigida publicada.** `diskcache==5.6.3` (`2023-08-31`) é a última versão no PyPI, e `ragas==0.4.4` (`2026-11-14`, última versão no PyPI) continua exigindo `diskcache>=5.6.3`.
- **Menor correção sem dependência nova**:
  - Não há upgrade de versão disponível upstream.
  - Alternativas para decisão do humano/coordenador (sem ignorar findings silenciosamente):
    1. **Isolar `evals/` fora do `uv.lock` da raiz** (projeto uv independente em `evals/` com seu próprio lockfile), mantendo o `uv.lock` raiz estritamente com dependências da aplicação/testes sem `diskcache` e preservando RAGAS (ADR-0006); **ou**
    2. **Registrar risco aceito formalmente** (ADR-0021) documentando que `diskcache` só existe em `training-evals` offline, não entra em nenhuma imagem de produção e não possui correção upstream.

## Resumo comparativo

| Pacote | Lockfile | Cadeia direta | Entra em imagem runtime? | Fix >= 7 dias? | Menor ação sem dep nova |
| --- | --- | --- | --- | --- | --- |
| `cross-spawn@7.0.6` | `apps/web/package-lock.json` | `eslint@9.39.5` (dev) | Não (só CI/builder) | Não (`7.1.0` em `2026-11-28`, completa 7d em `2026-12-05T18:49Z`) | Atualizar lockfile para `7.1.0` após `2026-12-05T18:49Z` (ou exceção humana) |
| `diskcache@5.6.3` | `uv.lock` | `training-evals` → `ragas@0.4.4` | Não (excluído dos 4 Dockerfiles) | Não existe fix upstream (`5.6.3` é latest) | Separar `evals/` em lockfile próprio ou registrar risco aceito formal |
