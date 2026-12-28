# Ajuste documental da ADR-0020 — gatilhos diferidos

Data: 2026-12-03. Executor: OpenAI, fallback do arquiteto autorizado na T-044; dispatch `ctx_8d07da0dcd2f`.
Escopo: corrigir o item 6 da ADR-0020 em resposta a `revisao-adr-google.md`, sem implementação, testes ou commit. A revisão anterior permanece preservada; este relatório não é revisão independente nem aceite.

## Desenho corrigido

- Antes de qualquer exclusão e com o sinal vazio, ambas as funções executam `SET CONSTRAINTS public.canonical_partition_complete, public.document_request_integrity, public.document_request_content_integrity IMMEDIATE`. Assim validam eventos antigos antes que seus pais sejam apagados.
- Mantêm os três gatilhos imediatos até o fim da transação exclusiva da exclusão. Os eventos da cascata executam dentro dos comandos internos da função `SECURITY DEFINER`, antes de limpar o sinal e retornar a `training_app`; nada da exclusão fica pendente para o commit.
- Corrigida a distinção entre a função `document_request_integrity()` e os dois gatilhos que a usam. A exceção de pedido ausente vale só para DELETE de conteúdo, com sinal não vazio e identidade do dono da tabela; o gatilho imediato do pedido já conferiu `OLD.owner_id` contra o sinal. O conteúdo é apagado pela cascata do pedido, preservando a conferência normal quando o pedido ainda existe.
- Acrescentados critérios para a futura prova real: commit pelo chamador após retorno de ambas as funções, eventos pendentes válidos e inválidos, DELETE direto de bytes, rollback e próxima transação. São critérios do desenho, não casos executados ou nova aprovação G3.
- A nota de backup foi atendida: recibos posteriores vêm de exportação/cópia mais recente, preservada antes do restore; o dump antigo não pode fornecê-los.

## Inventário estático de 0002 a 0008

| Migração | Constraints/gatilhos diferíveis | Efeito no desenho |
| --- | --- | --- |
| 0002 | Nenhum | Gatilhos ordinários; nenhuma pendência no commit. |
| 0003 | `canonical_partition_complete`, AFTER INSERT, linha 471; corpo `t011_canonical_complete`, linhas 221–229 | INSERT seguido de exclusão poderia deixar o evento conferindo spans apagados; validação antecipada com spans presentes resolve sem exceção no canônico. |
| 0004 | Nenhum | Validações/imutabilidade imediatas. |
| 0005 | Nenhum | Imutabilidade imediata. |
| 0006 | Nenhum | Nenhuma constraint diferível. |
| 0007 e SQL vendorizado Procrastinate 3.12.0 | Nenhum | Nenhuma alteração no esquema vendorizado. |
| 0008 | `document_request_integrity`, AFTER INSERT OR UPDATE, linha 108; `document_request_content_integrity`, AFTER INSERT OR UPDATE OR DELETE, linha 109 | Ambos passam a modo imediato antes da exclusão; só o segundo recebe novo evento na cascata DELETE. |

As FKs e constraints de unicidade examinadas não declaram DEFERRABLE. CHECKs e gatilhos ordinários não dependem do sinal no commit. A ADR registra a exigência de rever a lista em migrações futuras.

Fontes primárias consultadas: [PostgreSQL 17 — SET CONSTRAINTS](https://www.postgresql.org/docs/17/sql-set-constraints.html) e [Trigger Behavior](https://www.postgresql.org/docs/17/trigger-definition.html). A solução é inferência de desenho sobre essas regras e o código das migrações, ainda sujeita à revisão Google e à implementação/prova da T-044.

## Evidência

- Inspeção do inventário e atualização documental: **Passou**, limitada ao escopo estático descrito acima.
- Prova operacional das funções, commit e rollback no Postgres: **Não executado**, tarefa restrita ao desenho e ao validador; as funções ainda dependem da implementação T-044.
- Nova revisão independente Google: **Não executado**, a ser solicitada pelo coordenador.
- Validador de governança: **Passou**, `uv run validar-governanca`, saída `governança OK: 10 mudança(s), 47 tarefa(s), 65 requisito(s) na spec viva` em `validador-ajuste-adr0020.txt`.

Próximo passo: nova revisão Google da ADR-0020, em especial §6.2, §6.3, critérios de prova em §6.4 e origem dos recibos em §6.6; só depois retomar a implementação T-044 conforme decisão do coordenador.
