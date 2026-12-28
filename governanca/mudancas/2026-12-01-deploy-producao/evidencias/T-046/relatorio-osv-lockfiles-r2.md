# T-046 — Aplicação do patch `cross-spawn` 7.1.1 e varredura OSV R2 dos lockfiles

- **Data:** 2026-12-07T14:31:48-03:00
- **Dispatch Orca:** `ctx_636119b3a465` (worker Google, papel `avaliacao-observabilidade`; revisão independente pendente: OpenAI)
- **Autorização humana registrada em `T-046.md`:** “Aplique o patch, rode a varredura e continue em loop” (escopo: atualizar apenas o bloco de `cross-spawn` em `apps/web/package-lock.json` para `7.1.1` e executar a varredura existente nos dois lockfiles; sem requisito novo, mudança de scanner ou supressão).
- **Referência de planejamento:** `/tmp/t046-osv-planejamento-hymf_7me/relatorio.txt`.

## 1. Patch aplicado

Aplicado exclusivamente via ferramenta de edição em `apps/web/package-lock.json` (bloco `packages["node_modules/cross-spawn"]`, linhas 3246–3250), alterando apenas os três campos `version`, `resolved` e `integrity`:

```diff
     "node_modules/cross-spawn": {
-      "version": "7.0.6",
-      "resolved": "https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.0.6.tgz",
-      "integrity": "sha512-uV2QOWP2nWzsy2aMp8aRibhi9dlzF5Hgh5SHaB9OiTGEyDTiJJyx0uy51QXdyWbtAHNua4XJzUKca3OzKUd3vA==",
+      "version": "7.1.1",
+      "resolved": "https://registry.npmjs.org/cross-spawn/-/cross-spawn-7.1.1.tgz",
+      "integrity": "sha512-5C1f5EJPk6MZcJQRmWrfv8T5Vo+9H/OIZTOJdrTAZlmQDeMdmZxMQD6IHJMkvmF253SajbDvJ8UHJy3xjj9tyA==",
       "dev": true,
       "license": "MIT",
```

JSON validado (`json.load` sem erros). Nenhum outro campo, pacote, arquivo de scanner, `.npmrc`, `uv.lock` ou mudança alheia na árvore de trabalho foi modificado.

## 2. Conferência de hashes (SHA-256)

