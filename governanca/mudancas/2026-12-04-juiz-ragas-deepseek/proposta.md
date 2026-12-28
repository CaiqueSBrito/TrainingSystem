---
id: 2026-12-04-juiz-ragas-deepseek
titulo: Calibrar DeepSeek V4.1 Flash como juiz RAGAS de menor custo
trilha: llm
estado: aprovada
aprovacao: { por: humano, em: 2026-12-04, palavras: "Implemente os dois e continue em loop" }
---

## Por quê

Pedido humano: “Pegue um modelo mais barato e chinês doq o gpt-6.1-sol para o RAGAS”. O juiz atual (`openrouter/openai/gpt-6.1-sol`) tem preço de catálogo de US$ 2,00 de entrada / US$ 10,00 de saída por milhão de tokens. O candidato chinês datado `openrouter/deepseek/deepseek-v4.1-flash-1017` anuncia US$ 0,02 / US$ 0,20 e endpoints com `response_format` e `structured_outputs`. São preços publicados, não custo ou qualidade medidos. O modelo existe desde outubro e satisfaz a carência da ADR-0007.

Fontes consultadas em 2026-12-04: [catálogo OpenRouter](https://openrouter.ai/api/v1/models), [endpoints do DeepSeek](https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints).

## O que muda

- Calibrar o candidato exclusivamente em `EVAL_JUDGE_MODEL`, via integração LiteLLM existente. Verificar schema estrito no endpoint efetivo, orçamento de saída e concordância nos controles aprovados, sem alterar rótulos, prompts, rubricas ou limiares para fazê-lo passar.
- Se a calibração passar, construir uma nova linha de base no corpus de referência, com o mesmo juiz/configuração nos dois lados do novo diff. Preservar e identificar separadamente a baseline GPT-6.1 Sol: seus scores não são comparáveis diretamente aos da nova linha de base. Atualizar ADR-0006 após decisão e prova.
- Usar só dados autorizados para avaliação e aplicar as restrições existentes de roteamento e retenção também ao endpoint escolhido. Sem serviço ou biblioteca nova.

## Fora do escopo

Juiz de saída do chat E10, modelos Gemini, embeddings, fallback silencioso do juiz RAGAS e mudança de limiares. Ainda não executar chamadas pagas nesta etapa.

## Riscos

Um endpoint anunciar JSON estruturado não prova compatibilidade com os schemas do RAGAS nem qualidade do julgamento. Preço efetivo pode variar com rota, raciocínio e volume de tokens. Se os controles falharem ou a política de dados não puder ser satisfeita, não promover o candidato nem reclassificar os resultados anteriores.

## Pré-flight técnico

O runner já aceita seleção isolada por `--env-file` e rejeita comparações entre manifestos de juízes diferentes. A calibração existente tem seis controles positivos e seis negativos pareados. Antes das chamadas reais, verificar que ambos os runners aplicam no transporte a política de retenção e a compatibilidade de parâmetros, sem fallback interno. Registrar o endpoint efetivo e a política no manifesto; `data_collection=deny` não substitui `zdr=true` quando a rota exige retenção zero. Fixar teto explícito de tokens e chamadas, sem retries ocultos do LiteLLM ou Instructor. O subcomando `calibrar-juiz` do runner de geração é do E10 e não deve ser usado para essa troca.
