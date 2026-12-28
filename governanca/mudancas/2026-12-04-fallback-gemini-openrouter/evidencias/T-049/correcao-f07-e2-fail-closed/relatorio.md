# T-049 — E2 recusa SAFETY com falha fechada

2026-12-06 · executor OpenAI/rag-backend · despacho `ctx_7787743bfc09`.

**Prova focal offline: Passou, 264 casos, exit 0.** A implementação está entregue para revisão Anthropic e `seguranca-llm`; esta evidência não constitui revisão independente, avaliação de qualidade ou G4.

## Autorização e mudança

O G3 de F07/E2 está registrado na [T-049](../../../tarefas/T-049.md): humano “Aprovo”, em 2026-12-05. O candidato executado é uma cópia byte a byte de `../proposta-f07-e2-fail-closed/test_fallback_t049_f07_e2.py.proposed`, SHA-256 `682a3b18b4ef0f75a555d06d94b162672f5ac41a840a10e5a918b81e7b219ed4`. O novo G3 substitui somente a expectativa E2 antiga; os originais aprovados e as decisões históricas continuam intactos.

Somente dois fontes de produto mudaram em relação à entrada deste despacho:

- `packages/generation/src/training_generation/agents.py`: `_completion` rejeita `SAFETY` e `content_filter` exclusivamente em E2, antes de entregar o texto para validar `InputVerdict`. Retorna `GenerationError(kind="blocked", stage="E2", provider_code="SAFETY", retryable=False)`, inclusive com conteúdo válido benigno ou malicioso. A checagem comum às rotas fica após o controlador de transporte e fora do laço de tentativas: a recusa semântica não aciona retry ou troca. HTTP 200 mantém o resultado de sucesso de transporte na auditoria; as tentativas continuam registradas pelo orçamento real.
- `packages/generation/src/training_generation/input_transport.py`: remove a extração, retenção e reinserção de conteúdo SAFETY descartado pelo LiteLLM. Mantém o SDK real, o passthrough numérico de `thinkingBudget`, o timeout restante, um envio HTTP por tentativa e o fechamento do cliente.

`agents.py.diff` e `input_transport.py.diff` mostram o delta contra as cópias `.before` desta rodada, preservando alterações locais anteriores. `inspecao-estatica.json` comprova por AST que somente `_completion` mudou na classe `GenerationService`; os métodos ADK, geração, juiz E10, esquemas e configurações permanecem idênticos à entrada. Nenhum prompt, modelo, dependência, política de roteamento, contrato, caso aprovado ou arquivo da T-045 foi editado.

## Provas antes e depois

| Prova | Status | Resultado |
| --- | --- | --- |
| Antes, somente os 16 novos parâmetros E2 | Falhou | Oito passaram e oito falharam com `DID NOT RAISE GenerationError`, todos os vereditos válidos com SAFETY; exit 1, 17,54 s. |
| Depois, candidato completo congelado | Passou | 264 passaram, zero falhas/skips/xfails, 14 warnings dos SDKs; exit 0, 211,39 s. |
| F07/E2, primária | Passou | 12 parâmetros: flag ligada/desligada/ausente × veredito benigno/malicioso/vazio/JSON incompleto. STOP válido é aceito na mesma instância; SAFETY é terminal com uma tentativa e nenhum envio secundário. |
| F07/E2, secundária | Passou | Quatro parâmetros de conteúdo: STOP primário de controle; depois 503 primário → SAFETY secundário, duas tentativas na chamada, sem retry secundário ou retorno à primária. A única troca foi causada pelo 503. |
| F07/ADK e demais famílias do candidato | Passou | Oito cenários ADK SAFETY preservados; F01–F10, schema, prazos, cancelamento e auditoria concorrente cobertos pelo candidato completo. |
| Preservação e hashes G3 | Passou | 141 dos 143 arquivos de entrada idênticos; somente os dois fontes acima divergem. Candidato executado idêntico ao aprovado e fontes finais sem alteração durante os testes. |

`antes.txt`, `antes.xml` e `antes.exit` preservam a falha anterior; `pytest.txt`, `pytest.xml` e `pytest.exit` preservam a focal final. Não houve repetição do mesmo snapshot para obter sucesso. `comandos.json` registra argumentos e ambiente exatos; ambos os testes usaram `UV_OFFLINE=1`, `LITELLM_LOCAL_MODEL_COST_MAP=True` e `uv run --no-sync`.

`transporte.json` exporta somente identificação técnica do caso, rota, status, backend e destinos negados, sem payload ou credenciais. O plugin de observação é cópia inalterada do utilizado em R3: não substitui fixtures, asserções, transporte, relógio ou respostas. A execução utilizou serviços/SDKs reais contra os servidores HTTP locais dos dublês restritos ao arquivo de teste congelado. A guarda do harness proíbe DNS/conexões fora desses servidores; nenhuma tentativa externa foi registrada.

Foram retidos **404 envios HTTP** em 244 casos com fixture de transporte (298 primários e 106 secundários); os 20 casos restantes verificam o harness/schema. Somam-se seis envios primários de controle F09 que o próprio caso congelado verifica e limpa da lista: **410 envios locais contabilizados**. O observador HTTPX/aiohttp registrou 74 envios nos casos instrumentados, com igualdade de multiplicidade conferida pelos teardowns. Nos 16 novos casos E2, os **36 envios recebidos e 36 observados** incluem todos os controles STOP, sem limpar a captura; nenhum envio adicional por SAFETY. `resultados.json` contém resultados por caso e os totais.

## Limites e entrega aos revisores

| Item | Status | Alcance ou pendência |
| --- | --- | --- |
| RAG-ENT-002, recusa SAFETY no serviço E2 | Passou | Matriz offline aprovada; não comprova por si a jornada E3–E12. |
| RAG-RES-001 / RAG-RES-002, casos offline aprovados | Passou | Candidato completo; inclui política e auditoria no wire local, sem alegar disponibilidade real da rota. |
| Validador de governança | Passou | `validador.txt` e `validador.exit`; 12 mudanças, 49 tarefas, 65 requisitos vivos. |
| Revisão Anthropic e `seguranca-llm` | Não executado | Entrega ao coordenador para revisão entre provedores; conferir recusa terminal, isolamento de E2 e ausência de retenção de conteúdo SAFETY. |
| Diff RAGAS e disponibilidade real Vertex/ZDR | Bloqueado | Chamadas externas proibidas neste despacho; nenhuma avaliação remota executada. |
| Falhas históricas preflight T-045 R5 | Não executado | Fora desta focal; oito falhas anteriores preservadas em `../correcao-r3/pytest.xml`, sem reclassificação ou correção nesta entrega. |
| G4 | Não executado | Aceite final cabe ao humano; tarefa e governança global não foram alteradas pelo worker. |

`entrada.sha256.json`, `fontes-pre-teste.sha256.json`, `preservacao.json` e `artefatos.sha256.json` permitem auditar fontes, casos e evidências. As conferências dos manifestos `casos-propostos/casos.sha256` e `proposta-f07-e2-fail-closed/proposta.sha256` estão registradas em `hashes-g3.txt`. Sem acesso a `.env`, alteração de casos, chamadas externas, dependências novas, commit, push ou deploy.
