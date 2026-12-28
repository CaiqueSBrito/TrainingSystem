# T-049 — pacote proposto para G3

Status dos testes e da coleta: **Não executado**. G3: **Não executado** (aprovação pendente; este pacote não registra aprovação humana). Nenhum código de produto implementado nesta entrega.

Escopo: RAG-RES-001 e RAG-RES-002, conforme `proposta.md`, `delta.md`, `design.md`, T-049, despacho inicial `ctx_22d5f9ec6406` e correção pré-G3 `ctx_33397405fa5e`. Revisão Anthropic: `/tmp/claude-1000/s/473620227152/scratchpad/revisao-T-049-casos.md`. Referência técnica Google: `ctx_c4a343040202`, relatório `/home/caique-brito/.gemini/antigravity-cli/brain/4924c24d-a4b3-4ee8-8ea8-ce2bba8c1f5a/plan-fallback-gemini-openrouter.md`. Os hashes dessas fontes estão em `referencias.sha256`.

Rodada atual: `ctx_9a75a4e30acb`, correções H1/H2 da revisão `/tmp/claude-1000/s/473620227152/scratchpad/revisao-T-049-casos-r2.md`. Os oráculos B1–B5 foram mantidos; nenhum caso foi aprovado ou executado nesta rodada.

Verificação sintática por `ast.parse`: **Passou**, sem importar ou executar o módulo proposto. Testes e coleta, incluindo os novos canários: **Não executado**. Essa verificação de sintaxe e os hashes não comprovam que o harness já funcionou em execução.

A afirmação anterior de ausência de `design.md` estava incorreta. O desenho existente foi lido nesta rodada e incluído nas referências: a rota é **`google-vertex/global` com ZDR**, `data_collection=deny`, `require_parameters=true`, `allow_fallbacks=false`; sem permitir AI Studio no OpenRouter, relaxar retenção ou migrar linhagem histórica. `LLM_TIMEOUT_SECONDS` permanece limite **por tentativa**, combinado com o saldo do deadline lógico herdado do turno; a troca não reinicia esse deadline.

## Arquivos e isolamento

- `test_fallback_t049.py.proposed`: casos pytest materializados, sem importação, coleta ou execução nesta entrega. O sufixo `.py.proposed` impede sua identificação como módulo Python coletável pelo pytest. A pasta também fica fora dos `testpaths` (`packages`, `apps`, `tools`, `evals`). Não há `conftest.py`, plugin, alteração de configuração ou arquivo novo nas pastas de testes ativos.
- `casos.sha256`: hashes dos arquivos deste pacote, exceto o próprio manifesto.
- `preservados.sha256`: fotografia anterior à escrita dos casos; inclui fontes e testes de `packages/generation`, `packages/llm`, `packages/contracts`, ADRs, exemplos de ambiente, configuração/lock e tarefa/evidências T-045. Exclui caches Python. É inventário de preservação, sem leitura de `.env` real e sem afirmar que alterações de outros workers eram limpas no início.
- `referencias.sha256`: hashes das instruções, escopo e planejamento consultados; não substitui o registro de gate.
- `reconciliacao-r2.json`: hashes anteriores e divergências de entrada, inclusive atualização externa da T-049 e correção da informação sobre `design.md`. `preservados.sha256` mantém a fotografia original de 151 arquivos, sem rebaselining.
- `reconciliacao-r3.json`: fotografia dos hashes anteriores à correção H1/H2 e checagem de preservação da rodada atual. O registro R2 permanece intacto.

Nenhum teste existente foi copiado ou alterado. O arquivo proposto é autossuficiente e não importa `conftest` nem casos congelados de outras tarefas. Os dublês são o provedor HTTP local, o exportador de spans em memória e, para a sequência impossível de representar como dois status HTTP numa resposta única, o transporte Gemini que emite parcial e depois `UNAVAILABLE`. Os observadores de `httpx.AsyncHTTPTransport.handle_async_request` e `LiteLLMAiohttpTransport.handle_async_request` delegam cada método original e leem deadline, timeouts e trace ID sem alterá-los. Serviço, loop de retry, orçamento, contratos, ADK Runner/LlmAgent e adaptadores SDK permanecem reais nos testes. Não se define `DISABLE_AIOHTTP_TRANSPORT`, não se altera a seleção de backend e não se injeta um cliente alternativo em `GenerationService`.

