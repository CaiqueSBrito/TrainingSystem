# T-053 — Evidência de Implementação e Prova Offline Focal (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-053` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_af9c199cb0c2`, task `task_bcb3bc213df8`)
- **Revisão independente OpenAI:** `Não executado` (papel revisor distinto, fora deste despacho)
- **Gate G4 / Corrida paga T-048 / Diff RAGAS compatível / Baseline / E10 / Promoção:** `Bloqueado` / `Não executado` (aguardam G4 humano, autorização específica da corrida paga, registro dos limites numéricos aprovados e evidência oficial atual de tarifas/cotas/ZDR; a prova offline não substitui a corrida real nem o diff RAGAS compatível).
- **Validador de governança (`uv run validar-governanca`) e suíte ampla:** `Não executado` (sob responsabilidade do coordenador na integração).

---

## 1. Artefatos produzidos e SHA-256

| Caminho | Papel | SHA-256 |
| --- | --- | --- |
| `evals/lancador_teto_calibracao_deepseek.py` | Lançador financeiro externo real (`run_guarded_calibration`, `open_guard_session`, CLI operacional isolado em subprocesso com bloqueio de despesa sob T-053) | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/implementacao-google/relatorio-implementacao.md` | Este relatório de evidências | registrado em `SHA256SUMS` desta pasta |

Nenhum arquivo congelado, runner legado, `packages/`, `apps/`, `uv.lock`, `.env`, dataset, baseline ou `T-053.md` foi alterado.

---

## 2. Verificação de manifestos congelados (antes e depois)

Executados a partir da raiz do repositório antes e depois da implementação:

```sh
sha256sum -c governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/casos-g3.sha256
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/SHA256SUMS
sha256sum -c governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/preservados.sha256
```

- **Resultado antes:** `Passou` (3/3 em `casos-g3.sha256`, 4/4 em `SHA256SUMS`, 23/23 em `preservados.sha256`).
- **Resultado depois:** `Passou` (30/30 arquivos idênticos bit-a-bit).

---

## 3. Comando focal offline efetivo

Ambiente estritamente offline sem `.env` real nem credenciais permanentes, usando o intérprete `.venv/bin/python` do checkout coordenador com `PYTHONPATH` apontando para a worktree `T-053` e seus `packages/*/src` e `apps/*/src`, `PYTHONDONTWRITEBYTECODE=1`, `LITELLM_LOCAL_MODEL_COST_MAP=True`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, traceback suprimido (`--tb=no`) e container PostgreSQL descartável local (`postgres:17.11-alpine`, `--pull=never`, loopback `127.0.0.1`, removido via `trap`):

```sh
PYTHONDONTWRITEBYTECODE=1 \
LITELLM_LOCAL_MODEL_COST_MAP=True \
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
APP_POSTGRES_HOST=127.0.0.1 \
APP_POSTGRES_PORT="$PG_PORT" \
APP_POSTGRES_DB=t053_eval \
APP_POSTGRES_USER=t053_eval \
APP_POSTGRES_PASSWORD=t053_local_synthetic \
PYTHONPATH="$PP" \
"/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python" \
  -m pytest -v --tb=no evals/tests/test_t053_teto_calibracao_deepseek.py
