# T-045 R4 — pacote proposto para G3

2026-12-03, executor OpenAI, dispatch `ctx_429361be4251`.

Permissão de preparação: decisão humana registrada na tarefa, “Sim, aprovo os limites da T-045, continue em loop”; o despacho exige preparar e reportar para G3, sem implementar antes dele. **G3: Não executado**. Não registrar estes casos em `casos_aprovados` até o coordenador registrar o gate e os hashes de `casos-r4-g3.sha256`.

## Decisão representada nos casos

- Até 20 itens públicos por turno, sem reduzir textos, cardinalidades, tipos canônicos ou capacidade silenciosamente.
- E8 inicial dividido por alocação em lotes de no máximo seis; para teto remoto menor, a quantidade deve caber no teto (exemplo: 20000 comporta dois itens com a estimativa atual). Consulta reaproveita o contexto recuperado, cobertura não mistura fontes de alocações diferentes.
- Um reparo E8 global, incluindo reparo de envelope: até seis itens; selecionar os primeiros reprovados na ordem global original. Excedentes permanecem omitidos, com item_id, motivo e detalhe explícitos. A escolha determinística é uma proposta concreta para aprovação neste G3.
- Admissão por turno de até 13 em consulta e 26 em cobertura, incluindo embeddings; tentativas de transporte continuam sob a política existente e o prazo global, sem se converterem em reparos extras.
- Teto total E8 padrão de 56320 por chamada (6×9216+1024), nunca acima do teto remoto configurado de 65536. A reserva de 1024 é contábil, não um compromisso de teto separado de thinking. `thinking_level` também não é um teto numérico; aceitação pelo modelo real não foi demonstrada por estes casos locais.

## Casos executáveis novos

| Arquivo / grupo | Resultado esperado após implementação |
| --- | --- |
| `test_output_limits_t045_r4.py`: partida padrão | Configuração com modelos e credenciais de teste explícitos, fonte offline, max_items=20, textos preservados; partida aceita com teto por lote=56320, E10=6144, prazo=180 e timeout normal=60 |
| Configuração remota menor/inválida | Teto 20000 limita lote a dois e saída a 19456; teto abaixo de um item+reserva recusa a configuração |
| Runner E8, dois tipos, quantidades 1 e 6 | ADK e Runner reais entregam max_output_tokens=56320 ao transporte de teste; nenhum teto separado de raciocínio alegado |
| Tipos e histórico | Retorno Flashcard/Question canônico, nomes públicos no schema, roundtrip preservado, limites originais de geração e leitura de histórico acima dos novos limites |
| Prazo e retries | Timeout normal não dividido por tentativas; prazo restante prevalece; duas chamadas ADK contra HTTP local têm no máximo três tentativas cada, preservando registros de tentativas por chamada |
| `test_chat_limits_t045_r4.py`: consulta, dois tipos | 20 entregues em 6+6+6+2, contexto idêntico, E10 agregado único, 11 admissões (8 LLM+3 embeddings), auditoria durável por chamada/índice e isolamento de owner |
| Reprovação de 1, 6, 7 ou 20 | Um reparo de min(reprovados,6), bons preservados, 13 admissões no cenário com dois E10, excedente omitido explicitamente, 20 registros com IDs estáveis |
| Envelope inicial inválido | Consome o mesmo reparo global; cadeia repairs_call_id real e nenhuma nova geração após reprovação no juiz |
| Cobertura | Soma das quantidades=20, lote<=6, contexto de uma alocação por chamada inicial, reparo limitado, citações finais contidas na alocação original |
| 20 alocações canônicas | Ingestão real de documento sintético local com 20 seções, 20 E8 iniciais, um reparo, dois E10 e E2/E3/E4: 26 admissões; a 27ª é recusada |
| Citação cruzada no reparo | Evidência presente na união, mas de outra alocação, é recusada; não amplia o escopo do item |
| Reparo persistentemente inválido | Falha E9 não inicia terceiro E8 nem julgamento desnecessário; os 20 itens são omitidos com auditoria |
| Prazo entre lotes | O segundo lote recebe apenas o prazo restante; falha termina o turno sem entrega parcial nem reinício do relógio |
| Entrada count=21 | Recusa antes de modelos |

Os testes de integração reutilizam fixtures existentes sem editá-las: Postgres e Qdrant descartáveis reais, modelo e embeddings dublados somente nos arquivos de teste. A composição da admissão usa `ChatRuntime.factory` real. O prazo curto é exercitado na fronteira externa com o orçamento real. Nenhuma implementação interna é substituída para fazer lotes, remapear citações, validar ou persistir.

