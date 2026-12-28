# T-054 — Submissão de Pacote Revisado (r10) ao Gate G3 — Fechamento Pontual do Item 5 B10-3 Pós-r9 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_01e68f01802c`, task `task_c4d36a3d94d4`)
- **Origem desta rodada r10:** fechamento pontual EXCLUSIVO do único remanescente (item 5, B10-3 — prova de canais exatos por chamada e exceção obrigatória) apontado em `revisao-openai-suporte-r9.md` (`ctx_9b1ea9d9a4cb`, linhas 35–37; construtor r9 `ctx_e144ce067bff`), preservando os itens 1–4 e os 8 braços de sabotagem aprovados na r9, sem redesign e sem alterar produto.
- **Autorização aplicável:** ordem do principal autorizando exclusivamente esta correção pontual do item 5 (B10-3) e a execução offline isolada do novo repro B10-3 + coleta segura dos 49 seletores. A dispensa humana de gates vigente **não** é tratada como dispensa de revisão independente nem de critérios técnicos/qualidade.
- **Revisão independente OpenAI r10 e autorização de nova focal:** **Pendente** (nenhum verde por inferência; revisão independente obrigatória antes de focal).
- **Execução dos itens 1–4 r9, focal CLI-01–08 r10/congelada, containers/PostgreSQL/Qdrant reais, APIs pagas, `.env` real, build/lint/formatador, validador e commit:** **Não executado**.
- **Identidade efetiva 22 documento / 6 consulta (A2, sem `task_type` ou prefixo sintetizado), teardown integrado real, pacote numérico operacional, corrida paga T-048, baseline, diff, promoção:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r10 (SHA-256)

Todos os manifestos históricos foram verificados integralmente com `sha256sum -c`:
- `casos-g3.sha256`: **Passou** (4/4)
- `casos-g3-r2.sha256`: **Passou** (5/5)
- `casos-g3-r3.sha256`: **Passou** (5/5)
- `casos-g3-r4.sha256`: **Passou** (6/6)
- `casos-g3-r5.sha256`: **Passou** (7/7)
- `casos-g3-r6.sha256`: **Passou** (19/19)
- `casos-g3-r7.sha256`: **Passou** (13/13)
- `casos-g3-r8.sha256`: **Passou** (16/16)
- `casos-g3-r9.sha256`: **Passou** (13/13)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)
- `repro-pos-r7.sha256`: **Passou** (5/5)

| Arquivo (novo r10) | Papel no pacote G3 r10 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r10.py` | Variante versionada r10 da fixture privada de PostgreSQL administrativo descartável (zero alteração funcional em relação à r9; apenas rótulos/imports r10 para preservação histórica). | `14b9c92119c379d2a28c006720af60a47e8303eff3db64d3cdc4da6741fcd18c` |
| `evals/tests/t054_cli_support_r10.py` | Variante versionada r10 do suporte CLI (zero alteração funcional em relação à r9; preserva integralmente `export_sanitized_evidence_bundle`, `sitecustomize`, B01–B10; apenas rótulos/imports r10 para preservação histórica). | `f0f9855c9eabf854121c8cda2929f3a46f756b0695a134ca0815749536273eee` |
| `evals/tests/test_t054_cli_calibracao_r10.py` | 49 casos executáveis pytest (**49/49 seletores idênticos em ordem exata a r9, r8, r7 e r6**; CLI-01–08: 2/1/4/13/2/12/2/13), com única alteração funcional localizada no oráculo compartilhado `_assert_exact_observer_error_channels` / `_parse_probe_call_windows` e na sonda nominal B10-3 (seção `5f`: exceções originais obrigatórias + janelas por chamada + exclusividade física JSONL vs `stderr`). | `9eda61e75dc5944d6bdd95fbe3ffcdbea7dfefb7d6df601596424bd0135e5fb7` |
| `evals/tests/test_t054_suporte_repros_r10.py` | Repro offline isolado EXCLUSIVO do item 5 (B10-3): 3 testes cobrindo (1) sonda nominal principal + `gemini_timeout` nos 4 modos com exceções originais obrigatórias e oráculo por chamada/origem física, (2) controles negativos sobre o oráculo (evento removido por chamada distinguindo `invalid_config` vs `valid_config`, duplicado, canal extra/indevido, evento fora de janela, `error_class` divergente, timeout) + falha obrigatória em subprocesso sem `EvalConfigError`/`ReadTimeout`, e (3) preservação integral dos 8 braços reais de sabotagem no subprocesso com `sitecustomize`. | `f38e2af5dd56b75f5125597052962449ffd69fc2194cb95ebb44bd0b42d4f635` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alteração.

---

## 2. Coleta offline segura (`pytest --collect-only`)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r10.py
```

- **Exit code:** `0` · **Casos coletados:** `49 tests collected in 0.26s` (comparação programática confirmou **49/49 seletores idênticos em ordem exata** a `test_t054_cli_calibracao_r9.py`; CLI-01 a CLI-08: 2/1/4/13/2/12/2/13).

---

## 3. Verificações realizadas e limitações honestas

1. **Verificações realizadas:**
   - `ast.parse` validado nos 4 módulos r10.
   - `sha256sum -c` verde em todos os manifestos históricos (`casos-g3` 4/4, `r2` 5/5, `r3` 5/5, `r4` 6/6, `r5` 7/7, `r6` 19/19, `r7` 13/13, `r8` 16/16, `r9` 13/13, `snapshot-suporte-r2` 268/268, `repro-pos-r7` 5/5) e no manifesto `casos-g3-r10.sha256`.
   - Comparação programática confirmou 49/49 seletores idênticos em ordem entre `test_t054_cli_calibracao_r9.py` e `test_t054_cli_calibracao_r10.py`.
   - Repro offline isolado exclusivo B10-3 `evals/tests/test_t054_suporte_repros_r10.py` executado com captura literal sanitizada (`repro-suporte-r10.{cmd,txt,exit}`): **3 passed, 1 warning, exit 0** em 28,69 s (sem repetir itens 1–4 da r9).
2. **Limitações honestas (sem falsificar status):**
   - **Revisão independente OpenAI r10 antes da focal:** **Pendente** (nenhum verde por inferência).
   - **Focal CLI-01–08 r10:** **Não executado**.
   - **Identidade efetiva 22 documento / 6 consulta (A2):** **Bloqueado** (produto não configura `task_type`; nenhum prefixo sintetizado).
   - **Teardown integrado real com Docker/PostgreSQL/Qdrant:** **Bloqueado** (nenhum container/banco real executado).
   - **Build, lint, formatador, validador, APIs pagas, `.env` real e commit:** **Não executado**.
