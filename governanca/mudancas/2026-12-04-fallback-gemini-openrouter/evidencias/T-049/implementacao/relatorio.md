# T-049 — implementação e prova focal única

2026-12-05 · executor OpenAI · despacho `ctx_030c69819c6b` · revisão Anthropic pendente.

**Resultado: Falhou.** Implementação entregue no checkout, sem aprovação técnica ou G4. Uma execução de pytest: **191 Passou, 76 Falhou**, exit 1, 199,60 s, 267 casos; sem skips/xfails. Os fontes finais são idênticos aos hashes de `fontes-pre-teste.sha256.json`; nenhuma correção foi aplicada após observar os resultados e não houve segunda execução. As falhas permanecem nos artefatos originais.

## Arquivos de produto desta entrega

- `packages/generation/src/training_generation/settings.py`: opt-in desabilitado por padrão, validação fechada da política explícita Vertex/ZDR e elegibilidade apenas dos identificadores exatos aprovados; erro de configuração identifica a opção sem incluir seu valor.
- `packages/generation/src/training_generation/agents.py`: conexão dos agentes ADK ao novo adaptador quando habilitado e rota alternativa do E2 direto; E10 conserva o caminho anterior. Com fallback desligado, os agentes conservam o transporte Gemini anterior.
- `packages/generation/src/training_generation/fallback.py` (novo): adaptador ADK real que delega ao Gemini primário e ao LiteLlm secundário; cópias de request por tentativa, schema completo na primária via `response_json_schema`, derivação estrita na secundária, credencial revalidada antes do envio, interrupção terminal após conteúdo parcial.
- `packages/llm/src/training_llm/retry.py`: orçamento com ID por chamada, diagnóstico de rota/tentativa e atributos sanitizados; preserva o hook anterior para chamadas não controladas pelo novo controlador.
- `packages/llm/src/training_llm/routing.py` (novo): tentativas compartilhadas, única transição após 503, sem volta à origem, mesmo deadline e timeout por tentativa limitado pelo saldo; evento de span sanitizado por tentativa.

Política enviada à secundária: modelo `openrouter/google/gemini-3.1-flash-lite`, `only=[google-vertex/global]`, `allow_fallbacks=false`, `require_parameters=true`, `data_collection=deny`, `zdr=true`. SDK GenAI com uma tentativa por invocação controlada; LiteLLM com `num_retries=0` e `max_retries=0`; não se copia `HttpRetryOptions.attempts` para o retry da ponte secundária. As falhas abaixo impedem afirmar cumprimento integral.

## Comandos e evidências

Início: leitura de AGENTS, progresso, pipeline, papel, T-049, delta, design e decisões F07/F08/F09; `git log --oneline -10`; `uv run validar-governanca` — **Passou**, 12 mudanças, 49 tarefas, 65 requisitos vivos.

Integridade: `sha256sum -c .../casos-propostos/casos.sha256` — **Passou**. A cópia executada `test_fallback_t049.py` é byte a byte igual a `test_fallback_t049.py.proposed`, SHA-256 `342b9ae6cb8ad22861f20b7fa652847a24c16fa4ed289c4cd39be7b7cadce68a`. Nenhum snapshot aprovado, manifesto ou T-049.md foi editado. A mudança do registro G3 não foi usada para revalidar bytes divergentes de referências antigas.

Único comando de teste (stdout/stderr em `pytest.txt`, JUnit em `pytest.xml`, exit em `pytest.exit`, classificação por caso em `resultados.json`):

```sh
UV_OFFLINE=1 LITELLM_LOCAL_MODEL_COST_MAP=True uv run --no-sync pytest -v --tb=short governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/implementacao/test_fallback_t049.py packages/generation/tests/test_output_limits_t045_r4.py packages/generation/tests/test_preflight_t045_r5.py --junitxml=governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/implementacao/pytest.xml
```

| Pacote focal | Passou | Falhou |
| --- | ---: | ---: |
| Casos G3 T-049 | 182 | 68 |
| Limites T-045 R4 | 9 | 0 |
| Preflight T-045 R5 | 0 | 8 |

Final: `UV_OFFLINE=1 uv run --no-sync validar-governanca` — **Passou**, mesma contagem; `validador.txt` e `validador.exit`. `git diff --check -- packages/generation packages/llm` e análise sintática dos cinco fontes — **Passou**. Isso não substitui as falhas funcionais.

## Transporte efetivamente contado

Contagem feita pelos servidores HTTP locais e pelos observadores reais HTTPX/aiohttp dos casos aprovados, sem substituir o loop de produto. Não houve erro de teardown de cobertura ou tentativa externa reportada pelo harness. Não foi salvo um dump global de requests; os números abaixo são as contagens conferidas pelas asserções executadas, inclusive antes da asserção posterior que falhou. Não são estimativas extraídas de `num_retries` ou contagens de wrappers.

| Grupo | Requisições conferidas | Limite da conclusão |
| --- | ---: | --- |
| H1, oito canários | 12 | Cliente, observador e servidor concordam para 200/503, dois backends, um/dois envios idênticos; todos Passou. |
| F01, cinco etapas | 10 | Dois envios por etapa, primária→secundária; quatro etapas ADK Passou, E2 falha depois da contagem ao conferir thinking. |
| F02/F04, cinco etapas, orçamento 2/3 | 25 | Sequências de dois/três envios conferidas antes do erro final; E2 Passou, ADK perde status ao chegar à API de erro. |
| F03, cinco etapas | 5 | Um envio primário, sem secundária; todos Passou. |
| F05, cinco status × cinco etapas | 50 | Dois envios somente primários para 408/429/500/502/504; todos Passou. |
| F06, seis status × cinco etapas | 30 | Um envio primário por caso, sem retry/troca; oito casos ADK falham depois ao apresentar 402/422 como 500. |
| F09, cinco status permanentes secundários × cinco etapas | 50 | Primária→secundária, dois envios; casos falham posteriormente na preservação do status ou no thinking primário E2. |

