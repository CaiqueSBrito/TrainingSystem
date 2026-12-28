# Delta — teto financeiro da calibração DeepSeek

Spec afetada: `governanca/specs/avaliacao/spec.md`

## ADICIONA

### EVAL-FIN-001 — Cobertura do transporte (FIN-01)
QUANDO iniciar a execução isolada de `executar-avaliacao-ressalvas --calibrate` da T-048, o lançador DEVE ativar a guarda antes de inicializar os transportes e exigir exatamente uma reserva durável na mesma conta por envio físico autorizado dos clientes efetivos síncronos e assíncronos, sem modificar a requisição para admiti-la.

- Cenário: Dado o caminho real da calibração com respostas externas sintéticas apenas no teste, Quando executar ingestão/reconciliação Gemini, `gemini-embedding-2` para documentos e consultas, e o juiz RAGAS DeepSeek em `sail-research/fp4/us`, Então a prova no transporte efetivo observa uma reserva já persistida para cada envio e preserva requisição, schema, rota, política ZDR sem fallback e limites do juiz.

### EVAL-FIN-002 — Teto único antes do envio (FIN-02)
QUANDO avaliar cada envio externo autorizado, o lançador DEVE admiti-lo somente se o gasto liquidado somado às reservas abertas e ao pior custo verificável desse envio, em Decimal USD, for menor ou igual a US$ 5 na conta compartilhada da autorização T-048.

- Cenário: Dado US$ 4,99 liquidados ou reservados, incluindo Gemini, Quando um POST DeepSeek requerer US$ 0,01 e outro requerer US$ 0,00000001, Então o primeiro pode sair a US$ 5 exatos e o segundo não chega ao transporte.
- Cenário: Dado saldo insuficiente para o primeiro envio Gemini, Quando iniciar o fluxo, Então nenhum envio Gemini ou DeepSeek chega ao transporte.

### EVAL-FIN-003 — Limite de custo demonstrável (FIN-03)
SE não puder identificar e delimitar a operação efetiva com documentação oficial atual da rota, tarifa máxima, unidades e limites de toda parcela faturável, ENTÃO o lançador DEVE recusá-la antes de qualquer envio referente à operação.

- Cenário: Dada tarifa ausente ou vencida, unidade desconhecida, raciocínio ou adicional sem teto, corpo ou limite inválido, identidade ou rota divergente ou apenas estimativa de catálogo, Quando construir a requisição efetiva, Então a guarda recusa sem inferência, sonda paga, contagem remota sem autorização e custo enquadrado, nem taxa zero implícita.
- Cenário: Dada uma requisição sem teto explícito no payload, Quando calcular seu pior custo, Então a guarda usa somente um limite superior efetivo e documentado do provedor que cubra entrada, saída, raciocínio e adicionais aplicáveis, ou recusa se ele não puder ser demonstrado.

### EVAL-FIN-004 — Identidade por tentativa física (FIN-04)
QUANDO uma tentativa física alcançar a fronteira de envio, o lançador DEVE admitir somente as tentativas autorizadas no protocolo e atribuir ID e reserva próprios a cada tentativa admitida, sem deduplicação pelo corpo.

- Cenário: Dadas duas chamadas legítimas de corpo idêntico e uma nova tentativa de ingestão já prevista no protocolo, Quando atravessarem a fronteira com saldo, Então cada envio tem ID e reserva distintos.
- Cenário: Dado um retry DeepSeek, retry inesperado de outra operação, redirect, fallback ou saldo insuficiente para uma tentativa, Quando a fronteira for alcançada, Então a tentativa não sai e o pipeline não inicia novos envios em fases subsequentes.

### EVAL-FIN-005 — Retenção sob incerteza (FIN-05)
SE um envio admitido não tiver uso ou custo conclusivo conforme o contrato do provedor, ENTÃO o lançador DEVE conservar a reserva integral no histórico e respeitar o encerramento previsto no plano congelado.

