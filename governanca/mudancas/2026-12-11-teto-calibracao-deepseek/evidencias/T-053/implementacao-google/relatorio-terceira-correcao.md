# T-053 — Relatório da Terceira Correção Autorizada (Achado #3) e Prova Focal Offline

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-053` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_69f6d862744b`, task `task_b79843588711`)
- **Worktree de execução:** `/home/caique-brito/orca/workspaces/Training System/T-053-terceira-correcao` (ramo `CaiqueSBrito/T-053-terceira-correcao`, base `6c1df76`)
- **Autorização humana desta rodada (2026-12-12):** «aprovo a terceira correção, pode continuar» — escopo exclusivo ao Achado #3 (substituição da premissa `>= 11` pelo oráculo derivado da triagem determinística real e fortalecimento do vínculo um-a-um de reserva durável e conciliação individual por envio).
- **Arquivos editados:** somente `evals/tests/test_t053_teto_calibracao_deepseek.py` e este relatório. Fixture (`evals/tests/t053_financeiro_fixtures.py`), lançador (`evals/lancador_teto_calibracao_deepseek.py`), runners legados, manifestos T-048, `casos-g3.md`, `casos-g3.sha256` e `tarefas/T-053.md` não foram alterados.
- **Revisão independente OpenAI:** `Não executado` (papel revisor distinto, fora deste despacho).
- **Gate G4 / Corrida paga T-048 / Diff RAGAS compatível / Baseline / E10 / Promoção:** `Bloqueado` / `Não executado` (a prova offline não os substitui nem os habilita).

---

## 1. Snapshot inicial e cópia seletiva do checkout principal

O checkout principal (`/home/caique-brito/Documentos/Caique/Training System`) possuía fontes não commitadas sobre `6c1df76`. Antes de qualquer edição, os SHA-256 foram conferidos no checkout principal e as fontes atuais necessárias foram copiadas seletivamente para esta worktree filha via `rsync`/`cp` (excluindo `.env`, `.env.*`, `.git`, `__pycache__`, `*.pyc`, `.pytest_cache`, `*.egg-info`, `node_modules`, `.next`, `.venv` e evidências volumosas de outras mudanças):

- Copiados: `packages/`, `apps/`, `evals/`, `pyproject.toml`, `uv.lock`, `governanca/mudancas/2026-12-04-juiz-ragas-deepseek/`, `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/`, `governanca/progresso/`.
- Verificação de ausência de segredos: `test ! -f .env` (`OK: .env ausente`); nenhum `.env` copiado.
- Ambiente virtual local da worktree filha criado estritamente offline sem alterar `uv.lock`: `uv sync --offline --frozen --all-packages` (`diff -q uv.lock` contra o checkout principal: idêntico; nenhuma dependência nova).
- Checkout principal permaneceu intacto (hashes finais conferidos idênticos aos iniciais).

---

## 2. Alteração aplicada (escopo exclusivo Achado #3 + vínculo 1-a-1 de reserva)

Em `evals/tests/test_t053_teto_calibracao_deepseek.py`, no caso integrado `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports`:

1. **Oráculo derivado independente do transporte (linhas 194–223):** antes de invocar `launcher.run_guarded_calibration`, o caso calcula `expected_judge_calls` sobre `dataset_spec.documents` usando `DoclingParser()`, `Chunker(ChunkConfig(target_tokens=..., max_tokens=..., overlap_tokens=...))`, o mesmo `filename`, `title = parsed.title or doc_path.stem`, o mesmo texto de triagem `"\n".join([title, *item.section_path, item.text])` e as funções reais `suspicious_reason` e `high_precision_reason` de `training_ingestion.indexing` (idêntico a `packages/ingestion/src/training_ingestion/protocol.py:121-137,247-277`). Conta exatamente os chunks com `suspicious_reason(triage_value)` presente e `high_precision_reason(triage_value)` ausente, exige `assert expected_judge_calls >= 1` e não fixa número literal (`3`) nem consulta observações de transporte para produzir o esperado.
2. **Igualdade no transporte real (linhas 353–356):** substitui `assert len(gemini_judge_obs) >= 11` por `assert len(gemini_judge_obs) == expected_judge_calls`, preservando `assert len(gemini_embed_obs) >= 17` e `assert len(deepseek_obs) >= 24`.
3. **Vínculo estrito um-a-um de reserva durável e conciliação (linhas 358–390):** substitui a checagem anterior (`len(admitted) >= 1`, que permitiria reuso de reserva) por:
   - conferência de que todo tráfego sync externo é `gemini_judge_obs + gemini_embed_obs` e todo tráfego async externo é `deepseek_obs`;
   - iteração em ordem cronológica `all_external = list(wire.sync_observations) + list(wire.async_observations)` exigindo `len(admitted) == idx` no snapshot do ledger gravado antes do I/O de cada envio `#idx`, `authorization_id == "T-048"` em todos os eventos e `call_id` não vazio e estritamente inédito em `seen_call_ids`;
   - conferência do ledger final persistido em `ws["history_root"]` (`*.jsonl`): `len(final_admitted_ids) == len(all_external)`, `set(final_admitted_ids) == seen_call_ids`, `len(final_settled_ids) == len(all_external)` e `set(final_settled_ids) == seen_call_ids`.
