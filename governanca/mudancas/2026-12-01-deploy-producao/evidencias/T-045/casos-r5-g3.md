# T-045 R5 — casos novos propostos para G3

Preparação OpenAI, dispatch `ctx_2a186da9babf`, somente testes novos e manifesto. **G3: Não executado**. Nenhum produto, cenário congelado, tarefa/frontmatter ou manifesto anterior foi editado. Não executar estes casos até a aprovação dos arquivos e hashes do manifesto `casos-r5-g3.sha256`.

## Política que este G3 propõe tornar verificável

Após E7, antes de qualquer E8, materializar os mesmos lotes que serão executados e exigir `A+G+3<=B`: A são admissões efetivamente consumidas (incluindo embeddings), G é o número de lotes iniciais e B é o limite efetivo do modo herdado/atual, respeitando teto explícito menor. A reserva cobre um E10 inicial, um E8 único de reparo e um segundo E10. Retries de transporte continuam sob sua política e deadline atuais, sem se tornarem reparos extras. Não aumentar 13/26, os 20 itens públicos, seis itens por lote/reparo ou o prazo de 180 s.

Reserva não significa consumir `calls` nem deslocar `next` antecipadamente. Se tudo passar no primeiro julgamento, os dois slots de reparo ficam sem uso e sem cobrança de E8 adicional. Se o preflight recusar, não há E8/E10, item/omissão/fonte fabricados ou avanço de cursor; o erro é persistido sem fingir rate limit ou insuficiência de conteúdo. E2–E7 já executados continuam tendo seu custo real: a promessa é não iniciar E8 de um pedido previsivelmente inviável, não zerar todos os custos anteriores.

**Consequência conservadora para aprovação explícita:** o pedido é recusado mesmo quando caberia se nenhum reparo fosse necessário. Não se executa o caminho inicial para descobrir se o juiz aprovaria tudo, nem se desliga o reparo para acomodar o pedido. Exemplos cobertos, com A=6 (E2/E3/E4 e três embeddings):

| Pedido / limite | Sem reparo | Com reserva | Resultado proposto |
| --- | --- | --- | --- |
| 20 itens, lote 6, B=13 | 6+4+1=11 | 6+4+3=13 | Aceitar; reparo disponível |
| 20 itens, lote 6, B=12 explícito | 11 | 13 | Recusar antes de E8, inclusive se o juiz de teste aprovaria todos |
| 10 itens, lote 2, B=13 padrão | 6+5+1=12 | 6+5+3=14 | Recusar antes de E8 pelo mesmo motivo conservador |
| 20 itens, lote 2, B=13 | 6+10+1=17 | 6+10+3=19 | Recusar antes de E8 |
| 8 itens, lote 2, B=13 | 6+4+1=11 | 6+4+3=13 | Aceitar os oito solicitados, sem reduzir silenciosamente |

Consulta nova com Q embeddings usa total `G+6+Q`; continuação usa `G+5+Q` por não chamar E4. Cobertura não tem embeddings de consulta; com até 20 itens e lote>=1, G<=20 e o padrão 26 comporta `G+6` em pedido novo. Um teto explícito menor pode recusar a continuação, sem alterar o modo herdado ou seu cursor.

## Arquivos novos

### `packages/generation/tests/test_preflight_t045_r5.py`

Propõe a interface interna `RequestAdmission.preflight(required_calls, *, deadline)` para G3: deadline monotônico absoluto já existente, required_calls=G+3 no ponto pós-E7. Essa interface ainda precisa ser implementada; os casos não contêm uma implementação alternativa. Usam relógio controlado somente no teste, sem rede ou esperas.

- Limite exato 13 com A=6/G=4 aceito, 12 recusado; ambos sem mutação de calls/next/budget na pré-validação.
- Última admissão mínima em t=136, com agora=100/N=7/I=6: deadline 136 recusa, 136,001 aceita o teste de viabilidade por espaçamento, 100 recusa por expiração.
- Fila já ocupada: `next=110`, agora=100, N=7 exige considerar os dez segundos antes do próximo slot; deadline 146 não deixa tempo de resposta.
- `acquire` não dorme nem consome admissão para slot posterior ao deadline do turno.
- Rechecagem depois da espera: atraso do SO que cruza o deadline falha antes de devolver admissão para iniciar transporte.