Para não contar wrappers aninhados duas vezes, um `ContextVar` guarda somente identidades de objetos `Request` ativos na mesma task; o token é restaurado ao sair, inclusive com cancelamento/erro. Não há deduplicação por URL, payload ou requisição já concluída: dois retries com corpo igual continuam contando duas vezes. Um `Counter` independente confere multiplicidade de `(rota, marcador de chamada, SHA-256 do corpo)` entre observações e servidor. Tráfego ausente no observador, contagem duplicada ou retry interno não observado causa erro explícito de cobertura no teardown, fora da captura de erros de produto. Os fingerprints são apenas correlação no harness, sem payload em diagnóstico de divergência.

O harness configura dois servidores descartáveis em `127.0.0.1`, sobrescreve credenciais apenas com valores fictícios na memória do processo de teste, remove proxies, solicita mapa de custos local LiteLLM e bloqueia DNS/conexões fora dos dois destinos. `GOOGLE_GEMINI_BASE_URL` cobre google-genai/ADK; `GEMINI_API_BASE` cobre LiteLLM direto de E2. Defaults globais de base URL do GenAI e `litellm.api_base/api_key` são neutralizados por monkeypatch, restaurado pelo pytest. O teardown denuncia qualquer tentativa de saída, mesmo quando o SDK a converte em erro sanitizado. Não acessa Postgres, Qdrant ou modelo externo. Essas medidas estão **escritas, Não executado**; não são prova de isolamento já realizado.

## Matriz dos casos

`STAGES`: E2 direto; E3/E4 via ADK; E8 flashcard e E8 question via ADK. Cada cenário parametrizado produz um caso para cada entrada aplicável.

