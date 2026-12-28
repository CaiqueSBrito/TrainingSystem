# T-046 — Prova local de prontidão de imagens, manifestos OCI, inventário, varredura defensiva e Compose

Data (UTC): 2026-12-13  
Papel: `avaliacao-observabilidade` (Google)  
Tarefa: `T-046` (requisitos `DEP-IMG-001`, `DEP-SUP-001`; mudança `2026-12-01-deploy-producao`)  
Worktree: `/home/caique-brito/orca/workspaces/Training System/T-046-prontidao-local`  
Baseline git: `6c1df76` (`docs(governanca): registra revisão google das ADRs 0021 e 0020`)  
Rótulo do snapshot: **`snapshot-original-pre-correcao-observability`**

## 1. Escopo, restrições e aviso de snapshot original

- **Snapshot original (sem alterações):** conforme orientação do coordenador (`msg_c744eca36bf9`), esta prova permanece estritamente limitada ao snapshot original recebido neste worktree, **sem** incluir correção da regressão identificada em outra frente em `packages/observability/src/training_observability/setup.py` (caminho do `worker` sem ADK com Langfuse ligado). Todos os digests registrados abaixo são **originais deste snapshot**; esta evidência **não alega startup saudável** do worker com Langfuse ligado nem digests pós-correção.
- **Cópia seletiva (não é prova da árvore total):** o worktree contém o baseline `6c1df76` mais a cópia seletiva das alterações reais do checkout principal (96 arquivos modificados/não rastreados e 18 insumos-chave registrados com SHA-256 em `manifesto-insumos-sha256.json`). Os casos de teste pré-G3 de `T-044`, `T-047` e `T-050` estão excluídos apenas desta cópia.
- **Fallback T-049 e ZDR:** verificado por inspeção em `packages/generation/src/training_generation/settings.py` e `fallback.py`: `GEMINI_OPENROUTER_FALLBACK_ENABLED` tem padrão `false` (desabilitado), e a política `provider_policy()` mantém `zdr: True`, `data_collection: 'deny'`, `only: ['google-vertex/global']`, `allow_fallbacks: False` sem relaxamento.
- **Restrições cumpridas:**
  - Nenhum arquivo `.env` ou `.env.production` copiado, presente ou lido no worktree.
  - Nenhuma alteração em código de produto, CI, scanner, lockfiles, casos de teste, frontmatter ou evidências anteriores.
  - Nenhuma operação de escrita no GHCR, push, deploy, CI remoto, inferência LLM, gasto ou `mkdir` no checkout principal.
  - Nenhum re-execução do OSV-Scanner sobre lockfiles (resultado R4 já conhecido em `evidencias/T-046/relatorio-osv-lockfiles-r4.md` e ADR-0022).
  - Nenhuma suíte adicional nem validação geral executada; exatamente **1 build por imagem**, sem repetição.

## 2. Pré-condições verificadas antes dos builds

| Pré-condição | Resultado | Detalhe observado |
| --- | --- | --- |
| Docker / Buildx / Compose | Passou | Docker `29.9.2` (`overlayfs` + `io.containerd.snapshotter.v1`), Buildx `v0.38.1` (BuildKit `v0.34.0`), Compose `v5.6.1`, 92 GiB livres em `/` |
| Bases OCI fixadas | Passou | `docker buildx imagetools inspect` leu os 4 manifestos fixados: `uv:0.13.5@sha256:32a7bb...`, `python:3.13.11-slim-bookworm@sha256:20080e...`, `node:22.23.5-bookworm-slim@sha256:be979e...`, `postgres:17.11-alpine@sha256:e5d2ed...` |
| Scanner fixado do CI | Passou | `ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243` presente no cache local |
| OpenAPI por inspeção | Passou | `git diff apps/web/openapi.json` (6 remoções de `maxLength` em `evidence`, `back`, `front`, `explanation`, `options`, `stem`) corresponde 1:1 a `git diff packages/contracts/src/training_contracts/geracao.py` |
| Ausência de `.env` | Passou | `find . -maxdepth 3 -name '.env' -o -name '.env.production'` retornou vazio |

## 3. Builds dos 4 Dockerfiles do CI e manifestos OCI locais reais

Todos os builds usaram tags locais únicas não compartilhadas (`training-local-t046-prontidao/<svc>:20261213-6c1df76`) e exportação `docker save` do mesmo artefato para extração de layout OCI (`index.json`, `oci-layout`, `blobs/sha256/...`) e varredura defensiva.

### 3.1 Resultado dos builds

