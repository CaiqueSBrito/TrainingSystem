# T-044 — revisão OpenAI dos grants/migrate R1

**Falhou** por inspeção. Revisor OpenAI `ctx_9664d4479f4d` (`task_7d3b74102b3b`, mensagem `msg_f146bbc7bcc8`), autoria Google `ctx_5628723d501e`. Conformes a assinatura de três parâmetros, o uso de `Identifier`, a matriz nominal e as duas assinaturas exatas de exclusão. O parecer não revisou novamente a autoria OpenAI da migração R3.

| Referência no candidato R1 | Condição de correção defensiva |
| --- | --- |
| `infra/migrate/migrar.py:166–181` | Aplicar grants, default ACL e verificação em uma transação; preservar a transação externa via savepoint depois de rejeição. |
| `infra/migrate/migrar.py:183–245,366–394` | Conferir identidade autenticada, atributos, ownership, memberships e os privilégios de banco e `session_replication_role` definidos pela ADR. |
| `infra/migrate/migrar.py:20–28,275–309` | Conferir ACL por coluna, `MAINTAIN` do PG17 e opções de concessão. |
| `infra/migrate/migrar.py:247–267`, `infra/postgres/grants.sql:77–78` | Inventariar relações e sequências esperadas, verificar dono/ACL e limitar a concessão às sequências da matriz. |
| `infra/migrate/migrar.py:178,337–349`, `infra/postgres/grants.sql:15–71,80–92` | Qualificar esquema de objetos e Alembic e conferir identidade/assinatura completa de rotinas, não só nome. |

Permanecem **Passou** a focal BD-11/BD-12/R2-13, 3/3 exit 0, e a [contraprova](commit-training-app/relatorio.md) como LOGIN restrito, exit 0. A primeira sonda LOGIN continua **Falhou** por preparo de `csrf_token`. O script da contraprova foi preservado depois de semear a evidência que o revisor recebeu; não se atribui verificação desse script ao parecer. Commit de documento versionado como papel restrito, fila, API, requisito integral e release continuam fora desta prova. Não integrar R1 nem usar o 3/3 como substituto da revisão.
