# T-045 R4 — implementação; incompatibilidade de cenário G3 preservada

Executor OpenAI, dispatch `ctx_83844d9cbcca`, 2026-12-03.

Autorização: “Sim, aprovo os casos R4 e autorizo atualizar apenas essas expectativas, continue em loop”, registrada em T-045. Os dois arquivos R4 continuam com os hashes aprovados; manifesto `../casos-r4-g3.sha256` conferido antes e depois. Nenhum caso R4 alterado. Sem commit, deploy, chamadas pagas, dependências novas, alterações em web ou arquivos T-043.

## Implementação

- `GenerationSettings.e8_batch_size` limita cada chamada a min(6, max_items, capacidade do teto remoto após reserva). Padrão de 20 itens é aceito, mínimo estimado 9216/item mantido, E8 padrão 56320/chamada e E10 proporcional=6144. Teto 20000 comporta dois itens; abaixo de um item+reserva recusa configuração.
- Serviço E8 recusa quantidade acima do lote configurado. A pipeline divide cada alocação mantendo contexto/refs; consulta recupera uma vez. E9 faz validação/deduplicação agregadas; E10 julga o conjunto, sem multiplicar chamadas pelo número de lotes.
- Reparo único global continua incluindo envelope, recebe até os seis primeiros reprovados na ordem global original (ou menos se o teto configurado exigir). Excedente tem omissão com ID, motivo e detalhe sobre limite; itens bons mantêm conteúdo e histórico. Auditoria por call_id/índice/tentativa preservada.
- Admissão padrão é adaptada ao modo efetivo, inclusive ao modo herdado em continuação: 13 consulta, 26 cobertura. Inclui embeddings. Limite explícito de operador menor prevalece; maior não ultrapassa o limite do modo. API e CLI usam a política padrão. Intervalo de seis segundos e controle de tentativas/prazo global não foram ampliados ou reiniciados.
- Corrigido metadado `section_path` do contexto de uma alocação: um chunk pode cruzar seções, mas o texto filtrado enviado ao modelo deve ser rotulado com a seção da alocação efetiva.
- Tipos canônicos, contratos de histórico, nomes de schema e textos máximos existentes preservados; não houve edição de `packages/contracts` nesta execução.

Os parâmetros atuais de thinking foram preservados, sem converter reserva numérica em garantia de teto separado. A limitação já conhecida do LiteLLM para Gemini 3 continua explícita; estes testes não comprovam aceitação remota, nem resolvem a avaliação LLM bloqueada.

## Expectativas antigas alteradas sob autorização

Somente `test_output_limits_t045.py`, `test_output_limits_t045_r2.py` e `test_output_limits_t045_r3.py`: orçamento de E8 por lote/reserva; E10 proporcional/reserva; validação de limites na geração em vez do contrato histórico; comprimentos originais e mínimo 9216; configuração padrão com 20 aceita, ajustando quantidade de lote quando o teto remoto diminui. Casos de truncamento, isolamento, segredos, raciocínio, histórico, cardinalidades e demais verificações foram preservados.

`antes.json`, cópias em `antes/`, `depois.json`, `casos-atualizados.sha256` e `mudancas.diff` registram apenas a diferença desta execução sobre o workspace já alterado. O diff Git contra HEAD inclui trabalho anterior de outras frentes; não deve ser confundido com autoria desta sessão.

## Evidências com status exato

