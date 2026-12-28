# T-046 — Aplicação dos patches `filelock` 4.3.0 e `minimatch` 11.0.10 e varredura OSV R3 dos lockfiles

- **Data:** 2026-12-11T15:44:59-03:00 (`2026-12-11T18:44:59Z`)
- **Dispatch Orca:** `ctx_853fd517e335` (worker Google, papel `avaliacao-observabilidade`; revisão independente pendente: OpenAI)
- **Autorização humana registrada em `T-046.md`:** “continue” (2026-12-11, após exposição dos dois patches pendentes e carências; escopo corretivo adicional: atualizar somente o bloco de `filelock` em `uv.lock` e o bloco vulnerável de `minimatch` em `apps/web/package-lock.json`, preservando `cross-spawn` e cópias não afetadas, sem atualização ampla, dependência nova, alteração de política de carência, scanner, produto, casos, `.env`, commit ou deploy).

## 1. Revalidação de fontes oficiais, carência de 7 dias e avisos

Relógio UTC verificado no momento da revalidação: `2026-12-11T18:41:17Z` (corte de 7 dias completos: `2026-12-04T18:41:17Z`).

### 1.1 `filelock` (PyPI, `uv.lock`)

Fontes consultadas: PyPI JSON API (`https://pypi.org/pypi/filelock/json` e por versão), PyPI Simple API v1 (`https://pypi.org/simple/filelock/`), OSV API (`https://api.osv.dev/v1/query`) e GitHub Security Advisories (`ecosystem=pip&affects=filelock`).

| Versão | Upload máximo (UTC) | Carência 7 dias | Yanked | Avisos OSV / PyPI / GHSA | Observação |
| --- | --- | --- | --- | --- | --- |
| `4.2.11` (atual) | `2026-11-17T06:35:26Z` | Elegível | Não | 30 avisos (5 Medium, 25 Low) | 1 corrigido em `4.2.12`, 29 em `4.3.0` |
| `4.2.12` | `2026-11-18T01:20:03Z` | Elegível | Não | 30 avisos (inclui `GHSA-x9cq-qqfm-8972`) | Não cobre os achados |
| **`4.3.0` (escolhida)** | `2026-11-22T02:15:03.187174Z` | **Elegível** (desde `2026-11-29T02:15:03Z`) | Não | **0** | **Menor versão corretiva elegível que cobre todos os 30 achados atuais**; `requires_python >= 3.11`, `requires_dist = None` |
| `4.3.1` – `4.3.2` | `2026-11-23` – `2026-11-27` | Elegível | Não | 0 | Correções de bug sem aviso de segurança |
| `4.3.3` | `2026-12-04T18:20:48.789635Z` | Elegível (desde `2026-12-11T18:20:48.789635Z`) | Não | 0 | Correção de bug de GC em lock assíncrono (sem aviso de segurança); não necessária para cobrir os achados atuais |
| `4.4.0` – `4.5.1` | `2026-12-09` – `2026-12-11` | **Inelegível** (< 7 dias) | Não | 0 | Fora da carência |

- **Compatibilidade com dependentes no workspace (`uv.lock` / metadados instalados):**
  - `datasets==5.2.0`: `filelock`
  - `huggingface-hub==1.33.0`: `filelock>=3.10.0`
  - `litellm==1.109.1`: `filelock>=3.16.1,<5`
  - `torch==2.15.0+cpu`: `filelock`
  - `filelock 4.3.0` atende todos os intervalos, sem dependência transitiva nova (`requires_dist = None`) e compatível com Python 3.13 (`requires_python >= 3.11`).
- **Integridade verificada por download direto do PyPI:**
  - `filelock-4.3.0.tar.gz`: tamanho `742199` bytes, SHA-256 `143407310acf479e82d88068e3b9a6486f45fb410c0ed8729fe7359eaabeb6f1` (coincide 100% com PyPI Simple/JSON).
  - `filelock-4.3.0-py3-none-any.whl`: tamanho `244553` bytes, SHA-256 `f933f39f7e01249a4a49b9abab30edc6d4b874624c3de5dd0b0d137aa8adb979` (coincide 100% com PyPI Simple/JSON).

### 1.2 `minimatch` (npm, `apps/web/package-lock.json`)

Fontes consultadas: npm Registry (`https://registry.npmjs.org/minimatch`), OSV API (`https://api.osv.dev/v1/query`) e GitHub Security Advisories (`ecosystem=npm&affects=minimatch`).

