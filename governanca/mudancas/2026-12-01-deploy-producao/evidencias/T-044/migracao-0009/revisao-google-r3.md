# T-044 — revisão Google R3 e vínculo da prova complementar

Autor OpenAI `ctx_21dcf2f0cb97`; revisor Google `ctx_349a21f1b9eb` (`task_dc517dd210e5`, mensagem `msg_5025d76d2fec`). Nenhuma edição, execução ou análise ofensiva pelo revisor.

| Recorte | Status | Evidência e limite |
| --- | --- | --- |
| `repository.py` + `0009_erasure.py` | Passou | Revisão somente por inspeção: rechecagem e fencing preservados, slot único/ausente sob lock de titular, ordem reserva→versão→job→chunk coerente com FKs inspecionadas, `55006` de escopo e DELETE por vínculo, downgrade/ACL/definer/diferidos preservados. Sem achados bloqueantes de código. Nota informativa: `chat.py:129,167–169` adquire `KEY SHARE` em candidatos não selecionados, sem ciclo identificado por inspeção. |
| Focal R3 original | Falhou | Achado de evidência **Alta**, `ordem-r3/proof.raw.log:40–56`, exit 1 por `ValidationError` no preparo sintético. Esta prova e seus estados históricos não são substituídos. |
| Prova complementar de commit versionado | Passou | `ctx_9bb2731a3296`, exit 0, [relatório](commit-versionado/relatorio.md). Somente commit como migrador e preservação dos quatro pedidos sem vínculo; não reexecuta as outras asserções R3. |
| Pendências | Não executado | Cobertura funcional integral de auditoria/ack/checkpoint/ready/fencing, execução com grants como `training_app`, API/fila/ack persistido, dependência web T-047 e integração da migração. Preservar os testes congelados que assumem cabeça 0008. |

Vínculo independente do orquestrador: `cmp` entre [manifesto R3](ordem-r3/candidate.sha256) e [manifesto da prova complementar](commit-versionado/candidate.sha256) exit 0; `sha256sum --strict -c` conferiu 2/2 na candidata isolada revisada (`repository.py` `0a29338c9bc4e4199bd03f943ec792dfb97fa2ad582768bb242738a936d61e46`; `0009_erasure.py` `7f520598ee4b867a762f716a339db70db9e7624e0556f4bdf6663e551e030b78`). O código e primeira focal não foram reexecutados. Nenhuma aprovação humana individual nem prova integral de DEP-LGPD-001.