| Arquivo | SHA-256 antes | SHA-256 depois | Estado |
| --- | --- | --- | --- |
| `apps/web/package-lock.json` | `1ef815f4db4278d68371aa253a69bbadb64f07e44891a91b4576e2cdfbd193b6` | `8fa40225439e4570ce0c7a04c780d39b1d63e94e7f4d30d805b8d5102eaa5440` | Alterado (3 campos) |
| `uv.lock` | `cfc7564ae1fe14679771202f7ceabc71240356816196842516ca5bbdab3b8cc4` | `cfc7564ae1fe14679771202f7ceabc71240356816196842516ca5bbdab3b8cc4` | Inalterado |
| `apps/web/.npmrc` | `f9b8d772bc0fdfb202f5d11cd1b93c94a7a1d074104c4347b846267e60fd8cd0` | `f9b8d772bc0fdfb202f5d11cd1b93c94a7a1d074104c4347b846267e60fd8cd0` | Inalterado |
| `apps/web/package.json` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` | `95b022879e45a011eca48432dcf7561b5d76bfda174039a8a0f21787a21c1591` | Inalterado |
| `.github/actions/osv-scan/action.yml` | `0b1d762cfd2c0a9610827ca5c054c8b5c446c718f7933ad7fdb40760e7079a27` | `0b1d762cfd2c0a9610827ca5c054c8b5c446c718f7933ad7fdb40760e7079a27` | Inalterado |
| `.github/workflows/ci.yml` | `061940c087b8e6c3e76e9a02848b28995fcdf7dffeb8865d14a9d0ca3e58b5ba` | `061940c087b8e6c3e76e9a02848b28995fcdf7dffeb8865d14a9d0ca3e58b5ba` | Inalterado |

O log histórico `evidencias/T-046/osv-scan-lockfiles.txt` (2026-12-04) foi preservado intacto.

## 3. Varredura OSV-Scanner OCI (execução única)

- **Comando executado (uma única vez, raiz do repositório, bind somente leitura):**
  ```sh
  docker run --rm --mount "type=bind,source=$(pwd),target=/work,readonly" --workdir /work --entrypoint /root/osv-scanner ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243 scan source --lockfile=uv.lock --lockfile=apps/web/package-lock.json
  ```
- **Captura integral:** `evidencias/T-046/osv-scan-lockfiles-r2.txt`
- **Pacotes varridos:** 243 em `uv.lock` e 525 em `apps/web/package-lock.json`.
- **Exit code:** `1` (`EXIT_CODE_OSV_SCAN=1`).
- **Resumo do scanner:** `Total 3 packages affected by 32 known vulnerabilities (0 Critical, 0 High, 6 Medium, 26 Low, 0 Unknown) from 2 ecosystems. 31 vulnerabilities can be fixed.`

### Diferenciação dos achados

1. **`cross-spawn` (`apps/web/package-lock.json`, npm, dev) — remediado na varredura R2 (0 achados):**
   - Na varredura original de 2026-12-04 (`7.0.6`), constavam `GHSA-ghv9-86vm-4v8m` (CVSS 9.2 Critical) e `GHSA-m6qr-m48x-3xhh` (CVSS 8.3 High), além de `GHSA-w3gc-668g-rf8f` publicado posteriormente em 2026-12-04 para `<=7.1.0`.
   - Com `7.1.1`, **nenhum** aviso para `cross-spawn` aparece na saída do OSV-Scanner. Críticas e Altas caíram para `0` e `0`.
2. **`diskcache` (`uv.lock`, PyPI) — permanece aberto e sem correção publicada:**
   - `PYSEC-2026-2447` / `GHSA-w8v5-vhqr-4h9v` (CVSS 5.2 Medium, versão `5.6.3`, `FIXED VERSION: --`).
   - Sem release corretiva publicada; nenhuma supressão ou exclusão de lockfile aplicada.
3. **Novos achados na base OSV desde 2026-12-04 (fora do escopo autorizado nesta execução; não tocados):**
   - `filelock` `4.2.11` (`uv.lock`, PyPI): 30 avisos (5 Medium CVSS 4.4–4.7; 25 Low CVSS 2.2–3.6; `FIXED VERSION` `4.2.12` / `4.3.0`).
   - `minimatch (dev)` `11.0.9` (`apps/web/package-lock.json`, npm): 1 aviso (`GHSA-3924-r96c-gp9w`, CVSS 3.7 Low; `FIXED VERSION` `11.0.10`).

## 4. Status exatos de evidência

- **Aplicação do patch mínimo de 3 campos (`cross-spawn` 7.0.6 → 7.1.1) e verificação de integridade/hashes:** `Passou`
- **Eliminação dos achados de `cross-spawn` no OSV-Scanner dos lockfiles:** `Passou` (0 achados para `cross-spawn` em `evidencias/T-046/osv-scan-lockfiles-r2.txt`)
- **Varredura OSV-Scanner agregada dos dois lockfiles (`uv.lock` + `apps/web/package-lock.json`):** `Falhou` (`EXIT_CODE_OSV_SCAN=1`; `diskcache` sem correção + novos achados `filelock` e `minimatch`)
- **Upgrade corretivo de `diskcache`:** `Bloqueado` (sem versão corrigida publicada no PyPI)
- **`npm ci`, lint, testes web, build, CI remoto, varredura dos 4 digests de imagens e deploy:** `Não executado` (fora do escopo desta execução; não alegar equivalência com `DEP-SUP-001` completo)

## 5. Governança e restrições

- Sem alteração em scanner, `.npmrc`, `uv.lock`, frontmatter de `T-046.md` ou mudanças alheias.
- Sem supressão de achados, sem commit, sem push e sem deploy.
- Encaminhado para revisão independente OpenAI.
