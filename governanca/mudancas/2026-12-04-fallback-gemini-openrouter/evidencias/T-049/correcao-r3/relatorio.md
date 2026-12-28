# T-049 — correções E2/ADK/F07 e focal final

2026-12-05 · executor OpenAI · despacho `ctx_ae731c94961e` · revisão Anthropic pendente.

**T-049: Passou nos 250 casos offline do snapshot final. Agregado: Falhou, com 259 Passou e oito Falhou exclusivamente no preflight T-045.** Esses oito casos foram diagnosticados e preservados conforme o despacho, sem correção de arquivos da T-045. Nenhum resultado é aceite final, prova remota de Vertex/ZDR ou avaliação de qualidade.

## Alterações desta correção

- `packages/generation/src/training_generation/agents.py`: E2 com o Gemini exato usa a compatibilidade de transporte abaixo; E10 conserva seu caminho anterior. A conversão de eventos reconhece códigos internos fechados para timeout e saída inválida, sem copiar mensagens externas.
- `packages/generation/src/training_generation/fallback.py`: conserva status HTTP antes de o ADK convertê-lo em nome de exceção; retorna eventos com códigos sanitizados. Trata vazio, MAX_TOKENS e bloqueios antes de entregar o evento ao runner; conteúdo parcial continua impedindo retry/troca. Normaliza `error_code.value` quando o LiteLlm atribui um enum após a construção do Pydantic, preservando `SAFETY` como `blocked/SAFETY` na secundária ADK.
- `packages/generation/src/training_generation/input_transport.py` (novo): mantém E2 no LiteLLM, usando seu cliente HTTP real e a seleção normal de backend. Envia `thinkingBudget` numérico pelo passthrough nativo, pois o SDK instalado descarta `thinking.budget_tokens` para Gemini 3. Preserva somente o texto real de um candidato SAFETY em memória da tentativa, antes de o conversor LiteLLM apagá-lo, para a validação Pydantic existente; não inventa conteúdo nem altera a resposta HTTP. Não recupera conteúdo de prompt bloqueado ou resposta vazia. Libera o texto auxiliar e fecha o cliente ao terminar. Um `post` corresponde a um envio, sem o retry de ConnectError do método base; o timeout é recalculado na fronteira do envio pelo prazo restante.

Nesta rodada não foram editados `settings.py`, `training_llm/retry.py`, `training_llm/routing.py`, `chat.py`, CLI, contratos, prompts, exemplos de ambiente, ingestão, embeddings, E10 ou arquivos de avaliação. Não houve dependência nova, patch global de SDK, troca de modelo, relaxamento de schema/política ou alteração de oráculo.

Os métodos `judge`, `generate`, `_content_config` e as três funções de schema mantêm AST idêntica à entrada R2. Os limites e a política Vertex/ZDR do trabalho anterior continuam em vigor; a rota permanece desabilitada por padrão.

## Resultados preservados e snapshot final

| Evidência | T-049 Passou/Falhou | Limites T-045 R4 | Preflight T-045 R5 | Agregado |
| --- | --- | --- | --- | --- |
| `../implementacao/pytest.xml` | 182 / 68 | 9 Passou | 8 Falhou | 191 Passou, 76 Falhou |
| `../correcao-r2/pytest.xml` | 246 / 4 | 9 Passou | 8 Falhou | 255 Passou, 12 Falhou |
| `pytest.xml` desta pasta | **250 / 0** | **9 Passou** | **8 Falhou** | **259 Passou, 8 Falhou**, exit 1 |

R2 durou 200,03 s; a focal final R3 durou 199,08 s, com 267 casos e 14 warnings do SDK, sem skips/xfails. Os quatro casos T-049 ainda reprovados em R2 eram exclusivamente SAFETY secundário em E3/E4/E8 flashcard/E8 question. O LiteLlm faz atribuição posterior ao campo `error_code`; `str(FinishReason.SAFETY)` produz `FinishReason.SAFETY`, mas o valor canônico é `SAFETY`. A correção para `.value` foi seguida pela prova do novo snapshot. Não houve repetição de snapshot sem alteração para buscar sucesso.

`pytest.txt` e `pytest.xml` de todas as rodadas permanecem íntegros. `resultados-comparados.json` relaciona todos os casos, status e falhas; `fontes-pre-teste.sha256.json` fixa os seis fontes finais e foi conferido após o teste. As diferenças R2 estão nos arquivos `.diff` de `../correcao-r2/`; a diferença R3 é somente a normalização do enum no adaptador. Nenhum fonte mudou após o início da focal final.

Comando final; o comando R2 equivalente e a introspecção local dos tipos estão registrados em `comandos.json`:

```sh
UV_OFFLINE=1 LITELLM_LOCAL_MODEL_COST_MAP=True PYTHONPATH=governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/correcao-r3 uv run --no-sync pytest -v --tb=short -p t049_accounting_r3 governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/correcao-r3/test_fallback_t049.py packages/generation/tests/test_output_limits_t045_r4.py packages/generation/tests/test_preflight_t045_r5.py --junitxml=governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/correcao-r3/pytest.xml
```