| Serviço | Dockerfile (CI) | Tag local única (snapshot original) | Exit | Log bruto |
| --- | --- | --- | --- | --- |
| `api` | `apps/api/Dockerfile` | `training-local-t046-prontidao/api:20261213-6c1df76` | `0` | `build-api.log` |
| `worker` | `apps/worker/Dockerfile` | `training-local-t046-prontidao/worker:20261213-6c1df76` | `0` | `build-worker.log` |
| `web` | `apps/web/Dockerfile` | `training-local-t046-prontidao/web:20261213-6c1df76` | `0` | `build-web.log` |
| `backup` | `infra/backup/Dockerfile` | `training-local-t046-prontidao/backup:20261213-6c1df76` | `0` | `build-backup.log` |

### 3.2 Distinção estrita de hashes (snapshot original — `inventario-oci-e-rootfs.json`)

> **Atenção sobre `RepoDigests` no containerd local:** no Docker 29.9.2 com `io.containerd.snapshotter.v1`, `docker image inspect` preenche `.Id` e `.RepoDigests` com o digest local do índice OCI (`training-local-t046-prontidao/<svc>@sha256:...`). Isso **não** é um `RepoDigest` remoto do GHCR. Nenhuma imagem foi publicada; `RepoDigest remoto` é **Ausente / Não publicado** para as quatro imagens.

| Serviço | Config Digest (`oci_config_digest`) | Image ID / OCI Index local (`docker_image_id`) | Manifesto OCI `linux/amd64` (`oci_platform_manifest_digest`) | Hash do archive `.tar` (`archive_tar_sha256`) | RepoDigest remoto (GHCR) |
| --- | --- | --- | --- | --- | --- |
| `api` | `sha256:367c3a7474efea4676fe7ac4600ea334e98f2def53265d0c7cb41dd44f18e6d3` | `sha256:6ada0b698055b252f2222ec17ad315616ca47e3bbddbc91ace3d1dba6fcdc869` | `sha256:6e082556a94bbd0f32ee061384748faabbb137d12228187351608067fd620fbe` | `sha256:594795c2c65d248741be7cc2383753a26738ceed0899ff42441cacf24fef7788` | Ausente / Não publicado |
| `worker` | `sha256:b4f1f1aa7f6276758f59576b708e4dd5d900cb260971e11e96825e8a06cda1f0` | `sha256:44db2e9302e4e716e6092cf7aa9a95e377462f2386eda15519dad94bb594716d` | `sha256:4219ca18aa53e3828513e61c3cba1be014c5245e3470f7783f7f73b63d81adab` | `sha256:f92f9d57f28c9302be8755626b3dd629ea3fce0a5f218e555856574f2ed28ad4` | Ausente / Não publicado |
| `web` | `sha256:f2b6bd177e3717f64a8cdf7a1921b52365c820ab6da62fe03a864a0c516191e9` | `sha256:b5eb3fa93e2b29987bd9143731d3504f6473c98db1866ae0d293ea17b1894fb1` | `sha256:763af9c86918d0c643c17087753425585540ca6726bcfbd26f70d0a7932633c4` | `sha256:70eb832e7b55c7dc0250d3bc7f8b46dc6f7949fcfbd0b47cbfb2f1d86d6b02f5` | Ausente / Não publicado |
| `backup` | `sha256:073227a8aab9b0052254384e3375acd1bdfd256b7555615903a6317fae7a8e97` | `sha256:3cc938e7342c95ff5b21bb2094bed43429846a8b90b6a8e906b82ea97ee2d105` | `sha256:2c6a1e649e1e15662c50db14d5736adb69f02dd032318f99e2841918b7f06270` | `sha256:567eaa299916c27175a5d6ca43b363cb4946569e0f69569357ead5b1154e929e` | Ausente / Não publicado |

## 4. Inventário inspecionado nos mesmos artefatos (`orjson`, `diskcache`, `filelock` e pins de `models`)

A inspeção percorreu integralmente todas as camadas OCI de cada `.tar` exportado (mesmo artefato varrido pelo OSV-Scanner) e executou sonda offline (`docker run --rm --network=none --read-only`) sobre as mesmas imagens carregadas:

