# T-040 e T-021 — prontidão offline

Em 2026-12-13, a seleção de complementos offline **Passou** com **44 testes**, em uma chamada ao pytest, exit `0`, em 6,48 s. A prova integral com Langfuse está **Bloqueado** para esta rodada. O **Falhou** histórico da R5 permanece, com HTTP 503 em E3 após três tentativas e ausência de E4–E11.

## Recorte executado

A base Git é `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. A execução usou uma cópia somente leitura de 237 arquivos do worktree parcial, com o patch corrente de observabilidade e as fontes locais de geração, contratos e LLM. O manifesto da cópia tem SHA-256 `7cfd4af44e882f9b47efab6e653b1e441ff015408c49c7d6a83795755bd16f30`. O checkout principal forneceu só o Python já instalado e as dependências da .venv. As origens foram conferidas antes do pytest, com os fontes locais no PYTHONPATH. O namespace de rede tinha somente loopback e a sandbox não montou o diretório pessoal, o socket do Docker nem arquivos .env. Foram feitas zero chamadas reais a Gemini, OpenRouter, embeddings ou Langfuse.

Os casos T-040 usaram ADK, OpenInference e OTel reais com exportador in-memory. O caso A1 usou `Runner` e `LlmAgent` reais com dublê de transporte em teste, e verificou um `call_llm` correlacionado sem atributos de invocação nem conteúdo original. OBS-TRC-002 usou o exportador real contra loopback fechado/lento e um dublê de exportador que lança exceção. Os dois casos T-040 congelados conferem com os hashes da tarefa. [Execução e origens](execucao.txt) · [Seleção exata](selecao.txt) · [Hashes das fontes e casos](fontes.sha256).

## Bloqueios encontrados antes da execução

- **Runtime sem ADK — Bloqueado.** Por inspeção, o patch de `setup.py:40–57` removeu a guarda para ADK ausente. Em `setup.py:273–282`, se `find_spec("google.adk")` não encontra o módulo e a instrumentação está habilitada, `configure_observability` ainda repassa `instrumentor=None`. O parâmetro explícito prevalece sobre o default e o caminho chega a `None.instrument()` na linha 51. Isso afeta o cenário da imagem do worker sem ADK, que precisa exportar `worker_ingestion`. A mesma remoção torna incompatível o caso existente `test_instrument_google_adk_ativa_instrumentor_real_e_trata_ausencia_do_pacote`. O caso ficou **Não executado**. SHA-256 do `setup.py` usado `30bb41ad7ed6e12a2c24b8f6866b316e44117deb3e40b18d14d0d0827724e304`. Os casos com ADK instalado receberam um instrumentor real pelo caminho explícito e os casos de resiliência desativaram a instrumentação. O patch permaneceu no worktree e na cópia.
- **Snapshot final — Bloqueado.** O roteiro integral exige snapshot estável da T-045 e dos testes da API. O validador no recorte parcial saiu com `1` por oito divergências de hash em casos aprovados, nas tarefas T-033 (seis), T-035 (uma) e T-045 (uma). Esse resultado é do worktree parcial. A rodada se limitou aos casos independentes das divergências e dos serviços indisponíveis. [Saída do validador](execucao.txt).
- **E2 — Não executado.** Os casos antigos de E2 em `test_geracao_agentes.py` dublam `litellm.acompletion`, enquanto a configuração padrão do fixture segue pelo transporte Gemini direto introduzido no snapshot. Os casos de E2 no orquestrador dependem do sandbox com Docker e Postgres.
- **Integrações fora da seleção — Não executado.** A jornada T-040 com chat real precisa do fixture de Qdrant via Docker e Postgres. Os testes de composição de API, CLI e worker ficaram fora dos complementos escolhidos. As integrações remotas de Langfuse, a focal da API com SSE/linhagem, os casos de recuperação com a pilha de dados e o cliente web também ficaram fora da execução.

## Resultado por requisito

| Requisito | Status desta rodada | Evidência e alcance |
| --- | --- | --- |
| DEP-OBS-001 | **Passou** no complemento offline. **Bloqueado** para a prova integral | 6 casos T-040. Ativação, desativação, configuração parcial, shutdown único e mascaramento com hierarquia e IDs na memória. Worker sem ADK, topologia real e releitura integral v2 seguem pendentes. |
| OBS-TRC-001 | **Bloqueado** | O complemento T-040 verificou raiz e filhos ADK em memória. A prova de um `chat_turn` real com todas as etapas relidas na API v2 depende de liberação e snapshot corrigido. |
| OBS-TRC-002 | **Passou** no complemento offline | 3 casos. Descarte com aviso sem o canário secreto, caminho de span assíncrono sob transporte lento e contenção de exceções do exportador. Jornada completa da API sob indisponibilidade ficou **Não executado**. |
| RAG-ENT-001 | **Passou** no complemento offline. Jornada **Bloqueado** | 5 casos de NFKC, controles, limite e motivo. Passagem normalizada a E2/E3, cota antes do SSE e recusa sem LLM no orquestrador exigem os casos da jornada. |
| RAG-ENT-002 | **Bloqueado** | Compatibilidade do transporte E2 e sandbox do orquestrador pendentes. Sem evidência nova de cancelamento ou de ausência de spans E4–E12 após recusa. |
| RAG-CLS-001 | **Passou** no complemento offline | 2 casos com ADK real e transporte dublado, intenção/modo aceitos e rejeição de intenção inválida. |
| RAG-CLS-002 | **Bloqueado** | Caso de orquestração com a pilha de dados indisponível. Ausência dos spans E4–E10 sem prova nova. |
| RAG-PLN-001 | **Passou** no complemento offline | 3 casos com ADK e contrato reais, plano válido e rejeição de zero ou quatro consultas. |
| RAG-REC-001 | **Bloqueado** | Focal híbrida RRF e isolamento requerem Postgres/Qdrant descartáveis. A comparação da T-018 é uma pendência separada. |
| RAG-REC-002 | **Bloqueado** | Focal 6:2, leitura canônica e continuação requerem a pilha descartável. Mantido o histórico de falha, sem nova execução. |
| RAG-REC-003 | **Bloqueado** | Caso de cross-encoder real depende da pilha descartável e dos pesos fixados. Permanece a lacuna da asserção explícita 40→8 em E6 antes dos vizinhos em E7. |
| RAG-REC-004 | **Bloqueado** | Casos de corte e ausência de E8 requerem a pilha descartável. |
| RAG-GEN-001 | **Passou** no complemento offline | 1 caso ADK, contexto numerado com página e seção dentro do delimitador. |
| RAG-GEN-002 | **Passou** no complemento offline | 2 casos, schema de geração por tipo e recusa de item sem citação. |
| RAG-VAL-001 | **Passou** no complemento offline | 6 casos, referências e evidências normalizadas conferidas contra os chunks citados. |
| RAG-VAL-002 | **Passou** no complemento offline | 11 casos, alternativas, índice, conteúdo vazio ou trivial e duplicidade. |
| RAG-JUI-001 | **Passou** no complemento offline | 1 caso, uma chamada no transporte dublado e cinco vereditos. Qualidade do juiz ficou **Não executado**. |
| RAG-JUI-002 | **Passou** no complemento offline | 3 configurações Gemini (diretas ou roteadas) recusadas. |
| RAG-JUI-003 | **Não executado** | Reparo global e omissões após reprovação persistente fora da seleção. |
| RAG-SAI-001 | **Passou** no complemento offline. Jornada **Bloqueado** | 1 caso A4 puro de renderização, remoção de controles e preservação de texto literal. Igualdade SSE/linhagem e renderização no cliente aguardam focal do snapshot final. |
| RAG-SAI-002 | **Não executado** | Commit anterior à entrega e falha fechada na persistência fora da seleção. Evidência histórica mantida. |
| SEC-PRM-001 | **Não executado** | O caso A1 prova mascaramento do trace. A montagem de prompts da aplicação exige o caso próprio, inclusive um dublê compatível com o caminho E2. |
| OBS-LIN-001 | **Não executado** | Navegação item → citação → fonte → trace fora da seleção. |
| T-018 / diff RAGAS | **Não se aplica** | Comparação de qualidade fora do recorte autorizado desta prova de prontidão. |

## Prova real pendente

A microsonda R5 retornou HTTP 200 e E2 passou, mas E3 retornou HTTP 503 nas três tentativas. A R5 relê a raiz e as observações disponíveis, incluindo E1–E3, E12 e a ingestão do worker. O resultado integral da R5 continua **Falhou** e a próxima prova está **Bloqueado** até correção verificada, snapshot estável e autorização material nova. [R5 original](../langfuse-prod-r5/relatorio.md) · [Roteiro futuro e frase de liberação](roteiro-prova-real.md).
