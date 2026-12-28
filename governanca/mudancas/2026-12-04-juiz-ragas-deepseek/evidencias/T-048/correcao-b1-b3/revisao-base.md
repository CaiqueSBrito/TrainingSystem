# T-048 — revisão independente da implementação (Anthropic, somente leitura)

2026-12-05 · tarefa Orca `task_d323c22c50cf` · despacho `ctx_03fab280dbeb` · implementação revisada: OpenAI `ctx_1ca1c33c131a`.

Escopo: leitura de `AGENTS.md`, `governanca/pipeline.md`, T-048, delta, plano de prova real, `casos-g3.md`, relatório de implementação e evidências, código em `evals/` (`deepseek_judge.py`, `judge_transport.py`, diffs de `runner_ressalvas.py` e `runner_geracao.py`, `README.md`) e o código-fonte instalado do LiteLLM 1.109.1 para conferir as suposições. Não houve edição, pytest, chamada a provedor nem promoção.

## Veredito

**Implementação offline: aprovada com ressalvas. Prova remota: liberável só depois de resolver B1 e B2 (antes da rede) e de registrar a decisão sobre B3.** Nenhum desvio dos casos G3 congelados foi encontrado.

## Integridade (Passou, só por hashes)

- `sha256sum` de `casos-g3.md` (`c0eb5320…`), `test_t048_juiz_ragas.py` (`01954176…`) e `plano-prova-real-isolada.md` (`dbe6e406…`) coincide com `casos_aprovados` da T-048; `SHA256SUMS` OK.
- `preservados.sha256`: os 23 arquivos OK. `entrega.sha256`: os 5 arquivos de `evals/` OK, ou seja, o código revisado é o código provado.
- Observação: existe `casos-propostos/__pycache__/test_t048_juiz_ragas.cpython-313-pytest-9.2.0.pyc`, sem versionamento e fora de `SHA256SUMS`. Ele não altera os bytes aprovados, mas deve sair da pasta congelada antes do commit.

## Bloqueantes para a prova remota

**B1 — O provedor observado está fixado em código com o valor do dublê.** `deepseek_judge.py:100-102` exige `_hidden_params["upstream_provider"] == "Sail Research"`. O LiteLLM preenche esse campo a partir de `provider` no corpo da OpenRouter (`llms/openrouter/chat/transformation.py`), o que confirma o mecanismo. A string `"Sail Research"`, porém, vem só da resposta sintética do teste (`test_t048_juiz_ragas.py:121`) e não foi conferida contra o `provider_name` do snapshot de endpoints que o plano §3.5 exige. Se o nome real for diferente, cada corrida gasta uma chamada paga e termina Bloqueado. Antes da rede: confirmar o nome no snapshot autorizado e registrá-lo. Se divergir, o código precisa mudar com nova revisão, sem editar os casos.

**B2 — Sem ID de resposta nas observações.** O plano §3.4–3.5 e o C18 pedem vincular cada resposta remota por **ID**, modelo e provedor observado. As observações (`deepseek_judge.py:88-110`) guardam número da chamada, modelo, política, schema, uso e custo, mas não o `response.id`. Assim a evidência remota não fica rastreável chamada a chamada. Correção pequena antes da prova; outra saída é a decisão registrada de aceitar a limitação.

**B3 — Custo observado tende a ficar Bloqueado.** O custo só vem de `usage.cost` no corpo da OpenRouter, que o LiteLLM copia para `additional_headers["llm_provider-x-litellm-response-cost"]`. Conferi que esse caminho não usa o catálogo, então a origem está correta. O próprio LiteLLM anota que esse campo vem "quando `usage.include=true`", e o POST do candidato não envia `usage`. O dublê também não traz `cost`, então esse caminho não tem nenhum teste. O código falha fechado (`cost_status=Bloqueado`), o que está correto. Mesmo assim, se a OpenRouter não devolver `cost` por padrão, a etapa paga não permitirá concluir nada sobre economia, um dos objetivos da mudança. Isso exige decisão do humano antes da rede: aceitar o Bloqueado para economia ou incluir `usage.include` no transporte, o que muda o corpo do POST e passa por revisão.

## Ressalvas não bloqueantes