| Serviço | Usuário efetivo (offline) | `.env` nas camadas | `orjson` (camadas / runtime) | `diskcache` (camadas / runtime) | `ragas` (runtime) | `filelock` efetivo (camada final) | Observações de runtime |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `api` | `10001:10001` | `0` | `0` / ausente | `0` / ausente | ausente | **`4.3.3`** (`app/.venv/.../filelock-4.3.3.dist-info/METADATA`) | 203 distribuições Python em `/app/.venv` |
| `worker` | `10001:10001` | `0` | `0` / ausente | `0` / ausente | ausente | **`4.3.3`** (`app/.venv/.../filelock-4.3.3.dist-info/METADATA`) | 172 distribuições Python em `/app/.venv` |
| `web` | `1000:1000` (`node`) | `0` | `0` / ausente | `0` / ausente | n/a | ausente (sem Python na camada final) | Node `v22.23.5`, `has_npm_in_runtime: false` |
| `backup` | `70:70` | `0` | `0` / ausente | `0` / ausente | n/a | ausente (Alpine/Postgres sem Python) | `age-1.3.2-r1`, `curl-8.23.0-r0`, `jq-1.8.2-r0` |

**Pins de `models-requirements.txt` (estágio intermediário `models`, fora da camada final `runtime`):**
- `apps/api/models-requirements.txt:19`: `filelock==4.2.11` (SHA-256 do arquivo em `inventario-oci-e-rootfs.json`; zero linhas de `orjson`/`diskcache`).
- `apps/worker/models-requirements.txt:141`: `filelock==4.2.11` (zero linhas de `orjson`/`diskcache`).
- **Pendência explícita:** embora `filelock 4.2.11` não entre na camada final `runtime` (onde o `filelock` efetivo de `api` e `worker` é `4.3.3`), os arquivos `models-requirements.txt` seguem divergentes do `uv.lock` (`4.3.3`) e **não há exceção aprovada** para versão vulnerável de `filelock` em estágio de build.

## 5. Varredura defensiva das 4 imagens com o scanner fixado do CI

Executada exatamente conforme `.github/actions/osv-scan/action.yml` (`ghcr.io/google/osv-scanner-action@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243`, entrypoint `/bin/sh -eu -c 'set -f; exec /root/osv-scanner $1' -- "scan image --archive /scan/<svc>.tar"`), sem supressão e sem demonstração de exploit.

| Serviço | Status | Exit | Resumo bruto do OSV-Scanner | Ecossistemas / fontes acusadas | Achados em pacotes da app (`/app/.venv` ou Node) | Artefatos brutos |
| --- | --- | --- | --- | --- | --- | --- |
| `api` | **Falhou** | `1` | 36 pacotes, 234 vulns (13 Critical, 79 High, 93 Medium, 20 Low, 29 Unknown; 123 corrigíveis) | `pip 25.3` da imagem base Python (`/usr/local/lib/python3.13/...`) + OS Debian 12 (`/var/lib/dpkg/status`) | **0** (`orjson`, `diskcache`, `filelock` = 0) | `osv-scan-image-api.txt`, `osv-scan-image-api.exit` |
| `worker` | **Falhou** | `1` | 37 pacotes, 247 vulns (14 Critical, 86 High, 98 Medium, 20 Low, 29 Unknown; 123 corrigíveis) | `pip 25.3` da imagem base Python + OS Debian 12 (`/var/lib/dpkg/status`) | **0** (`orjson`, `diskcache`, `filelock` = 0) | `osv-scan-image-worker.txt`, `osv-scan-image-worker.exit` |
| `web` | **Falhou** | `1` | 22 pacotes, 86 vulns (2 Critical, 23 High, 44 Medium, 11 Low, 6 Unknown; 18 corrigíveis) | OS Debian 12 (`/var/lib/dpkg/status` da base `node:22.23.5-bookworm-slim`) | **0** | `osv-scan-image-web.txt`, `osv-scan-image-web.exit` |
| `backup` | **Falhou** | `1` | 18 pacotes, 146 vulns (1 Critical, 29 High, 14 Medium, 3 Low, 99 Unknown; 146 corrigíveis) | Binários Go (`/usr/bin/age*`, `/usr/local/bin/gosu`) + OS Alpine (`/lib/apk/db/installed`) | **0** (scripts shell próprios sem achados) | `osv-scan-image-backup.txt`, `osv-scan-image-backup.exit` |

- **OSV dos lockfiles (`uv.lock` + `apps/web/package-lock.json`):** **Não reexecutado** nesta rodada (resultado R4 já conhecido: **Falhou**, exit 1, com `orjson` 3.13.0 e `diskcache` 5.6.3 formalmente aceitos na ADR-0022 sem supressão).
- **Impacto direto no CI:** no estado atual das imagens-base e pinos, o job `build-images` do CI (e, por consequência, `publish-candidates` / `promote-release`) **falhará (exit 1)** nas quatro imagens, independentemente do resultado de `osv-scan` dos lockfiles.

