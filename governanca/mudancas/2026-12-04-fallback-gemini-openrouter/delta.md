# Delta — mesma versão do Gemini por rota secundária

Spec afetada: `governanca/specs/chat/spec.md`

## ADICIONA

### RAG-RES-001 — Fallback limitado ao mesmo Gemini
QUANDO uma chamada Gemini do chat (E2, E3, E4 ou E8) falhar com HTTP 503 na rota primária, SE o fallback estiver habilitado, houver uma rota secundária elegível e o orçamento permitir, ENTÃO o sistema DEVE tentar `openrouter/google/gemini-3.1-flash-lite` sem trocar o modelo, reiniciar o prazo, ampliar os limites, reaproveitar saída parcial ou enfraquecer o schema. O orçamento de tentativas é compartilhado pelas duas rotas, com no máximo uma troca por chamada lógica e sem retries internos não contabilizados.

- Cenário: Dado HTTP 503 no Google AI Studio e capacidade restante, Quando a rota OpenRouter estiver elegível, Então há transição apenas para o mesmo Gemini com os limites e schema da chamada original.
- Cenário: Dada recusa de segurança, credencial inválida, falta de crédito, truncamento, saída inválida ou orçamento esgotado, Quando a etapa falhar, Então o fallback não é acionado pelo evento e o comportamento de falha vigente é preservado.

### RAG-RES-002 — Roteamento restrito e auditoria por tentativa
QUANDO a rota secundária for usada, o sistema DEVE restringir o OpenRouter a uma rota Google Vertex elegível com retenção zero e parâmetros exigidos, sem fallback interno, e registrar por tentativa a rota e o resultado sanitizado, sem chaves, documentos ou prompts nos logs e traces.

- Cenário: Dada uma rota que não satisfaz a política ou o schema, Quando a chamada secundária for preparada, Então não há envio por rota menos restrita.
- Cenário: Dados dois lotes E8 que usem rotas diferentes, Quando suas tentativas forem auditadas, Então cada chamada fica associada à rota que efetivamente utilizou.

## MODIFICA

## REMOVE
