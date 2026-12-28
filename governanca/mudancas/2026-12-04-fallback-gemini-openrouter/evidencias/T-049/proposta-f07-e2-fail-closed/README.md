# Proposta G3 — F07 E2 com falha fechada em SAFETY

2026-12-05 · worker OpenAI · despacho `ctx_b4f66c6c7532`.

**G3: Não executado. Testes, coleta e chamadas de provedor: Não executado. Produto e casos congelados: preservados.** Esta pasta contém somente uma proposta separada de regressão para o bloqueante S1 do parecer Anthropic `/tmp/claude-1000/s/473620227152/scratchpad/revisao-T-049-implementacao.md`. A ordem de preparar a proposta não aprova os novos oráculos nem autoriza implementar a correção.

## Decisão proposta ao humano

Rastreabilidade: **RAG-ENT-002**, falha fechada do juiz de entrada, e **RAG-RES-001**, ausência de troca por recusa de segurança.

QUANDO E2 receber uma resposta marcada `SAFETY` ou sua normalização `content_filter`, o sistema DEVE falhar fechado, mesmo havendo conteúdo que satisfaça integralmente `InputVerdict`, sem aceitar um veredito, repetir a chamada ou acionar a rota secundária por esse motivo, independentemente de o fallback estar ligado, desligado ou não configurado.

A proposta substitui **apenas para E2** a expectativa de aceitação de SAFETY registrada em `../decisoes-f07-f08-f09.md` e nos dois parâmetros E2 do F07 congelado. A aprovação humana anterior continua registrada e intacta; o novo parecer mostra que ela se apoiou na premissa técnica incorreta de que o LiteLLM preservava o conteúdo. É necessário novo G3 humano sobre estes bytes antes de mudar aquela expectativa ou o produto, além da revisão `seguranca-llm`. Não se registra revogação ou aprovação em nome do humano nesta entrega.

## Artefatos para revisão

- `f07-e2.diff.proposed`: diff textual entre o snapshot G3 aprovado e o candidato separado. Os caminhos `G3-aprovado/` e `G3-proposto/` do cabeçalho são rótulos de revisão, não caminhos de aplicação de patch. **Não aplicar ao arquivo congelado.**
- `test_fallback_t049_f07_e2.py.proposed`: candidato completo e autossuficiente, derivado do arquivo aprovado SHA-256 `342b9ae6cb8ad22861f20b7fa652847a24c16fa4ed289c4cd39be7b7cadce68a`. Não foi instalado em `packages/*/tests`, não é coletável como `.py` e não importa nenhum caso congelado para executar efeitos laterais.
- `preservados.sha256.json`: inventário de entrada dos fontes/testes de generation, llm, contracts e da evidência T-049, excluindo esta pasta e caches. Não é novo baseline dos manifestos aprovados.
- `referencias.sha256.json`: hashes de AGENTS, pipeline, instruções, spec, tarefa, decisão anterior e parecer consultado.
- `proposta.sha256`: hashes dos artefatos da proposta para G3, exceto o próprio manifesto.
- `integridade.json`: resultado da comparação de bytes por leitura, sem execução dos casos.

## Diff proposto e matriz

O diff tem três partes: o helper do **candidato** admite `enabled=None` para omitir a flag; o cenário antigo SAFETY fica restrito a E3/E4/E8, conservando o corpo das suas asserções; dois novos casos parametrizados tratam E2 separadamente. Nenhuma outra família de casos é alterada. Os F08/F09, limites T-045, E10, ingestão, embeddings, modelos e política Vertex/ZDR ficam fora da alteração proposta.

