# T-055 R2 — Relatório de Correção dos Cinco Achados e Prova Focal Offline

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055` — Separar a elegibilidade de release do resultado bruto do OSV
- **Rodada:** `R2` (snapshot seletivo pós-parecer independente OpenAI `ctx_b2be62004b46`; R1 preservada intacta)
- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity via Orca, dispatch `ctx_b13a4064d13c`)
- **Revisão independente:** OpenAI/Codex (pendente sobre esta R2)
- **Gate G4:** Pendente (nenhuma integração, commit, push, merge, CI remoto, varredura real, publicação, promoção ou deploy)

---

## 1. Conferência de hashes SHA-256 (antes e depois)

### 1.1 Quatro arquivos congelados em G3 (intactos — 0 bytes alterados)

| Arquivo congelado | SHA-256 antes (G3) | SHA-256 depois (R2) | Estado |
| --- | --- | --- | --- |
| `casos-propostos/matriz-casos.md` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` | Intacto |
| `casos-propostos/dep-sup-002-resultado-bruto.md` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` | Intacto |
| `casos-propostos/dep-sup-003-elegibilidade-lockfiles.md` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` | Intacto |
| `casos-propostos/dep-sup-004-prova-ausencia-digest.md` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` | Intacto |

### 1.2 Arquivos alterados no escopo autorizado T-055

| Arquivo | SHA-256 antes (snapshot R1) | SHA-256 depois (R2) |
| --- | --- | --- |
| `.github/workflows/ci.yml` | `590c0286640796bf104f15f25b8d300e9bc3d4b213c5df8715804effd6c2a63f` | `1ae644916dddf6d29ba85ba5b98c83f33669ee9fd69853ff555f246db1e629ea` |
| `.github/actions/osv-scan/action.yml` | `1d186b7cddf80a3db2ae08e3fe0468fba2b3c27f866f93bb0689f0bc73b020c7` | `eb9a65fe1276487dd55e139ce76b34208a2f074f07ff30a7268829a25f7457e0` |
| `.github/scripts/osv_release_gate.py` | `f496c6e468963d4b60f6cde424a5e70d34f4e2792d67003ca09a4a4622fc8817` | `d2744186145cee3b71ead15d5962300e5b1936929d918f4344e47636f80e98bb` |
| `infra/tests/test_dep_sup_t055_gate.py` | `b1e5ccd7d488c241b160eface1ccc56a1754e5a0898988cf6d6d9f8b38d2772d` | `4fd8bc75ec444ca9cf3e632fe5a20d806a9c41b7036a96526e2749eedc48c8d4` |

### 1.3 Novos artefatos de prova R2

| Artefato | SHA-256 |
| --- | --- |
| `evidencias/T-055/r2/focal-offline-output.txt` | `acac01dca1265576d7996fdeb4e7a3a567e1348c7e3e2a27da2d18cde788fd46` |
| `evidencias/T-055/r2/focal-offline-junit.xml` | `cff5b67f4481218846cc6f0a462ecabe38b67ce027613f1e5a2fdc5443764650` |
| `evidencias/T-055/r2/focal-offline-exit.txt` | `b220a69a0e9379862c78446d272f7a5d5074e39376e3251b33387fa40932752c` |
| `evidencias/T-055/r2/relatorio-focal-offline.md` | este arquivo |

Nenhum arquivo da R1, de `tarefas/T-055.md`, de C5/C6 (`infra/tests/test_dep_aud_sup_borda_ci.py`), lockfiles, Dockerfiles ou código de produto foi alterado.

---

## 2. Correções aplicadas aos cinco achados do parecer OpenAI (`ctx_b2be62004b46`)

1. **Achado 1 — Conclusão e completude (`DEP-SUP-002`, `DEP-SUP-003`):**
   - Parser JSON estrito (`parse_strict_json_bytes` com `object_pairs_hook`) rejeitando chaves duplicadas em todos os JSONs (`report.json`, metadados, provas e descritores OCI).
   - Rejeição explícita de `results: null` e de `results: []` sem fontes; o avaliador exige que **ambos** os lockfiles (`uv.lock` e `apps/web/package-lock.json`) constem em `report.json["results"]` com `source.type == "lockfile"` e `packages` lista válida, sem depender isoladamente do marcador de extração `Scanned ...`.
   - Exigência da chave `vulnerabilities` (lista explícita) em cada item de `packages[]` e validação estrita de coerência bidirecional entre `vulnerabilities` e `groups` (rejeita `groups` vazio com `vulnerabilities` não vazio, `groups` não vazio com `vulnerabilities` vazio, IDs em `groups` fora de `vulnerabilities` ou mistura de canônicos).
   - Conferência estrita de `scanner_image == PINNED_OSV_SCANNER_IMAGE` e busca recursiva de `osv-scanner.toml` em toda a árvore do repositório (não apenas na raiz).
   - Captura separada de `raw-stderr.txt` e detecção real de erros operacionais em `raw-output.txt`/`raw-stderr.txt` mesmo com exit `0` ou `1`, sem depender de flag autodeclarada.
2. **Achado 2 — Bruto isolado do canal de comandos do runner (`DEP-SUP-002`):**
   - `.github/actions/osv-scan/action.yml` redireciona sempre `stdout` e `stderr` de `/root/osv-scanner` para arquivos (com `raw-output-file` e `raw-stderr-file`, ou `/tmp/osv-scanner-raw.out` se omitidos), removendo completamente `cat "$RAW_FILE"` e `::stop-commands::`, e emite no log do runner apenas uma linha estruturada fixa (`osv-scan-action: completed exit_code=<rc>`), preservando o código de saída real.
   - `build-images` passa a gravar e publicar os brutos da varredura de imagem como artefato isolado (`build-image-scan-${{ matrix.name }}`, `if: always()`), mantendo o scan estrito e sem `continue-on-error`.
   - `osv_release_gate.py` sanitiza qualquer string emitida em stdout/summary contra sequências `::` e caracteres de controle.
3. **Achado 3 — Cadeia de descritores OCI, camadas e inventário (`DEP-SUP-004`):**
   - `publish-candidates` coleta os descritores OCI brutos via `docker buildx imagetools inspect --raw` (`descriptors/root.json` e `descriptors/manifest-<os>-<arch>.json` para cada plataforma executável do índice, filtrando apenas manifestos de atestação `unknown/unknown`).
   - `_verify_descriptor_chain_and_extract_tar_layers` verifica criptograficamente `image_digest == sha256(root.json) -> manifest(s) executável(is) -> config_digest -> rootfs.diff_ids` (descompactando gzip quando aplicável) contra o `.tar` efetivamente varrido pelo OSV e inspecionado para ausência, suportando layouts Docker (`manifest.json`) e OCI (`index.json` + `blobs/sha256/...`), rejeitando ambiguidade (`len != 1`) e rejeitando índices multi-arch com plataformas executáveis sem cobertura completa.
   - `_reconstruct_final_filesystem_from_layers` aplica semântica válida de camadas OCI: whiteouts (`.wh..wh..opq` e `.wh.<alvo>`) da camada `i` afetam **somente** camadas anteriores `0..i-1`, nunca ocultando arquivos adicionados na própria camada `i`.
   - Além de caminhos de módulos/bibliotecas/wheels, `_inspect_metadata_files_for_forbidden_packages` inspeciona o conteúdo real de `METADATA`, `PKG-INFO`, `top_level.txt`, `RECORD`, `.pth` e `.egg-link` (normalização PEP 503) para detectar `orjson` e `diskcache`.
4. **Achado 4 — Isolamento por serviço, brutos e consumo (`DEP-SUP-004`):**
   - `promote-release` removeu `merge-multiple: true` para `image-evidence-*` e passou a baixar cada serviço em subdiretório isolado (`evidence/images/{api,worker,web,backup}`).
   - `seal_image_scan_evidence` valida estritamente o JSON do relatório OSV de imagem (sem ignorar elementos de tipo incompatível), verifica `scanner_image`, `scanner_args`, erros operacionais nos logs brutos e grava `archive_sha256` e `artifacts`.
   - `evaluate_promotion_gate` exige subdiretório isolado por serviço (rejeita arquivos soltos na raiz), revalida todos os brutos no consumo (`exit-code.txt`, `raw-output.txt`, `raw-stderr.txt`, `osv-image-report.json` re-parseado com JSON estrito e `0` vulnerabilidades, `descriptors/root.json` e `descriptors/manifest-*.json`) e exige `scan_doc["archive_sha256"] == proof_doc["archive_sha256"]`.
5. **Achado 5 — Consumo dos exatos quatro digests canônicos validados (`DEP-SUP-004`, `CS-047`):**
   - `verify-promotion` (`id: verify_promotion`) emite os 4 digests canônicos validados em `$GITHUB_OUTPUT` (`api_digest`, `worker_digest`, `web_digest`, `backup_digest`) exclusivamente quando `allowed=true`.
   - O passo de promoção em `promote-release` declara `ENFORCE_VALIDATED_DIGESTS: "true"` e recebe `VALIDATED_{API,WORKER,WEB,BACKUP}_DIGEST` diretamente de `steps.verify_promotion.outputs.*`, consumindo-os sem reler nem normalizar `digests/digest-*.txt` antes de chamar `docker buildx imagetools create`. O ramo `else` (somente quando `ENFORCE_VALIDATED_DIGESTS` não está definido) preserva o teste histórico isolado C5/C6 sem alterar nem relaxar seu oráculo.

---

## 3. Prova focal offline R2

- **Intérprete:** `/usr/bin/python3` (Python 3.14.4 já instalado; zero `uv sync`, zero instalação, zero rede, zero acesso a `.env`/credenciais/Docker/GHCR/scanner real).
- **Comando:** `/usr/bin/python3 -m unittest discover -s infra/tests -p test_dep_sup_t055_gate.py -v` (executado via harness JUnit gravando `focal-offline-output.txt`, `focal-offline-junit.xml` e `focal-offline-exit.txt`).
- **Nota de transparência:** na primeira execução da focal R2, 2 testes (`CS-033` e `R2_achado5`) falharam por um falso positivo real em `.github/scripts/osv_release_gate.py` (`"-c"` em `FORBIDDEN_SCANNER_FLAGS` casava como substring no nome `.osv-candidate-<svc>.tar`). Corrigiu-se o bug em `_has_forbidden_scanner_flag` (flags `-*` comparadas apenas como token exato ou prefixo `flag=`), e a execução focal final fechou verde.
- **Código de saída:** `0` (`evidencias/T-055/r2/focal-offline-exit.txt`)
- **Resultado:** `56` testes executados, `0` falhas, `0` erros (`0.660s`).

---

## 4. Matriz achado/caso → requisito → status literal e referência

| Achado / Caso | Requisito | Método | Status literal | Referência |
| --- | --- | --- | --- | --- |
| `CS-001`–`CS-006` | `DEP-SUP-002` | Prova focal offline R2 | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| `CS-007`–`CS-032` | `DEP-SUP-003` | Prova focal offline R2 | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| `CS-033`–`CS-050` | `DEP-SUP-004` | Prova focal offline R2 | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Achado 1 (`test_R2_achado1_*`) | `DEP-SUP-002`, `DEP-SUP-003` | Oráculo causal offline R2 | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Achado 2 (`test_R2_achado2_*`) | `DEP-SUP-002` | Oráculo causal offline R2 (shell real da action) | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Achado 3 (`test_R2_achado3_*`) | `DEP-SUP-004` | Oráculo causal offline R2 (cadeia OCI, whiteouts, METADATA) | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Achado 4 (`test_R2_achado4_*`) | `DEP-SUP-004` | Oráculo causal offline R2 (isolamento, brutos no consumo) | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Achado 5 (`test_R2_achado5_*`) | `DEP-SUP-004` | Oráculo causal offline R2 (passagem real de digests validados) | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Contrato CI/Action + shell isolado | `DEP-SUP-002`, `DEP-SUP-003`, `DEP-SUP-004` | Contrato local com dublê (`test_ci_workflow_e_action_*`) | `Passou` | `evidencias/T-055/r2/focal-offline-output.txt`, `focal-offline-junit.xml` |
| C5/C6 histórico direto (`infra/tests/test_dep_aud_sup_borda_ci.py`) | `DEP-SUP-001` (regressão C5/C6) | Execução direta do arquivo histórico | `Não executado` | Motivo: `pytest` não instalado no `/usr/bin/python3` do sistema e `uv sync` é proibido nesta worktree seletiva (sem alegar equivalência com o teste local) |
| Prova operacional remota (scanner v2.7.1 real, CI remoto, 4 digests no GHCR, SBOM/proveniência, promoção) | `DEP-SUP-002`, `DEP-SUP-003`, `DEP-SUP-004` | Execução operacional em CI/GHCR | `Bloqueado` | Motivo: recorte offline sem scanner real, Docker daemon, GHCR ou CI remoto (`evidencias/T-055/dependencia-t046.md`) |

---

## 5. Limites da prova e lacunas documentadas

1. **Contrato operacional do OSV-Scanner v2.7.1 em `--format=json` para alvos sem achados:** sem executar o binário real `ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659...` (proibido nesta etapa offline), não é possível comprovar operacionalmente se a versão fixada emite entradas em `results[]` para lockfiles com `0` vulnerabilidades sem flags adicionais. Em conformidade com a regra fail-closed, **não** foi inventada flag nem semântica não comprovada do scanner: o verificador exige ambos os lockfiles em `report.json["results"]` e bloqueia caso algum alvo limpo seja omitido até verificação operacional no runner real.
2. **Provas operacionais de imagem e registro:** build real, `imagetools inspect --raw` contra o GHCR, preservação de atestações SBOM/proveniência após `imagetools create` e aprovação dos 4 scans reais de imagem (histórico T-046 `Falhou`) permanecem `Bloqueado` nesta etapa offline.
3. **C5/C6 histórico e validador de governança:** `infra/tests/test_dep_aud_sup_borda_ci.py` permanece `Não executado` nesta worktree seletiva por ausência de `pytest` pré-instalado (sem `uv sync`); `uv run validar-governanca` não foi executado na worktree seletiva conforme instrução (execução reservada ao checkout completo pelo coordenador).
4. **Revisão independente e G4:** revisão independente OpenAI sobre a R2 e aceite humano G4 continuam pendentes; nenhuma integração foi feita.