| Versão | Publicação (UTC) | Carência 7 dias | Deprecated | Avisos OSV / GHSA | Observação |
| --- | --- | --- | --- | --- | --- |
| `11.0.9` (atual em `typescript-estree`) | `2026-11-16T21:52:08.927Z` | Elegível | Não | 1 (`GHSA-3924-r96c-gp9w`, Low 3.7) | Corrigido em `11.0.10` |
| **`11.0.10` (escolhida)** | `2026-11-30T19:39:15.988Z` | **Elegível** (desde `2026-12-07T19:39:15.988Z`) | Não | **0** | **Menor (e única) versão corretiva elegível que cobre o achado atual**; mesmas dependências (`brace-expansion: ^5.0.12`, `@isaacs/nonrecursive-glob-match: ^1.1.0`), `engines: "20 \|\| >=22"`, `license: BlueOak-1.0.0`, `funding` idêntico |
| `11.0.11` – `11.0.12` | `2026-12-07` – `2026-12-08` | **Inelegível** (< 7 dias) | Não | 0 | Fora da carência |

- **Compatibilidade e cópias preservadas:**
  - `node_modules/@typescript-eslint/typescript-estree` declara `minimatch: ^11.0.1` — `11.0.10` satisfaz o intervalo sem dependência nova.
  - Cópias não afetadas revalidadas no OSV (0 avisos) e preservadas intactas: `node_modules/minimatch` (`3.1.5`) e `node_modules/@redocly/openapi-core/node_modules/minimatch` (`5.1.9`).
  - `node_modules/cross-spawn` (`7.1.1`) preservado intacto.
- **Integridade verificada por download direto do npm Registry:**
  - `minimatch-11.0.10.tgz`: tamanho `123772` bytes, SRI `sha512-L3/cjhQ5E6lft0VCp/2mO3Ic74RnutKy3rz7iGwp/6w1hKcO262g2rbfacFyw6eBig5OdI0nu5PpuA0/WQs9Tw==` (coincide 100% com o registro oficial).

## 2. Patches aplicados (exclusivamente via ferramenta de edição)

### 2.1 `uv.lock` (linhas 877–885, bloco `[[package]] name = "filelock"`)

```diff
 [[package]]
 name = "filelock"
-version = "4.2.11"
+version = "4.3.0"
 source = { registry = "https://pypi.org/simple" }
-sdist = { url = "https://files.pythonhosted.org/packages/bf/9d/7ec738e68764703d07eb4da4b43aabf0ae6f969f34cb3792a88af400abc5/filelock-4.2.11.tar.gz", hash = "sha256:0cb84119fb8dce17898e1f69c974d5019daa59c4d7656be390a5fa59ccced912", size = 680235, upload-time = "2026-11-17T06:35:26.056Z" }
+sdist = { url = "https://files.pythonhosted.org/packages/6c/bf/a895b0b8e83d0a64d134f658e393e83998abfc22bbb8b58181ce55268706/filelock-4.3.0.tar.gz", hash = "sha256:143407310acf479e82d88068e3b9a6486f45fb410c0ed8729fe7359eaabeb6f1", size = 742199, upload-time = "2026-11-22T02:15:03.187Z" }
 wheels = [
-    { url = "https://files.pythonhosted.org/packages/ed/50/efc158a54b0046104b546f24b28ca1bf25b72969adb960032252a1687a96/filelock-4.2.11-py3-none-any.whl", hash = "sha256:020e229e4bb9d410fc799c07ddf45fa217cba970278f40b30751d94f309b69e2", size = 222003, upload-time = "2026-11-17T06:35:24.668Z" },
+    { url = "https://files.pythonhosted.org/packages/68/66/870b527908a06c7ec0e91239bd2c4d0bb22921efd4f915428b4e47d461a6/filelock-4.3.0-py3-none-any.whl", hash = "sha256:f933f39f7e01249a4a49b9abab30edc6d4b874624c3de5dd0b0d137aa8adb979", size = 244553, upload-time = "2026-11-22T02:15:01.667Z" },
 ]
```

### 2.2 `apps/web/package-lock.json` (linhas 2208–2212, bloco `packages["node_modules/@typescript-eslint/typescript-estree/node_modules/minimatch"]`)

