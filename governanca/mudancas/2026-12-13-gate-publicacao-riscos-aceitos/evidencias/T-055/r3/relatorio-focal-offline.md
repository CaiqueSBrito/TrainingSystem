# T-055 R3 — Relatório de Correção dos Remanescentes da Revisão Independente e Prova Focal Offline

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055` — Separar a elegibilidade de release do resultado bruto do OSV
- **Rodada:** `R3` (snapshot seletivo pós-parecer independente OpenAI R2 `ctx_96ad0c53c0ab`; R1 e R2 permanecem reprovadas, isoladas e sem reclassificação)
- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity via Orca, dispatch `ctx_57520c1d43d4`, `task_23166b56f87c`)
- **Revisão independente:** OpenAI/Codex (pendente sobre esta R3; este relatório não constitui parecer de aprovação própria)
- **Gate G4:** Pendente (nenhuma integração, commit, push, merge, CI remoto, varredura real, publicação, promoção ou deploy)

---

## 1. Conferência de hashes SHA-256 (antes e depois)

### 1.1 Quatro arquivos congelados em G3 (intactos — 0 bytes alterados)

| Arquivo congelado | SHA-256 antes (G3) | SHA-256 depois (R3) | Estado |
| --- | --- | --- | --- |
| `casos-propostos/matriz-casos.md` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` | Intacto |
| `casos-propostos/dep-sup-002-resultado-bruto.md` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` | Intacto |
| `casos-propostos/dep-sup-003-elegibilidade-lockfiles.md` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` | Intacto |
| `casos-propostos/dep-sup-004-prova-ausencia-digest.md` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` | Intacto |

### 1.2 Arquivos alterados no recorte autorizado T-055

| Arquivo | SHA-256 antes (snapshot R2) | SHA-256 depois (R3) |
| --- | --- | --- |
| `.github/workflows/ci.yml` | `1ae644916dddf6d29ba85ba5b98c83f33669ee9fd69853ff555f246db1e629ea` | `197c7a6dd0aad7d45d88930a9d5f17683586868f5a75ed0adefd0d62252eb276` |
| `.github/actions/osv-scan/action.yml` | `eb9a65fe1276487dd55e139ce76b34208a2f074f07ff30a7268829a25f7457e0` | `33b7839adaa5d610b121895c3d08b94119a5fe0098c52a2289c4b6d09e0fd830` |
| `.github/scripts/osv_release_gate.py` | `d2744186145cee3b71ead15d5962300e5b1936929d918f4344e47636f80e98bb` | `a6e916a047445321d1672ae9f314ee7b4965e8d034057eb43fc925ee288b90c9` |
| `infra/tests/test_dep_sup_t055_gate.py` | `4fd8bc75ec444ca9cf3e632fe5a20d806a9c41b7036a96526e2749eedc48c8d4` | `0bcf2d8e1e9425459cdf1e83d6108a321fd4911a7f75046cc3db8109cd60166e` |

### 1.3 Novos artefatos de prova R3

| Artefato | SHA-256 |
| --- | --- |
| `evidencias/T-055/r3/focal-offline-output.txt` | `bf92f30b665acb9dc45dc8eea23cc6f9d9bce81bd01d174b12457d6a759f5554` |
| `evidencias/T-055/r3/focal-offline-junit.xml` | `5fb96ce014028328418fb6e8fd43046b3c78a07b98642905434f8d5f618fb846` |
| `evidencias/T-055/r3/focal-offline-exit.txt` | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |
| `evidencias/T-055/r3/relatorio-focal-offline.md` | este arquivo |

Nenhum arquivo de R1, de R2, de `tarefas/T-055.md`, de C5/C6 histórico (`infra/tests/test_dep_aud_sup_borda_ci.py`), dos quatro Markdown G3, de Dockerfiles, de lockfiles ou de código de produto foi alterado.

---

## 2. Correções defensivas aplicadas aos quatro remanescentes da R2

1. **Remanescente 1 — Decisão canônica invariável (`DEP-SUP-004`):**
   - Removido completamente `ENFORCE_VALIDATED_DIGESTS` e o ramo `else` que relia `digests/digest-*.txt` no passo de promoção em `.github/workflows/ci.yml`.
   - Toda execução do shell capaz de chamar `docker buildx imagetools create` exige invariavelmente: `PROMOTION_DECISION_ALLOWED == "true"`, `COMMIT_SHA` (40 hex), `RUN_ID` e `RUN_ATTEMPT` preenchidos, os quatro `VALIDATED_{API,WORKER,WEB,BACKUP}_DIGEST` em formato `sha256:<64 hex>` e verificação criptográfica do artefato selado `evidence/promotion-decision.json` (+ `.sha256`) via novo subcomando `verify-promotion-decision`, confirmando `allowed == true`, `binding` (`commit_sha`, `run_id`, `run_attempt`) e igualdade exata dos quatro digests antes de qualquer efeito.
   - **Incompatibilidade explícita com o positivo isolado C5/C6 histórico:** o teste histórico `infra/tests/test_dep_aud_sup_borda_ci.py` extrai o shell de promoção e o executa apenas com `digests/digest-*.txt` e Docker dublado, sem decisão canônica nem contexto da execução. Por conflito direto com a guarda invariável exigida, o teste histórico **não** foi editado, **não** foi mantido ramo permissivo e **não** foi executado para confirmar conflito previsível. Todos os seus invariantes (quatro digests, validação completa antes da primeira escrita, promoção via `imagetools create` sem rebuild e negativos com zero chamadas) estão preservados nos oráculos T-055 (`test_ci_workflow_e_action_preservam_contrato_t055_e_c5_c6`, `test_R2_achado5_*` e `test_R3_remanescente1_*`).
2. **Remanescente 2 — Completude verificável (`DEP-SUP-002`, `DEP-SUP-003`):**
   - `.github/actions/osv-scan/action.yml` passou a aceitar `invocation-file` e gravar diretamente da execução da action (`scanner_image` fixado, `scanner_args`, `exit_code`, `workdir`, `completed=true`), integrado nas três chamadas em `.github/workflows/ci.yml`.
   - `raw-stderr.txt` (inclusive com 0 bytes) e `invocation.txt` tornaram-se estritamente obrigatórios com selo SHA-256 na selagem e na avaliação de lockfiles e imagens.
   - Em `evaluate_lockfiles_evidence`, rejeitam-se coleções vazias (`packages: []`) e extrações com `0` pacotes, e a decisão separa estruturalmente `invocation`, `target_completeness` por alvo (`uv.lock`, `apps/web/package-lock.json`), `raw_scan` e `eligibility`.
   - Não foi implementado caminho otimista para alvos limpos: o formato JSON real do OSV-Scanner v2.7.1 para alvos sem achados e a conclusão remota por alvo permanecem **Bloqueado** offline.
3. **Remanescente 3 — Isolamento total de brutos e diagnósticos (`DEP-SUP-002`):**
   - Em `.github/workflows/ci.yml` (`publish-candidates`), o upload de `image-evidence-${{ matrix.name }}` passou a rodar com `if: ${{ !cancelled() && steps.publish.outcome == 'success' }}` após a remoção do `.tar`, preservando brutos e descritores em artefato isolado inclusive em falha do scan candidato, enquanto `digest-*` permanece condicional ao sucesso e o exit real do scanner continua bloqueando o job.
   - Todos os CLIs em `.github/scripts/osv_release_gate.py` (`evaluate-lockfiles`, `list-executable-manifests`, `seal-image-evidence`, `verify-promotion`, `verify-promotion-decision`) passaram a emitir no `stdout` exclusivamente estados, códigos, contagens e valores canônicos validados sob controle da aplicação. `_write_lockfile_summary` emite apenas estados, contagens e constantes da `ADR_0022_ACCEPTED`, mantendo detalhes externos nos artefatos selados.
   - `main()` captura exceções e emite no `stderr` somente JSON controlado com `error_code` interno (sem traceback nem `str(exc)` derivado de entrada externa), preservando exit code `!= 0`.
4. **Remanescente 4 — Prova por imagem e revalidação no consumo (`DEP-SUP-004`):**
   - `_verify_descriptor_chain_and_extract_tar_layers` valida equivalência criptográfica (`config_bytes` idênticos e `diff_ids` na mesma ordem) quando `manifest.json` e `index.json` coexistem no mesmo `.tar`, recusando representações conflitantes.
   - `_reconstruct_final_filesystem_from_layers` modela tipos reais (`dir`, `reg`, `sym`, `lnk`, `other`), resolve symlinks e hardlinks com proteção contra ciclos e escape da raiz, inspeciona conteúdo de metadados apontados por links e declara **inspeção inconclusiva** (falha fechada) para metadados relevantes acima de `METADATA_MAX_BYTES`/ilegíveis, links críticos quebrados/cíclicos/fora da raiz ou entradas não-regulares em áreas críticas de pacotes/metadados.
   - `_parse_and_count_image_osv_report` rejeita `results: []`, `packages: []` e entradas sem `source.path`/`source.type`/`package.name`/`package.version`.
   - `inspect_candidate_image_absence` persiste `descriptors/config.json` bruto verificado e grava o inventário selado `inventory-<svc>.json` (+ `.sha256`).
   - `_verify_service_descriptor_chain_at_consumption` reabre e revalida no consumo `descriptors/root.json`, manifestos executáveis, `descriptors/config.json` bruto (inclusive no ramo de manifesto único), plataforma real, `rootfs.diff_ids`, contagem de camadas e o inventário selado `inventory-<svc>.json` (conferindo cobertura de metadados relevantes e re-executando os padrões proibidos sobre `paths` e `resolved_links` no consumidor).
5. **Isolamento de oráculos inertes em `infra/tests/test_dep_sup_t055_gate.py`:**
   - Corrigidas as fixtures inertes de `CS-003` (verifica preservação do artefato de 6 avisos), `CS-010`, `CS-011`, `CS-017 A` (mantém `groups` coerente na mutação para isolar a regra específica), `CS-044` (isola divergência de `image_name`) e `test_R2_achado3_*` (adiciona subcaso real de camada adulterada).

---

## 3. Prova focal offline única pós-patch (R3)

- **Intérprete:** `/usr/bin/python3` já instalado no ambiente (zero `uv run`, zero `uv sync`, zero instalação, zero rede, zero Docker, zero segredos, zero scanner real).
- **Execução:** única execução pós-patch sobre `infra/tests/test_dep_sup_t055_gate.py`, gravando `focal-offline-output.txt`, `focal-offline-junit.xml` e `focal-offline-exit.txt` (sem repetição).
- **Código de saída:** `0` (`evidencias/T-055/r3/focal-offline-exit.txt`)
- **Resultado:** `60` testes executados, `0` falhas, `0` erros, `0` skips (`0.890s`).

---

## 4. Matriz de remanescentes e casos → requisito → status literal e referência

| Item / Caso | Requisito | Método | Status literal | Referência |
| --- | --- | --- | --- | --- |
| `CS-001`–`CS-006` | `DEP-SUP-002` | Prova focal offline R3 (única) | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| `CS-007`–`CS-032` | `DEP-SUP-003` | Prova focal offline R3 (única) | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| `CS-033`–`CS-050` | `DEP-SUP-004` | Prova focal offline R3 (única) | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Remanescente 1 — Decisão canônica invariável (`test_ci_workflow_*`, `test_R2_achado5_*`, `test_R3_remanescente1_*`) | `DEP-SUP-004` | Oráculo causal offline R3 | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Remanescente 2 — Completude (`test_R2_achado1_*`, `test_R3_remanescente2_*`) | `DEP-SUP-002`, `DEP-SUP-003` | Oráculo causal offline R3 | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Remanescente 3 — Isolamento (`test_R2_achado2_*`, `test_R3_remanescente3_*`) | `DEP-SUP-002` | Oráculo causal offline R3 | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| Remanescente 4 — Prova por imagem e consumo (`test_R2_achado3_*`, `test_R2_achado4_*`, `test_R3_remanescente4_*`) | `DEP-SUP-004` | Oráculo causal offline R3 | `Passou` | `evidencias/T-055/r3/focal-offline-output.txt`, `focal-offline-junit.xml` |
| C5/C6 histórico direto (`infra/tests/test_dep_aud_sup_borda_ci.py`) | `DEP-SUP-001` (histórico) | Não executado na R3 | `Não executado` | Motivo: não executado conforme instrução R3; o caso positivo isolado entra em conflito esperado com a guarda invariável de decisão canônica (preservando os invariantes nos oráculos T-055) |
| Validador de governança (`uv run validar-governanca`) | Governança | Não executado na worktree seletiva | `Não executado` | Motivo: proibido executar `uv run`/validador no snapshot seletivo (reservado ao checkout completo pelo coordenador) |
| Formato JSON real do OSV-Scanner v2.7.1 para alvos limpos (lockfiles e imagens) e conclusão remota por alvo | `DEP-SUP-002`, `DEP-SUP-003`, `DEP-SUP-004` | Execução operacional com scanner fixado | `Bloqueado` | Motivo: sem scanner real, rede, Docker daemon ou runner real nesta etapa offline; gate falha fechado sem caminho otimista |
| Prova operacional por 4 digests no GHCR, proveniência de artefatos no runner, retenção de SBOM/proveniência e verificação do `.tar` real | `DEP-SUP-004` | Execução operacional em CI/GHCR | `Bloqueado` | Motivo: sem CI remoto, GHCR, runner real ou 4 scans de imagem aprovados (`evidencias/T-055/dependencia-t046.md`; R1/R2 permanecem reprovadas e isoladas) |

---

## 5. Limites documentados e preservação de R1/R2

1. **R1 e R2 preservadas:** os resultados e pareceres independentes de R1 (`evidencias/T-055/revisao-openai.md`) e R2 (`evidencias/T-055/r2/revisao-openai.md`) permanecem inalterados, reprovados e isolados.
2. **Formato JSON do OSV v2.7.1 para alvos limpos (`Bloqueado`):** sem executar a imagem fixada `ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659...`, não há demonstração offline de que `--format=json` emita `results[]` não vazios com `packages[]` não vazios para lockfiles ou imagens com zero vulnerabilidades. O gate mantém postura fail-closed e bloqueia coleções vazias até comprovação operacional compatível com o pin.
3. **Fronteira física do `.tar` no consumo (`Bloqueado` operacionalmente):** como `.osv-candidate-<svc>.tar` é removido antes do upload por tamanho, o consumidor revalida criptograficamente `descriptors/root.json`, manifestos executáveis, `descriptors/config.json`, plataforma real, `rootfs.diff_ids` e o inventário selado `inventory-<svc>.json` (re-checando padrões proibidos e cobertura de metadados), mas a proveniência do artefato entre jobs no runner real e a concordância do OSV real com o `.tar` permanecem `Bloqueado` até execução operacional em CI remoto.
4. **Conflito do caso positivo isolado C5/C6 histórico:** a guarda invariável de promoção exige decisão canônica positiva e os quatro digests vinculados à execução em qualquer invocação do shell; assim, o caso positivo isolado de `infra/tests/test_dep_aud_sup_borda_ci.py` (que invoca o shell sem decisão) é estruturalmente incompatível e permanece não editado.