| Verificação | Status | Evidência |
| --- | --- | --- |
| Validador na retomada | Passou | Saída observada: 10 mudanças, 47 tarefas, 65 requisitos |
| Focal isolada pós-implementação | Falhou | `pytest-focal.txt`: 173 passed, 2 failed, 1 warning, 108,53 s |
| Correção do metadado por alocação | Passou | `pytest-metadados.txt`: 1 passed, 4,23 s; repetição apenas do caso que motivou a correção, sem alterar o teste |
| Diagnóstico do cenário de citação cruzada | Passou | `diagnostico-citacao.txt`: contexto do reparo tem só Biologia, zero candidatos de outra seção; fluxo normal entrega 6 e omite 14 |
| Preservação dos hashes G3 R4 | Passou | `sha256sum -c ../casos-r4-g3.sha256`, todos OK |
| Whitespace do diff no escopo | Passou | `git diff --check` no escopo alterado |
| Validador de fechamento | Falhou | `validador.txt`: hash antigo do caso R1 ainda registrado no frontmatter; atualizações autorizadas pelo humano exigem registro do novo hash pelo coordenador |
| Suíte integral no snapshot final | Não executado | Não houve nova suíte integral após o ajuste dos metadados; não se somam resultados de snapshots diferentes como se fossem uma execução verde |
| Aceitação remota e diff RAGAS | Bloqueado | Condições de crédito/provedor anteriores preservadas; nenhuma chamada paga executada |
| OpenAPI/web | Não executado | Encaminhar ao dono frontend conforme plano abaixo |

Comando da focal isolada:

```sh
uv run --no-sync pytest -q --tb=short \
  packages/generation/tests/test_output_limits_t045.py \
  packages/generation/tests/test_output_limits_t045_r2.py \
  packages/generation/tests/test_output_limits_t045_r3.py \
  packages/generation/tests/test_output_limits_t045_r4.py \
  packages/generation/tests/test_chat_limits_t045_r4.py \
  packages/generation/tests/test_chat_integration.py \
  packages/generation/tests/test_geracao_settings.py \
  packages/generation/tests/test_retry_timeout_a1.py \
  packages/contracts/tests/test_geracao_bruta.py
```

Todos os testes reais de modelo foram excluídos da seleção explícita. Integrações usaram Postgres/Qdrant descartáveis reais, chamadas de modelo/embedding dubladas apenas nos testes e HTTP local nos casos de retries. Fixtures encerraram os recursos descartáveis ao fim. Avisos da focal corretiva sobre limpeza de diretórios pytest de backup são de outros testes no ambiente; nenhum diretório dessa outra frente foi manipulado.

## Incompatibilidade nova: não editada

`test_r4_repair_cannot_borrow_citation_from_other_allocation` presume que, ao reparar os primeiros seis reprovados globais, há um chunk de outra seção no contexto do reparo. A evidência diagnóstica após a correção de metadados mostra lotes iniciais [6,6,4,4] e reparo de seis com contexto somente `['Biologia']`: a seleção aprovada concentra esse reparo na primeira alocação. A expressão `next(c for c in context.chunks if c.section_path != own.section_path)` não tem candidato e o dublê de transporte lança StopIteration, convertido em erro do turno. O snapshot da focal inicial já apresentava esse erro, sem entrega, em vez da asserção esperada de cinco entregas.

Não se deve ampliar o contexto do reparo só para satisfazer o teste, pois isso viola o escopo dos itens selecionados. Proposta para autorização específica: corrigir apenas a preparação desse cenário, usando o corpus sintético de vinte alocações iguais já presente no outro caso R4, ou distribuindo reprovações de modo que os seis primeiros realmente envolvam duas alocações. Preservar a seleção dos seis primeiros, a injeção de citação cruzada e o resultado esperado de cinco entregues/quatorze excedentes mais um rejeitado. O caso permanece intacto até nova autorização/G3; não houve skip, xfail ou afrouxamento da expectativa.

## Próximos passos do coordenador

1. Registrar no frontmatter o hash atualizado autorizado do R1, disponível em `casos-atualizados.sha256`, mantendo o histórico do hash anterior e a frase humana; esta sessão não alterou tarefa/frontmatter.
2. Obter autorização específica para corrigir a preparação do cenário R4 incompatível, registrar novo hash e despachar a correção/teste focal; a tarefa não está integralmente concluída.
3. Despachar revisão de outro provedor, incluindo segurança da montagem dos contextos, e manter aceite remoto/RAGAS bloqueados até ambiente e autorização de execução disponíveis.
4. Após estabilizar contratos, pedir ao frontend regeneração OpenAPI/tipos via `npm run openapi:generate`, `npm run openapi:check` e `npm run typecheck` em `apps/web`; conferir nomes canônicos, histórico sem limites retroativos e capacidade pública de 20, depois a guarda/build exigida pelo CI. Nenhum arquivo web foi editado aqui.