| ID | Requisito | Comportamento observável exigido |
| --- | --- | --- |
| F01 | RAG-RES-001/002 | Primária 503, secundária 200: contrato real aceito, sequência HTTP `[primary, fallback]`, modelo exato, credenciais separadas e política estrita no wire. Comparação estrutural recursiva de schemas primário/secundário contra contrato canônico e sua derivação estrita, incluindo `required`, `items`, enums, tipos, limites, `$ref/$defs` e `strict`. Textos, temperatura, raciocínio e tokens preservados; E8 cobre ambos os tipos e reparo existente. |
| F02/F04 | RAG-RES-001/002 | Orçamento 2 ou 3 e 503 persistente nas duas rotas: exatamente 1 chamada primária e N−1 secundárias, mesmo com `Retry-After: 0`; nunca volta à primária, sem retries invisíveis no SDK ou na ponte ADK/LiteLLM. Erro final tem status e contagem exatos; auditoria distingue cada tentativa. |
| F03 | RAG-RES-001 | Orçamento 1: exatamente uma chamada primária e zero secundárias. |
| F05 | RAG-RES-001 | 408/429/500/502/504 seguidos de sucesso: retry permanece exclusivamente na primária, sem contornar quota com a rota alternativa. |
| F06 | RAG-RES-001 | 400/401/402/403/404/422 primários: uma tentativa, sem retry nem fallback. |
| F07 | RAG-RES-001 | Truncamento, saída vazia e JSON/schema inválidos: falha terminal na rota atual. SAFETY com conteúdo válido preserva o resultado vigente: primária Gemini e E2 direto aceitam o contrato; ADK/LiteLlm secundário marca `blocked/SAFETY`. SAFETY nunca causa troca ou retry extra; o único acesso secundário nesse cenário deriva de um 503 anterior. Veredito malicioso válido de E2 permanece malicioso. |
| F07 parcial | RAG-RES-001 | Transporte Gemini emite parcial e `UNAVAILABLE`: nenhum retorno de resultado, nenhuma segunda chamada primária ou secundária; parcial não concatena nem atravessa tentativas. ADK e o wrapper real continuam no caminho. |
| F07 limites | RAG-RES-001 | Item E8 da secundária com texto acima do limite fica bruto em E8 e é rejeitado pelo validador real consumido em E9. Sem confundir envelope bruto com entrega final ou alterar validação histórica. |
| F08 | RAG-RES-001 | Backoff sem espaço não envia a secundária. Deadline lógico é idêntico nas duas requisições; a primária consome 0,65s de 1s e a secundária de 0,55s deve ser cortada até 1,12s totais. Um reinício permitiria sucesso em aproximadamente 1,22s e reprovaria o caso. Observação HTTP exige `timeout=min(LLM_TIMEOUT_SECONDS,saldo)`. Caso distinto permite duas tentativas de 0,25s sob timeout por tentativa de 0,4s e turno de 2s, preservando o contrato vigente. Cancelamento impede nova tentativa. |
| F09 | RAG-RES-001/002 | Desligado explicitamente ou por padrão: permanece na primária; outro modelo não ativa rota fixa. Política inválida tem controle com fallback desligado e chamada primária bem-sucedida, depois exige recusa identificada pela opção do fallback. Credencial perdida após startup válido é injetada como dado de teste: a primária precisa atingir o servidor e devolver 503, sem qualquer envio secundário nem recuperação da chave por cache/ambiente. |
| F09 runtime | RAG-RES-002 | 400/401/402/403/404 da secundária: para após duas tentativas totais; não remove controles, não repete nem volta à primária. As restrições são conferidas no payload real recebido pelo servidor. |
| F10 lotes | RAG-RES-002 | Três chamadas E8 no mesmo turno usam primária, fallback e primária; cada chamada possui ID, rota, resultado e tentativas próprios, sem fallback persistente entre chamadas ou rótulo único que apague a mistura. |
| F10 concorrência | RAG-RES-001/002 | Resposta escolhida por marcador técnico no payload: E2 faz 503→200 em duas tentativas; E3 faz 429→503→503→503 em quatro. Seis requests totais. Etapa, ID de chamada no registro/span e trace ID no transporte correlacionam cada sequência/status, independentemente da intercalação entre tasks. |
| F10 privacidade | RAG-RES-002 | Pipeline de tracing de produção com exportador em memória e ADK real: spans de sucesso/falha preservam agregados; captura INFO, stdout/stderr, eventos, atributos, status e diagnóstico não podem conter as sentinelas privadas. Não há alegação de cobertura de toda a cadeia de exceções ou de auditoria por tentativa em logs/traces. |
| H1 canários do harness | H1 da revisão | HTTPX e LiteLLM/aiohttp reais, cada um contra o servidor local, com status 200 e 503 e um ou dois envios idênticos sequenciais. Quantidade e status devem coincidir no cliente, observador e servidor. A escolha explícita de backend existe somente nesses canários de verificação do harness, sem alterar o backend dos casos do produto. |
| H2 canários do harness | H2 da revisão | Os aliases enumerados snake_case/camelCase aceitam schemas equivalentes; ausência, duas grafias simultâneas, perda de required/items/limite aninhado, referência inválida ou strict=false são rejeitados. F01 permanece a prova de leitura da requisição real dos SDKs, enquanto esses canários validam somente o oráculo. |

## Contrato de observação proposto para G3

As interfaces públicas `GenerationService.input_verdict/classify/plan/generate` e contratos Pydantic existentes são usados diretamente. Os nomes de configuração de fallback seguem o planejamento Google e são apenas propostas neste arquivo: `GEMINI_OPENROUTER_FALLBACK_ENABLED`, `OPENROUTER_FALLBACK_DATA_COLLECTION`, `OPENROUTER_FALLBACK_REQUIRE_ZDR`, `OPENROUTER_FALLBACK_ALLOW_PROVIDERS`. Habilitar com política ausente ou incompatível deve falhar fechado. Não há edição em arquivos de ambiente.

Para a recusa de política, o caso propõe `ConfiguracaoInvalida.setting` com o nome exato da opção nova: um erro de inicialização independente de fallback não satisfaz o oráculo. A credencial ausente foi retirada do cenário de startup: E10 já a exige e faria o caso passar sem fallback implementado. O novo cenário conclui startup com chave válida e depois injeta sua perda em `settings.openrouter_api_key` por `object.__setattr__`, removendo também a chave fictícia do ambiente. Trata-se de entrada defensiva em dataclass congelada, sem substituir lógica; **não** prova mecanismo operacional de rotação de segredos e pressupõe revalidação antes da troca. Isso está explícito para revisão dos casos.

