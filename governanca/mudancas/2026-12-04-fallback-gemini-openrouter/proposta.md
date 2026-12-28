---
id: 2026-12-04-fallback-gemini-openrouter
titulo: Fallback do Gemini pelo OpenRouter sem trocar de modelo
trilha: llm
estado: aprovada
aprovacao: { por: humano, em: 2026-12-04, palavras: "Implemente os dois e continue em loop" }
---

## Por quê

Pedido humano: “use o openrouter como fallback para essa chamada do gemini, usando o mesmo modelo porem no openrouter”. R5 registrou HTTP 503 em E3 apesar de E2 e da microsonda terem passado. O [catálogo de endpoints do OpenRouter](https://openrouter.ai/api/v1/models/google/gemini-3.1-flash-lite/endpoints) confirma o mesmo identificador `google/gemini-3.1-flash-lite`, inclusive endpoints Google AI Studio e Google Vertex. A disponibilidade real do caminho alternativo ainda não foi provada.

## O que muda

- Manter Google AI Studio como caminho primário e Google ADK como orquestrador. Acrescentar via LiteLLM a rota `openrouter/google/gemini-3.1-flash-lite` para as chamadas Gemini do chat (E2/E3 e, para a mesma família/configuração, E4/E8). Não enviar dados a modelos alternativos.
- Usar a via secundária apenas em falha transitória classificável da rota primária e se houver tempo e tentativas disponíveis. Consumir o mesmo orçamento de transporte e prazo global, sem contornar quotas; no máximo uma troca por chamada lógica. Sem fallback para erro de credencial, falta de crédito, recusa de segurança, truncamento ou saída inválida.
- Preservar schema, limites, falha fechada, validação e auditoria. Não registrar prompt, documento ou chave; registrar somente rota, código sanitizado e contagem. Bloquear fallback se a política de retenção/roteamento não puder ser cumprida. Provar em teste de fronteira sem rede, depois em jornada isolada com prova real separada; registrar a rota efetiva também nas avaliações.

## Fora do escopo

Embeddings, juiz de ingestão, juiz de saída E10, troca automática de modelo, nova biblioteca, ampliação de orçamento, publicação e deploy. O fallback do chat, sozinho, não fecha a T-017.

## Riscos

O OpenRouter pode atingir a mesma infraestrutura do Google, portanto não garante recuperação de todo 503. A rota adicional altera o tratamento dos dados e pode custar mais ou responder de modo diferente ao mesmo schema. Confirmar compatibilidade de resposta estruturada, timeout e requisitos de dados antes de habilitar. A prova de qualidade não mistura resultados de rotas diferentes sem registrar a configuração.

A [política de roteamento do OpenRouter](https://openrouter.ai/docs/guides/routing/provider-selection) permite exigir parâmetros (`require_parameters`), restringir retenção (`zdr`, `data_collection`) e desabilitar novas tentativas internas (`allow_fallbacks`). A implementação deve verificar o envio efetivo dessas restrições e manter a fallback indisponível se não houver rota elegível. Esses controles não substituem os requisitos de transferência internacional da ADR-0019.

## Pré-flight técnico

- O [catálogo público ZDR](https://openrouter.ai/api/v1/endpoints/zdr) lista `google-vertex/global` para o identificador exato `google/gemini-3.1-flash-lite`. Usar essa rota como candidata, não como garantia de elegibilidade da chave, disponibilidade de inferência ou conformidade contratual.
- Na implementação proposta, uma camada única contabiliza cada tentativa e a troca de rota. Os retries nativos dos SDKs devem ser desativados também na ponte ADK/LiteLLM para não multiplicar o orçamento. Preservar schema estrito e registrar a rota efetiva por chamada; não rotular todo o E8 com uma rota quando seus lotes usarem rotas diferentes.
