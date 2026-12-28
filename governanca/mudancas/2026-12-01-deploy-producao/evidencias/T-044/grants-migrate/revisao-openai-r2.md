# T-044 — revisão independente OpenAI dos grants/migrate R2

**Falhou** por inspeção. Revisor `ctx_1d5f48b52eca` (`task_9816c306a83d`, mensagem `msg_5f8f755cecbb`), autoria Google `ctx_d901bb7c9b54`. Hashes R2 conferidos (`f599655d…` grants e `36c17f8c…` verificador), sem edições nem execução por quem revisou.

| Referência no candidato R2 | Bloqueio sob ADR-0020 §§1 e 4 |
| --- | --- |
| `infra/migrate/migrar.py:1013–1027,330–379` | O caminho de entrada chama Alembic antes de validar identidade e atributos do migrador. Mover a recusa do papel inadequado para antes de qualquer operação de migração ou grants. |
| `infra/migrate/migrar.py:563–585` | A guarda considera `CREATE` efetivo somente em `public`; precisa recusar `CREATE` da execução em outros esquemas do banco também. |
| `infra/migrate/migrar.py:439–497` | Ownership da execução é verificado só para classes selecionadas. Objetos de outras classes, por exemplo large objects, ficam fora. A negativa de ownership do banco atual deve cobrir o catálogo de dependências de proprietário pertinente. |

A revisão considerou fechadas a atomicidade grants/default ACL/verificação, savepoint, atributos e membership da execução, verificação de ACL/colunas/MAINTAIN/grant options, inventário em `public`, e qualificação/assinaturas das rotinas. Sem forçar limite de conexões, memberships adicionais do migrador, política de backup ou endurecimento geral do `search_path` fora da ADR.

As provas A **Passou** 3/3 exit 0 e B1 **Passou** por asserções antes da falha (sem exit 0 próprio; processo histórico B exit 1) estão preservadas. B2/C [provisionadas](retificacao-r2/b2c-provisionado/relatorio_b2_c_r2_provisionado.md) **Passou**, exit 0 cada no mesmo candidato. Nenhuma muda o estado das execuções anteriores, cobre commit de documento versionado como LOGIN, fila/API, requisito integral, integração ou autorização operacional. Migração R3 e repository permanecem dependências seladas de autoria OpenAI, não cobertas por auto-revisão neste parecer.
