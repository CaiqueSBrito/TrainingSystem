# T-054 — Matriz do Único Achado Remanescente (r12) — Conciliação Financeira do Prefixo CLI-06

- **Origem normativa:** revisão independente OpenAI r11 (`revisao-openai-suporte-r11.md` §19, dispatch `ctx_dd11cbd495e3` sobre construção Google `ctx_bce6230f19e1`), que aprovou por inspeção CLI-01, CLI-06 documento, CLI-08 e o perfil do limite `gemini_ingestion_judge`, mantendo como único remanescente de suporte/oráculo a comprovação financeira do prefixo em CLI-06.
- **Preservação histórica:** todos os manifestos históricos conferidos intactos (`casos-g3` 4/4 até `casos-g3-r11` 11/11, `snapshot-suporte-r2` 268/268, `repro-pos-r7` 5/5, T-053 3/3, T-048 4/4 e 23/23) e `focal-r10/` intocado (44/49 aprovados, 5 falhas, exit `1`, 166,531 s; não repetida). 49/49 seletores CLI-01–08 preservados em ordem exata. Produto, lançador, runners, T-053, T-048, lock, modelos, tarifas, `task_type`, semântica e `T-054.md` intocados.
- **Status honestos:**
  - **Prova isolada offline r12 (`repro-suporte-r12.{cmd,txt,exit}`):** **Passou** (`11 passed in 0.32s`, exit `0`; leitura somente-leitura dos bundles históricos reais `focal-r10/bundles/` invocando diretamente o oráculo candidato r12).
  - **Revisão independente OpenAI r12:** **Pendente** (obrigatória após esta entrega).
  - **Focal CLI-01–08 r12 / 49 casos congelados / exploração / reexportação / infra real / API paga / `.env` real / build / lint / formatador / validador / commit:** **Não executado**.
  - **CLI-05 (identidade efetiva 22 documento / 6 consulta, A2) e alternativa documental de 28 embeddings (`alternativa-tecnica-28-embeddings.md`, não aplicada):** **Bloqueado**.

---

## Matriz: único achado §19 → linhas exatas → prova e status

| Achado (`revisao-openai-suporte-r11.md` §19) | Linhas na r12 (`evals/tests/test_t054_cli_calibracao_r12.py`) | Regra implementada (campos reais do bundle + algoritmo `_scan_and_validate_history`) | Prova isolada offline (`evals/tests/test_t054_suporte_repros_r12.py`) | Status |
| --- | --- | --- | --- | --- |
| **Único achado §19 — Força da conciliação financeira no oráculo do prefixo CLI-06** (r11 linhas 2963–3004 checavam apenas positividade e `actual_usd == charged_usd` no manifesto, aceitando manifesto 6/6 com ledger intacto ou `actual_usd > reserved_usd`) | L43 (`InvalidOperation`), L2911–2933 (`_parse_cli06_decimal`), L2936–3309 (`_assert_cli06_operation_limit_stage_contract`), L3397 (`budget_cap_usd=CAP_USD`) | 1) **Valores finitos/não-negativos** (`_parse_cli06_decimal`, rejeita `None`/`bool`/`NaN`/`Infinity`/negativo, diagnóstico fixo/sanitizado).<br>2) **Ordem e abertura**: `opening` exclusivo no índice 0 com `authorization_id == "T-048"`, `cumulative_charged_usd == cumulative_actual_usd + cumulative_retained_usd <= cap5` (e `== prior_charged_usd` quando presente); veda eventos `retained`/`discrepancy`/desconhecidos.<br>3) **Por `call_id`**: `admitted` estritamente anterior a `settled`, `reserved_usd > 0`, `actual_usd <= reserved_usd`, `actual_usd + released_usd == reserved_usd`, sem reservas abertas remanescentes.<br>4) **Saldo acumulado antes de cada envio**: `running_actual + running_retained + reserved_usd <= cap_usd <= CAP_USD (5.00)` incluindo prior autorizado, custo já liquidado e reservas abertas; reconcilia `cumulative_{charged,actual,retained}_usd` em cada evento.<br>5) **Reserva durável anterior ao wire**: `admitted_order == settled_order`, `len(admitted_order) == len(wire_trace)`, `wire.last_admitted_call_id`, `wire.last_admitted_operation`, `wire.admitted_count_before_response == 1..N` e `wire.admitted_authorization_ids == {"T-048"}`.<br>6) **Somas reais e manifesto**: `sum(actual) + sum(released) == sum(reserved)`; `manifest.actual_usd == opening_actual + sum(actual)`; `manifest.retained_usd == 0`; `manifest.charged_usd == manifest.actual_usd + manifest.retained_usd <= cap5`; `manifest.budget_cap_usd == cap_usd`; `manifest.calls_by_operation == counts_by_op`. | **Positivos:** `test_repro_r12_01` (fecha os 11 envios reais de `cli06_limit_gemini_ingestion_judge__200ee917be`, US$ 0,0000264) e `test_repro_r12_02` (outros 3 bundles históricos CLI-06: 0, 25 e 31 envios).<br>**Negativos independentes:** `test_repro_r12_03` (manifesto 6/6 com ledger intacto), `test_repro_r12_04` (`actual_usd > reserved_usd`), `test_repro_r12_05` (`reserved != actual + released`), `test_repro_r12_06` (somas/totais divergentes mesmo `<= 5.00`), `test_repro_r12_07` (cap acumulado excedido antes do envio via prior autorizado e reservas abertas simultâneas), `test_repro_r12_08` (`settled` antes de `admitted`, ID desconhecido, `opening` fora de ordem, `admitted_count_before_response == 0`), `test_repro_r12_09` (`NaN`, negativo, retenção não-zero no manifesto e reserva aberta sem liquidação). | **Passou** (prova isolada offline: `11 passed in 0.32s`, exit `0`, `repro-suporte-r12.txt`). Focal r12: **Não executado**. Revisão independente OpenAI r12: **Pendente**. |

---

## Comando exato executado (prova isolada offline r12)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync --offline pytest -vv --tb=short evals/tests/test_t054_suporte_repros_r12.py
```

- **Exit code:** `0` (`repro-suporte-r12.exit`) · **Resultado:** `11 passed in 0.32s` (`repro-suporte-r12.txt`).
