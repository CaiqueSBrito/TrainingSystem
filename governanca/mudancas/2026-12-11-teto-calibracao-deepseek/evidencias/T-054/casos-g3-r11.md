# T-054 — Submissão de Pacote Revisado (r11) — Quatro Correções Pontuais Pós-Focal Real r10 (`EVAL-FIN-001`–`EVAL-FIN-009`)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_bce6230f19e1`, task `task_6c78d710e960`)
- **Origem desta rodada r11:** correção pontual EXCLUSIVA das 4 falhas de suporte/oráculo observadas na única focal real r10 (`focal-r10/pytest.txt`: 44 passaram / 5 falharam, 49 casos, exit `1`, 166,531 s; não repetida), preservando a 5ª falha (CLI-05 — bloqueio de produto 22/6) e entregando análise técnica separada `alternativa-tecnica-28-embeddings.md` (não aplicada).
- **Revisão independente OpenAI r11:** **Pendente** (obrigatória após este patch; não supor tarefa verde).
- **Focal CLI-01–08 r11, 49 casos congelados, casos de exploração, infra Docker/PostgreSQL/Qdrant real, APIs pagas, `.env` real, build/lint/formatador, validador e commit:** **Não executado**.
- **Identidade efetiva 22 documento / 6 consulta (A2, CLI-05), alternativa técnica de 28 embeddings sem evidência tarifária oficial vinculante, pacote operacional e corrida paga T-048:** **Bloqueado**.

---

## 1. Preservação histórica e candidatos r11 (SHA-256)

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
- `snapshot-suporte-r2.sha256`: **Passou** (268/268)
- `repro-pos-r7.sha256`: **Passou** (5/5)

| Arquivo (novo r11) | Papel no pacote r11 | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_postgres_support_r11.py` | Variante r11 da fixture privada de PostgreSQL/Docker com correção pontual do defeito 1 (`resolve_verified_local_docker_env` distingue exit `!= 0` → `indisponível` de exit `0` com stdout vazio/whitespace → `identidade`). | `f19e78b7f1447d2ac2f028c442d8d2fa662d396b2fb0da9f9801b57b6b8b0169` |
| `evals/tests/t054_cli_support_r11.py` | Variante versionada r11 do suporte CLI (zero alteração funcional em relação à r10). | `0b99caff3ea31539f26afd53b6a8c4446b3ca8809b6ad30effed141836f89abc` |
| `evals/tests/test_t054_cli_calibracao_r11.py` | 49 casos executáveis pytest (**49/49 seletores idênticos em ordem exata a r10–r6**), com correções pontuais dos defeitos 2, 3 (contrato por operação/estágio em CLI-06) e 4 (imports `DEEPSEEK_MODEL` e `DEEPSEEK_ENDPOINT` da fixture canônica em CLI-08); CLI-05 preservado `Bloqueado`. | `d16ead67ca919e8c2a17f57e5752f1d9052a7fdd92cb7118293ae0060bd1b953` |
| `evals/tests/test_t054_suporte_repros_r11.py` | Repro defensivo offline isolado exclusivo dos 4 defeitos r11 (7 testes, sem focal, sem infra real, sem rede paga). | `c6c50e44e759da6740a6807b39a4fa72b13bc6cabbe1767bbae348eb52e58374` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/alternativa-tecnica-28-embeddings.md` | Documento técnico separado (NÃO aplicado) analisando limite único de 28 embeddings vs. 22/6; conclui **Bloqueado / Inviável** no estado atual sem evidência tarifária/cota oficial vinculante. | `ae7ad9d3f5c42819620a04696e2fc2cf86f654ff585d919dca715ab2e8640e37` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r11.cmd` | Comando exato do repro defensivo offline r11. | `e8709b1e43b3434ae497bb2086094e74eb7256e47d636ba421a116251020afd3` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r11.txt` | Saída literal do repro defensivo offline r11 (`7 passed in 0.12s`). | `43de393d5f6094d73850b50aeb345840b02de444dbbf0105258982c3615b2031` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/repro-suporte-r11.exit` | Código de saída (`0`) do repro defensivo offline r11. | `9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa` |

---

## 2. Coleta offline segura (`pytest --collect-only`)

```sh
UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" \
PYTHONPATH="$PWD" uv run --no-sync --offline pytest --collect-only -q evals/tests/test_t054_cli_calibracao_r11.py
```

- **Exit code:** `0` · **Casos coletados:** `49 tests collected in 0.05s` (**49/49 seletores idênticos em ordem exata** a `test_t054_cli_calibracao_r10.py`).
