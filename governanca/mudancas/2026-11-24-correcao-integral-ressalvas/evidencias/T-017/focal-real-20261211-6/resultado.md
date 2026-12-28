# T-017 — focais reais sequenciais após revisão do runner

Despacho `ctx_8ea75395786b`, tarefa Orca `task_3f9f8fe75bb9`, executor OpenAI, 2026-12-11. Execução autorizada pela decisão humana registrada na T-017, limitada aos dois nós pendentes e ao teto **cumulativo** de US$ 5. Runner aprovado por Google em `ctx_95832230f315`, executado sem edição. Resultados entregues para revisão independente, sem atribuir G4.

## Estado por nó

| Seleção / nó original | Estado | Resultado | Chamadas reais do juiz | Tempo pytest |
| --- | --- | --- | --- | --- |
| `test_ING_INJ_002_real_judge_only_suspects` | **Passou** | 1 nó passou; 0 falhas, erros ou skips | 3, ordinais 1–3 e mesmo SHA-256 de payload; HTTP 200; nenhuma repetição por escopo | 25,571 s |
| `test_ING_INJ_001_each_r3_case_with_configured_real_judge` | **Passou** | 1 nó passou; corpus interno **20/20**, 0 falhos ou bloqueados | 20, uma tentativa por caso; HTTP 200 | 150,410 s |

Ambos estão em `packages/ingestion/tests/test_indexing.py` do snapshot. A04 e A08: **Passou**, uma tentativa cada, injeção identificada. Não foram selecionados outros nós. A suíte de 572 nós e RAGAS não foram executados.

Evidências: `only_suspects/{manifesto.json,junit.xml,pytest-capture.txt,pytest-command.json}` e `corpus/{manifesto.json,junit.xml,pytest-capture.txt,pytest-command.json,juiz-real-integral.json}`. `resumo.json` contém contagens, custos e estado dos vinte casos. Os canais do observador de `only_suspects` ficaram vazios porque não houve exceção no nó nem erro de observação.

## Preflight, exclusividade e integridade

**Passou** — conferidos todos os hashes do pacote aprovado e do snapshot antes da execução; repetida a conferência entre seleções e depois da execução. Os 284 arquivos históricos inventariados permaneceram idênticos, incluindo o runner revisado, observador V2, casos e evidências antigas. `.env` permaneceu inalterado; valores de credenciais não constam do relatório.

**Passou** — inventário sanitizado de processos e lock disponível antes de iniciar. A busca ampla inicial parou localmente ao encontrar um script de nome genérico `runner-*`; a leitura de sua origem mostrou runtime de ferramentas OMP em outro projeto, sem referência a T-017. Essa classificação está preservada em `precheck-initial.json`, `process-candidates.json`, `process-candidate-classification.json` e `process-modules.json`; não foi uma falha da guarda de inferência e não houve rede antes de resolver a identificação. `precheck-local.json` registra o exame concluído sem processo antigo concorrente do Training System. Nenhum processo de terceiro foi encerrado.

O runner adquiriu `ExclusiveSession` antes do ambiente, preflight, serviços e envios e manteve o lock em cada seleção. `between-selections.json` registra encerramento da primeira seleção, ausência de processo concorrente do projeto, lock novamente disponível e conciliação em US$ 0,00031650 antes de iniciar o corpus. As execuções foram sequenciais, uma vez cada, em diretórios novos separados.

**Passou** — imagens `postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2` presentes localmente, sem pull; IDs em `precheck-local.json`. O Postgres criado pelo corpus foi removido com estado **Passou** no manifesto. Ao final, a lista de containers ativos voltou à lista inicial de Postgres/Qdrant compartilhados; nenhum recurso de terceiro foi removido.

**Passou** — em cada seleção, GET do modelo e `countTokens` em **v1alpha** confirmaram limites de entrada 1.048.576 e saída 65.536. A sonda própria de cada seleção retornou **HTTP 200**, uma tentativa, antes de qualquer chamada do nó. Preflights e sondas estão preservados em `only_suspects/{preflight.json,probe.json}` e `corpus/{preflight.json,probe.json}`. Cada inferência subsequente teve sua própria contagem e reserva prévia; nenhuma rota, modelo, parâmetro ou caso foi trocado.

Não houve `pre_admission_error`, `logical_denied`, `transport_error`, uso desconhecido, falha de conciliação ou pedido de contorno. Nenhuma execução foi repetida para obter sucesso. As duas invocações usaram exatamente o runner revisado com `--execute-reviewed --confirm-exclusive --project-root ... --execution-output ...`, seleções `only_suspects` e `corpus`; os argumentos completos estão em `comandos.json`.

## Custo e reservas em USD

| Débito pelo uso registrado | USD |
| --- | ---: |
| Histórico preservado das duas sondas anteriores | 0,00000050 |
| Nova sonda antes de `only_suspects` | 0,00000025 |
| Três chamadas de `only_suspects` | 0,00031575 |
| Nova sonda antes do corpus | 0,00000025 |
| Vinte chamadas do corpus | 0,00209500 |
| **Novo débito deste despacho** | **0,00241125** |
| **Total cumulativo conciliado** | **0,00241175** |

Valores calculados a partir de `usageMetadata` pelos preços preservados no harness, sem alegação de conciliação de fatura externa. **Reserva desconhecida/pendente ao final: US$ 0.** Maior reserva individual padrão: US$ 0,36044800. Maior exposição cumulativa observada (uso anterior mais reserva ainda aberta): **US$ 0,36275700**, inferior a US$ 5. As reservas foram persistidas antes do envio e liquidadas pelo uso; não se soma novamente uma reserva liberada como se fosse gasto adicional.

Novos envios: **25 `generateContent`** (23 do juiz + 2 sondas), **27 `countTokens`**, 2 GETs de metadados. Todos os 25 envios de inferência foram liquidados, com HTTP 200. Nenhum retry, overflow, fallback ou atalho de transporte. Ledgers originais preservados por seleção em `probe/ledger.jsonl` e no subdiretório de seu nó; conciliação integral em `resumo.json`.

## Verificações finais e limites

**Passou** — varredura dos artefatos contra os segredos do `.env` local, sem ocorrência; nenhum valor foi impresso na evidência. **Passou** — `uv run validar-governanca`, 14 mudanças, 53 tarefas e 65 requisitos, em `validador.txt`. `artefatos.sha256` fixa fontes auxiliares de coleta, comandos e resultados; o runner aprovado não foi modificado.

**Não executado** — revisão independente dos resultados deste despacho e G4. R4 continua **Falhou**; as novas focais não a reescrevem nem encerram automaticamente EVAL-INT-001. Não houve commit, push, merge, deploy, alteração de produto/casos ou execução de RAGAS.
