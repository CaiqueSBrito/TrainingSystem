# T-049 — limiares iniciais de Faithfulness

Decisão delegada pelo humano: “Defina os limiares que achar melhor e continue em loop”. Valores iniciais para esta comparação, não calibrados empiricamente e não aplicáveis à recuperação de ressalvas ou à T-048.

| Critério | Aceite |
| --- | --- |
| Média macro (peso igual por item) | Baseline e candidato ≥ 0,95 |
| Piso por item | Todo item, em ambos os braços, ≥ 0,85 |
| Queda máxima da média | média do candidato − média da baseline ≥ −0,02 |

Avaliar sem arredondar antes do gate. Reportar também cada diferença pareada. Conjunto completo e pré-definido de casos autorizados, com flashcards e questões; mesmo dataset, juiz, versões e protocolo nos dois braços. Exigir evidência de uso da rota alternativa no braço candidato nos casos previstos. Não descartar casos malsucedidos, imputar nota ou usar uma observação histórica isolada como baseline. A comparação é Bloqueado se faltar artefato completo e comparável ou rota elegível; uma execução completa que viole um dos limites é Falhou. Os valores não demonstram significância estatística nem prontidão para produção.

A exigência de retenção zero estrita permanece. Não habilitar rota com `safety_retention=true` nem inferir qualidade a partir de testes offline.
