# T-044/T-047 — retomada sob dispensa temporária

Ordem humana «Continue a implementação»; «Até o final de hoje, o G1, G2 e G3 estão dispensados», até o fim de 2026-12-13 UTC−03:00. Dispensa registrada nas duas tarefas, sem G3 nem G4 atribuídos. Nenhuma operação de produção ou consumo de modelos pela aplicação.

| Requisito | Recorte | Status | Referência |
| --- | --- | --- | --- |
| DEP-LGPD-001, DEP-SEN-001 | Integridade do pacote vigente (não prova funcional) | Passou | `sha256sum --strict -c` validou as 15 entradas de `backend-g3.sha256` (7), `infra-g3.sha256` (3), `contratos-g3.sha256` (2) e `../T-047/web-g3.sha256` (3); os quatro digests dos manifestos são os listados em `pacote-g3-release.md`. |
| DEP-LGPD-001 | Construção dos modelos HTTP R2-15 | Bloqueado | Orca `ctx_1740300cb370` (Anthropic/Claude Code: assinatura indisponível) e fallback autorizado `ctx_1b4d7da81498` (OpenAI/GPT-6.1 Sol: cota indisponível reportada pelo agente principal), mesma tarefa `task_bd0b61df9c64`, encerrada como `blocked`. Retomar somente quando houver executor autorizado. |
| DEP-LGPD-001 | Focal R2-15 e revisão Google | Não executado | Nenhum modelo entregue pelos despachos acima. |
| DEP-LGPD-001 | Migração aditiva 0009 | Bloqueado | `ctx_f69ef3dffd9b` (`task_d0b3d55ffd50`): executor nominal Orca/Codex sem cota, reportado pelo agente principal. Despacho encerrado como `blocked`, sem execução repetida ou troca de modelo/provedor. |
| DEP-LGPD-001 | Focal PostgreSQL da 0009 e revisão independente | Não executado | O despacho não produziu candidata; não se aplicou migração a banco compartilhado. Grants/migrate aguardam o SQL real, e fila/API/restore não receberam despacho antecipado. |
| DEP-LGPD-001 | Teto/backoff do cleanup | Bloqueado | ADR-0020 §6.5 distingue proposta (cinco tentativas/ciclo e 30/60/120/240 s) de norma; a ADR-0012 exige limite, sem valores. Recomendação encaminhada: ratificar explicitamente a proposta revisada ou escolher outra política e tratar a divergência com os casos sem alterá-los implicitamente. Não bloqueia contratos, SQL fiel à ADR ou filtros Qdrant. |
| DEP-LGPD-001, DEP-SEN-001 | T-047 funcional | Não executado | Sem rotas/contratos reais da exclusão, sem despacho frontend e sem regeneração OpenAPI/tipos. |

Conflitos: os trabalhos ativos de T-054 (revisão somente leitura em worktree próprio), T-055 (CI) e T-056 (imagens) não possuem os caminhos de contrato/migração; os despachos prévios de casos e auditoria T-044/T-047 já se encerraram. Não reservar `apps/api/{app,auth,security}.py`, OpenAPI ou runbook neste corte. A cabeça atual do Alembic é `0008`; `test_auth_migration.py:18,41` e `test_worker_migrations_t028.py:57` assumem essa cabeça. Uma revisão aditiva real `0009` entra em conflito com esses oráculos históricos; candidatos ficam isolados até o conflito ser tratado explicitamente. Não se altera, reexecuta ou reclassifica evidência histórica para integrar a migração.

O [diff proposto e não aplicado](proposta-oraculos-cabeca-0009.md) mantém cobertura específica de `0008` nos casos históricos e propõe um caso T-044 separado para a cabeça única vigente. Decisão sobre a mudança de casos e integração é separada da dispensa. Não houve review de produto ou achados novos de implementação.

Remanejamento possível, sem execução ou autorização inferida:

1. Retomar os contratos quando Anthropic/Claude ou o fallback já autorizado OpenAI/GPT-6.1 Sol voltar; revisão Google em ambos. Para a migração, retomar o papel nominal OpenAI/Codex; revisão Anthropic quando restabelecida. Se Anthropic continuar indisponível, Google é o revisor independente previsto no README de papéis para autoria OpenAI (não usar o fallback OpenAI para revisar OpenAI).
2. Se esperar os provedores não for aceitável, o humano pode autorizar um executor Google para um recorte isolado, mantendo a fronteira do papel. Designar revisor Anthropic ou OpenAI distinto e disponível antes do aceite; não usar Google como revisor desse recorte. A revisão integrada deve considerar todos os provedores que contribuírem, inclusive a frente de grants. Sem autorização desse remanejamento, manter o bloqueio.

## Verificação final

- **Passou** — as 15 entradas dos quatro manifestos conferidas novamente. Casos históricos mantidos: `test_auth_migration.py` SHA-256 `e7a4d318b495dcd37be3ff5f62f3db8e7007e433b623ae2b373c3e446b78dca2`; `test_worker_migrations_t028.py` `ed2019c26bb3feead76d49d243f88e98ca778eab67b0fe51aae609eb2f440345`.
- **Passou** — nos dois worktrees, não apareceram `training_contracts/erasure.py` nem uma migração `0009*`; exports, metadados lineage e startup do worker coincidem com o checkout principal. Nenhuma implementação integrada.
- **Passou** — `uv run --offline --no-sync validar-governanca`, exit 0: `governança OK: 16 mudança(s), 56 tarefa(s), 65 requisito(s) na spec viva`. A retomada também executou `uv run validar-governanca`, exit 0, antes da tarefa T-056 aparecer no inventário.
