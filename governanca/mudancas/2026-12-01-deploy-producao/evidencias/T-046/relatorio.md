# Evidência — T-046 R3 (artefatos visíveis, validação prévia dos 4 digests, persistência no restore e runbook alinhado)

- **Tarefa:** `T-046` (`governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-046.md`)
- **Requisitos:** `DEP-AUD-001` (parte da borda / C1), `DEP-SUP-001` (C5 e C6)
- **Papel / Provedor:** `avaliacao-observabilidade` (`google`)
- **Data:** `2026-12-03`
- **Plano executado:** `evidencias/T-046/plano-correcao-r3.md` (aprovado pelo humano; zero nova dependência).
- **Frontmatter:** não editado. **Healthcheck da `api` em `infra/compose.prod.yaml`:** não editado.

## Correções da R3 (sobre a revisão `ctx_69f08774befe`)

1. **CI — artefatos visíveis, erro em ausência, validação prévia dos 4 digests e linguagem honesta (`.github/workflows/ci.yml`):**
   - `publish-candidates` grava os digests em caminho visível `digests/digest-${IMAGE_NAME}.txt` (sem prefixo `.`) e configura `if-no-files-found: error` no `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`.
   - `promote-release` baixa em `digests/`, executa **Fase 1** (verifica existência dos 4 arquivos e valida os 4 digests contra `^sha256:[0-9a-f]{64}$` antes de qualquer promoção) e só depois executa **Fase 2** (promoção sequencial via `docker buildx imagetools create` sem rebuild). Nenhuma promessa de atomicidade de tags no GHCR.
2. **Restore — digest restaurado no próprio `backup` e persistência atômica em `ENV_FILE` (`infra/backup/restaurar-host.sh`):**
   - Valida `image_tag`, os 4 `image_digests` (`^sha256:[0-9a-f]{64}$`, sem fallback por tag), `CONFIRM_WIPE_VOLUMES`, existência de `ENV_FILE` e permissão de escrita no diretório de `ENV_FILE` **antes** de `compose down` ou `docker volume rm`.
   - Exporta os 4 `*_IMAGE_DIGEST` + `IMAGE_TAG` restaurados também para o contêiner `backup` durante `restaurar.sh` (sem misturar conjuntos).
   - Após `restaurar.sh` concluir com sucesso, atualiza atomicamente (`mktemp` + `chmod 0600` + `mv`) as 5 chaves em `ENV_FILE` (preservando os demais segredos e modo `0600`) para que o `up -d --wait` final e os próximos `up`/`backup-host.sh` usem o conjunto restaurado.
3. **Runbook (`docs/operacao/deploy.md`):**
   - §4.4: atualizado para `up -d --build --wait` na prova local com `infra/compose.dev.yaml`.
   - §7.4 / §9.2: documentado uso do `BACKUP_IMAGE_DIGEST` do manifesto no contêiner `backup` e persistência atômica (`0600`) em `/etc/training-system/.env.production`.
   - §11.1: removida sugestão de `caddy reload`; documentada rotação externa real (`logrotate` com `copytruncate` sobre `caddy_logs`) para baixo tráfego.
   - §11.2: alinhado à ausência de IP na borda (agregado sem IP em `/var/log/caddy/access.log` vs correlação por `origin_key` HMAC no log estruturado da `api`).
   - §11.3: substituída menção a atomicidade por validação prévia dos 4 digests seguida de promoção sequencial sem rebuild.
4. **Congelado `infra/tests/test_dep_img_imagens.py` (autorizado na R3):**
   - Diff mínimo (apenas `extra_files=(COMPOSE_DEV,)` no `build` e `config` dos 2 testes `@pytest.mark.image_build`, sem relaxar nenhuma verificação) e hashes antigo (`06ce83660f98399d6487b5e779a222140f4255e580d7c937a44d67f9421404ba`) / novo (`96681ed5e4a5695860c16fe74fe195be1724e452db0c834836c4343904512cb3`) registrados em `evidencias/T-046/alteracao-test-dep-img-imagens-r3.txt`.

## Provas executadas (falhas preservadas)

- **SHA-256 de `infra/tests/test_dep_aud_sup_borda_ci.py`:** `e8e7918f4c0b94c643219540ca7faeb6b7e985e329f8017c52fd3324dedfcc91`
- **Tentativa 1 R3 (preservada em `evidencias/T-046/pytest-r3.txt`):** `67 passed, 2 failed, 1 skipped, 15 deselected`. Causas exatas:
  1. `restaurar-host.sh` checava `ENV_FILE` antes de validar `image_tag`, quebrando o teste congelado `test_r3_b8_b9_restaurar_host_preserva_caddy_e_valida_image_tag` (que testa `image_tag: "latest"` sem `ENV_FILE`). Corrigido movendo a checagem de `ENV_FILE`/`ENV_DIR` para logo após a validação de `image_tag`/`image_digests` e ainda antes do `compose down`.
  2. Colisão de subnet `172.30.10.0/24` da rede `edge` no probe do Caddy com o ensaio simultâneo do Langfuse. Corrigido isolando a rede `edge` (`!override` sem subnet fixa) apenas no `override-caddy-log-probe.yaml` do teste novo.
- **Prova final isolada R3 (`evidencias/T-046/pytest-r3-fix.txt`):**
  ```bash
  uv run pytest infra/tests -m "not stack and not image_build" -v
  ```
  Resultado: **69 passed, 0 failed, 1 skipped, 15 deselected em 13.43s**, incluindo:
  - execução real do script `promote-release` contra stub de `docker` (negativo 1 artefato ausente -> 0 promoções; negativo 1 digest inválido -> 0 promoções; positivo 4 digests -> 4 `imagetools create` + resumo completo);
  - execução real de `restaurar-host.sh` contra stub de `docker` (negativos sem alterar `ENV_FILE` nem chamar `down`/`rm`; positivo rodando `backup restaurar.sh` com o `BACKUP_IMAGE_DIGEST` do manifesto e persistindo atomicamente modo `0600` em `ENV_FILE`);
  - `caddy adapt` e log JSON real sanitizado no Caddy `2.10.2-alpine` sem colidir com o ensaio simultâneo do Langfuse.

## Status por critério

| Critério | Status | Evidência / motivo |
| --- | --- | --- |
| `DEP-AUD-001` (borda Caddy — JSON real sanitizado, `caddy adapt`, retenção e alerta externo sem IP na borda) | `Passou` | `evidencias/T-046/pytest-r3-fix.txt` |
| `DEP-SUP-001` (scanner OCI por digest, artefatos visíveis, validação prévia + promoção sequencial sem rebuild, restore 4 digests + persistência `ENV_FILE`, Opção B + `test_dep_img_imagens.py`) | `Passou` | `evidencias/T-046/pytest-r3-fix.txt`, `evidencias/T-046/alteracoes-congelados-r2.txt`, `evidencias/T-046/alteracao-test-dep-img-imagens-r3.txt` |
| Execução externa no GHCR (build, SBOM, proveniência, promoção de tags e subida de stack real por digest publicado) | `Bloqueado` | Sem push, CI remoto ou publicação no GHCR nesta tarefa; requer execução real do workflow em `main` após aprovação e commit humano. |
