# T-054 — Relatório de Preparação dos Casos CLI-01–08 (pré-G3)

- **Papel / Provedor:** `avaliacao-observabilidade` (Google / Antigravity)
- **Tarefa:** `T-054` (mudança `2026-12-11-teto-calibracao-deepseek`, dispatch `ctx_a7f9d505ffd0`, task `task_9103c47ab591`)
- **Worktree:** `/home/caique-brito/orca/workspaces/Training System/T-054-casos-cli`
- **Data:** 2026-12-12

---

## 1. Conferência inicial do snapshot e integridade

- Comando executado antes de qualquer criação de arquivo: `sha256sum -c governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/snapshot.sha256`
- Resultado: **Passou** (239/239 arquivos presentes e idênticos bit-a-bit; zero arquivos ausentes).
- Ausência de segredos: `test ! -f .env` (**Passou** — nenhum `.env` presente ou carregado).
- Nenhum arquivo de produto (`evals/lancador_teto_calibracao_deepseek.py`, `evals/runner_ressalvas.py`, `evals/runner_geracao.py`, `packages/*`), caso congelado T-053/T-048, dataset, dependência, lockfile ou arquivo canônico de governança (`tarefas/T-054.md`, `delta.md`, `progresso.md`) foi modificado.

---

## 2. Arquivos novos criados (escopo exclusivo T-054 pré-G3)

| Caminho | Papel | SHA-256 |
| --- | --- | --- |
| `evals/tests/t054_cli_support.py` | Suporte exclusivo de teste para execução da entrada pública CLI em subprocesso com negação física de rede externa, transporte HTTP sintético apenas na fronteira externa e observador de `taskType` de embeddings | `18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267` |
| `evals/tests/test_t054_cli_calibracao.py` | 45 casos pytest cobrindo integralmente CLI-01–08 e `EVAL-FIN-001`–`EVAL-FIN-009` | `f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.md` | Pacote de submissão G3 com seletores exatos, matriz requisito→caso e análise pré-correção | registrado em `casos-g3.sha256` |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.sha256` | Manifesto SHA-256 dos artefatos de submissão G3 | — |
| `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/relatorio-preparacao.md` | Este relatório de preparação | — |

---

## 3. Verificações e status exatos

| Verificação | Status | Observação literal |
| --- | --- | --- |
| Integridade `snapshot.sha256` (antes e depois) | `Passou` | 239/239 arquivos `OK`. |
| Segurança de imports pré-coleta (sem rede/segredos/SDKs) | `Passou` | `t054_cli_support.py` e `test_t054_cli_calibracao.py` importam apenas stdlib, `pytest`, `httpx` e constantes/helpers estáticos de `t053_financeiro_fixtures.py`; `test ! -f .env` OK. |
| Coleta focal sem `.venv` na worktree (`uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao.py`) | `Falhou` | Exit code `2` (`Failed to spawn: pytest`, worktree sem `.venv` e sem permissão para instalar dependências). `.venv` vazio criado pelo `uv` foi removido em seguida (`rm -rf .venv`). |
| Coleta focal com `.venv` somente leitura do coordenador (`UV_PROJECT_ENVIRONMENT=... uv run --no-sync pytest -p no:cacheprovider --collect-only -q evals/tests/test_t054_cli_calibracao.py`) | `Passou` | Exit code `0`, `45 tests collected in 0.13s`, zero dependências instaladas, zero rede. Saída literal registrada em `casos-g3.md`. |
| Execução dos casos CLI-01–08 (prova vermelha ou fluxo positivo pré-correção) | `Não executado` | Recusa temporária atual da CLI (`paid_run_not_authorized_under_t053`) já é conhecida; execução proibida antes do G3 e da implementação autorizada. |
| Implementação do lançador (`evals/lancador_teto_calibracao_deepseek.py`) | `Não executado` | Proibida antes do G3 humano. |
| Validador de governança (`uv run validar-governanca`), build/lint/formatador e suítes | `Não executado` | Fora da verificação autorizada deste despacho; validador será executado pelo coordenador após integração. |
| Pacote numérico operacional (79 envios / 84 min), corrida paga T-048, baseline, diff e promoção | `Bloqueado` | Exigem G3, implementação, revisão OpenAI, G4 e aprovação humana explícita dos limites, tarifas vinculantes e cotas reais. |

---

## 4. Limites, achados e pendências humanas

1. **Achado em `packages/llm/src/training_llm/__init__.py:200-226` (`taskType` em embeddings):** `GeminiModels._embed` não informa `task_type` em `EmbedContentConfig`; portanto, `taskType` não consta no payload JSON de transporte (`wire_task_type=None`), sendo a distinção documento/consulta expressa no prefixo do texto (`document_input` vs `query_input`). O transporte de aplicação não foi alterado; o observador de teste registra `wire_task_type` literalmente e classifica documento/consulta pelo conteúdo do payload no fio (nunca por ordem ou rótulo da guarda).
2. **Hipótese numérica 3 juízos / 22 embeddings documento / 6 consulta / 48 DeepSeek (79 envios):** mantida como hipótese explícita em **CLI-05** sem ajustar números; qualquer divergência contra a triagem real ou o traçado no fio bloqueará a consolidação do pacote numérico.
3. **Gate humano pendente:** aprovação **G3** dos 45 casos CLI-01–08 (`casos-g3.md` e `casos-g3.sha256`). Nenhum G3, G4, pacote operacional, limite ou corrida paga foi aprovado por este worker, e nenhum commit foi realizado.
