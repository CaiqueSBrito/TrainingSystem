# T-043 | Prontidão da auditoria e das sessões

Despacho Orca `ctx_992c54ac82a0`. Worktree `T-043-T-045-focais-release`, HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`.

| Aspecto | Status | Evidência e limite |
| --- | --- | --- |
| Descoberta R4 e casos congelados | Passou | Preservada a focal histórica de 38 casos e a reavaliação Google R4 registrada na tarefa. Os dois módulos aprovados da T-043 e o `tests/conftest.py` congelado da T-024 conferem com `frozen-discovery-after.json`. A focal antiga de descoberta com falhas permanece histórica. [R4](../relatorio-discovery-r4.md) |
| F5, correlação do pseudônimo entre login e ação autenticada | Passou | Preservada a prova offline de 8 casos, com revisão independente Google registrada na tarefa. `auth.py`, `limits.py`, `security.py` e os casos registrados conferem com o pós-F5. Os 12 itens do manifesto F5 conferem, inclusive o consumidor técnico que exerceu a normalização do PostgreSQL. [F5](../f5-correcao/relatorio.md) |
| DEP-SEN-001, senhas comuns e encerramento de outras sessões | Passou | Preservadas as provas anteriores no escopo coberto. A lista local tem o SHA-256 publicado no arquivo de procedência R3 e os hashes dos casos aprovados conferem. O artefato web que inclui `/auth/logout-all` coincide com o OpenAPI cuja guarda passou. [R3](../relatorio.md) · [OpenAPI](../../T-045/web-openapi-sync-r4.txt) |
| F2, ação do evento e cadastro | Não executado | O manifesto candidato confere. A revisão pré-G3 aprovou a preparação por inspeção e a autorização de F5 cobriu a normalização no esquema de seis campos. A adição de `action` e as alterações nos seis casos do esquema fechado aguardam G3 específico. [Casos candidatos](../casos-contexto-g3.md) |
| Documentação de saúde no worktree | Falhou | A tarefa registra alinhamento posterior do runbook, mas o arquivo presente neste worktree ainda usa `/openapi.json` no passo de subida da web. A ADR-0019 também descreve o healthcheck antigo. O README da API descreve o 404 do OpenAPI com docs desativadas e o `/healthz` dedicado. Encaminhar o runbook ao dono operacional e a ADR ao arquiteto. [Runbook](../../../../../../docs/operacao/deploy.md#L112) · [ADR-0019](../../../../../../docs/adr/0019-topologia-producao.md#L108) · [README da API](../../../../../../apps/api/README.md#L61) |
| F3, retenção sob volume | Não executado | O risco de perda do histórico local segue aberto. O registro da tarefa descreve o limite operacional da rotação e o achado original continua válido para a decisão de retenção. [Revisão de segurança](../revisao-seguranca-llm.md#f3--baixa--flood-anônimo-empurra-os-eventos-antigos-para-fora-da-rotação) |
| Nova focal de API com PostgreSQL | Não executado | A F5 já cobre o aspecto cujo código confere. Esta rodada deixou fora os testes que criam banco através da fixture padrão. Cada banco tem nome próprio, mas a fixture usa o servidor obtido da configuração de linhagem. Nenhum PostgreSQL ou Qdrant exclusivo foi usado. A única execução da rodada foi a focal sem serviços da T-045. [Focal T-045](../../T-045/prontidao-release/relatorio.md) |

A [comparação SHA-256](comparacao-sha256.tsv) registra os caminhos cobertos e suas referências. Os hashes do OpenAPI e dos tipos web conferem com a prova histórica. O limite de retenção F3 pertence à operação de logs de segurança. As provas de observabilidade do chat e de imagem/digests seguem nas frentes T-040/T-021 e T-046.

**Próxima decisão humana proposta para F2**, a registrar com os hashes antes de qualquer edição de casos congelados.

> “Aprovo os casos do manifesto `casos-contexto-g3.sha256` para F2 e autorizo atualizar apenas as seis asserções do esquema fechado para incluir `action`. Registrem os hashes atualizados antes da execução.”

**Decisão operacional separada para F3**, ainda pendente.

> “Definam a janela de retenção dos eventos de auditoria sob volume e apresentem uma prova para essa janela, preservando os eventos exigidos por DEP-AUD-001.”

O consumidor técnico de F5 também espera seis campos. Qualquer ajuste nele para acomodar F2 deve ser identificado na revisão dos casos, preservando a verificação do pseudônimo. G4 permanece pendente. Esta rodada produziu apenas os artefatos de prontidão solicitados.
