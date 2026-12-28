# T-044 — revisão independente Google da fila/worker

**Passou**, recorte isolado, sem bloqueante para API ou restore. Autor OpenAI `ctx_05fa556450c5`; revisor Google `ctx_291fbb2295d1` (`task_677b3fbdb7b4`, mensagem `msg_4d434e2596a3`). Sete arquivos exclusivos, snapshot 22/22 e quatro casos/suportes conferidos. [Focal preservada](relatorio.md): 63/63, exit 0, cleanup confirmado. Revisão só por inspeção, sem repetir a focal ou executar validador.

| Severidade | Arquivo no candidato | Ressalva não bloqueante |
| --- | --- | --- |
| Média | `packages/lineage/src/training_lineage/queue_logging.py:104–126` | Singleton e mutação global dos namespaces da infraestrutura: filtro instalado pelo SDK pode afetar o mesmo handler; erros de outras operações podem ser reduzidos a categoria de fila sem encaminhamento OTel. Distinguir handlers/integração e provar acabamento no recorte API/OTel sem reexpor conteúdo. |
| Baixa | `apps/worker/src/training_worker/reconciliation.py:14–28` | Manutenção periódica da exclusão roda depois da reconciliação de ingestão; uma falha anterior pode adiar a manutenção. |
| Baixa | `apps/worker/src/training_worker/cli.py:35–44` | Ressalva no comando de retomada administrativa, cuja chamada real pelo entrypoint não integra a focal. Não presumir prova operacional da CLI pelo teste do pacote. |

O parecer verificou as assinaturas de enqueue/retomada, bootstrap de logging, injeção de `erasure_index` e rotinas de recuperação/purga. Rotas/API, restore, OTel, serviço contínuo/CLI e requisito integral continuam sem prova nesta focal. Revisão `seguranca-llm` obrigatória da entrega permanece pendente. Nenhuma integração ou aprovação humana individual.
