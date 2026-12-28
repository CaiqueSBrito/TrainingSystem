# Evidência complementar — T-046 R3 (`image_build` e `stack` com `COMPOSE_DEV`)

- **Comando único executado (tag exclusiva `T033_IMAGE_TAG=t046-r3-comp`, sem alterar código nem casos, sem rerodar falhas):**
  ```bash
  T033_IMAGE_TAG=t046-r3-comp uv run pytest -v \
    infra/tests/test_dep_img_imagens.py::test_imagem_construida_nao_roda_como_root_nem_contem_segredos_ou_testes \
    infra/tests/test_dep_img_imagens.py::test_imagem_api_carrega_reranker_sem_rede_externa \
    infra/tests/test_dep_top_compose.py::test_migrate_sobe_banco_vazio_ate_head_e_termina_com_zero \
    infra/tests/test_dep_top_compose.py::test_migracao_com_falha_impede_subida_de_api_e_worker \
    infra/tests/test_dep_bkp_backup.py::test_backup_gera_manifesto_e_restauracao_em_pilha_nova_devolve_dados
  ```
- **Saída bruta preservada:** `evidencias/T-046/pytest-r3-complementar.txt` (`5 passed, 2 failed` em `636.59s`).
- **Focais anteriores preservadas intactas:** `pytest.txt`, `pytest-r2.txt`, `pytest-r2-fix.txt`, `pytest-r3.txt`, `pytest-r3-fix.txt`.

## Status exato por cenário

| Cenário | Marcador | Status | Observação |
| --- | --- | --- | --- |
| `test_dep_img_imagens.py::test_imagem_construida_nao_roda_como_root_nem_contem_segredos_ou_testes[api]` | `image_build` | `Passou` | Build via `COMPOSE_DEV` e inspeção da imagem `api:t046-r3-comp` aprovados. |
| `test_dep_img_imagens.py::test_imagem_construida_nao_roda_como_root_nem_contem_segredos_ou_testes[worker]` | `image_build` | `Passou` | Build via `COMPOSE_DEV` e inspeção da imagem `worker:t046-r3-comp` aprovados. |
| `test_dep_img_imagens.py::test_imagem_construida_nao_roda_como_root_nem_contem_segredos_ou_testes[web]` | `image_build` | `Falhou` | Build via `COMPOSE_DEV` iniciou normalmente, mas falhou no `prebuild` da `web` por `WEB-TIP-001`: `/repo/apps/web/openapi.json diverge do OpenAPI atual da apps/api` (fora do escopo de T-046). |
| `test_dep_img_imagens.py::test_imagem_api_carrega_reranker_sem_rede_externa` | `image_build` | `Passou` | Reranker offline carregado em `--network none` na imagem `api:t046-r3-comp`. |
| `test_dep_top_compose.py::test_migrate_sobe_banco_vazio_ate_head_e_termina_com_zero` | `stack` | `Passou` | Banco vazio subiu com `migrate` via `COMPOSE_DEV` até o head do Alembic. |
| `test_dep_top_compose.py::test_migracao_com_falha_impede_subida_de_api_e_worker` | `stack` | `Passou` | Falha de `migrate` impediu subida de `api` e `worker` em sandbox descartável. |
| `test_dep_bkp_backup.py::test_backup_gera_manifesto_e_restauracao_em_pilha_nova_devolve_dados` | `stack` | `Falhou` | Backup, auditoria (`age` + `manifest.json`), `restaurar.sh`, `migrate` e `verify_pg` passaram; falhou na linha 415 (`verify_qd = run_compose(..., "migrate", ...)`) por faltar `extra_files=(COMPOSE_DEV,)` nessa chamada de sonda pós-restauração no teste (tentou puxar o digest sintético `sha256:1111...`). |
