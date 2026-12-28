# T-045 | Prontidão dos limites de saída

Despacho Orca `ctx_992c54ac82a0`. Worktree `T-043-T-045-focais-release`, HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`.

| Aspecto | Status | Evidência e limite |
| --- | --- | --- |
| DEP-LLM-001, complemento offline no snapshot atual | Passou | 8 casos R4 já aprovados, uma invocação, saída 0. Configuração padrão e teto menor, limite E8 no Runner ADK com transporte substituído pela fixture de teste, tipos de histórico e saída de geração, e orçamento de prazo em memória. [Saída integral](pytest-focal.txt) |
| R4, implementação e fixture de citação cruzada | Falhou | A prova inicial registrou 173 acertos e 2 falhas. O caso isolado de metadados passou posteriormente. A fixture congelada de citação cruzada continua incompatível com a seleção dos seis primeiros itens elegíveis, que ficam na mesma alocação na preparação atual. Nenhuma repetição nesta rodada. [Relatório R4](../implementacao-r4/relatorio.md) |
| R5, pré-validação de admissão e prazo | Não executado | Os hashes dos candidatos conferem. O G3 ainda precisa decidir, entre outros oráculos, a reserva conservadora de capacidade antes de E8 mesmo quando um turno sem reparo caberia no orçamento. A focal confirmou a configuração e o cálculo local de prazo já autorizados em R4. [Proposta R5](../casos-r5-g3.md) |
| R6, isolamento da evidência no E10 e rejeição de referência inválida por item | Passou | Resultado histórico de 181 casos offline, 34 cenários R6 incluídos, seguido de revisão independente Google aprovada. O hash de `chat.py` e os dos casos R6 conferem. `agents.py`, `settings.py` e `retry.py` divergem do pós-R6. A prova histórica continua vinculada àquele snapshot e a focal atual cobre apenas os pontos R4 acima. A execução corretiva autorizada e a revisão independente da R6 foram técnicas. O registro disponível não contém G3 humano dos novos casos R6. [Relatório R6](../correcao-seguranca-r6/relatorio.md) |
| PostgreSQL/Qdrant, integração E8/E9/E10 no conjunto atual | Não executado | A fixture de integração usa o servidor PostgreSQL configurado e inicia Qdrant em container. A focal adotou a seleção sem serviços, sem abrir conexão ou provisionar banco/coleção. |
| OpenAPI e tipos TypeScript | Passou | Conferência dos dois hashes contra a guarda OpenAPI histórica. O build da árvore compartilhada registrado naquela prova falhou no TypeScript por imports de componentes da T-047. Nesta rodada houve somente comparação de hashes. A prova de build/digests pertence à T-046. [Guarda e build históricos](../web-openapi-sync-r4.txt) |
| Aceitação remota dos parâmetros e diff RAGAS | Bloqueado | Execução remota e avaliação paga fora da autorização desta rodada. Os limites humanos registrados são 20 itens públicos, até seis por lote E8, 13 chamadas em consulta, 26 em cobertura e um reparo de até seis itens. Os 1.024 tokens de thinking entram na conta local do teto E8. A compatibilidade remota, o comportamento de thinking e o diff contra a baseline aprovada exigem evidência própria. |

## Seleção e isolamento

A [comparação SHA-256](comparacao-sha256.tsv) mostra três diferenças de produto posteriores ao pós-R6. Por inspeção, são alterações no transporte e configuração de fallback e no mecanismo de registro de tentativas. `chat.py` difere da R4 pela correção já registrada em R6. Os testes nos manifestos R4, R5 e R6 conferem. Os hashes dos casos R1/R2/R3 anteriores à autorização R4 são históricos. Seus arquivos atuais conferem com `implementacao-r4/casos-atualizados.sha256`, e o hash R1 confere também com o frontmatter atual. `preservados-seguranca-r6.sha256` compara parte do produto com o estado anterior à correção e todos os testes listados conferem. Os contratos estão identificados no [snapshot da focal](snapshot-focal.sha256).

A seleção contém cinco funções do arquivo congelado R4, quatro instâncias da função E8 e oito casos ao todo. O preflight por inspeção confirmou que as fixtures escolhidas fornecem configuração e contexto sintéticos e substituem somente o transporte Gemini no teste do Runner. A fixture de servidor HTTP e as fixtures de integração ficam fora da seleção. Os imports auxiliares apenas definem essas fixtures. A execução aplicou o [comando registrado](comando-focal.sh) com a `.venv` existente em montagem somente leitura, fontes do worktree pelo `PYTHONPATH`, ambiente limpo, diretório temporário e namespace de rede separado. O runner bloqueou aberturas de `.env`, conexões, resolução de nomes e criação de subprocessos. Foram verificadas as origens dos 41 módulos próprios carregados. Os hashes do snapshot conferiram antes e após a focal. R5, a fixture incompatível R4 e os casos defensivos R6 ficaram fora da seleção. As provas de telemetria de T-040/T-021 permanecem nas próprias frentes.

## Próximas decisões humanas

**Para preparar a correção da fixture congelada R4**, proposta de frase literal.

> “Autorizo alterar somente a preparação do caso R4 de citação cruzada no reparo para distribuir os reprovados entre alocações, preservando as asserções originais. Apresentem o novo hash para G3 antes de executar.”

**Para deliberar sobre R5**, proposta de frase literal.

> “Aprovo os casos identificados em `casos-r5-g3.sha256` e a recusa conservadora antes de E8 quando o orçamento efetivo ou o prazo não comportar os lotes, o julgamento e a reserva de reparo, mesmo que o primeiro julgamento pudesse aprovar tudo.”

Eventual incorporação formal dos casos defensivos R6 como regressão congelada requer G3 explícito para `casos-seguranca-r6-g3.sha256`. G4, a prova remota e o diff RAGAS seguem pendentes. Os artefatos desta rodada são suplementares às evidências já registradas em T-045.
