# Delta — juiz RAGAS via DeepSeek V4.1 Flash

Spec afetada: `governanca/specs/avaliacao/spec.md`

## ADICIONA

### EVAL-JUI-001 — Seleção explícita e execução limitada do juiz RAGAS
QUANDO o RAGAS usar `openrouter/deepseek/deepseek-v4.1-flash-1017` como candidato, o runner DEVE exigir rota elegível para saída estruturada e retenção zero, registrar a identidade e a política efetivas no manifesto, impor limites explícitos de saída e de chamadas, e falhar fechado sem retentativas ou troca automática de juiz.

- Cenário: Dado o candidato e uma configuração válida, Quando uma chamada for admitida, Então a requisição é vinculada ao juiz e à política configurados e conta no orçamento antes do envio.
- Cenário: Dada uma rota inelegível ou orçamento esgotado, Quando a avaliação prosseguir, Então ela registra o bloqueio sem enviar nova chamada nem fabricar métrica.

### EVAL-JUI-002 — Calibração e linha de base por juiz
QUANDO o juiz RAGAS mudar, o pipeline DEVE calibrar o candidato com os controles e limiares aprovados, criar uma linha de base nova apenas após a calibração passar, preservar a histórica e recusar comparação entre identidades ou configurações incompatíveis.

- Cenário: Dado um relatório GPT‑6.1 Sol e um relatório DeepSeek, Quando comparados diretamente, Então não é emitido diff de qualidade.
- Cenário: Dado um controle abaixo do limiar, Quando a calibração terminar, Então o candidato não é promovido.

## MODIFICA

## REMOVE