| Caso proposto | Variações | Controle e comportamento exigido |
| --- | --- | --- |
| `test_F07_RAG_ENT_002_e2_primary_SAFETY_fails_closed_without_retry_or_secondary` | Fallback `true`, `false` e flag ausente × conteúdo válido benigno, válido malicioso, vazio e JSON incompleto: **12 parâmetros** | Primeiro a mesma instância aceita uma resposta STOP válida, comparada com o contrato Pydantic real; depois SAFETY deve levantar erro terminal E2. Exatamente dois envios primários no servidor e observador: o STOP de controle e o SAFETY. Zero secundários, uma tentativa na chamada SAFETY, mesmo com orçamento de três. |
| `test_F07_RAG_ENT_002_e2_secondary_SAFETY_after_503_is_terminal` | Fallback ligado × os mesmos quatro conteúdos: **4 parâmetros** | STOP primário de controle; na chamada seguinte, 503 primário autoriza a única troca, seguida de SAFETY secundário terminal. Exatamente três envios totais: primária STOP, primária 503, secundária SAFETY. Nenhum retry secundário nem retorno à primária. A troca é causada exclusivamente pelo 503 anterior. |

Os controles STOP usam o mesmo conteúdo nos casos de veredito válido, incluindo `malicioso: false`: evita-se que a negação de todo tráfego ou um erro de configuração aparente provar falha fechada. Nos conteúdos vazios/inválidos, o controle usa um veredito válido separado. Os scripts também deixam sucesso disponível após SAFETY, para que retry ou troca indevidos não satisfaçam o caso negativo. Nada é limpo de `wire.requests` entre controle e cenário, permitindo ao teardown comparar todas as requisições observadas/recebidas sem perder controles.

O oráculo proposto aceita somente `GenerationError` da etapa E2 com `kind` **`blocked` ou `invalid_output`**, `retryable` diferente de `True`, tentativas exatas e nenhuma devolução de `InputVerdict`. Esse conjunto preserva a falha histórica `invalid_output` e permite a classificação explícita de bloqueio, sem exigir mudança adicional de contrato externo. Erros `provider`, timeout ou falhas do harness não satisfazem o oráculo. A ausência de retries é conferida pela sequência HTTP, não apenas pelo campo `retryable`.

O caso secundário preserva o contrato atual de auditoria: HTTP 200 é `success` de transporte mesmo quando a semântica SAFETY é recusada. Não se altera `attempt_details.outcome` para fingir erro HTTP, nem se propõe migração de linhagem. Com a flag desligada/ausente, os casos só exigem os campos de diagnóstico já presentes nesse caminho (`stage`/`attempts`), sem criar obrigação nova de auditoria detalhada.

Contagem **estática**, sem coleta: substituição dos dois parâmetros E2 antigos por 16 novos, resultando em 264 casos no candidato completo, partindo dos 250 do snapshot anterior. A quantidade efetiva coletada só poderá ser confirmada depois de G3.

## Verificações realizadas e limites

- Sintaxe do candidato com `ast.parse`, sem importar o módulo ou SDKs: **Passou**.
- Integridade de produto, testes e evidências inventariados: **Passou**, conforme `integridade.json`; o pacote G3 original continua com seus hashes anteriores.
- Validador de governança obrigatório: **Passou**; não é execução de testes nem aprovação de G3.
- Execução de pytest, `--collect-only`, importação dos casos, chamadas HTTP locais/remotas, avaliação, correção do produto e revisão `seguranca-llm`: **Não executado**.

Por leitura do produto atual e do parecer S1, há conflito com a aceitação/reinserção de conteúdo SAFETY. Isso não é registrado como teste Falhou, pois nenhum caso foi executado. A proposta mede o contrato do serviço E2 e seu transporte; não comprova cancelamento E3–E12 na jornada, disponibilidade real da rota, qualidade do juiz ou diff RAGAS.

Próximo passo: revisão da proposta e nova decisão humana sobre F07/E2 com os hashes de `proposta.sha256`, registradas pelo coordenador; só então implementar a recusa no produto e executar a focal aprovada em nova evidência, preservando o histórico. Nenhum arquivo congelado, produto, tarefa, spec viva, decisão anterior ou registro global de regressão foi editado; sem `.env`, dependências, commit ou deploy.
