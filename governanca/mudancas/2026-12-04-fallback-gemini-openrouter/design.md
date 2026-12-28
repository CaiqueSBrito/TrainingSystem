# Design — orçamento e auditoria do fallback Gemini

## Transporte

- E2 permanece no LiteLLM; E3/E4/E8 permanecem nos agentes e runners ADK existentes. A troca é no transporte da chamada lógica, não na sessão nem no turno. E8 inicial e reparo têm a mesma política.
- A configuração é opt-in. Só o identificador primário exato `gemini-3.1-flash-lite` (com prefixo `gemini/` em E2) é elegível. O destino é `openrouter/google/gemini-3.1-flash-lite`, com rota `google-vertex/global`, `allow_fallbacks=false`, `require_parameters=true`, `data_collection=deny` e `zdr=true`. Se os SDKs não preservarem as restrições na requisição efetiva, não habilitar a rota. Não tratar o catálogo como prova de acesso da chave ou autorização de dados reais.

## Tentativas e saída

- Com fallback ativo, o controlador da chamada é dono das tentativas das duas rotas. Google GenAI usa uma única tentativa por invocação; no LiteLLM, retries são zero. O adaptador ADK não pode copiar `http_options.retry_options.attempts` do Google para `num_retries` do LiteLLM: os parâmetros têm semânticas diferentes.
- A troca ocorre somente no 503 da origem, antes de conteúdo parcial, com tempo e tentativas restantes. Depois da troca não se volta à origem. `LLM_RETRY_ATTEMPTS=1` não permite fallback. O timeout de cada tentativa não ultrapassa o menor entre o limite da chamada e o prazo restante; a espera consome esse mesmo prazo. O 429 fica na política da rota atual, sem contornar a cota.
- Preservar schema, limite de saída, validação local, cancelamento e falha fechada. Não usar fallback para truncamento, conteúdo inválido ou recusado. Conservar os limites T-045, inclusive lotes e reparo único; não substituir nem concatenar trechos parciais.

## Evidência

Registrar a rota por tentativa da chamada lógica, não em um único campo agregado para todo E8. Usar identificadores de rota fechados e códigos sanitizados; não registrar payload ou segredo. A prova offline deve contar requisições no transporte, não só invocações do wrapper, e distinguir recusa antes do envio de erro entregue pela rota secundária. A prova remota isolada valida a disponibilidade e a resposta estruturada da rota alternativa; não induzir 503 no provedor real nem usar uma falha simulada como evidência de indisponibilidade externa.

Referências: planejamento técnico `ctx_c4a343040202`, [roteamento do OpenRouter](https://openrouter.ai/docs/guides/routing/provider-selection) e [catálogo ZDR](https://openrouter.ai/api/v1/endpoints/zdr). Código e provas ainda pendentes nesta etapa.