Cada entrada produzida pelo `turn_budget` continua correspondendo a **uma chamada lógica**, com `stage` e `attempts`. Para permitir teste defensivo por tentativa, este pacote propõe os campos adicionais abaixo. É contrato de diagnóstico interno a revisar em G3, sem migração de tabelas ou contratos externos:

```json
{
  "stage": "E8",
  "call_id": "identificador-tecnico-unico",
  "attempts": 2,
  "primary_attempts": 1,
  "fallback_attempts": 1,
  "route": "fallback",
  "effective_model": "openrouter/google/gemini-3.1-flash-lite",
  "fallback_used": true,
  "fallback_trigger_status": 503,
  "attempt_details": [
    {"attempt": 1, "route": "primary", "status_code": 503, "outcome": "error"},
    {"attempt": 2, "route": "fallback", "status_code": 200, "outcome": "success"}
  ]
}
```

Na primária, `effective_model` é o identificador configurado: `gemini/gemini-3.1-flash-lite` para E2 e `gemini-3.1-flash-lite` para E3/E4/E8. Nos spans, os atributos propostos pelo planejamento Google são `training.provider.{attempts,primary_attempts,fallback_attempts,route,effective_model,fallback_used,fallback_trigger_status}`. Os testes não congelam mensagens de exceção externas, timestamps, nomes privados de classes ou um schema de linhagem novo.

A correlação concorrente propõe também `training.provider.call_id` no span da etapa, igual ao ID da entrada de diagnóstico. O observador HTTP captura o trace ID real no contexto da requisição e o marcador técnico do payload de teste; não é exigido encaminhar `call_id` ao provedor, criar coluna ou modificar o contrato externo. `attempt_details.outcome` neste pacote continua indicando somente êxito/erro **HTTP**, não aceitação semântica da saída.

Há acoplamento explícito aos contextos privados `_CURRENT` e `_DEADLINE` de `training_llm.retry`, usados para observar orçamento/deadline; aos métodos de transporte dos SDKs instalados; e ao transporte Gemini no caso de parcial. Refatorar esses pontos exigirá rever o harness antes de executar casos congelados, sem alterar as expectativas de comportamento em silêncio.

Os casos HTTP contam requests que realmente chegaram ao servidor. Não tratam `num_retries=0`, `max_retries=0` ou `HttpRetryOptions(attempts=1)` isoladamente como prova; o comportamento observado deve revelar o vazamento de retries identificado na análise Google.

## Limites e próximo passo

Não foram executados testes, coleta (`--collect-only` incluída), build, formatter, linter ou chamadas de modelo. O validador local de governança exigido pelo pipeline foi executado sem sync e em modo offline: `UV_OFFLINE=1 uv run --no-sync validar-governanca` — **Passou**, exit 0, `governança OK: 12 mudança(s), 49 tarefa(s), 65 requisito(s) na spec viva`. Esse resultado não executa nem aprova os casos. O manifesto é calculado somente por leitura de bytes com SHA-256. Casos aprovados, produto, dependências, ADRs, ambiente e T-045 permanecem fora da edição.

São propostas de teste de transporte/comportamento, não prova de aceitação remota de Vertex/ZDR, disponibilidade, qualidade de LLM, persistência E12, SSE ou jornada real. Essas provas separadas continuam pendentes após G3 e implementação, conforme T-049. Nenhum resultado é convertido em `Passou` por inspeção, e não há skip/xfail para contornar o produto ainda ausente.

Entregar os paths e os hashes de `casos.sha256` ao orquestrador para G3. Só depois da aprovação registrada devem os casos ser instalados em coleta explícita/ativa e o produto implementado, sem modificar os bytes aprovados. Nenhuma implementação de produto é autorizada por este relatório.

## Reconciliação da revisão pré-G3

As cinco correções pedidas foram escritas, com status **Não executado**: B1 separa deadline lógico/timeout por tentativa e observa o deadline nas duas rotas; B2 compara schemas recursivos; B3 remove falso positivo da chave no startup e exige recusa específica da política; B4 preserva SAFETY com conteúdo por adaptador; B5 usa scripts assimétricos e correlação por chamada. Isso não representa nova aprovação independente ou G3.