## Conflitos que G3 precisa registrar

Os casos antigos permanecem intactos e não foram executados nesta preparação. Há expectativas incompatíveis com decisões posteriores: R1 exige E8 proporcional ao turno sem reserva e tetos antigos; R2 exige mínimo 4096 e textos reduzidos; `test_preserved_default_capacity_requires_explicit_operator_choice` da R3 exige recusa do padrão de 20 itens. Uma implementação correta da decisão humana nova não poderá satisfazer todas essas expectativas simultaneamente. O coordenador deve obter/registrar autorização específica para substituir ou retirar apenas expectativas obsoletas; este pacote não as altera, não as ignora com skip/xfail e não autoriza declarar a suíte integral verde.

## Casos de avaliação LLM propostos, sem execução

Não alterar o dataset congelado nem seus rótulos ou limiares. Estes cenários complementares precisam ser incorporados a uma extensão versionada no escopo `evals/`, pelo papel dono, depois de G3; são planejamento, não um dataset já compatível com o runner.

| ID | Fonte existente / pedido | Verificação determinística e avaliação |
| --- | --- | --- |
| EV-T045-R4-01 | `evals/datasets/geracao/docs/ciclo_hidrologico.md`, 20 flashcards, consulta | Até 20, quatro E8 iniciais; citações verificáveis, sem duplicatas entre lotes; comparar faithfulness/qualidade contra protocolo e baseline aprovados |
| EV-T045-R4-02 | `evals/datasets/geracao/docs/fundamentos_criptografia.md`, 20 questões, consulta | Mesmo orçamento, tipos e alternativas válidas; avaliar fundamentação e rubrica inalteradas |
| EV-T045-R4-03 | Três fontes existentes do dataset geração, 20 itens, cobertura | Cobertura canônica por alocação, citações sem cruzamento, contagem proporcional mantida |
| EV-T045-R4-04 | Continuação de sessão com histórico previamente válido | `gerar_mais` herda plano/tipo/escopo; histórico com textos longos continua legível; não repete itens, E4 não executado |
| EV-T045-R4-05 | Artefato com mais de seis reprovações, se observado na avaliação controlada | Um reparo, até seis substituições e omissões explícitas; não repetir chamadas pagas para provocar esse resultado; reprodução determinística fica nos testes locais |
| EV-T045-R4-06 | Configuração Gemini 3 de produção sem trocar modelo | Conferir teto total enviado e finish_reason/MAX_TOKENS, distinguir reserva/nível de thinking de teto separado; não inferir aceitação remota do dublê |

**Avaliação real e diff RAGAS: Bloqueado**, conforme restrição de crédito/provedor já registrada. Não executar chamadas pagas nesta preparação. Não inventar novas métricas, limiares ou baseline; qualquer adaptação do runner/dataset deve ter casos aprovados próprios e preservar as capturas anteriores.

## Plano de sincronização OpenAPI

Depois de G3 e da estabilização dos contratos, encaminhar ao dono `frontend` a regeneração por `npm run openapi:generate` em `apps/web`, seguida de `npm run openapi:check` e `npm run typecheck`, usando dependências existentes. Conferir schema canônico dos itens históricos sem maxLength retroativo, nomes Flashcard/Question/Citation, limites próprios da geração e API pública ainda aceitando até 20. Guardar o diff dos artefatos e rodar o build exigido pelo CI após a guarda OpenAPI; não editar manualmente o arquivo gerado nem adicionar dependências. Status: **Não executado**; nenhum arquivo web alterado por este worker.

## Evidência desta preparação

- Testes novos: **Não executado**, aguardando G3; não se afirma fase vermelha observada nem aprovação operacional.
- Sintaxe dos dois arquivos: conferir por AST sem importar produto, executar pytest ou criar bytecode; resultado em `preparacao-r4.txt`.
- Validador de retomada: **Passou**, `uv run --no-sync validar-governanca`, 10 mudanças, 47 tarefas, 65 requisitos; execução posterior, se feita, registrada separadamente.
- Produto, casos congelados, tarefa/frontmatter, modelos, prompts, dependências e arquivos web não alterados por este worker; workspace contém alterações de outras frentes.
- Próximo passo: coordenador apresentar os arquivos e hashes para G3, resolver o conflito de expectativas antigas e só depois despachar implementação e revisão de outro provedor.