O caso de aceitação em 136,001 verifica somente condição necessária por espaçamento; **não promete conclusão do modelo em 1 ms**. Não introduz margem de latência arbitrária nem teto separado para thinking. Vinte e seis inícios separados por 6 s ocupam ao menos 150 s entre primeiro e último; a conclusão sob latência imprevisível continua sujeita ao prazo/timeout e pode falhar após chamadas já efetuadas.

### `packages/generation/tests/test_chat_preflight_t045_r5.py`

PG/Qdrant, recuperação, orquestração, contexto e persistência são reais e descartáveis; os modelos/embeddings são os dublês de fronteira já restritos aos testes R4. Não há substituição do preflight ou de `_context_for` por mocks.

- Lote 2/pedido 20: erro antes do primeiro E8, exatamente seis admissões anteriores, nenhum E10/auditoria E8/item/cursor novo.
- Reserva conservadora: tabela acima exercitada com juiz configurado para aprovar tudo ou reprovar; como E8 não começa, o juiz não é chamado para descobrir qual ramo ocorreria.
- Limite exato com e sem reparo: 20 itens solicitados, B=13; sem falhas usa 11 admissões e entrega 20, com 20 reprovações usa 13 e entrega seis/omite 14.
- Pedido de oito/lote dois: quatro E8 de dois, entrega os oito; a configuração menor é válida, não recusada globalmente na partida.
- Prazo expirado: atraso na fronteira do modelo, zero E8/E10 e nenhum avanço de cursor; não exige que o sistema prossiga até E7 caso já detecte a expiração antes.
- Modo herdado: sessão inicial em cobertura, nova classificação sugerindo consulta, `gerar_mais` usa cobertura, não chama E4 e com lote um/pedido 20 usa 25 de 26 admissões, contando o reparo de um item e a omissão dos outros 19.
- Recusa de continuação herdada com teto explícito 24: requereria 25; não chama E8, mantém plano herdado sem E4 e preserva integralmente cursor e quantidade anteriores.
- Contexto combinado de alocação única deve ser idêntico ao caminho singular: metadata da seção efetivamente incluída, sem texto de outra seção.
- União com chunk real compartilhado entre Permitida e Outra deve manter uma entrada/ref por chunk, os dois textos autorizados e prefixo comum `['Manual']`; repetir uma alocação na lista não duplica texto/refs.

Os casos de metadados criam sua própria ingestão sintética seguindo o mecanismo já existente de chunk misto. São cenários novos; não modificam nem substituem o caso congelado `test_r4_repair_cannot_borrow_citation_from_other_allocation`, cuja alteração de preparação continua aguardando autorização específica.

## Preservação e evidência desta preparação

- Testes/coleta: **Não executado**. Não se afirma fase vermelha observada, ambiente operacional aprovado ou qualidade de modelo demonstrada.
- Validador: **Não executado** nesta preparação, conforme escopo sem execução de testes e sem edição de governança existente.
- Chamadas externas/modelos pagos: **Não executado**.
- Conferência de sintaxe via AST: **Passou**, cinco funções de teste no arquivo unitário e nove no de integração, sem importar produto ou coletar testes; não é execução dos casos nem evidência de aprovação funcional.
- Conferência do manifesto G3 R4: **Passou**, todos os hashes anteriores seguem válidos, inclusive o arquivo com o cenário de citação cruzada.
- `preservados-r5.sha256` registra os arquivos de testes existentes, incluindo os dois R4 e o cenário de citação cruzada dentro deles, para conferência de preservação; não atualiza qualquer aprovação anterior.
- Próximo passo: coordenador apresentar os novos arquivos, esta consequência conservadora e os hashes para G3; registrar o gate antes de implementar ou executar os casos. Os limites humanos anteriores permanecem, e não se infere autorização para editar a fixture congelada.
