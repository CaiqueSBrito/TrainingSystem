# T-054 — Submissão de Pacote Revisado (r9) ao Gate G3 — Correções Pontuais Pós-r8 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_e144ce067bff`, task `task_ee6ea371ed4b`)
- **Origem desta rodada r9:** correção pontual exclusiva dos 5 remanescentes demonstrados em `revisao-openai-suporte-r8.md` (`ctx_d774bb4e0396`), sem redesign e sem alterar produto.
- **Autorização humana literal aplicável:** «autorizo corrigir o suporte e os casos, pode continuar» (`tarefas/T-054.md`, referente a `proposta-correcao-suporte-oraculos-pos-revisao.md`, escopo A1–A5), com autorização do principal para correção pontual r9 (manifesto + B02/B07/B10) e execução exclusiva dos novos repros isolados offline (não autoriza focal 49/congelada, infraestrutura real nem APIs pagas).
- **Gate G3 r9 (aprovação dos novos bytes):** **Pendente de revisão independente OpenAI posterior e aprovação humana**. Nenhum G3, focal expressa ou G4 concedido.
- **Execução focal CLI-01–08, containers/PostgreSQL/Qdrant reais, APIs pagas, build/lint/formatador e validador:** **Não executado**.
- **Identidade efetiva 22 documento / 6 consulta (A2), teardown integrado real, pacote numérico operacional (79 envios / 84 min), corrida paga T-048, baseline, diff, promoção, commit/push/merge/deploy:** **Bloqueado / Não executado**.

---

## 1. Preservação histórica e candidatos G3 r9 (SHA-256)

Todos os manifestos anteriores foram verificados com `sha256sum -c`:
- `casos-g3.sha256`: **Passou** (4/4)
- `casos-g3-r2.sha256`: **Passou** (5/5)
- `casos-g3-r3.sha256`: **Passou** (5/5)
- `casos-g3-r4.sha256`: **Passou** (6/6)
- `casos-g3-r5.sha256`: **Passou** (7/7)
- `casos-g3-r6.sha256`: **Passou** (19/19)
- `casos-g3-r7.sha256`: **Passou** (13/13)
- `casos-g3-r8.sha256`: **Passou** (16/16)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)

| Arquivo (novo r9) | Papel no pacote G3 r9 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r9.py` | Variante própria r9 da fixture privada de PostgreSQL administrativo descartável (preserva integralmente r8: B02 1 linha/2 colunas, B03, B06, B07 e B09). | `dd4b3aadd836d6308bfb06eed3c9d43225fa2e1b91a1e240a99729361cf78dff` |
| `evals/tests/t054_cli_support_r9.py` | Suporte CLI r9 independente: endurece `export_sanitized_evidence_bundle` exigindo arquivo regular canônico `output_dir / "t053-manifest.json"` (sem fallback por glob/outro JSON) e presença obrigatória de `run_id` e `authorization_id` em stdout E no manifesto canônico com igualdade e autorização T-048, mantendo `opening` real sem `run_id` no evento; preserva integralmente todo o restante da r8. | `d2a4e0a2527543d0a654308361e3c00f06cfb9a1c8b7f26117491790b228b7f2` |
| `evals/tests/test_t054_cli_calibracao_r9.py` | 49 casos executáveis pytest (**49/49 seletores idênticos em ordem a r8, r7 e r6**), importando exclusivamente os módulos r9 próprios e preservando integralmente B01–B10 e todos os oráculos aprovados. | `9d98af4ee0020fffc24dc4f6ac200cdafedd9568c47528a59480940812dd348c` |
| `evals/tests/test_t054_suporte_repros_r9.py` | Suíte versionada exclusiva de 5 repros offline isolados cobrindo integralmente os 5 remanescentes da revisão r8 (Manifesto canônico + omissões isoladas, B02 cursor r7 + `info` malformado r8 nas 4 fronteiras do filho `sitecustomize`, B07 derivação JSONL + fallback real com `DROP`+`SELECT`, B10-2 comparação pública limpo vs injeção pertinente em slug e `reconcile_only`, B10-3 sabotagem dos wrappers reais no subprocesso `sitecustomize` + 4 modos inclusive `gemini_timeout`). | `28dc1e837206c86b58c29a2f6694d148e99ab46448df4d4110ce650c82392b4f` |

> **Nota sobre fixtures:** tarifas, tetos de tokens e limites continuam herdados exclusivamente de `evals/tests/t053_financeiro_fixtures.py` (`fixture_only: true`, `not_authorized_tariff_or_default: true`), sem alteração.

---

## 2. Coleta offline segura (`pytest --collect-only`)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r9.py
```

- **Exit code:** `0` · **Casos coletados:** `49 tests collected in 0.25s` (comparação programática confirmou **49/49 seletores idênticos em ordem exata** a `test_t054_cli_calibracao_r8.py`; CLI-01 a CLI-08: 2/1/4/13/2/12/2/13).

---

## 3. Verificações realizadas e limitações honestas

1. **Verificações realizadas:**
   - `ast.parse` validado nos 4 módulos r9.
   - `sha256sum -c` verde em todos os manifestos históricos (`casos-g3` 4/4, `r2` 5/5, `r3` 5/5, `r4` 6/6, `r5` 7/7, `r6` 19/19, `r7` 13/13, `r8` 16/16, `snapshot-suporte-r2` 268/268) e no manifesto `casos-g3-r9.sha256`.
   - Comparação programática confirmou 49/49 seletores idênticos em ordem entre `test_t054_cli_calibracao_r8.py` e `test_t054_cli_calibracao_r9.py`.
   - Suíte versionada de repros offline isolados `evals/tests/test_t054_suporte_repros_r9.py` executada com captura literal (`repro-suporte-r9.{cmd,txt,exit}`): **5 passed, 1 warning, exit 0** em 45,20 s (tentativa 1 com `SyntaxError: nonlocal` preservada intacta em `repro-suporte-r9-tentativa1.{cmd,txt,exit}`).
2. **Limitações honestas (sem falsificar status):**
   - **Revisão independente OpenAI r9 e Gate G3 r9:** **Pendente** (nenhum G3/focal expressa/G4 concedido).
   - **Focal CLI-01–08 r9:** **Não executado**.
   - **Identidade efetiva 22 documento / 6 consulta (A2):** **Bloqueado** (produto não configura `task_type`; semântica de embedding inalterada).
   - **Teardown integrado real com Docker/PostgreSQL/Qdrant:** **Bloqueado** (nenhum container/banco real executado).
   - **Build, lint, formatador, validador e APIs pagas:** **Não executado**.
