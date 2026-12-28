# T-054 — Análise Técnica Separada (NÃO APLICADA): Alternativa de Limite Único de 28 Embeddings vs. Separação 22 Documento / 6 Consulta

- **Estado deste documento:** **Proposta/análise técnica somente — NÃO APLICADA.** Nenhuma política atual, guarda financeira, lançador, produto, modelo, `task_type` ou oráculo de CLI-05 foi alterado.
- **Conclusão executiva atual:** **Bloqueado / Inviável para aplicação imediata.** No estado atual do repositório **não existe evidência tarifária e de cota operacional oficial vinculante** comprovando que embeddings de documento e consulta no `gemini-embedding-2` compartilham tarifa, unidade faturável, teto de entrada e cota vinculantes. A única tabela presente no repositório é uma **fixture sintética de teste** (`evals/tests/t053_financeiro_fixtures.py:213-276`), explicitamente marcada com `"fixture_only": True` e `"not_authorized_tariff_or_default": True`, que **não prova tarifa operacional**.
- **Prioridade normativa:** preservar garantias financeiras e de auditabilidade, nunca buscar teste verde artificialmente. T-054 permanece separada do deploy geral e sem dispensa de qualidade.

---

## 1. Diagnóstico factual no código e na evidência da focal r10

1. **Produto não envia `task_type` na chamada real de embeddings:**
   - Em `packages/llm/src/training_llm/__init__.py:200-225`, tanto `embed_document(title, section_path, text)` quanto `embed_query(query)` delegam ao mesmo método `_embed(value)`, que invoca `self.client.models.embed_content(model=self.settings.embedding_model, contents=value, config=types.EmbedContentConfig(output_dimensionality=self.settings.embedding_dim, http_options=...))` **sem definir `task_type`**.
   - A focal real r10 (`governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/focal-r10/bundles/cli05_full_positive__2e11866066/wire_trace.jsonl`, linhas 1–31) comprovou no transporte que todas as 28 chamadas a `/v1beta/models/gemini-embedding-2:batchEmbedContents` chegam ao fio com `"wire_task_type": null`, `"wire_task_type_present": false` e `"wire_effective_embedding_kind": null`.
   - Consequentemente, `test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace` falha corretamente em modo fail-closed (`Bloqueado (A2 — identidade efetiva de embeddings não comprovada)`), conforme exigido pela proposta A2 (`proposta-correcao-suporte-oraculos-pos-revisao.md:30-35`).

2. **Classificação atual na guarda financeira depende de prefixo textual, não de `task_type`:**
   - Em `evals/lancador_teto_calibracao_deepseek.py:695-699`, a guarda classifica o POST de embedding apenas pelo prefixo textual do corpo:
     ```python
     is_query = sample_text.startswith("task: question answering | query:")
     op_name = "gemini_embedding_query" if is_query else "gemini_embedding_document"
     ```
   - E exige cotas separadas em `evals/lancador_teto_calibracao_deepseek.py:103-110,440-456` (`gemini_embedding_document` e `gemini_embedding_query`).
   - Como o prefixo textual é convenção interna do texto enviado (e não parâmetro `taskType` reconhecido pela API Gemini), ele serve apenas como diagnóstico auxiliar — **não prova identidade efetiva de tarefa no provedor** (A2).

3. **Tabela de preços presente no repositório é estritamente sintética:**
   - Em `evals/tests/t053_financeiro_fixtures.py:213-276`, tanto `gemini_embedding_document` quanto `gemini_embedding_query` aparecem com os mesmos valores fictícios (`"input_usd_per_1m_tokens": "0.15"`, `"documented_provider_max_input_tokens": 8192`, `"output_usd_per_1m_tokens": "0.00"`, `"reasoning_usd_per_1m_tokens": "0.00"`).
   - Entretanto, o próprio cabeçalho da fixture declara `"fixture_only": True`, `"not_authorized_tariff_or_default": True`, `"source": "fixture://t053-offline-synthetic-pricing"`. Logo, a igualdade numérica nessa fixture **não comprova** tarifação ou cota real vinculante no Google Gemini API.

---

## 2. Análise da alternativa: limite único de 28 embeddings (`gemini_embedding`)

A alternativa consistiria em unificar as duas chaves financeiras (`gemini_embedding_document` = 22 e `gemini_embedding_query` = 6) em uma única operação financeira de embedding com cota única de 28 chamadas (`max_calls = 28`), sem exigir comprovação de `task_type` na camada financeira da calibração.

### 2.1. Pré-condições obrigatórias (sem as quais a alternativa é INVIÁVEL / Bloqueado)

A unificação para limite único de 28 só pode ser considerada tecnicamente defensável se **TODAS** as condições abaixo forem comprovadas objetivamente antes de qualquer implementação:

1. **Evidência tarifária oficial vinculante (não fixture):** captura oficial, datada e com hash verificável da tabela de preços do provedor Google para o modelo/rota exatos (`gemini-embedding-2` em `:batchEmbedContents` / `:embedContent`), comprovando que documento e consulta (inclusive com `task_type` omitido) compartilham exatamente:
   - a mesma tarifa máxima aplicável por unidade faturável;
   - a mesma unidade faturável (tokens de entrada, sem adicional oculto ou diferenciação por `task_type`);
   - o mesmo limite superior documentado de tokens de entrada por requisição (`documented_provider_max_input_tokens`) que permita demonstrar o pior custo conservador antes de cada envio.