- Cenário: Dada uma reserva durável, Quando ocorrer timeout, 429/503, resposta inconclusiva, cancelamento assíncrono ou queda antes da liquidação, Então a reserva permanece integral, inclusive na conciliação posterior, sem retry para obter sucesso, dupla liquidação ou contabilização de economia a custo zero.

### EVAL-FIN-006 — Liquidação comprovada (FIN-06)
QUANDO a identidade e a cobrança de um envio forem verificadas conforme o contrato do provedor, o lançador DEVE registrar a cobrança uma única vez e liberar somente a diferença comprovada ou, se o valor exceder a reserva, registrar a discrepância e bloquear todos os envios posteriores.

- Cenário: Dada uma cobrança verificável com tokens de raciocínio e regras de cache ou adicionais aplicáveis, Quando liquidar e depois reconciliar novamente, Então a cobrança inclui todas as parcelas aplicáveis, sem segunda liquidação, e apenas a diferença comprovada é liberada.
- Cenário: Dada uma cobrança válida acima da reserva, Quando verificá-la, Então o desvio é registrado, a hipótese de precificação é invalidada e não há novo envio.

### EVAL-FIN-007 — Histórico exclusivo e durável (FIN-07)
QUANDO iniciar ou conciliar a autorização T-048, o lançador DEVE adquirir exclusividade na raiz de histórico dedicada, reconciliar todo o gasto e as reservas do escopo uma única vez e impedir envio se a integridade, a conta ou a persistência durável anterior ao envio não puderem ser comprovadas.

- Cenário: Dados dois processos para a mesma autorização, uma reserva aberta e mudança de diretório de saída, Quando iniciar ou conciliar, Então só um processo pode admitir, sem zerar saldo nem duplicar acumulados; reabrir para conciliar não autoriza uma segunda corrida.
- Cenário: Dado histórico esperado ausente, truncado, detectavelmente adulterado, ambíguo ou acima do teto, ou falha ao gravar duravelmente a reserva, Quando a guarda avaliar o envio, Então bloqueia antes do transporte.

### EVAL-FIN-008 — Isolamento, prazo e trilha sanitizada (FIN-08)
SE orçamento, prazo ou pré-condição da corrida isolada falhar, ENTÃO o lançador DEVE bloquear novos envios, registrar o resultado `Bloqueado` com motivo fixo em artefatos sanitizados e preservar o teardown exclusivamente dos recursos próprios do sandbox, sem fabricar métricas nem promover o candidato.

- Cenário: Dado tráfego fora da fronteira autorizada, inclusive no bootstrap ou backend externo do sandbox, prazo vencido na preparação, outra calibração fora da guarda, parâmetros da corrida real ainda não registrados ou recusa financeira, Quando verificar a pré-condição, Então o fluxo permite somente o tráfego local indispensável e as operações externas autorizadas enquanto elegíveis, recusa o desvio antes do transporte e não faz novos envios após o bloqueio.
- Cenário: Dado erro contendo valor-sentinela sensível, recursos próprios e alheios e um diretório de saída ainda não usado, Quando encerrar, Então manifesto e trilha são coletados no diretório novo com orçamento, origem/data/hash da tabela, operação/provedor, reserva/liquidação/retenção, valores e unidade, IDs seguros, status e motivo fixo, sem segredo, `Authorization`, corpo, prompt, conteúdo ou traceback bruto; apenas os recursos próprios são desmontados.

### EVAL-FIN-009 — Preservação do protocolo legado (FIN-09)
O lançador DEVE limitar-se à única calibração prevista da T-048 e preservar os artefatos aprovados e a semântica dos dois runners legados, mantendo os novos casos financeiros separados e sem executar E10 ou criar nova baseline.

- Cenário: Dados pacote congelado, dataset, baselines e juiz histórico Sol, Quando comparar hashes e executar a prova offline focal aplicável, Então os artefatos aprovados permanecem idênticos e os runners de ressalvas e geração mantêm sua semântica, inclusive fingerprint Sol e regras de compatibilidade; o lançador não executa E10, baseline ou promoção.

## MODIFICA

## REMOVE
