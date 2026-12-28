# Design — calibração isolada do juiz DeepSeek

## Rota candidata

Fixar `openrouter/deepseek/deepseek-v4.1-flash-1017` em `sail-research/fp4/us` para a primeira calibração. Em 2026-12-04, a rota constava tanto no [catálogo ZDR](https://openrouter.ai/api/v1/endpoints/zdr) quanto nos [endpoints do modelo](https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints) com `response_format` e `structured_outputs`. Preço observado: US$ 0,02 por milhão de tokens de entrada e US$ 0,20 de saída. Isso não comprova elegibilidade da chave, conformidade contratual, disponibilidade, qualidade ou custo efetivo.

Enviar `provider.only` com o slug completo, `require_parameters=true`, `allow_fallbacks=false`, `zdr=true` e `data_collection=deny` na requisição efetiva. Não relaxar a política se não houver endpoint elegível. As provas remotas ficam restritas ao corpus de avaliação autorizado; a política de roteamento não substitui os requisitos de transferência internacional.

## Guardas e comparação

- Reusar seleção de juiz e sandbox existentes. Limitar `max_tokens`, contabilizar requisições no transporte e desativar retries não contabilizados, inclusive Instructor e LiteLLM. Registrar limites e rota no fingerprint do juiz. Não alterar semântica do E10 nem a configuração vigente durante a calibração.
- Executar os controles positivos e negativos do protocolo aprovado sem mudar prompts, rótulos ou limiares. Instabilidade ou rota incompatível bloqueiam a corrida; falha em um controle reprova a calibração. Nenhum resultado é convertido em métrica por fallback.
- Só gerar a nova baseline se a calibração passar. Comparar a partir dela com a mesma configuração de juiz e protocolo; a baseline histórica GPT-6.1 Sol permanece intacta. Conferir o custo observado separadamente do catálogo.

Referência: planejamento técnico `ctx_01f122907e55`. Nenhuma chamada paga foi executada nesta etapa.
