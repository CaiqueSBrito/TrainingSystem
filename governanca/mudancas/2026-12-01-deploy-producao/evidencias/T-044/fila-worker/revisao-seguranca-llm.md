# T-044 — etapa 7, revisão `seguranca-llm` de fila, worker e adaptador

**Falhou (reprovado)** no recorte fila/worker. Parecer independente somente leitura `ExecutarPrivacidadeRelease.DefensivaFilaExtincao` (`security-reviewer`); worktree `T-044-fila-erasure`, [candidato selado](snapshot.sha256), [focal histórica 63/63](relatorio.md) e [focal histórica Qdrant 6/6](../focal-qdrant.txt) ambas **Passou** nos respectivos recortes. Nenhuma prova, hash ou validador repetido pelo revisor. O [parecer anterior Google](revisao-google.md) continua válido no próprio escopo, com três ressalvas não bloqueantes; não substitui esta etapa. Não integra fila/worker.

## Achados novos por inspeção

| Severidade | Referência no candidato | Observação e correção defensiva |
| --- | --- | --- |
| Média | `apps/worker/src/training_worker/erasure.py:94–130`; Procrastinate 3.12.0 `worker.py:167–191` e `sql/schema.sql:290–318,390–435` | Recuperação por heartbeat reutiliza o job sem invalidar a escrita do claim anterior. A transação de recuperação serializa o lock, mas não vincula ack/retry à geração que completou o trabalho. Risco de transição fora da tentativa ativa e de esgotamento de tentativas/retomada administrativa incoerentes. Recomenda-se transição atômica condicionada ao estado e geração do claim ativo; oráculos defensivos de contrato, sem reproduzir ataque. |
| Média | `apps/worker/src/training_worker/erasure.py:42–51`; `packages/ingestion/src/training_ingestion/erasure.py:30–41`; `infra/compose.prod.yaml:237,250–251,591–593` | A topologia atual usa HTTP interno para autenticar o cliente, não o servidor Qdrant; a resposta `COMPLETED` não está autenticada no canal que suporta a confirmação de limpeza. Risco de exposição de credencial/identificadores e de purgar obrigação sem prova suficiente. Recomenda-se canal TLS com autenticação do servidor e recusa da configuração de produção sem canal confiável; requer decisão operacional separada sobre topologia/segredos, sem mudança local desses itens. Não é falha do filtro do adaptador. |

## Controles revisados e limites

- **Passou** por inspeção: contrato fechado do envelope e UUIDs, locks, defer na mesma conexão física sem autocommit, retomada do estado exato com recibo/envelope preservado na mesma transação. Não valida seleção da rota.
- **Passou** por inspeção: filtro Qdrant por titular ou titular e versão, `wait=True` e exigência de `COMPLETED`; skip de `none`; purga somente do estado `succeeded` na fila/tarefa exatas. Não resolve autenticação do servidor nem fencing da tentativa.
- **Passou** por inspeção: sanitização nos sinks locais cobertos, sem caminho ativo de propagação de payload cru no wiring revisado; handlers posteriores e OTel fora do parecer. Reiterados os três achados Google: mutação global/filtro compartilhado, dependência da reconciliação de ingestão e ausência de prova do entrypoint CLI administrativo real.
- **Não executado**: prova operacional sobre falha/partição com processo anterior vivo, falha do próprio ack, serviço contínuo, configuração Qdrant de produção, CLI real, OTel, API/202/frontend e restore R2-14. Não há declaração de conformidade integral de `DEP-LGPD-001`.