Esses grupos somam **182 requisições locais com contagem explicitamente verificada**, não o total de tráfego de toda a suíte. Não se declara o F10 concorrente como aprovado: sua asserção de status falhou antes das correlações finais de seis requests.

Também passaram os cinco casos de deadline lógico sem reinício, os cinco de timeout por tentativa sob prazo maior, cancelamento, descarte de parcial, perda de chave, política inválida, configuração desligada/default, modelo diferente, mistura de lotes E8 e limites locais de itens. F01 ADK comprova no wire os schemas e a política de roteamento nos quatro cenários. As provas remotas continuam separadas.

## Falhas que exigem correção de produto, sem mudar oráculos

1. **F01 E2 e F09 E2:** o LiteLLM primário não levou `thinkingBudget/thinking_budget` ao wire conforme exigido pelo contrato aprovado. F01 falha nessa checagem; não é falha de schema demonstrada por esse traceback. É necessário preservar o orçamento exato no transporte E2, sem alterar E10.
2. **F02/F04, F06, F09, F10:** exceções do adaptador atravessam o ADK e perdem status HTTP na conversão para evento. Observados 503 secundário→`status_code=None`, 402/422 primários→500. Sequências de requests são limitadas, mas a API de erro não conserva a classificação exigida. O timeout por falta de espaço no backoff ADK também chega como `provider`, não `timeout`.
3. **F07:** saída vazia nos agentes, truncamento secundário e SAFETY secundário recebem classificação `provider` em vez de `invalid_output`/`invalid_json`/`blocked`. SAFETY com conteúdo válido no E2 primário resulta em `invalid_output`, contrariando F07 ratificado. A semântica aprovada continua obrigatória; nenhuma expectativa foi relaxada.
4. **F10:** os cenários concorrente e tracing com falha ADK param no erro de status, antes das verificações completas de correlação/privacidade. Os cenários de tracing com sucesso passaram; não há prova integral da cadeia de falha.
5. **T-045 R5, oito falhas:** cinco `AttributeError` por ausência de `RequestAdmission.preflight`, um teste de reserva futura com a mesma ausência, um `take()` que dorme quando deveria recusar e um que não lança timeout após oversleep. `RequestAdmission` está em `packages/llm/src/training_llm/__init__.py`, que permaneceu com o hash de entrada. Essa funcionalidade preexistente da T-045 não foi alterada por esta entrega nem corrigida fora do escopo da T-049. Não há execução de baseline nesta rodada que permita atribuir causalidade histórica.

| Requisito/prova | Status | Evidência/pendência |
| --- | --- | --- |
| RAG-RES-001 | Falhou | Erros, thinking E2 e semântica F07/F08 nos casos acima; `pytest.xml`. |
| RAG-RES-002 | Falhou | Rota/schema ADK demonstrados, mas F09/F10 não completam o contrato; `pytest.xml`. |
| Disponibilidade real Vertex/ZDR e parâmetros aceitos remotamente | Bloqueado | Chamadas pagas proibidas nesta tarefa; catálogos/payload local não comprovam acesso real. |
| Diff RAGAS e qualidade real | Bloqueado | Sem autorização para chamadas pagas; nenhum runner de avaliação executado ou editado. |
| Revisão Anthropic / segurança-llm | Não executado | Coordenador deve despachar revisão independente com estas evidências e falhas preservadas. |
| G4 / ativação da rota | Não executado | Tarefa reprovada; opt-in continua desligado por padrão. |

## Preservação e limites

Os métodos `judge` (E10), `generate` (incluindo reparo/lote E8), `_content_config`, `generation_response_schema`, `gemini_response_schema` e `_strict_json_schema` têm AST idêntica ao arquivo de entrada `agents.py.before`. Os nove casos de limites T-045 R4 passaram; isso não transforma os oito preflights reprovados em sucesso. Todos os arquivos inventariados de ingestão e `packages/llm/src/training_llm/__init__.py` preservam seus hashes. Embeddings e juiz de ingestão não foram alterados.

`entrada.sha256.json` foi capturado após a primeira edição de settings.py; por isso não é baseline anterior dessa fonte. A tentativa inicial de inventário usou `python` inexistente (exit 127), corrigida para `python3` somente para captura de arquivos, antes das demais edições; não houve teste nesse comando. `agents.py.before` e `retry.py.before` preservam as entradas desses fontes. `divergencias-desde-inventario.json` registra também alterações concorrentes em `evals/runner_geracao.py` e `evals/runner_ressalvas.py`: não foram feitas por este worker, lidas para implementar, revertidas ou incorporadas aos seus diffs. Não se rebasearam os manifestos aprovados.

Não houve acesso a `.env` real, novas dependências, mudanças em contratos/ADRs/runner de avaliação, chamadas pagas, commit, push ou deploy. Evidências estão nesta pasta; `comandos.json`, hashes, JUnit e stdout mantêm o snapshot e os resultados para revisão. Correção e nova prova focal dependem da próxima orientação do coordenador, respeitando a execução única desta rodada.
