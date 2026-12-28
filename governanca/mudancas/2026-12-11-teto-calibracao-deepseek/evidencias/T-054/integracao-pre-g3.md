# Integração T-054 — gate G3 pendente

2026-12-12. Preparação Google/Orca `ctx_a7f9d505ffd0` integrada seletivamente: novos casos/suporte e pacote documental. Nenhum produto ou caso congelado alterado. G1/G2 registrados na tarefa pela ordem literal humana; T-053 permanece concluída.

## Evidências atuais

- CLI-01–08: **Não executado** (45 casos preparados; coleta do executor **Passou**, `45 tests collected in 0.13s`, após primeira coleta **Falhou** por pytest ausente na worktree, preservada no relatório).
- EVAL-FIN-001–009: **Não executado** quanto à nova prova CLI; matriz de seletores em `casos-g3.md`. Coleta não demonstra comportamento.
- Prova vermelha pré-correção: **Não executado**, recusa conhecida não repetida.
- Manifesto dos candidatos: conferir saída em `manifesto-integrado.txt`.
- Lançador/T-053: hashes permanecem os de entrada registrados em `protocolo-pre-correcao.md`.
- Revisão independente: **Não executado**. O relato do construtor não é revisão.

## Lacuna bloqueante da proposta numérica e de CLI-05

O worker constatou que `EmbedContentConfig` não define `task_type`. O observador registra literalmente `wire_task_type=None`; a separação pelo prefixo do texto no payload é diagnóstico de conteúdo, não prova de identidade efetiva de tarefa documento/consulta no provedor. Portanto a divisão **22 documento / 6 consulta está Bloqueado** para consolidação; não inferir por ordem, rótulo da guarda ou prefixo. O total histórico 28 embeddings não resolve esta lacuna. Não ajustar números nem alterar aplicação/casos congelados para fazê-la desaparecer.

O pacote é candidato ao G3 com esta ressalva explícita, não pacote operacional aprovado nem declaração de que a separação foi provada. Recomendação ao principal: apresentar a lacuna junto aos arquivos/hashes; antes de aprovação do oráculo CLI-05, obter decisão humana sobre critério efetivo observável, mantendo a proposta numérica bloqueada. Não ampliar escopo para configurar task_type em produto sem nova autorização.

## Decisões e conflitos

A posição do construtor de usar o prefixo do payload como separação suficiente fica vencida para consolidação numérica: prevalece a exigência do principal de observar task_type efetivo. Preservados os candidatos originais e seus hashes para decisão humana; nenhuma revisão ou gate foi fabricado.

Implementação CLI aguarda G3 humano. Prova offline única/revisão OpenAI/G4 são posteriores; gasto e pacote operacional permanecem separados e não autorizados nesta unidade.