- **R1 — O classificador compartilhado muda o diagnóstico do Sol no Faithfulness.** `judge_transport.classify_eval_exception` agora verifica timeout antes do status e passou a reconhecer `APITimeoutError` e `IncompleteOutputException`. Como `litellm.Timeout` herda de `openai.APITimeoutError` e traz `status_code=408`, um timeout Sol que antes saía como `provider/408/true` agora sai como `timeout/null/true`. O `IncompleteOutputException` Sol saía como `provider/null/null` e agora sai como `invalid_output`. O fingerprint, o modo, os retries e o orçamento ficam iguais, e `parar` também. Só os campos de diagnóstico do relatório Sol mudam, e N1 não cobre isso. O relatório afirma que o "caminho E10 [foi] preservado": convém registrar essa diferença.
- **R2 — O Faithfulness DeepSeek não exige calibração.** No runner de ressalvas, `--execute` exige calibração DeepSeek Passou, mas `run_faithfulness_evaluation` aceita o candidato sem calibração. Isso cumpre os casos G3, que tratam da calibração no runner de ressalvas, mas um relatório Faithfulness DeepSeek não deve servir de evidência de promoção enquanto a regra não for decidida.
- **R3 — Rótulo de falha impreciso.** Em `_candidate_failure_report`, todo `EvalBlockedError` que não seja de orçamento vira `transport_identity`, inclusive "Caso X não possui retrieved_contexts". O status continua Bloqueado, então só o rótulo do diagnóstico fica errado.
- **R4 — Parser numérico permissivo.** `int()` e `float()` em `from_mapping` aceitam `1_000`, dígitos Unicode e notação `1e3` para o timeout. Isso não contraria o G3, mas é mais permissivo que "inteiro positivo" no sentido literal.
- **R5 — Egresso do LiteLLM na corrida real.** Sem `LITELLM_LOCAL_MODEL_COST_MAP=True`, o import do LiteLLM baixa o catálogo de custos por HTTP síncrono, fora da OpenRouter. O plano remoto deve fixar essa variável no comando ou declarar esse egresso como autorizado.
- **R6 — Mesmo teto nas duas corridas.** `max_calls` faz parte do fingerprint e precisa ser igual na calibração e na avaliação. O plano já prevê 48 nas duas. Se 48 não bastar para a contagem real do RAGAS instalado, a correção é nova configuração com nova calibração, nunca aumentar o teto no meio da corrida. O cálculo do plano (até 3 contextos × precisão, uma chamada por contexto) coincide com o comportamento de `ContextPrecisionWithReference`.

## Conferido sem problema

- **Transporte estruturado:** Instructor `JSON_SCHEMA`, `strict=true`, `strict_schema` recursivo (fecha `$defs` e itens de lista sem mexer nas classes compartilhadas) e validação local `strict`/`extra="forbid"` antes do descarte de extras. Saída truncada (`length`) cai em `IncompleteOutputException` e vira `invalid_output`. Os campos de rota e ferramentas que poderiam enfraquecer o pedido são removidos e reaplicados pelo transporte.
- **ZDR e rota:** `extra_body.provider` com `only=[slug]`, `require_parameters`, `allow_fallbacks=false`, `zdr=true` e `data_collection=deny`. O slug é validado como exatamente `sail-research/fp4/us` no parser, no manifesto e no comparador.
- **Retries:** no caminho assíncrono, o LiteLLM 1.109.1 (`_get_wrapper_num_retries`) só usa o global `litellm.num_retries` quando `num_retries is None`, e o candidato envia `0` explícito. `retry_policy` é removido e o Instructor recebe `max_retries=0`. O caminho síncrono (`utils.py:2229`, `kwargs.get(...) or litellm.num_retries`) cairia no global, mas o candidato não o usa. O C14 manual continua necessário.
- **Contabilização:** a admissão acontece com lock antes do I/O, consome a vaga mesmo quando a chamada falha e o teto zero bloqueia. O orçamento é igual a `cfg.max_calls`, e o `max_calls` da corrida Faithfulness também. O esgotamento é tratado como `EvalBudgetExceeded`, nunca como erro do provedor.
- **Privacidade:** as observações não guardam texto, chave nem corpo da requisição. Os erros são reescritos `from None` com categoria sanitizada e o log do SDK é redigido dentro de `create`. Ressalva: `__context__` continua apontando a exceção original, mas não é impresso. O C17 (CLI, traceback e logs assíncronos do LiteLLM fora do contexto redigido) segue Não executado.
- **Metadados e compatibilidade Sol/E10:** o payload Sol mantém os 9 campos, porque `transport_payload()` retorna `{}` para juízes que não são o candidato. O `model_serializer` de `_JudgeManifest` remove os campos aditivos fora do DeepSeek, o que preserva o hash da calibração histórica. Os comparadores exigem presença e igualdade de `TRANSPORT_FIELDS`, a identidade duplicada `config`/`config.judge` e `judge_config_sha256` recalculado. O caminho Sol nos dois runners continua no código anterior, `_build_real_litellm_instructor_client`/`_admitted_transport`; ver a exceção R1. Saída DeepSeek com `open("x")` e recusa de arquivo já existente.

## Limites dos 160 testes

- São 20 funções congeladas com parametrização, rodadas uma vez com `LITELLM_LOCAL_MODEL_COST_MAP=True`. Não reexecutei nem validei o log além da leitura do relatório.
- As respostas HTTP são sintéticas e combinam com a implementação em pontos que ninguém verificou contra a API real: nome do provedor (B1), ausência de `usage.cost` (B3) e `response.model` igual ao slug datado. Por isso, provam o contrato do transporte, não a compatibilidade com a OpenRouter nem com a Sail Research.
- Não cobrem C14–C21 nem a parte operacional de C22: defaults globais conflitantes, concorrência, elegibilidade remota, CLI hostil e logs, metadados declaratórios contra a captura, calibração real, `--execute` sem calibração e baseline. Também não cobrem a mudança de classificação do Sol (R1), o custo nem o ID de resposta (B2).
- A prova original (R1, 106 passed e 54 failed) continua registrada como Falhou. A segunda prova mudou apenas o ambiente do comando.

## O que falta antes da prova remota

1. Resolver B1 e B2 (ou registrar as decisões) e decidir B3 com o humano.
2. Registrar R1 e R2 na T-048. Remover o `__pycache__` da pasta congelada.
3. Seguir `plano-prova-real-isolada.md` com autorização numérica própria, snapshot de endpoints/ZDR que confirme `provider_name` e suporte a `structured_outputs`, `LITELLM_LOCAL_MODEL_COST_MAP=True` e o teto de 48 em calibração e baseline.
