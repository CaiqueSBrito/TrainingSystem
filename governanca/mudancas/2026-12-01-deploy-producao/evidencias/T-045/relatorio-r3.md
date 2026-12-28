# T-045 R3 — regressões corrigidas; capacidade e A2 Bloqueado

Executor openai, despacho `ctx_628b8fdb86a9`, 2026-12-03.
Autorização da focal adicional e orientação: mensagem `msg_379625d118f2` do coordenador, em resposta à pergunta `msg_b561ba6d6ea2`.

## Resultado

**Passou** a focal adicional: `pytest-r3.txt`, exit 0, **27 passed in 0.84s**. Inclui todo `packages/contracts/tests/test_geracao_bruta.py` e os casos novos `test_output_limits_t045_r3.py`, preparados antes das correções. As duas falhas da R2 foram corrigidas sem editar seus casos: schema com nomes públicos Flashcard/Question/Citation e retorno de instâncias canônicas Flashcard/Question, inclusive no roundtrip JSON e no construtor com instâncias Python.

`pytest-r2.txt` e o relatório R2 permanecem intactos: **Falhou**, 2 falhas e 279 acertos; a R3 é uma prova adicional diferente e não reinterpreta a R2 como verde. Manifestos R1, R2 e R3 conferidos intactos com `sha256sum -c`. Nenhum caso congelado foi alterado. Os casos R2 dependentes da redução de texto não foram repetidos na R3; sua validade após a orientação de preservar os tamanhos cabe ao coordenador, sem alegação de suíte integral verde.

## Schema enviado ao provedor versus runtime

`GenerationOutput.itens` usa `Item` canônico. Um `field_validator(mode="before")` aplica `validar_item` aos itens e devolve objetos canônicos após validar os limites de geração; logo o runtime recusa excesso de comprimento/cardinalidade de fato, mesmo sem um provedor que aplique JSON Schema. `validar_item` usa internamente os contratos Generated* limitados e converte o resultado para o tipo canônico.

Separadamente, `GenerationOutput.model_json_schema()` fornece os limites dos contratos Generated* com os nomes públicos originais. Esse método é chamado por `generation_response_schema()` em `training_generation/agents.py`, que restringe o tipo, remove apenas chaves não suportadas pelo Gemini e fornece o `output_schema` aos agentes ADK E8. Os `maxLength`/`maxItems` são, portanto, visíveis no schema entregue ao transporte do provedor; não se confundem com a validação independente em Python. Esta focal inspeciona o schema, não faz chamada remota.

Os contratos históricos Flashcard/Question/Citation não impõem limites retroativos. ItemRecord e ItemLineage os utilizam; a continuação chama `validar_item_gravado` e o rendering compartilhado preserva a validação histórica. O OpenAPI de clientes que usam esses tipos históricos não deve impor os novos tetos de geração.

## A1: redução retirada e trade-off preservado

Conforme orientação, retiradas as reduções de texto e de CHAT_MAX_ITEMS preparadas na R2. Os limites de **geração** voltam aos comprimentos da R1: front/stem 2000, back/explanation 4000, cada alternativa/evidência 1000 caracteres. Mantidos os limites de cardinalidade já autorizados: opções até 6, citações até 4. O default CHAT_MAX_ITEMS permanece **20**.

O orçamento mínimo é derivado desses limites, com estimativa de 3 caracteres por token, 512 caracteres adicionais para JSON/metadados, folga de 50% e arredondamento em blocos de 1024. A Question soma 16000 caracteres nos campos; o mínimo calculado é **9216 tokens por item**, em vez de 4096. A razão caracteres/token é estimativa para prosa, não garantia universal para Unicode, escapes, IDs ou todo tokenizador.

**Bloqueado para configuração operacional**: com o limite configurado padrão de modelo em 65536 e raciocínio reservado de 1024, 20×9216+1024 = **185344** tokens, acima do teto. A validação A3 recusa essa configuração na partida. A produção mencionada na revisão com CHAT_MAX_ITEMS=10 também seria recusada (93184 tokens). Um máximo de 6 itens caberia (56320), mas **não foi aplicado ao ambiente nem adotado como default**, pois reduzir capacidade exige decisão humana. A focal verifica tanto a recusa quanto uma configuração explícita de 6 itens apenas dentro do teste.

É necessária decisão humana entre capacidade por turno, tamanhos de texto e orçamento/modelo. Não há configuração coerente de padrão 4096 por item com os comprimentos preservados usando essa estimativa e folga; não foi adotado um teto de modelo fictício para permitir a partida. A tarefa não está pronta para deploy.

## A2 e demais pendências

A2 continua **Bloqueado no transporte real**: `thinking.budget_tokens` é descartado pelo mapeamento instalado do LiteLLM para Gemini 3, conforme inspeção documentada na R2. Não foi substituído por thinking_level, não foi trocado o modelo e não se alega que nível seja teto numérico. A implementação preparada com ThinkingConfig e thinking.budget_tokens é parcial; as provas com dublês não resolvem essa limitação.

A4 mantém orçamento E10 proporcional a max_items, com reserva de raciocínio. A5 preserva leitura histórica e validação de saída separadas. Aceitação remota e diff RAGAS continuam **Bloqueado**, com o limite de crédito OpenRouter já registrado na tarefa. Revisões independentes e aceite final: **Não executado** nesta frente.

**Schema mudou de novo**: a web deve regenerar OpenAPI/tipos após estabilização, porque os modelos históricos deixaram de impor maxLength e os contratos de geração passaram a ser separados. Nenhuma alteração em apps/web foi feita por este worker.

## Comando adicional autorizado

```sh
uv run --no-sync pytest -q packages/contracts/tests/test_geracao_bruta.py packages/generation/tests/test_output_limits_t045_r3.py
```

Sem commit, push, merge, deploy, alteração de frontmatter, novos modelos, prompts ou dependências. Alterações de outras frentes foram preservadas. Encaminhamento com outcome failed porque, apesar de corrigidas as duas regressões, A1 operacional e A2 seguem Bloqueado e a tarefa integral não está concluída.
