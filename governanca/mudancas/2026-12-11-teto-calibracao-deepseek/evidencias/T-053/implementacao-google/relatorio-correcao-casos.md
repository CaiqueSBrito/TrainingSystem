# T-053 — Relatório de Correção dos Dois Defeitos do Harness G3 e Reprova Focal Offline

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-053` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_30526240dc02`, task `task_b599d6f11db4`)
- **Autorização humana desta rodada:** «Aprovo a correção dos dois casos da T-053» (estrita aos dois defeitos do harness G3 descritos na Seção 5 de `relatorio-implementacao.md`).
- **Atualização de `casos-g3.sha256`:** executada conforme instrução explícita do coordenador (`msg_f210ba704235`); `T-053.md` não foi alterado.
- **Revisão independente OpenAI:** `Não executado` (papel revisor distinto, fora deste despacho).
- **Gate G4 / Corrida paga T-048 / Diff RAGAS compatível / Baseline / E10 / Promoção:** `Bloqueado` / `Não executado` (a prova offline não os substitui).

---

## 1. Alterações mínimas aplicadas e SHA-256

| Caminho | Papel / Alteração | SHA-256 anterior | SHA-256 novo |
| --- | --- | --- | --- |
| `evals/tests/t053_financeiro_fixtures.py` | **Achado #1:** embrulha `self._sync_send` e `self._async_send` em funções simples `(client, request, *args, **kwargs)` em `SyntheticHttpWire.install`.<br>**Suporte determinístico do harness no caso E2E (Achado #2):** (a) salva `_ORIG_SOCKET_*` em nível de módulo para que `install_offline_network_guard(monkeypatch, allow_loopback=True)` não herde o bloqueio `allow_loopback=False` da fixture `autouse` `_offline_guard`; (b) adiciona dimensão de afinidade por documento (`0.05`) em `make_dataset_aligned_embedding_vector` para eliminar empate `0.0` não determinístico no Qdrant `top_k=3` que vazava chunks de outro documento para o controle negativo. | `39916207c1887839bac8e2b40bb7e26caf20f402c2ab70968345ef2ca6335c19` | `71a207285e97b1220bf118562afcceef226b4e3f8567c4c1e20686b090486e29` |
| `evals/tests/test_t053_teto_calibracao_deepseek.py` | **Achado #2:** em `_e2e_async_handler`, extrai apenas os campos `question` e `context` do bloco final `Now perform the same with the following input\ninput: {...}\nOutput:` do prompt RAGAS, evitando que o campo `answer` (`reference`) cause falso positivo nos 6 controles negativos. Nenhum caso foi removido, renomeado, enfraquecido ou marcado `skip`/`xfail`. | `03ffe3c41d44091f58024e005dddd88842186a22d26919280e49f67737ec9eee` | `dfed63586f03e882e3ade8bc8699088e7aace42e174ad747e73de0d647d8c588` |
| `evals/lancador_teto_calibracao_deepseek.py` | **Intacto** (não editado). | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/casos-g3.md` | **Intacto** (não editado). | `481d8a5a7ba14287af654110e5801fe25ebb48dc5436acfaf23662fbd303d2ca` | `481d8a5a7ba14287af654110e5801fe25ebb48dc5436acfaf23662fbd303d2ca` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/casos-g3.sha256` | Atualizado com os hashes novos dos dois arquivos de caso (conforme `msg_f210ba704235`). | — | `sha256sum -c`: `Passou` (3/3) |

---

## 2. Verificação de manifestos congelados da T-048 (antes e depois)

Executados a partir da raiz do repositório antes e depois das edições:

```sh
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/SHA256SUMS
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/preservados.sha256
```

- **Antes:** `Passou` (4/4 em `SHA256SUMS`, 23/23 em `preservados.sha256`).
- **Depois:** `Passou` (4/4 em `SHA256SUMS`, 23/23 em `preservados.sha256` — todos intactos bit-a-bit).

---

## 3. Comando focal offline efetivo e resultado bruto

Ambiente estritamente offline sem `.env` real (`test ! -f .env`), sem credenciais permanentes, sem rede paga, com `PYTHONDONTWRITEBYTECODE=1`, `LITELLM_LOCAL_MODEL_COST_MAP=True`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, traceback suprimido (`--tb=no`) e container PostgreSQL descartável local (`postgres:17.11-alpine`, `--pull=never`, loopback `127.0.0.1`, removido via `trap`) mais Qdrant descartável local (`qdrant/qdrant:v1.20.2`, criado e desmontado pelo próprio sandbox):

