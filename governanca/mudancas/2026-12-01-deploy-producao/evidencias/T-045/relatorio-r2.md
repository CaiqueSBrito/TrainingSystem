# T-045 R2 — implementação parcial; prova Falhou

Executor openai, despacho `ctx_628b8fdb86a9`, 2026-12-03. Sem commit.

## Decisões e casos

A pergunta `msg_024a69aa3570` solicitou esclarecer a incompatibilidade entre os limites antigos, a folga de 50% e o padrão de 4096, além do destino dos casos congelados. A resposta Orca `msg_e008b07964dc` informou que o coordenador havia parado sem responder e orientou decidir e registrar a escolha.

Escolha: limites de geração front/stem=1000, back/explanation=2000, alternativa=500, evidência=400 caracteres; até 6 alternativas e 4 citações. A Question tem no máximo 7600 caracteres nesses textos; somam-se 512 caracteres estimados de JSON/metadados, divide-se por 3 caracteres/token e aplica-se 50% de folga, com arredondamento em blocos de 1024: 4096 tokens. A função deriva os valores do schema, rejeitando orçamento configurado menor. É estimativa de prosa, não uma garantia matemática para qualquer Unicode/tokenização/escape JSON.

`test_output_limits_t045_r2.py` foi preparado antes de alterar código de aplicação; hash congelado em `casos-r2.sha256` e conferido intacto depois da única prova. O arquivo R1 permanece intacto e seu hash foi conferido. As expectativas R1 de limites antigos e E10 fixo foram preservadas como histórico, sem execução nesta focal; os testes R1 de truncamento e transporte foram executados.

## Implementação preparada

- A1: contratos de geração separados (`GeneratedFlashcard`, `GeneratedQuestion`, `GeneratedCitation`), max_length e cardinalidades; orçamento mínimo derivado do schema, padrão 4096.
- A2: orçamento explícito positivo `GENERATION_THINKING_BUDGET_TOKENS`, padrão 1024, somado aos tetos; `ThinkingConfig.thinking_budget` nos agentes ADK e `thinking.budget_tokens` no LiteLLM. Há bloqueio operacional conhecido, abaixo; não considerar A2 resolvida.
- A3: `GENERATION_MODEL_MAX_OUTPUT_TOKENS`, padrão 65536; configuração E3/E4/E8 com raciocínio acima disso é recusada na partida. O padrão de `CHAT_MAX_ITEMS` passa de 20 a 10, coerente com a configuração de produção mencionada na revisão: 20×4096 já excederia o teto de 65536. Não alteradas variáveis de outras frentes.
- A4: `GENERATION_E10_MAX_OUTPUT_TOKENS` passa a significar orçamento por item, padrão 256; teto total `max_items × valor + thinking_budget_tokens`.
- A5: contratos canônicos persistidos sem limites retroativos; `validar_item` aplica limites à geração; `validar_item_gravado` preserva validação estrutural e invariantes antigas no histórico da continuação. `ItemRecord` e `ItemLineage` continuam usando o contrato histórico; nenhuma edição em packages/lineage. Rendering compartilhado usa a validação histórica, depois da validação de geração no fluxo E9/E11.

## Prova única

**Falhou**: `pytest-r2.txt`, exit 1, **2 failed, 279 passed in 5.93s**. Sem teste intermediário ou repetição.

Falhas de regressão reais em `packages/contracts/tests/test_geracao_bruta.py`, não alterado:

1. `test_rag_gen_002_tipo_obrigatorio_no_schema_da_geracao`: `GenerationOutput.model_json_schema()` agora usa nomes GeneratedFlashcard/GeneratedQuestion em vez de Flashcard/Question.
2. `test_rag_gen_002_lote_com_tipo_ida_e_volta`: `GenerationOutput` devolve subclasses em vez das classes canônicas originais.

Os casos novos A1–A5 passaram nesta focal, mas isso não autoriza ignorar as duas regressões. Próxima correção proposta: manter `GenerationOutput.itens` com tipos canônicos e aplicar a validação limitada em validador de campo; preservar os nomes públicos no schema de GenerationOutput. É necessária autorização para outra prova focal, pois o despacho limitou a execução a uma única prova.

Comando usado:

```sh
uv run --no-sync pytest -q packages/generation/tests/test_output_limits_t045_r2.py packages/generation/tests/test_geracao_agentes.py packages/generation/tests/test_geracao_validacao.py packages/generation/tests/test_geracao_prompts.py packages/contracts/tests/test_itens.py packages/contracts/tests/test_geracao_bruta.py packages/contracts/tests/test_resposta_linhagem.py packages/generation/tests/test_output_limits_t045.py::test_adk_request_preserves_stage_budget packages/generation/tests/test_output_limits_t045.py::test_litellm_budget_and_truncation_even_with_valid_json packages/generation/tests/test_output_limits_t045.py::test_adk_truncation_never_returns_partial_content packages/generation/tests/test_output_limits_t045.py::test_context_text_is_outside_item_limits
```

## Bloqueio A2 comprovado por inspeção

O LiteLLM instalado descarta `thinking.budget_tokens` para Gemini 3+: `.venv/lib/python3.13/site-packages/litellm/llms/vertex_ai/gemini/vertex_and_google_ai_studio_gemini.py`, `_map_thinking_param`, linhas 1467–1488, avisa que o modelo aceita nível de raciocínio e usa os padrões do provedor. Portanto, o dublê de `acompletion` comprova somente que o produto envia o parâmetro, não que o transporte real mantém o teto numérico. Não se deve apresentar esse resultado como prova operacional da A2.

A documentação oficial atual distingue níveis de raciocínio dos orçamentos antigos: [Gemini thinking](https://aistudio.google.com/docs/thinking), [Google Cloud thinking](https://docs.cloud.google.com/gemini-enterprise-agent-platform/models/thinking). A [model card do Gemini 3.1 Flash-Lite](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-3-1-Flash-Lite-Model-Card.pdf) informa saída de 64K tokens. Nenhum modelo, prompt ou dependência foi trocado.

Decisão necessária: aceitar configuração explícita por nível para Gemini 3 com reserva de tokens (sem prometer teto numérico de raciocínio), ou autorizar outra estratégia/modelo compatível com orçamento numérico. Não foi feita chamada externa paga.

## Estados e integração

| Item | Status | Evidência |
| --- | --- | --- |
| Casos novos A1–A5 e regressões de truncamento selecionadas | Passou | pytest-r2.txt, incluídos nos 279 |
| Regressão focal integral selecionada | Falhou | 2 falhas de compatibilidade de GenerationOutput |
| Integridade dos casos R1/R2 | Passou | sha256sum -c de ambos os manifestos: OK |
| Validador no início da sessão | Passou | 10 mudanças, 47 tarefas, 65 requisitos |
| A2 no transporte real Gemini 3 | Bloqueado | SDK descarta orçamento numérico; decisão acima necessária |
| Diff RAGAS e aceitação remota dos parâmetros | Bloqueado | Crédito OpenRouter já registrado na tarefa; nenhuma avaliação paga executada |
| Revisões independentes e aceite | Não executado | Competem ao coordenador |

**O schema mudou de novo.** A web precisará regenerar OpenAPI/tipos após a correção final dos contratos: a leitura de histórico deixa de impor maxLength, e os limites de geração passam a contratos próprios. Não foi editado frontend.
