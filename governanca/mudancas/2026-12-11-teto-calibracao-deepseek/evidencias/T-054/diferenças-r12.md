# T-054 — Diferenças r11 → r12 (Somente Oráculo Financeiro do Prefixo CLI-06)

- **Base preservada intacta:** `evals/tests/{t054_postgres_support_r11.py,t054_cli_support_r11.py,test_t054_cli_calibracao_r11.py,test_t054_suporte_repros_r11.py}`, todos os artefatos históricos `v1`–`r11`, `snapshot-suporte-r2.sha256` (268/268), `repro-pos-r7.sha256` (5/5), T-053 (3/3), T-048 (4/4 e 23/23) e `focal-r10/` (44/49 aprovados, 5 falhas, exit `1`, 166,531 s).
- **Preservados sem regressão:** 49/49 seletores CLI-01–08 na mesma ordem, CLI-01, CLI-06 documento, CLI-08, B01–B10, CLI-05 com bloqueio explícito A2 (22/6), `alternativa-tecnica-28-embeddings.md` não aplicada, produto, lançador, runners, SDK, modelos, tarifas, `task_type`, semântica de embedding, locks, dependências e `T-054.md`.

## 1. `evals/tests/t054_postgres_support_r12.py` (Versionamento puro)

- Variante versionada r12 de `t054_postgres_support_r11.py` com **zero alteração funcional** (AST idêntica à r11 após normalização `r11` → `r12` / `R11` → `R12`).

## 2. `evals/tests/t054_cli_support_r12.py` (Versionamento puro)

- Variante versionada r12 de `t054_cli_support_r11.py` com **zero alteração funcional** (AST idêntica à r11 após normalização `r11` → `r12` / `R11` → `R12`).

## 3. `evals/tests/test_t054_cli_calibracao_r12.py` (Única alteração funcional — achado §19 CLI-06)

- **Import (`L43`):** acrescenta `InvalidOperation` de `decimal`.
- **Helper `_parse_cli06_decimal` (`L2911–2933`):** valida `Decimal` finito não-negativo (ou estritamente positivo quando `allow_zero=False`), rejeitando `None`, `bool`, `NaN`, `Infinity`, negativos e valores malformados com diagnóstico fixo/sanitizado (`CLI-06[<op>]: <codigo_fixo>:<campo>`).
- **Oráculo `_assert_cli06_operation_limit_stage_contract` (`L2936–3309`) e chamada explícita com `budget_cap_usd=CAP_USD` (`L3397`):**
  - Valida `manifest.authorization_id == AUTHORIZATION_ID`, `manifest.unit == "USD"`, `cap_usd <= CAP_USD (5.00)` e `manifest.budget_cap_usd == cap_usd`.
  - Percorre sequencialmente `ledger_events` seguindo a mesma máquina de estados de `_scan_and_validate_history` (`evals/lancador_teto_calibracao_deepseek.py:555–629`):
    - Exige `opening` exclusivamente no índice 0 com `cumulative_charged_usd == cumulative_actual_usd + cumulative_retained_usd <= cap_usd` (e `== prior_charged_usd` quando presente no ledger bruto).
    - Rejeita `opening` fora de ordem, eventos `retained`/`discrepancy`/`pricing_discrepancy`/`over_reservation` e eventos desconhecidos.
    - Para cada `admitted`: verifica `call_id` único, operação no prefixo permitido, `reserved_usd > 0`, **saldo acumulado antes do envio** (`running_actual + running_retained + reserved_usd <= cap_usd`, englobando prior autorizado + custo já liquidado + reservas abertas + nova reserva) e igualdade com `cumulative_{charged,actual,retained}_usd`.
    - Para cada `settled`: exige `admitted` anterior com reserva aberta para o mesmo `call_id` e operação, `actual_usd <= reserved_usd`, `actual_usd + released_usd == reserved_usd`, e igualdade com `cumulative_{charged,actual,retained}_usd`.
    - Exige zero reservas abertas remanescentes (`open_reservations == {}`), `admitted_order == settled_order` e `len(admitted_order) == len(wire_trace)`.
  - Valida no `wire_trace` que cada envio possui `last_admitted_call_id`, `last_admitted_operation`, `admitted_count_before_response == 1..N` (comprovando reserva durável anterior ao wire) e `admitted_authorization_ids == {AUTHORIZATION_ID}`.
  - Concilia somas reais (`sum(actual) + sum(released) == sum(reserved)`) com `manifest.actual_usd`, `manifest.charged_usd`, `manifest.retained_usd == 0` e `manifest.calls_by_operation`, sem confiar em positividade isolada ou mera igualdade `manifest.actual_usd == manifest.charged_usd`.
  - Usa apenas diagnósticos fixos e sanitizados em todas as assertivas.

## 4. `evals/tests/test_t054_suporte_repros_r12.py` (Prova isolada offline)

- 9 funções de teste (11 itens coletados/executados) lendo os bundles históricos reais de `focal-r10/bundles/` somente-leitura e invocando o mesmo oráculo candidato `_assert_cli06_operation_limit_stage_contract` (sem executar 49 focais, sem reexportar, sem infra real, sem rede paga):
  1. `test_repro_r12_01_positive_historical_gemini_ingestion_judge_11_sends_reconciles`
  2. `test_repro_r12_02_positive_other_historical_cli06_limit_bundles_reconcile` (3 operações complementares: 0, 25 e 31 envios)
  3. `test_repro_r12_03_negative_manifest_6_6_with_intact_ledger_rejected`
  4. `test_repro_r12_04_negative_settled_actual_exceeds_reservation_rejected`
  5. `test_repro_r12_05_negative_reservation_not_equal_actual_plus_released_rejected`
  6. `test_repro_r12_06_negative_divergent_sums_and_manifest_totals_rejected`
  7. `test_repro_r12_07_negative_cumulative_cap_exceeded_before_send_rejected`
  8. `test_repro_r12_08_negative_out_of_order_events_mismatched_ids_and_wire_order_rejected`
  9. `test_repro_r12_09_negative_non_finite_negative_values_and_nonzero_retention_rejected`