O plugin de observação pytest exporta somente as listas de rota/status já capturadas pelo harness, o backend observado e o nome técnico do caso. Não substitui fixture, cliente, respostas, relógio ou asserções, nem exporta payload, headers, segredos ou documentos.

## Requisições reais do transporte local

`transporte.json` registra **371 entradas HTTP retidas nos servidores**, sendo 268 primárias e 103 secundárias, em 230 casos com fixture HTTP. Há mais seis envios primários de controle diferencial F09: os casos aprovados conferem cada controle bem-sucedido e depois limpam deliberadamente `wire.requests`; por isso esses seis não aparecem na captura final por caso. Assim, há **377 envios locais contabilizados para T-049**, incluindo os controles verificados pelas asserções originais; não são invocações de wrapper nem chamadas a modelos externos. Os 20 casos restantes são canários de schema sem fixture HTTP. Os testes T-045 não entram nesse total.

Os observadores de transporte real HTTPX/aiohttp registraram **38 envios** nos casos que os habilitam, com igualdade de multiplicidade/status com os servidores conferida pelo teardown aprovado. O F10 concorrente passou: seis envios observados e recebidos, E2 `503→200`, E3 `429→503→503→503`, correlação por chamada e trace. Não houve erro de cobertura de teardown ou destino externo bloqueado; as listas `denied` ficaram vazias. O número 38 é o subconjunto instrumentado pelos observadores, não o total de requisições da suíte.

F01 passou nas cinco etapas, conferindo schema recursivo, thinking, temperatura, teto de tokens, modelo, textos e política estrita no wire. F02/F04 provaram orçamento 2/3 sem retries HTTP extras para 503 persistente; F07 passou com a assimetria ratificada (primária/E2 aceitam SAFETY com conteúdo válido, ADK secundário bloqueia), sem retry/troca por recusa, truncamento, vazio ou saída inválida. F08/F09/F10 passaram com deadline compartilhado, timeout por tentativa, cancelamento, perda de credencial, política inválida, lotes mistos e tracing sanitizado nos cenários aprovados.

## T-045 separada e preservada

Diagnóstico completo: [diagnostico-t045.md](../correcao-r2/diagnostico-t045.md). São **seis AttributeError pela ausência de `RequestAdmission.preflight`** e **duas falhas em `acquire` por ausência da guarda de deadline antes/depois da espera**. Os oito casos falham igualmente nas rodadas preservadas e na focal final.

Retificação do relatório inicial: a classe está em **`packages/generation/src/training_generation/chat.py:658`**, não em `training_llm/__init__.py`; o método dos dois últimos casos é `acquire`, não `take`. O relatório inicial não foi reescrito. O hash de `chat.py` é idêntico na entrada da primeira implementação, na entrada desta correção e após os testes: `7a29da38860f87a9827677df10a74195bbc4e60369bd599c3aca52d758f23355`. Nenhum caso ou arquivo da T-045 foi corrigido para mascarar essas falhas; cabe ao dono dessa tarefa tratar o preflight e sua integração.

## Integridade e pendências de revisão

`sha256sum -c .../casos-propostos/casos.sha256` — **Passou** antes/depois; todas as cópias executadas do G3 preservam SHA-256 `342b9ae6cb8ad22861f20b7fa652847a24c16fa4ed289c4cd39be7b7cadce68a`. Não se modificou a tarefa nem se recalculou snapshot aprovado para acomodar registros de G3. `entrada.sha256.json`, `r2-preservada.sha256.json`, `preservacao.json` e os manifestos de artefatos permitem conferir a conservação da evidência reprovada, fontes protegidos e casos congelados.

Checkout compartilhado: `divergencias-desde-entrada.json` detectou alterações concorrentes em `evals/README.md` e `evals/deepseek_judge.py`, além dos dois fontes próprios alterados que já existiam. Esses arquivos de avaliação não foram editados, revertidos ou utilizados na implementação. `input_transport.py` é um arquivo novo desta entrega, portanto não aparece como divergência de um arquivo anterior.

| Verificação/pendência | Status | Alcance |
| --- | --- | --- |
| RAG-RES-001, casos offline aprovados | Passou | 250 casos T-049 do snapshot final, incluindo o controle de transporte. |
| RAG-RES-002, casos offline aprovados | Passou | Wire da política restrita e diagnóstico/tracing por chamada/tentativa nos cenários aprovados. |
| Limites T-045 R4 | Passou | Nove casos, sem alegar aprovação integral da T-045. |
| Preflight T-045 R5 | Falhou | Oito casos preservados e diagnosticados, fora da correção solicitada. |
| Validador de governança | Passou | `validador.txt`: 12 mudanças, 49 tarefas, 65 requisitos vivos. |
| Revisão Anthropic e segurança-llm | Não executado | Handoff ao coordenador; esta entrega não se autorrevisa. |
| Disponibilidade/aceitação real de Vertex/ZDR e diff RAGAS | Bloqueado | Chamadas externas e credenciais reais proibidas neste despacho; nenhuma execução remota ou avaliação paga. |
| G4 e ativação da rota | Não executado | Sem aceite final ou ativação; fallback desligado por padrão. |

Sem acesso a `.env`, chamadas externas, dependências novas, commit, push ou deploy. As provas offline não substituem acesso real à rota, qualidade de LLM, E12/jornada, nem revisão independente.
