# SegT045R4 — regressões novas R6 propostas para G3

Executor OpenAI, dispatch `ctx_c116f1e956fd`. **G3: Não executado**. Escopo: preparar casos novos e hashes para os dois achados defensivos, sem alterar produto ou casos congelados, sem pytest, chamadas externas ou atualização de frontmatter.

## Achado: texto de outra alocação chega a E10

`packages/generation/tests/test_e10_isolation_t045_r6.py` usa ingestão, Postgres, Qdrant, pipeline, validação determinística, resolução canônica e `GenerationService.judge` reais. Só E2/E3/E4/E8 externos e `litellm.acompletion` são dublados no teste. O teste captura o JSON efetivamente montado pelo juiz real dentro dos delimitadores do prompt; não substitui a montagem ou o remapeamento por um mock.

O corpus sintético novo tem Manual/Permitida/Outra e um chunk real que cruza Permitida e Outra. Cada E8 inicial guarda o contexto filtrado original por identidade de item. A pré-condição exige que o mesmo chunk_id apareça com textos/escopos diferentes nas alocações; dois chunks independentes não demonstrariam a falha reportada.

`test_r6_e10_batches_only_original_slice_per_item_with_shared_chunk` é parametrizado para Flashcard e Question e para duas rotas:

- Sem reparo: 20 itens, uma única chamada E10 com o lote completo. Cada `trechos_citados.texto` deve ser exatamente o recorte original usado para aquele item e sua seção correspondente, com ref consistente com a citação serializada. A união de outra alocação no mesmo chunk não pode substituir esse recorte.
- Com reparo: o primeiro juiz reprova exatamente um item de Permitida e um de Outra. Assim os dois reprovados realmente compartilham chunk e pertencem a alocações distintas, sem depender da fixture congelada defeituosa. Um único E8 repara os dois; o segundo E10 recebe dois itens numa única chamada e continua vendo o recorte original de cada um. Os 20 são entregues quando o reparo passa, mantendo IDs e histórico [1,2] somente nos dois reparados.

O teste observa comportamento do payload, sem prescrever uma nova assinatura obrigatória do método `judge`. A implementação posterior pode usar contextos por item ou referências locais próprias no lote, desde que mantenha o recorte correto, a correspondência entre item/citação/trecho e o número de chamadas. Não autoriza alterar modelos, prompts congelados, rubrica, parâmetros ou dependências.

## Achado: chunk_ref não textual aborta o turno no remapeamento

`packages/generation/tests/test_ref_isolation_t045_r6.py` fornece valores JSON reais possíveis no envelope bruto de E8: array, objeto, null, número e booleano. Abrange os dois tipos de item. Não usa tuple, bytes ou outro valor que um JSON remoto não produziria.

`test_r6_initial_nontext_ref_rejects_only_item_and_uses_one_repair`:

- Um item malformado entre três. Os dois bons devem permanecer entregues, com seu conteúdo e tentativa inicial preservados.
- O valor não textual fica auditado sem conversão enganosa para referência textual inexistente; há veredito E9 `violacao_de_schema` para o item, que não chega ao primeiro E10.
- Variante de reparo válido: só o item inválido é reparado, mantendo seu ID; os três são entregues e o segundo E10 recebe somente o reparado.
- Variante de reparo persistentemente malformado: só esse item é omitido com motivo de schema e mesmo ID; não há novo E10 desnecessário nem terceira geração. Históricos guardam os valores brutos de ambas as tentativas.

`test_r6_repair_nontext_ref_omits_only_failed_item_without_third_generation`:

- Os três itens iniciais têm referências válidas; o primeiro E10 reprova apenas o item alvo.
- O único E8 de reparo devolve chunk_ref não textual. O remapeamento do retorno não pode derrubar o turno nem afetar os dois bons.
- Resultado: dois entregues, um omitido com ID estável e detalhe, E9 registra violação de schema na tentativa 2, sem segundo E10 para o reparo malformado nem terceiro E8.
- Não força substituir o motivo de omissão histórico do primeiro juiz por outro motivo: exige a evidência E9 correta para o reparo e preserva a política vigente de motivo estável.

Os casos iniciais atravessam tanto o remapeamento para refs globais quanto a preparação dos itens para reparo; os casos de reparo atravessam o remapeamento de retorno. Listas/objetos detectam uso indevido como chave hash antes de E9; null/número/booleano detectam a transformação indevida de um erro de tipo em uma referência textual aparentemente válida.

## Limites e preservação

Os pedidos usam três itens em consulta ou 20 em cobertura, lotes e reparo dentro dos limites humanos existentes, um único reparo global e E10 único por rodada. Não elevam admissão 13/26, prazo, tentativas ou capacidade pública. Não prometem teto separado de thinking.

Nenhum cenário R4/R5 é editado, removido, marcado skip/xfail ou substituído. Em particular, `test_r4_repair_cannot_borrow_citation_from_other_allocation` continua intacto e sua correção de preparação ainda depende da autorização específica. O novo cenário de dois reprovados de seções diferentes serve ao achado E10 e não reinterpreta a falha histórica como aprovada.

## Evidência desta preparação e próximo passo

- Pytest/coleta/fase vermelha: **Não executado**. As regressões estão propostas, não se afirma que já reproduziram operacionalmente os achados.
- Chamadas externas ou pagas: **Não executado**.
- Produto, tarefas/frontmatter e casos congelados: sem edição nesta preparação.
- Conferência AST dos dois arquivos novos: **Passou**, uma função parametrizada de E10 e duas de isolamento de referência, sem importar produto ou executar testes; não substitui G3 ou prova funcional.
- Conferência dos manifestos anteriores R4 e R5: **Passou**, todos os hashes seguem válidos, inclusive o cenário congelado de citação cruzada.
- Manifesto novo: `casos-seguranca-r6-g3.sha256`; hashes dos testes anteriores e produto observado em `preservados-seguranca-r6.sha256`, sem alterar manifestos antigos.
- Encaminhar os dois arquivos novos e esta matriz para G3; só depois implementar e executar uma focal local, mantendo avaliação remota/diff RAGAS sob os bloqueios e autorizações existentes e revisão independente de outro provedor.