Para B2, a comparação primária resolve referências locais porque o GenAI pode inlinear `$defs`; a secundária também exige a estrutura não expandida de `$ref/$defs`. Ambos mantêm `required/items`, enums, tipos e restrições aninhadas. A normalização admite somente anotações não restritivas, caixa de tipos, ordem de `required/enum/anyOf`, `nullable` equivalente à união com null e `const` equivalente a enum unitário. Referência inválida, remoção de constraints ou enfraquecimento de strict não são ignorados.

Divergências/limites que continuam registrados, sem estender o escopo desta correção:

- N1: `design.md` existia; a afirmação anterior estava errada e foi corrigida. O manifesto antigo de referências divergia somente na T-049 editada externamente; os hashes anterior/atual estão em `reconciliacao-r2.json` e a referência atual foi atualizada.
- N2: ainda não há casos específicos para 429/5xx secundários além de 503, nem ConnectError/ReadTimeout primários. Isso não é coberto por alegação genérica de teste de transporte.
- N3: permanecem agregados nos spans e detalhes HTTP no diagnóstico, sem prova por tentativa em logs/traces nem resultado semântico de HTTP 200 inválido. Também não se exige ausência de `fallback_trigger_status` quando não houve troca. São lacunas da proposta; não foram aceitas em nome do humano.
- N4: captura ampliada para INFO e stdout/stderr no caso de tracing; `__cause__/__context__` ainda não são percorridos integralmente.
- N5: defaults globais de URL/credencial foram neutralizados, mas flag de mapa local não desfaz importação anterior do LiteLLM. O bloqueio de rede continua obrigatório. Langfuse aponta para porta local não permitida para tráfego: se houver I/O além do exportador em memória no shutdown, a primeira execução deve revelar a incompatibilidade do harness; não há exceção liberando saída externa.
- N6: o caso de parcial continua dependente do transporte `Gemini.generate_content_async`; isso restringe a implementação a delegar a esse adaptador, conforme desenho atual.

A checagem de bytes é independente de teste/coleta. O relatório de divergências não transforma limites não executados em evidência de comportamento.

## Correções H1/H2 e distinção entre sucesso e falha

H1: a primária E2 e as secundárias LiteLLM passam a ser observadas também quando o backend real é aiohttp. F08 ainda exige exatamente duas observações e o mesmo deadline; F10 ainda exige seis requests com as sequências assimétricas originais e correlação por chamada. Não se removeu nenhuma dessas asserções para contornar a lacuna do observador. Canários escritos, **Não executado**, distinguem status 200 com corpo válido de status 503 e conferem que dois envios idênticos são dois, sem converter erro HTTP em sucesso de produto.

H2: a leitura do envelope aceita somente aliases equivalentes enumerados para `generationConfig/generation_config`, `maxOutputTokens/max_output_tokens`, `thinkingConfig/thinking_config`, `thinkingBudget/thinking_budget` e as quatro grafias `responseJsonSchema/response_json_schema/responseSchema/response_schema`. A semântica da família de schema é preservada: `response_json_schema` não passa a ser tratado como `response_schema`. Cada campo obrigatório deve ter **exatamente uma** grafia presente; ausência ou aliases simultâneos falham por `AssertionError` identificável, sem default. Não há coerção de tipos/valores nem renomeação dos campos do contrato. A comparação estrutural recursiva e o schema secundário estrito permanecem obrigatórios, incluindo refs, required, items e todas as restrições aninhadas.

Nos casos positivos de produto, resultado válido, sequência HTTP, observação de transporte e schema devem concordar; uma exceção inesperada do harness não é aceita como resultado válido. Nos casos negativos, o tipo/código de erro do produto e a quantidade/rota efetivamente recebida continuam sendo exigidos. As verificações independentes do observador são feitas no teardown e não podem ser satisfeitas por um `GenerationError` produzido a partir de falha interna do harness. Os canários de schema usam `pytest.raises(AssertionError)` apenas ao remover deliberadamente uma restrição ou apresentar aliases ambíguos, nunca como fallback da prova positiva.

A ressalva R2 sobre F09 permanece para decisão em G3: a injeção de perda de chave em dataclass congelado exige revalidação e pode excluir um desenho que armazene a credencial no adaptador. Esse caso foi mantido conforme o escopo de preservar B1–B5; não se presume que a restrição tenha sido aceita. A assimetria de SAFETY entre os adaptadores também continua explícita. H1/H2 corrigem o harness, sem resolver por conta própria essas decisões ou as lacunas N2–N6.
