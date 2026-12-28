# T-054 — Submissão de Pacote Revisado (r12) — Conciliação Financeira do Oráculo de Prefixo CLI-06 (`EVAL-FIN-002`/`004`/`006`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_ffbe4403ac4d`, task `task_a876ab036c90`)
- **Origem desta rodada r12:** único achado remanescente da revisão independente OpenAI r11 (`revisao-openai-suporte-r11.md` §19, dispatch `ctx_dd11cbd495e3` sobre construção `ctx_bce6230f19e1`): força da comprovação financeira no oráculo do prefixo autorizado de CLI-06 (`_assert_cli06_operation_limit_stage_contract`), preservando integralmente CLI-01, CLI-06 documento, CLI-08, B01–B10, r11, históricos e a única focal r10 (`focal-r10/pytest.txt`: 44 passaram / 5 falharam, exit `1`, 166,531 s; não repetida).
- **Revisão independente OpenAI r12:** **Pendente** (obrigatória após este patch; não supor tarefa verde).
- **Focal CLI-01–08 r12, 49 casos congelados, casos de exploração, reexportação de infra, Docker/PostgreSQL/Qdrant real, APIs pagas, `.env` real, build/lint/formatador, validador e commit:** **Não executado**.
- **Identidade efetiva 22 documento / 6 consulta (A2, CLI-05), alternativa documental de 28 embeddings (`alternativa-tecnica-28-embeddings.md`, não aplicada), pacote operacional e corrida paga T-048:** **Bloqueado**.

---

## 1. Preservação histórica e candidatos r12 (SHA-256)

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
- `casos-g3-r10.sha256`: **Passou** (10/10)
- `casos-g3-r11.sha256`: **Passou** (11/11)
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)
- `repro-pos-r7.sha256`: **Passou** (5/5)
- `T-053/casos-g3.sha256`: **Passou** (3/3)
- `T-048/casos-propostos/SHA256SUMS` e `preservados.sha256`: **Passou** (4/4 e 23/23)

| Arquivo (novo r12) | Papel no pacote r12 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r12.py` | Variante versionada r12 da fixture privada de PostgreSQL/Docker (AST idêntica à r11 após normalização de versão; zero mudança funcional). | `736009f7aabd6f32e092e777c73219ff018e6729fd25f7c9a00c035e9cdb19c0` |
| `evals/tests/t054_cli_support_r12.py` | Variante versionada r12 do suporte CLI (AST idêntica à r11 após normalização de versão; zero mudança funcional). | `3df8a9597743e82189cb8a0860c2b44b49f49c4a521a866a1c801cd6c122d3f4` |
| `evals/tests/test_t054_cli_calibracao_r12.py` | 49 casos executáveis pytest (**49/49 seletores idênticos em ordem exata a r11–r6**); única mudança funcional no oráculo de conciliação financeira do prefixo CLI-06 (`_parse_cli06_decimal` e `_assert_cli06_operation_limit_stage_contract`, linhas 2911–3310 e chamada explícita com `budget_cap_usd=CAP_USD` na linha 3397); CLI-05 preservado `Bloqueado`. | `d28fdc650db0ce88c679e5ee401b403cdf59ca2bfe85edf9aa541ae7fc9b5d6e` |
| `evals/tests/test_t054_suporte_repros_r12.py` | Prova isolada offline exclusiva do oráculo candidato r12 lendo os bundles históricos `focal-r10/bundles/` somente-leitura (11 itens: 1 positivo principal de 11 envios + 3 positivos dos demais estágios CLI-06 + 7 controles negativos independentes; sem focal, sem reexportação, sem infra real, sem rede paga). | `6e4eeab4a890bb5ffc9f415ab6a3d77f36c4b344352fca748144e48e100281dd` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r12.cmd` | Comando exato da prova isolada offline r12. | `b73bc66ec5baf7e5cc8cea627191964799c08efd968a7209e7da53a7f20c2571` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r12.txt` | Saída literal da prova isolada offline r12 (`11 passed in 0.32s`). | `7aa82131c5317ec8dccf3abd40b17669f2238aeca70fedd3b3b251264c4ec053` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r12.exit` | Código de saída (`0`) da prova isolada offline r12. | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |

---

## 2. Coleta offline segura (`pytest --collect-only`)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r12.py
```

- **Exit code:** `0` · **Casos coletados:** `49 tests collected in 0.05s` (**49/49 seletores idênticos em ordem exata** a `test_t054_cli_calibracao_r11.py`–`r6.py`).
