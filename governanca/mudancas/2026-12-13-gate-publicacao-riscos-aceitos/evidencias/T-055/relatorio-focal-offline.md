# T-055 — Relatório da Implementação e Prova Focal Offline

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055` — Separar a elegibilidade de release do resultado bruto do OSV
- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity via Orca)
- **Revisão independente:** OpenAI/Codex (pendente)
- **Gate G4:** Pendente (sem commit, push, merge, CI remoto, varredura real, publicação, promoção ou deploy)

## 1. Conferência de hashes (antes e depois)

Os 4 arquivos de casos congelados em G3 permaneceram **intactos** (0 bytes alterados):

| Arquivo | SHA-256 (congelado G3 = final) |
| --- | --- |
| `casos-propostos/matriz-casos.md` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` |
| `casos-propostos/dep-sup-002-resultado-bruto.md` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` |
| `casos-propostos/dep-sup-003-elegibilidade-lockfiles.md` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` |
| `casos-propostos/dep-sup-004-prova-ausencia-digest.md` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` |

Baseline de CI conferido antes da edição (bate 100% com `dependencia-t046.md`):

- `.github/workflows/ci.yml` antes: `061940c087b8e6c3e76e9a02848b28995fcdf7dffeb8865d14a9d0ca3e58b5ba` → depois: `590c0286640796bf104f15f25b8d300e9bc3d4b213c5df8715804effd6c2a63f`
- `.github/actions/osv-scan/action.yml` antes: `0b1d762cfd2c0a9610827ca5c054c8b5c446c718f7933ad7fdb40760e7079a27` → depois: `1d186b7cddf80a3db2ae08e3fe0468fba2b3c27f866f93bb0689f0bc73b020c7`

Arquivos novos criados exclusivamente no escopo autorizado:

- `.github/scripts/osv_release_gate.py` (`f496c6e468963d4b60f6cde424a5e70d34f4e2792d67003ca09a4a4622fc8817`)
- `infra/tests/test_dep_sup_t055_gate.py` (`b1e5ccd7d488c241b160eface1ccc56a1754e5a0898988cf6d6d9f8b38d2772d`)
- `governanca/mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/focal-offline-output.txt`
- `governanca/mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/focal-offline-junit.xml`
- `governanca/mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/relatorio-focal-offline.md`

## 2. Resumo da implementação

1. **Verificador e selador fail-closed (`.github/scripts/osv_release_gate.py`)** — biblioteca padrão Python 3 (zero dependência nova):
   - **DEP-SUP-002:** preserva saída original (`raw-output.txt`, `report.json`), código de saída real (`exit-code.txt`) e status bruto (`Passou`/`Falhou`) separadamente do veredito (`elegível sem exceção`, `elegível por exceção`, `bloqueado`). Bloqueia supressão (`--config`, `--ignore`, `osv-scanner.toml`) ou omissão de lockfile. Trata relatórios/provas estritamente como dados inertes (sem `eval`, shell, interpolação de templates ou comandos de runner em `GITHUB_OUTPUT`/`GITHUB_STEP_SUMMARY`).
   - **DEP-SUP-003:** exige selo SHA-256 íntegro, `commit_sha`, `run_id`, `run_attempt` e hashes SHA-256 reais de `uv.lock` e `apps/web/package-lock.json`; confirma ambos os lockfiles na saída bruta do scanner (sem presumir emissão de `results` para alvo limpo); distingue erro operacional (`exit_code not in (0, 1)` ou flag explícita) e inconsistência `exit_code × achados`; aceita apenas `exit 0 + 0 achados` ou `exit 1 + conjunto exato das 5 associações canônicas da ADR-0022` (com suporte seguro aos aliases documentados na ADR-0022 e rejeição de camuflagem, subconjuntos, duplicações ambíguas, troca de pacote/versão/lockfile).
   - **DEP-SUP-004:** inspeciona diretamente as camadas do archive `.tar` do candidato final (`docker save` puxado por `@digest`, respeitando whiteouts OCI `.wh.`) para provar ausência de `orjson` e `diskcache`; sela `absence-proof-<svc>.json` e `image-scan-<svc>.json` vinculados a `(image_name, image_digest, commit_sha, run_id, run_attempt, image_stage=final, source_kind=ci_candidate_digest)`; rejeita atomicamente o conjunto inteiro se qualquer uma das 4 imagens (`api`, `worker`, `web`, `backup`), sua varredura, sua prova de ausência, a elegibilidade `DEP-SUP-003` ou qualquer gate pré-existente falhar.
2. **Action OCI (`.github/actions/osv-scan/action.yml`)**: mantém a imagem `ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659...` e invocação direta de `/root/osv-scanner` sem `exit_code_redirect.sh`, adicionando apenas entradas opcionais `exit-code-file` e `raw-output-file` (com `::stop-commands::` em `GITHUB_ACTIONS` para evitar interpretação de comandos de runner) e devolvendo exatamente o `rc` original.
3. **Workflow (`.github/workflows/ci.yml`)**:
   - `osv-scan` mantém o passo do scanner sem `continue-on-error` (resultado bruto visível e status real `Falhou` em exit 1), avalia a elegibilidade em passo separado (`if: always()`) e publica o artefato selado `osv-lockfiles-evidence`.
   - `publish-candidates` mantém `needs: [governanca, python-tests, web, osv-scan, build-images]`, exige `push` em `refs/heads/main`, todos os demais gates em `success`, `needs.osv-scan.outputs.eligibility` válido, revalida criptograficamente `osv-lockfiles-evidence` (`--require-eligible`) antes de construir/publicar, preserva SBOM/proveniência e varredura estrita do candidato puxado por digest, e gera/sela `image-scan-*` e `absence-proof-*` antes do upload.
   - `promote-release` executa `verify-promotion` **antes** do passo `imagetools create`, preservando integralmente o passo shell validado pelo teste histórico C5/C6.

## 3. Prova focal offline executada (execução única)

- **Ambiente:** `/usr/bin/python3` (Python 3.14.4 já instalado, sem `uv sync`, sem rede, sem Docker/GHCR/scanner real, diretórios temporários isolados).
- **Comando único:** `python3 - <<'PY' ...` executando `unittest` sobre `infra/tests/test_dep_sup_t055_gate.py` com gravação de saída bruta e JUnit XML.
- **Código de saída:** `0`
- **Resultado:** `51` testes executados, `0` falhas, `0` erros (`0.329s`).
- **Contagem por requisito / CS-ID:**
  - `DEP-SUP-002` (`CS-001`–`CS-006`): **6/6** (`Passou`)
  - `DEP-SUP-003` (`CS-007`–`CS-032`): **26/26** (`Passou`)
  - `DEP-SUP-004` (`CS-033`–`CS-050`): **18/18** (`Passou`)
  - Contrato real `.github/workflows/ci.yml`, `.github/actions/osv-scan/action.yml` e passo isolado de promoção C5/C6: **1/1** (`Passou`)

## 4. Tabela de evidências (Requisito → Status literal → Arquivo)

| Requisito | Método | Status literal | Arquivo de evidência |
| --- | --- | --- | --- |
| `DEP-SUP-002` | Prova focal offline `CS-001`–`CS-006` | `Passou` | `evidencias/T-055/focal-offline-output.txt`, `evidencias/T-055/focal-offline-junit.xml` |
| `DEP-SUP-003` | Prova focal offline `CS-007`–`CS-032` | `Passou` | `evidencias/T-055/focal-offline-output.txt`, `evidencias/T-055/focal-offline-junit.xml` |
| `DEP-SUP-004` | Prova focal offline `CS-033`–`CS-050` | `Passou` | `evidencias/T-055/focal-offline-output.txt`, `evidencias/T-055/focal-offline-junit.xml` |
| `DEP-SUP-004` | Evidência operacional remota por digest candidato (4 imagens no GHCR na mesma execução/revisão) | `Bloqueado` | `evidencias/T-055/dependencia-t046.md` (motivo: prova offline sem CI remoto, sem GHCR e sem 4 digests candidatos publicados; T-046 segue bloqueada) |

## 5. Conflitos e lacunas

- **Conflitos com casos históricos (C5/C6 / `test_dep_ci_workflow.py`):** nenhum conflito de contrato. O passo `verify-promotion` foi posicionado **antes** do passo `imagetools create` em `promote-release`, mantendo o trecho shell de validação dos 4 digests e o grafo `needs` compatíveis com C5/C6.
- **Lacuna de ambiente local nesta worktree:** a worktree não possui `.venv` pré-instalado (e sincronizar dependências é proibido nesta etapa), portanto `pytest` e `httpx` não estavam disponíveis no Python do sistema para importar `infra/tests/test_dep_aud_sup_borda_ci.py` diretamente; a compatibilidade com C5/C6 (action OCI, grafo de jobs, passo shell de promoção com stub `docker`) foi verificada diretamente dentro de `test_dep_sup_t055_gate.py::test_ci_workflow_e_action_preservam_contrato_t055_e_c5_c6`. O revisor OpenAI/Codex poderá rodar `pytest infra/tests/test_dep_sup_t055_gate.py infra/tests/test_dep_aud_sup_borda_ci.py -k "t055 or c5_c6"` num ambiente com `.venv` já sincronizado.
- **Lacuna operacional esperada:** a execução remota do CI, o scan real das 4 imagens candidatas no GHCR e a prova operacional por digest de `DEP-SUP-004` permanecem `Bloqueado` / `Não executado` nesta etapa offline.