2. **Evidência de cota operacional compartilhada:** comprovação de que o provedor não impõe cotas/limites distintos entre chamadas de documento e consulta quando `task_type` está ausente, de modo que um limite único de 28 envios cubra integralmente a exposição financeira e operacional.
3. **Preservação integral das invariantes da guarda financeira:** mesmo com uma operação única de 28 chamadas, a guarda deve continuar garantindo, sem relaxamento:
   - reserva durável em `Decimal` (USD) gravada em ledger antes de cada envio físico (1:1 por requisição);
   - verificação pré-envio `gasto_liquidado + reservas_abertas + pior_custo_envio <= US$ 5,00`;
   - liquidação única e exata liberando somente a diferença comprovada pelo uso retornado;
   - retenção integral sob incerteza (`timeout`, HTTP `429`/`503`, queda, cancelamento ou uso inconclusivo);
   - ausência de retry/fallback oculto, exclusão mútua na raiz de histórico e ledger anti-reset.

**Situação atual das pré-condições:** as pré-condições **1 e 2 NÃO estão satisfeitas** no repositório atual (apenas fixture sintética existe). Portanto, o estado técnico da alternativa é **Bloqueado**.

---

## 3. O que permanece vs. o que se perde em relação à garantia 22/6

| Dimensão de garantia | Com separação 22 documento / 6 consulta (atual) | Com limite único de 28 embeddings (alternativa) | Avaliação |
| --- | --- | --- | --- |
| **Teto financeiro total (US$ 5,00)** | Garantido por reserva durável 1:1 antes de cada envio | **Permanece** (se tarifa/teto de entrada forem comprovadamente idênticos e vinculantes) | Equivalente sob pré-condição 1 |
| **Teto total de chamadas de embedding (28)** | `22 + 6 = 28` | **Permanece** (`28`) | Equivalente |
| **Reserva durável, liquidação e retenção sob incerteza** | 1:1 por `call_id` no ledger | **Permanece** (1:1 por `call_id` no ledger) | Equivalente |
| **Isolamento de cota entre fase de ingestão/reconciliação (22) e fase de recuperação (6)** | **Garantido:** bug que gere 23 embeddings de documento bloqueia na chamada 23; bug na recuperação bloqueia na 7ª consulta | **PERDE-SE:** um desvio na ingestão/reconciliação pode consumir até 28 chamadas de documento (invadindo a margem das 6 consultas) antes de o limite único disparar | **Perda real de proteção por fase** |
| **Detecção de inversão de papel (documento vs. consulta) na fronteira de transporte** | Exige comprovação de `task_type` efetivo (hoje `Bloqueado` em CLI-05 porque produto omite `task_type`) | **PERDE-SE** como invariante financeira: a guarda deixa de distinguir papel de documento e consulta no fio | **Perda explícita de observabilidade de papel** |
| **Qualidade semântica dos embeddings (`task_type` no modelo)** | **Não resolvida** pela guarda atual (produto omite `task_type`) | **Não resolvida** pela alternativa (continua sem `task_type` no produto) | Exige trilha LLM separada se desejado |

---

## 4. Opções de decisão humana e escopo próprio

Nenhuma dessas opções pode ser executada dentro da T-054 atual sem nova decisão humana e escopo dedicado:

1. **Opção A — Manter política atual 22/6 e resolver `task_type` no produto (Trilha LLM separada):**
   - Abrir mudança própria na trilha LLM (`packages/llm/src/training_llm/__init__.py`) para configurar `task_type` explícito (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`) em `_embed`, acompanhada de avaliação guiada RAGAS contra baseline, revisão independente e gates G1–G4.
   - **Prós:** preserva integralmente o isolamento 22/6 e resolve a lacuna semântica na origem.
   - **Contras:** altera comportamento de embedding de produto e exige ciclo completo de trilha LLM antes de desbloquear CLI-05.
2. **Opção B — Adotar limite único de 28 embeddings na camada financeira (Nova mudança / delta próprio):**
   - Somente **após** anexar evidência tarifária e de cota oficial vinculante do provedor Google (pré-condições 1 e 2).
   - Abrir mudança/delta formal com gates humanos G1/G2/G3/G4 para alterar `evals/lancador_teto_calibracao_deepseek.py`, schema de `pricing_table` e `run_limits`, e os casos G3 de CLI-05/CLI-06, registrando explicitamente a aceitação humana da perda de isolamento de cota entre 22 (documento) e 6 (consulta).
   - **Prós:** não altera semântica de embedding do produto nem finge identidade `task_type` inexistente.
   - **Contras:** perde detecção precoce por fase (22 vs. 6) e permanece **Bloqueado** até existir evidência oficial vinculante de tarifa e cota.
3. **Opção C — Manter T-054 bloqueada em CLI-05 (status atual):**
   - Mantém todas as garantias atuais intactas sem alterar produto nem política financeira até decisão humana entre Opção A e Opção B.

---

## 5. Conclusão

- **Aplicação nesta rodada:** **Não aplicada.**
- **Viabilidade imediata da alternativa de 28 embeddings:** **Bloqueado / Inviável no estado atual** por ausência de evidência tarifária e de cota oficial vinculante (a fixture sintética `t053_financeiro_fixtures.py` não comprova tarifa operacional) e por exigir mudança de política/código do lançador e decisão humana explícita sobre a perda do isolamento de cota 22/6.
- **Preservação:** CLI-05 permanece falhando de forma explícita e fail-closed (`Bloqueado`) em `test_t054_cli_calibracao_r11.py`; nenhuma identidade foi fabricada e nenhum critério de qualidade foi relaxado.