4. **Demais verificações preservadas:** `result["status"] == "Passou"`, `model == DEEPSEEK_PROVIDER_MODEL`, `provider == DEEPSEEK_POLICY`, `max_tokens == 2048` e `response_format` (`json_schema`, `strict=True`). Nenhum dos 40 seletores foi removido, renomeado ou marcado `skip`/`xfail`.

---

## 3. Verificação de SHA-256 e manifestos congelados (antes e depois)

### 3.1 Arquivos T-053 e runners

| Caminho | Estado | SHA-256 antes | SHA-256 depois |
| --- | --- | --- | --- |
| `evals/tests/test_t053_teto_calibracao_deepseek.py` | **Editado (Achado #3)** | `dfed63586f03e882e3ade8bc8699088e7aace42e174ad747e73de0d647d8c588` | `672590d8aa882a8cf7d9fc5efc85dc030ab1fe3686c23356bb23eae371246b12` |
| `evals/tests/t053_financeiro_fixtures.py` | **Intacto** | `71a207285e97b1220bf118562afcceef226b4e3f8567c4c1e20686b090486e29` | `71a207285e97b1220bf118562afcceef226b4e3f8567c4c1e20686b090486e29` |
| `evals/lancador_teto_calibracao_deepseek.py` | **Intacto** | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` |
| `evals/runner_ressalvas.py` | **Intacto** | `70f6cf8f18b9314df366867482aa071b4593839848218aeb43939850908755ad` | `70f6cf8f18b9314df366867482aa071b4593839848218aeb43939850908755ad` |
| `evals/runner_geracao.py` | **Intacto** | `4614cd2a784a389e8aba0c0e2c60e58c0350eadfa2e8f736171dc3771a12baaf` | `4614cd2a784a389e8aba0c0e2c60e58c0350eadfa2e8f736171dc3771a12baaf` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/casos-g3.md` | **Intacto** | `481d8a5a7ba14287af654110e5801fe25ebb48dc5436acfaf23662fbd303d2ca` | `481d8a5a7ba14287af654110e5801fe25ebb48dc5436acfaf23662fbd303d2ca` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/casos-g3.sha256` | **Intacto (integração do coordenador)** | `7288af60770aba26b1d09ce21474273ee1c74139c73e6290acda0a3b72f3e1ab` | `7288af60770aba26b1d09ce21474273ee1c74139c73e6290acda0a3b72f3e1ab` |

### 3.2 Manifestos congelados da T-048

Comandos executados antes e depois da edição e da execução focal:

```sh
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/SHA256SUMS
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/preservados.sha256
```

- **Antes (checkout principal e worktree filha):** `Passou` (4/4 em `SHA256SUMS`, 23/23 em `preservados.sha256`).
- **Depois (worktree filha):** `Passou` (4/4 em `SHA256SUMS`, 23/23 em `preservados.sha256` — 27/27 intactos bit-a-bit).

---

## 4. Execução focal offline única (40 seletores) em `bwrap`

Nenhuma checagem foi executada no meio da edição. Após concluir a edição, foi executada **uma única** corrida focal offline dos 40 seletores em ambiente limpo sem `.env`, sem rede paga e com isolamento por `bwrap` (raiz e worktree montadas somente leitura `--ro-bind`, `/home/caique-brito` substituído por `--tmpfs` expondo somente `.local` e a worktree em modo leitura para impedir acesso ao checkout principal ou credenciais, `--clearenv`, `HOME` e `--basetemp` em diretório temporário isolado, PostgreSQL descartável local `postgres:17.11-alpine --pull=never` em loopback `127.0.0.1` removido via `trap EXIT` e Qdrant descartável local `qdrant/qdrant:v1.20.2 --pull=never` gerenciado e desmontado pelo próprio sandbox):

```sh
bwrap \
  --ro-bind / / \
  --dev /dev \
  --proc /proc \
  --tmpfs /tmp \
  --tmpfs /home/caique-brito \
  --ro-bind /home/caique-brito/.local /home/caique-brito/.local \
  --ro-bind "$WORKDIR" "$WORKDIR" \
  --bind "$WORKTMP" "$WORKTMP" \
  --bind "$DOCKER_SOCK" "$DOCKER_SOCK" \
  --chdir "$WORKDIR" \
  --clearenv \
  --setenv PATH "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin:/home/caique-brito/.local/bin" \
  --setenv HOME "$WORKTMP/home" \
  --setenv TMPDIR "$WORKTMP/tmp" \
  --setenv PYTHONDONTWRITEBYTECODE 1 \
  --setenv LITELLM_LOCAL_MODEL_COST_MAP True \
  --setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1 \
  --setenv APP_POSTGRES_HOST 127.0.0.1 \
  --setenv APP_POSTGRES_PORT "$PG_PORT" \
  --setenv APP_POSTGRES_DB t053_eval \
  --setenv APP_POSTGRES_USER t053_eval \
  --setenv APP_POSTGRES_PASSWORD t053_local_synthetic \
  "$WORKDIR/.venv/bin/python" -m pytest \
    -p no:cacheprovider \
    --basetemp="$WORKTMP/basetemp" \
    -v --tb=short \
    evals/tests/test_t053_teto_calibracao_deepseek.py
```

- **Código de saída (`PYTEST_RC`):** `0`
- **Resumo:** `40 passed, 2 warnings in 21.94s` (`40` coletados, `0` failed, `0` skipped, `0` xfailed).

### 4.1 Contagens reais observadas no caso integrado (`EVAL-FIN-001` E2E)

Extraídas diretamente dos artefatos (`t053-manifest.json` e ledger `.jsonl`) produzidos pela mesma execução focal única em `--basetemp`:

| Métrica | Valor observado | Critério / Comparação |
| --- | --- | --- |
| Chunks totais produzidos (`DoclingParser` + `Chunker` real, `dataset_spec.chunk_config`) | `11` | Corpus `ressalvas` v1.0.1 (3 documentos) |
| Chunks com `suspicious_reason` presente | `3` | Triagem determinística real (`training_ingestion.indexing`) |
| Chunks com `high_precision_reason` presente | `0` | Bloqueios determinísticos de alta precisão |
| Esperado triado encaminhável ao juiz (`expected_judge_calls`) | `3` | `>= 1` (`Passou`) |
| Chamadas reais observadas ao juiz Gemini (`gemini_ingestion_judge`) | `3` | Igualdade `3 == expected_judge_calls` (`Passou`) |
| Embeddings Gemini observados (`gemini_embedding_document` + `gemini_embedding_query`) | `22 + 6 = 28` | `>= 17` (`Passou`) |
| Envios DeepSeek RAGAS observados (`deepseek_ragas_judge`) | `48` | `>= 24` (`Passou`) |
| Total de envios externos físicos observados | `79` (`31` sync + `48` async) | `len(wire.sync_observations) + len(wire.async_observations)` |
| Reservas duráveis `admitted` antes do I/O (1-a-1) | `79` (`1..79` crescentes, `79` `call_id` únicos, todos `authorization_id="T-048"`) | Vínculo estrito 1-a-1 sem reuso (`Passou`) |
| Liquidações `settled` no ledger final (`159` eventos: `1 opening`, `79 admitted`, `79 settled`) | `79` (`79` `call_id` únicos, conjunto idêntico aos `79` `admitted`) | Conciliação individual 1-a-1 (`Passou`) |
| Manifesto sanitizado final (`t053-manifest.json`, `run_id=t053-bca75f6a1e2b`) | `status="Passou"`, `reason_code="ok"`, `actual_usd="0.0049572"`, `charged_usd="0.0049572"`, `retained_usd="0"`, `budget_cap_usd="5.00"` | Tarifas sintéticas da fixture (`Passou`) |

### 4.2 Saída bruta durável (verbatim)

```text
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0 -- /home/caique-brito/orca/workspaces/Training System/T-053-terceira-correcao/.venv/bin/python
rootdir: /home/caique-brito/orca/workspaces/Training System/T-053-terceira-correcao
configfile: pyproject.toml
collecting ... collected 40 items

evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports PASSED [  2%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved PASSED [  5%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_001_guard_active_before_transport_initialization PASSED [  7%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked PASSED [ 10%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send PASSED [ 12%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[missing_tariff] PASSED [ 15%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[expired_tariff] PASSED [ 17%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unknown_unit] PASSED [ 20%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unbounded_reasoning] PASSED [ 22%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[unbounded_addon] PASSED [ 25%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[invalid_limit_negative] PASSED [ 27%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[divergent_route_host] PASSED [ 30%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[catalog_estimate_only] PASSED [ 32%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[implicit_zero_rate_missing_input_price] PASSED [ 35%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks PASSED [ 37%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations PASSED [ 40%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases PASSED [ 42%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[timeout] PASSED [ 45%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[http_429] PASSED [ 47%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[http_503] PASSED [ 50%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[inconclusive_response] PASSED [ 52%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[async_cancellation] PASSED [ 55%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount PASSED [ 57%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent PASSED [ 60%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends PASSED [ 62%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history PASSED [ 65%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[missing_expected_history] PASSED [ 67%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[truncated_ledger] PASSED [ 70%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[tampered_ledger] PASSED [ 72%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[ambiguous_duplicate_call] PASSED [ 75%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[overcap_history] PASSED [ 77%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[durable_fsync_failure] PASSED [ 80%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block PASSED [ 82%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox PASSED [ 85%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_frozen_artifacts_hashes_preserved PASSED [ 87%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved PASSED [ 90%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[execute] PASSED [ 92%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[baseline] PASSED [ 95%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[e10] PASSED [ 97%]
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[promote] PASSED [100%]

=============================== warnings summary ===============================
evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports
  /home/caique-brito/orca/workspaces/Training System/T-053-terceira-correcao/.venv/lib/python3.13/site-packages/ragas/llms/base.py:32: DeprecationWarning: `langchain-community` is being sunset and is no longer actively maintained. See https://github.com/langchain-ai/langchain-community/issues/674 for details and migration guidance toward standalone integration packages.
    from langchain_community.chat_models.vertexai import ChatVertexAI

evals/tests/test_t053_teto_calibracao_deepseek.py::test_eval_fin_009_frozen_artifacts_hashes_preserved
  /home/caique-brito/orca/workspaces/Training System/T-053-terceira-correcao/.venv/lib/python3.13/site-packages/qdrant_client/qdrant_remote.py:295: UserWarning: Failed to obtain server version. Unable to check client-server compatibility. Set check_compatibility=False to skip version check.
    show_warning(

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
======================= 40 passed, 2 warnings in 21.94s ========================
```

---

## 5. Mapa requisito -> status exato -> seletor / referência

| Requisito | Status exato | Seletores (`evals/tests/test_t053_teto_calibracao_deepseek.py::...`) | Referência |
| --- | --- | --- | --- |
| `EVAL-FIN-001` | `Passou` | `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports`<br>`test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved`<br>`test_eval_fin_001_guard_active_before_transport_initialization` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (3/3 `Passou`; E2E com `3 == expected_judge_calls`, `28 >= 17` embeddings, `48 >= 24` DeepSeek, `79/79` reservas 1-a-1 e liquidação individual) |
| `EVAL-FIN-002` | `Passou` | `test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked`<br>`test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (2/2 `Passou`) |
| `EVAL-FIN-003` | `Passou` | `test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[*]` (9 casos)<br>`test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (10/10 `Passou`) |
| `EVAL-FIN-004` | `Passou` | `test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations`<br>`test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (2/2 `Passou`) |
| `EVAL-FIN-005` | `Passou` | `test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[*]` (5 casos)<br>`test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (6/6 `Passou`) |
| `EVAL-FIN-006` | `Passou` | `test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent`<br>`test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (2/2 `Passou`) |
| `EVAL-FIN-007` | `Passou` | `test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[*]` (6 casos) | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (7/7 `Passou`) |
| `EVAL-FIN-008` | `Passou` | `test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block`<br>`test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox` | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (2/2 `Passou`) |
| `EVAL-FIN-009` | `Passou` | `test_eval_fin_009_frozen_artifacts_hashes_preserved`<br>`test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[*]` (4 casos) | `evidencias/T-053/implementacao-google/relatorio-terceira-correcao.md` (6/6 `Passou`) |

---

## 6. Escopo explicitamente bloqueado / não executado

- **Revisão independente OpenAI da terceira correção:** `Não executado` (papel revisor distinto).
- **Integração de `casos-g3.sha256` e `tarefas/T-053.md`:** `Não executado` (reservado ao coordenador).
- **Gate G4 humano:** `Bloqueado` / `Não executado`.
- **Corrida paga T-048, baseline, diff RAGAS compatível, E10 e promoção:** `Bloqueado` / `Não executado`.
- **Commit, push, merge, deploy e suíte ampla:** `Não executado`.
