# Comparação RAGAS pós-atualização do limite OpenRouter (snapshot `6c1df76` com T-038)

- **Data (UTC)**: `2026-12-03`
- **Snapshot commitado avaliado**: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (worktree destacado `/tmp/t038-eval-6c1df76`, sem alterações não commitadas do checkout principal; removido após a execução)
- **Baseline de referência**: `ragas-run-b647f4ac987c` (`baseline-inicial-v1.0.1.json`)
- **Dataset / Juiz / Calibração**: `ressalvas-recuperacao-segura-v1` `1.0.1` (`8f0d3582ffca643727089879959982f25c87387b56db93fb2a95f1ce339bae8d`) / `openrouter/openai/gpt-6.1-sol` / `ragas-calib-0fd37cd1aae7` (inalterados)
- **Status geral da execução**: **`Bloqueado`** (falha externa de provedor durante a ingestão de documentos; sem repetição)

---

## 1. Pré-flight sem modelos

- `preflight.json` (`run_id`: `preflight-16b549cf7ce6`):
  - `evaluation_status`: `Não executado`
  - `blockers`: `[]`
  - `credentials_present`: `GEMINI_API_KEY: true`, `OPENROUTER_API_KEY: true`
  - Todos os pacotes do workspace (`evals.runner_ressalvas`, `training_retrieval`, `training_contracts`, `training_ingestion`, `training_lineage`, `training_llm`) foram importados exclusivamente do worktree commitado `/tmp/t038-eval-6c1df76`.
- Consulta somente leitura ao saldo da chave OpenRouter (`GET https://openrouter.ai/api/v1/key`, campos numéricos sanitizados em `openrouter-key-antes.json`):
  - `limit`: `2` USD | `usage`: `0.554741` USD | `limit_remaining`: `1.445259` USD (confirmando a atualização de limite informada pelo humano).

---

## 2. Execução real única e causa do bloqueio

- **Observação de setup local (sem chamada a modelos)**: uma tentativa inicial falhou imediatamente no setup do sandbox (`ValueError: Defina APP_POSTGRES_DB no ambiente ou no .env`) porque `create_lineage_engine()` lê `.env` no diretório corrente do worktree destacado; criado symlink somente leitura de `.env` no worktree antes da execução real única.
- **Execução real única (`exit_code = 1`)**:
  - Rodou em sandbox descartável (`_disposable_evaluation_sandbox`: banco PostgreSQL temporário `eval_ressalvas_*` + container Qdrant descartável) e foi interrompida em ~37 s durante a etapa de **ingestão de documentos** (`execute_scope_ingestion_and_retrieval` → `_ingest_document_with_resumable_retries` em `evals/runner_ressalvas.py:129`):
    ```
    EvalProviderError: Falha sanitizada no juiz RAGAS: provider
    ```
  - Apesar da mensagem fixa de `EvalProviderError`, o traceback (`ragas-stderr.txt`) comprova que a exceção foi levantada a partir de `IngestionStageError` (`category="provider"`) na ingestão (provedor Gemini: juiz de ingestão/embeddings), **antes** da etapa de recuperação (`E7_context`, não houve geração de `e7-vizinhos.jsonl`) e **antes** de qualquer chamada ao juiz RAGAS no OpenRouter.
  - `comparacao.json` não foi gerado. Conforme a regra de execução única sem retry em erro, a execução **não foi repetida**.

---

## 3. Veredito por métrica

| Métrica | Baseline (`ragas-run-b647f4ac987c`) | Candidato (`6c1df76`, `RetrievalService` + T-038) | Delta | Status exato | Motivo |
| --- | ---: | ---: | ---: | --- | --- |
| `context_precision_with_reference` | `1.0000` | — | — | **Bloqueado** | Execução interrompida na ingestão por `EvalProviderError` (provedor) antes da recuperação e do juiz RAGAS |
| `context_recall` | `1.0000` | — | — | **Bloqueado** | Execução interrompida na ingestão por `EvalProviderError` (provedor) antes da recuperação e do juiz RAGAS |
| `deterministic_provenance_hit_rate` | `1.0000` | — | — | **Bloqueado** | Execução interrompida na ingestão antes da recuperação |
| `faithfulness` | `Não se aplica` | `Não se aplica` | — | **Não se aplica** | Escopo restrito a ingestão e recuperação segura, sem estágio de geração (E8) |

---

## 4. Custo observado

- **OpenRouter (`openrouter-key-antes.json` → `openrouter-key-depois.json`)**:
  - Antes: `usage = 0.554741` USD | `limit_remaining = 1.445259` USD
  - Depois: `usage = 0.554741` USD | `limit_remaining = 1.445259` USD
  - **Custo observado no OpenRouter**: **`$0.000000` USD** (nenhuma requisição chegou ao juiz RAGAS).
- **Gemini API (ingestão parcial antes da falha de provedor)**: custo não exposto pelo runner/API (`Não disponível`).

---

## 5. Limpeza da sandbox e escopo preservado

- Worktree temporário `/tmp/t038-eval-6c1df76`: removido (`git worktree list` lista apenas o checkout principal).
- Container Qdrant descartável: removido (`docker ps -a` sem containers `eval`/`ressalvas`).
- Banco PostgreSQL temporário `eval_ressalvas_*`: removido (`SELECT datname ... LIKE 'eval_ressalvas_%'` retornou `[]`).
- Nenhuma evidência anterior de `T-036` ou `T-038` foi sobrescrita; `T-017` não foi executada; nenhum modelo, limiar, prompt, dataset, caso ou frontmatter foi alterado; sem commit/push/deploy.