## 6. Renderização local do Compose sem `build:` e conjunto coerente de refs digest

Comando executado (sem subir a stack, usando arquivo `.env` sintético descartável removido imediatamente após o comando):
`docker compose -f infra/compose.prod.yaml --env-file <sintetico> --profile ops config --format json`

- **Exit code:** `0` (**Passou** para validação de renderização local).
- **Diretivas `build:`:** `0` nos 8 serviços renderizados (`api`, `app-postgres`, `backup`, `caddy`, `migrate`, `qdrant`, `web`, `worker`).
- **Coerência das referências digest:** todas as 5 referências de aplicação (`migrate`, `api`, `worker`, `web`, `backup`) seguem `^ghcr\.io/caiquesbrito/training-system/(api|worker|web|backup)@sha256:[0-9a-f]{64}$`, `migrate` e `api` compartilham o mesmo `API_IMAGE_DIGEST`, e o ambiente do serviço `backup` propaga coerentemente os 4 `*_IMAGE_DIGEST`.
- **Limite explícito:** os 4 digests injetados nesta renderização são os **digests locais de manifesto OCI do snapshot original**, usados exclusivamente para provar a sintaxe e coerência do Compose; **não** foram promovidos a digests remotos do GHCR e **não** simulam publicação. Detalhes em `compose-render-prova.json`.

## 7. Resumo de status por verificação

| Verificação | Status | Evidência |
| --- | --- | --- |
| Manifesto SHA-256 de insumos copiados e base | Passou | `manifesto-insumos-sha256.json` |
| Build local dos 4 Dockerfiles do CI (`api`, `worker`, `web`, `backup`) | Passou | `build-{api,worker,web,backup}.log` |
| Manifestos OCI locais reais e distinção de hashes (snapshot original) | Passou | `inventario-oci-e-rootfs.json` |
| Ausência inspecionada de `orjson` e `diskcache` nas 4 imagens | Passou | `inventario-oci-e-rootfs.json` |
| `filelock` efetivo `4.3.3` em `api`/`worker` (com pendência `4.2.11` em `models-requirements.txt`) | Passou (runtime) / Pendência em `models` | `inventario-oci-e-rootfs.json` |
| Varredura defensiva OSV-Scanner das 4 imagens (`build-images`) | **Falhou** (exit 1 nas 4) | `osv-scan-image-{api,worker,web,backup}.{txt,exit}` |
| Varredura OSV-Scanner dos lockfiles | Não executado nesta rodada (R4 conhecido: **Falhou**, ADR-0022) | `../relatorio-osv-lockfiles-r4.md` |
| Renderização local do Compose sem `build:` e refs digest coerentes | Passou | `compose-render-prova.json` |
| Publicação no GHCR, CI remoto, promoção e deploy | Não executado (fora do escopo autorizado) | — |

## 8. Próximos gates (decisões e ações necessárias)

1. **Correção da regressão em `packages/observability/src/training_observability/setup.py`** (em outro snapshot/frente) — necessária antes de gerar os digests definitivos de release.
2. **Decisão humana sobre vulnerabilidades nas 4 imagens-base (`osv-scan` de imagens em `Falhou`):** atualizar os digests fixados das imagens-base (`python:3.13.11-slim-bookworm`, `node:22.23.5-bookworm-slim`, `postgres:17.11-alpine`) e o pin `age=1.3.2-r1` (respeitando carência de 7 dias da ADR-0007 e regra 4) ou deliberar sobre o tratamento desses achados.
3. **Alinhamento de `apps/{api,worker}/models-requirements.txt` (`filelock==4.2.11` → `4.3.3`):** corrigir o pin do estágio `models` (sem exceção aprovada para versão vulnerável).
4. **Decisão estritamente humana sobre o CI e o gate `osv-scan`:** qualquer alteração em `.github/workflows/ci.yml` ou no scanner (por exemplo, desacoplar ou tratar o bloqueio de `osv-scan` dos lockfiles cobertos pela ADR-0022 para liberar `publish-candidates`/`promote-release`) é **estritamente uma decisão humana**.
5. **Revisão independente (provedor OpenAI)** desta prova e dos artefatos de prontidão.
6. **Gates humanos pendentes:** G3 dos casos pré-G3 excluídos desta cópia (`T-044`, `T-047`, `T-050`), aceite final **G4** da `T-046`, e autorização humana explícita para commit, push, CI remoto, publicação no GHCR (`publish-candidates`/`promote-release`) e deploy.