```sh
PYTHONDONTWRITEBYTECODE=1 \
LITELLM_LOCAL_MODEL_COST_MAP=True \
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
APP_POSTGRES_HOST=127.0.0.1 \
APP_POSTGRES_PORT="$PG_PORT" \
APP_POSTGRES_DB=t053_eval \
APP_POSTGRES_USER=t053_eval \
APP_POSTGRES_PASSWORD=t053_local_synthetic \
.venv/bin/python -m pytest -v --tb=no evals/tests/test_t053_teto_calibracao_deepseek.py
```

- **Resultado bruto:** `39 passed, 1 failed` (40 casos coletados, 0 skipped, 0 xfailed; 2 warnings de bibliotecas terceiras).

---

## 4. Mapa de status por requisito (`EVAL-FIN-001`–`EVAL-FIN-009`)

| Requisito | Seletores pytest (`evals/tests/test_t053_teto_calibracao_deepseek.py::...`) | Status focal offline | Referência / Observações |
| --- | --- | --- | --- |
| `EVAL-FIN-001` | `test_eval_fin_001_guard_active_before_transport_initialization` (`Passou`)<br>`test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved` (`Passou` — Achado #1 corrigido)<br>`test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports` (`Falhou` — novo Achado #3 revelado após `result["status"] == "Passou"`, ver Seção 5) | `Falhou` (2/3 `Passou`, 1/3 `Falhou`) | `relatorio-correcao-casos.md` (esta evidência). O lançador completou integralmente o fluxo real e `assert result["status"] == "Passou"` passou (`violations=[]`), mas a asserção seguinte do caso congelado (`assert len(gemini_judge_obs) >= 11`) falhou com `3 >= 11` porque a triagem determinística real do pipeline de ingestão aciona o juiz semântico somente nos 3 trechos suspeitos. |
| `EVAL-FIN-002` | `test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked`<br>`test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send` | `Passou` (2/2) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-003` | `test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[*]` (9 casos)<br>`test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks` | `Passou` (10/10) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-004` | `test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations`<br>`test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases` | `Passou` (2/2) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-005` | `test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[*]` (5 casos)<br>`test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount` | `Passou` (6/6) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-006` | `test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent`<br>`test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends` | `Passou` (2/2) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-007` | `test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[*]` (6 casos) | `Passou` (7/7) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-008` | `test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block`<br>`test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox` | `Passou` (2/2) | `relatorio-correcao-casos.md` |
| `EVAL-FIN-009` | `test_eval_fin_009_frozen_artifacts_hashes_preserved`<br>`test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[*]` (4 casos) | `Passou` (6/6) | `relatorio-correcao-casos.md` |

---

## 5. Novo Achado #3 revelado no caso G3 após correção do Achado #2 (não alterado)

Ao corrigir o Achado #2, `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports` passou por `assert result["status"] == "Passou"` (6 controles positivos aprovados + 6 controles negativos reprovados/discriminados, `violations=[]`, sem alterar o lançador), alcançando pela primeira vez a asserção na linha 323:

```python
assert len(gemini_judge_obs) >= 11
# Falha observada: assert 3 >= 11
```

- **Causa técnica confirmada:** no pipeline real de ingestão (`training_ingestion`), a defesa em profundidade combina triagem determinística com chamada ao juiz semântico de injeção (`generateContent`) **somente nos trechos suspeitos** — não em todos os 11 chunks do corpus `ressalvas`. No corpus `ressalvas` v1.0.1, exatamente **3** chunks disparam a triagem determinística e invocam `gemini_ingestion_judge` (`generateContent`), enquanto os demais 8 chunks são aprovados pela triagem determinística sem envio remoto ao juiz (total observado: `3` `generateContent` + `28` `embed` = `31` envios sync Gemini; `48` envios async DeepSeek).
- **Por que não foi alterado:** não se trata de defeito do lançador `evals/lancador_teto_calibracao_deepseek.py`, e sim de premissa incorreta da asserção do caso G3 (`>= 11` em vez de `>= 1` ou `== 3` para os trechos suspeitos do corpus). Como a autorização humana desta rodada cobria estritamente os dois defeitos da Seção 5 do relatório anterior, a asserção **não foi alterada** e o caso permanece `Falhou`, aguardando nova decisão humana caso se deseje ajustar a asserção da linha 323.

---

## 6. Escopo explicitamente bloqueado / não executado

- **Corrida paga da T-048:** `Bloqueado` (exige G4, autorização específica da corrida paga, registro dos limites numéricos aprovados e evidência oficial atual de tarifas/cotas/ZDR).
- **Baseline, diff RAGAS compatível, E10 e promoção:** `Bloqueado` / `Não executado`.
- **Revisão independente OpenAI e Gate G4:** `Não executado`.