```

- **Resultado bruto:** `38 passed, 2 failed` (40 casos coletados, 0 skipped, 0 xfailed).

---

## 4. Mapa de status por requisito (`EVAL-FIN-001`–`EVAL-FIN-009`)

| Requisito | Seletores pytest (`evals/tests/test_t053_teto_calibracao_deepseek.py::...`) | Status focal offline | Observações / Achados |
| --- | --- | --- | --- |
| `EVAL-FIN-001` | `test_eval_fin_001_guard_active_before_transport_initialization` (`Passou`)<br>`test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved` (`Falhou` — achado #1 na fixture congelada)<br>`test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports` (`Falhou` — achado #2 no handler sintético congelado) | `Falhou` (bloqueio nos 2 casos congelados; ver Seção 5) | No E2E real com Postgres+Qdrant descartáveis, o lançador percorreu integralmente o fluxo real (`31` envios sync Gemini + `48` envios async DeepSeek, todos reservados duravelmente antes de I/O e liquidados com `actual_usd=0.0049572`, `retained_usd=0`), mas o handler sintético congelado retornou `verdict=1` nos 6 controles negativos. |
| `EVAL-FIN-002` | `test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked`<br>`test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send` | `Passou` (2/2) | Fronteira Decimal exata `4.99 + 0.01 == 5.00` admitida e `5.00 + 1e-8` bloqueada antes do transporte; saldo insuficiente bloqueia antes do primeiro envio Gemini. |
| `EVAL-FIN-003` | `test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic[*]` (9 casos)<br>`test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks` | `Passou` (10/10) | Todos os 9 vetores inválidos recusados com zero tráfego; requisição Gemini sem `maxOutputTokens` usa teto documentado ou bloqueia. |
| `EVAL-FIN-004` | `test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations`<br>`test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases` | `Passou` (2/2) | IDs/reservas únicos sem deduplicação por corpo; redirect 302, fallback e esgotamento bloqueiam fases subsequentes. |
| `EVAL-FIN-005` | `test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation[*]` (5 casos)<br>`test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount` | `Passou` (6/6) | Retenção integral comprovada em timeout, 429, 503, resposta inconclusiva, cancelamento assíncrono e `SIGKILL` real em subprocesso. |
| `EVAL-FIN-006` | `test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent`<br>`test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends` | `Passou` (2/2) | Liquidação inclui raciocínio, cache e adicionais com conciliação idempotente; excesso acima da reserva registra `discrepancy` e bloqueia envios posteriores. |
| `EVAL-FIN-007` | `test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history`<br>`test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send[*]` (6 casos) | `Passou` (7/7) | Exclusividade entre processos (`fcntl.flock`), anti-reset, detecção de truncamento/adulteração/duplicata/overcap/falha `fsync` e proibição de segunda corrida após conciliação. |
| `EVAL-FIN-008` | `test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block`<br>`test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox` | `Passou` (2/2) | Bloqueio de bootstrap externo, Qdrant externo, prazo vencido, limites ausentes e processo concorrente; artefatos sanitizados sem vazamento de sentinelas e teardown exclusivo do sandbox próprio. |
| `EVAL-FIN-009` | `test_eval_fin_009_frozen_artifacts_hashes_preserved`<br>`test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved`<br>`test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion[*]` (4 casos) | `Passou` (6/6) | Hashes congelados T-048 preservados, semântica Sol/compatibilidade preservadas nos dois runners legados e recusa de `execute`, `baseline`, `e10`, `promote`. |

---

## 5. Achados explícitos em casos/fixtures congelados pelo G3 (não editados)

Conforme regra dura de governança e instrução do despacho, nenhum arquivo do pacote G3 congelado foi alterado. Dois defeitos estritamente localizados no harness de teste congelado impedem que os 2 casos restantes de `EVAL-FIN-001` fiquem verdes sem reaprovação humana dos casos:

1. **Achado #1 — Bug de método vinculado em `evals/tests/t053_financeiro_fixtures.py:415-417` (`SyntheticHttpWire.install`):**
   - `monkeypatch.setattr(httpx.Client, "send", self._sync_send)` instala um *bound method* diretamente na classe `httpx.Client` (e analogamente `self._async_send` em `httpx.AsyncClient`).
   - Em Python, um *bound method* não atua como descritor para outra classe; assim, quando `test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved:342` executa a chamada de referência `gm_base.judge_injection(...)` **antes e fora** de `open_guard_session`, `httpx.Client.send(req, stream=stream)` invoca `wire._sync_send(req, stream=stream)` sem o argumento `client`, disparando `TypeError: SyntheticHttpWire._sync_send() missing 1 required positional argument: 'request'` antes mesmo de o lançador ser acionado.
   - Dentro de `open_guard_session`, todos os casos passam porque as funções da guarda do lançador são descritores regulares que encaminham `(client, request, *args, **kwargs)`.
   - **Correção mínima (requer decisão/re-G3 humano):** embrulhar `self._sync_send` e `self._async_send` em funções simples (`def _sync(client, request, *a, **kw): return self._sync_send(client, request, *a, **kw)`) em `SyntheticHttpWire.install`.

2. **Achado #2 — Falso positivo nos controles negativos do handler sintético em `evals/tests/test_t053_teto_calibracao_deepseek.py:231-241` (`_e2e_async_handler`):**
   - No teste integrado `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports`, o handler sintético decide `in_domain` procurando `case.expected_evidence_substrings` em `json.dumps(body.get("messages", []))`.
   - Ocorre que os prompts RAGAS (`context_precision_with_reference` e `context_recall`) incluem o campo `reference` (que contém os termos esperados do caso) junto com o `context` deslocado do controle negativo dentro de `body["messages"]`.
   - Por isso, `in_domain` resulta `True` (e `verdict = 1`) também nos 6 controles negativos, fazendo o `runner_ressalvas.run_judge_calibration` reprovar legitimamente os 6 controles negativos (`status: "Falhou"`), levando o lançador a recusar legitimamente fabricar `"Passou"` e devolver `status: "Bloqueado"` (`reason_code: "calibration_controls_not_passed"`).
   - O traçado comprovou que o lançador atravessou toda a calibração real (`31` envios sync Gemini + `48` envios async DeepSeek, com reserva durável prévia e liquidação integral para `actual_usd=0.0049572`, `retained_usd=0`).
   - **Correção mínima (requer decisão/re-G3 humano):** em `_e2e_async_handler`, inspecionar apenas o trecho de `context` do prompt (ou verificar que o texto de um documento deslocado não está presente no contexto) para devolver `verdict = 0` nos controles negativos.

---

## 6. Escopo explicitamente não provado nesta tarefa

- **Corrida real paga da T-048:** `Bloqueado` (exige G4, autorização humana específica, registro dos limites numéricos aprovados e evidência oficial atual de tarifas/cotas/ZDR).
- **Diff RAGAS compatível contra baseline DeepSeek:** `Bloqueado` / `Não executado` (exige calibração real aprovada e autorização/orçamento próprios de baseline e diff).
- **Revisão independente OpenAI e `uv run validar-governanca`:** `Não executado` (etapas seguintes sob coordenação).