```diff
     "node_modules/@typescript-eslint/typescript-estree/node_modules/minimatch": {
-      "version": "11.0.9",
-      "resolved": "https://registry.npmjs.org/minimatch/-/minimatch-11.0.9.tgz",
-      "integrity": "sha512-KCFkfyjqerNlSstjlhIGNXIKZGA/6O4V4RlhZ+Dsr621SPPw0mzlypE9D9ZOoPiVefHID+j7/XuMMlqfD/F60Q==",
+      "version": "11.0.10",
+      "resolved": "https://registry.npmjs.org/minimatch/-/minimatch-11.0.10.tgz",
+      "integrity": "sha512-L3/cjhQ5E6lft0VCp/2mO3Ic74RnutKy3rz7iGwp/6w1hKcO262g2rbfacFyw6eBig5OdI0nu5PpuA0/WQs9Tw==",
       "dev": true,
       "license": "BlueOak-1.0.0",
```

## 3. Conferência de hashes (SHA-256)

| Arquivo | SHA-256 antes | SHA-256 depois | Estado |
| --- | --- | --- | --- |
| `uv.lock` | `cfc7564ae1fe14679771202f7ceabc71240356816196842516ca5bbdab3b8cc4` | `001e87aecefd26a141e41ed994382e6df51a251031ea7e7dc27b6cd265aeff7e` | Alterado (bloco `filelock`) |
| `apps/web/package-lock.json` | `8fa40225439e4570ce0c7a04c780d39b1d63e94e7f4d30d805b8d5102eaa5440` | `05d2568886626a6eb8bf2dacd52878ebacd0cb3d158c3c9edd3006c9cb4deb5a` | Alterado (3 campos de `minimatch` em `typescript-estree`) |
| `apps/web/.npmrc` | `f9b8d772bc0fdfb202f5d11cd1b93c94a7a1d074104c4347b846267e60fd8cd0` | `f9b8d772bc0fdfb202f5d11cd1b93c94a7a1d074104c4347b846267e60fd8cd0` | Inalterado |
| `apps/web/package.json` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` | Inalterado |
| `pyproject.toml` | `37897ebd23bb65103758c8171579804c6fc1c78c1a64b59ab3f35da4a5c3703c` | `37897ebd23bb65103758c8171579804c6fc1c78c1a64b59ab3f35da4a5c3703c` | Inalterado |
| `.github/actions/osv-scan/action.yml` | `0b1d762cfd2c0a9610827ca5c054c8b5c446c718f7933ad7fdb40760e7079a27` | `0b1d762cfd2c0a9610827ca5c054c8b5c446c718f7933ad7fdb40760e7079a27` | Inalterado |
| `.github/workflows/ci.yml` | `061940c087b8e6c3e76e9a02848b28995fcdf7dffeb8865d14a9d0ca3e58b5ba` | `061940c087b8e6c3e76e9a02848b28995fcdf7dffeb8865d14a9d0ca3e58b5ba` | Inalterado |

Logs históricos (`osv-scan-lockfiles.txt` e `osv-scan-lockfiles-r2.txt`) preservados intactos.

## 4. Verificação focal de instalação e compatibilidade

1. **Validação sintática dos lockfiles:** `tomllib.load` em `uv.lock` e `json.load` em `apps/web/package-lock.json` passaram sem erro; confirmadas versões `filelock==4.3.0`, `minimatch` (`11.0.10`, `3.1.5`, `5.1.9`) e `cross-spawn` (`7.1.1`).
2. **Consistência `uv`:**
   - `uv lock --check` → exit 0 (`Resolved 243 packages in 1ms`).
   - `uv sync --all-packages --frozen --dry-run` → exit 0 (`- filelock==4.2.11`, `+ filelock==4.3.0`; `.venv` compartilhado não alterado).
   - Instalação isolada descartável (`UV_PROJECT_ENVIRONMENT=/tmp/t046-verif-rdbfTE/venv uv sync --frozen --package training-llm`) → exit 0 (72 pacotes instalados, incluindo `filelock==4.3.0`, `litellm==1.109.1` e `huggingface-hub==1.33.0`; importação de `filelock.FileLock` confirmada em runtime).
3. **Instalação isolada `npm ci`:**
   - Cópia descartável contendo `apps/web/package.json`, `apps/web/package-lock.json` e `apps/web/.npmrc` intacto → `npm ci --ignore-scripts` exit 0 (`added 457 packages, and audited 458 packages in 5s`, `found 0 vulnerabilities`).
   - Verificação em runtime Node: `minimatch@11.0.10` em `@typescript-eslint/typescript-estree` carregado e validado (`minimatch("a/b.ts", "**/*.ts") === true`), cópias `3.1.5` e `5.1.9` e `cross-spawn@7.1.1` confirmadas. Diretório temporário removido ao término.

## 5. Varredura OSV-Scanner OCI (execução única)

- **Comando executado (uma única vez, raiz do repositório, bind somente leitura):**
  ```sh
  docker run --rm --mount "type=bind,source=$(pwd),target=/work,readonly" --workdir /work --entrypoint /root/osv-scanner ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243 scan source --lockfile=uv.lock --lockfile=apps/web/package-lock.json
  ```
- **Captura integral:** `evidencias/T-046/osv-scan-lockfiles-r3.txt`
- **Pacotes varridos:** 243 em `uv.lock` e 525 em `apps/web/package-lock.json`.
- **Exit code:** `1` (`EXIT_CODE_OSV_SCAN=1`).
- **Resumo do scanner:** `Total 2 packages affected by 5 known vulnerabilities (0 Critical, 0 High, 1 Medium, 0 Low, 4 Unknown) from 1 ecosystem. 0 vulnerabilities can be fixed.`

### Diferenciação dos achados na R3

1. **`filelock` (`uv.lock`, PyPI) — remediado (0 achados):** os 30 avisos observados na R2 para `4.2.11` foram eliminados com `4.3.0`.
2. **`minimatch` (`apps/web/package-lock.json`, npm, dev) — remediado (0 achados):** `GHSA-3924-r96c-gp9w` eliminado com `11.0.10`; `apps/web/package-lock.json` encerra a R3 com **0 vulnerabilidades** nos 525 pacotes (incluindo `cross-spawn` `7.1.1` e cópias `minimatch` `3.1.5` e `5.1.9`).
3. **`diskcache` `5.6.3` (`uv.lock`, PyPI) — permanece aberto e sem supressão:** `PYSEC-2026-2447` / `GHSA-w8v5-vhqr-4h9v` (CVSS 5.2 Medium, `FIXED VERSION: --`).
4. **Novos avisos na base OSV desde a R2 (`orjson` `3.13.0`, `uv.lock`, PyPI) — fora do escopo autorizado e sem versão corretiva no OSV:** `PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405` e `PYSEC-2026-4406` (severidade `Unknown`, `FIXED VERSION: --`). Não tocado nem suprimido.

## 6. Status exatos de evidência

- **Revalidação de fontes oficiais, integridade e carência de 7 dias (`filelock` 4.3.0 e `minimatch` 11.0.10):** `Passou`
- **Aplicação dos patches mínimos nos dois lockfiles e preservação de `cross-spawn` e cópias não afetadas:** `Passou`
- **Verificação focal de instalação/compatibilidade (`uv lock --check`, `uv sync --frozen` isolado, `npm ci --ignore-scripts` isolado):** `Passou`
- **Eliminação dos achados de `filelock` e `minimatch` no OSV-Scanner R3 (0 achados em `apps/web/package-lock.json` e 0 para `filelock` em `uv.lock`):** `Passou` (`evidencias/T-046/osv-scan-lockfiles-r3.txt`)
- **Varredura OSV-Scanner agregada dos dois lockfiles (`uv.lock` + `apps/web/package-lock.json`):** `Falhou` (`EXIT_CODE_OSV_SCAN=1`; `diskcache` 5.6.3 e 4 novos avisos de `orjson` 3.13.0, todos com `FIXED VERSION: --` e 0 vulnerabilidades corrigíveis reportadas pelo scanner)
- **Upgrade corretivo de `diskcache` e `orjson`:** `Bloqueado` (sem versão corrigida reportada no OSV; `orjson` fora do escopo autorizado nesta execução)
- **Validador de governança (`uv run validar-governanca`):** `Passou`
- **Suíte completa Python/web, build de imagens, CI remoto, varredura dos 4 digests e deploy:** `Não executado` (fora do escopo desta execução; não alegar fechamento integral de `DEP-SUP-001`)

## 7. Governança e restrições

- Nenhuma alteração em código de produto, casos de teste, scanner, política de carência (`pyproject.toml`, `apps/web/.npmrc`), `.env`, frontmatter de `T-046.md`, commit, push ou deploy.
- Encaminhado para revisão independente OpenAI.
