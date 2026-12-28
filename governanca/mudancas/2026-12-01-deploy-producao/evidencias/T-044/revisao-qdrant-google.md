# T-044 — revisão independente e integração do adaptador Qdrant

**Passou** por inspeção, recorte parcial DEP-LGPD-001. Autor OpenAI `ctx_faf69c04abd9`; revisor Google/Antigravity `ctx_233d46e80657` (`task_cde4aa258a46`, mensagem `msg_69b71b680744`). Sem achados bloqueantes e sem repetir a focal. SHA-256 do único arquivo revisado: `6fc8d8bc6383b16f35c0eec89c8c7d6a573589251f77862f6ef40a253a6b2a3f`.

A revisão confirmou o `must` conjuntivo de titular/versão, filtro por titular exclusivo em `erase_owner`, validação fechada sem repetir valores inválidos, idempotência, `wait=True` e aceitação apenas de `UpdateStatus.COMPLETED`. Falhas são categorizadas com mensagem estática, sem propagar o texto bruto do SDK. [Focal preservada](focal-qdrant.txt): **Passou** 6/6, exit 0, seis contêineres próprios criados/removidos e hashes de teste/suporte intactos. O wrapper original saiu 1 por tratar a diferença de `diff --no-index` como erro; os exits individuais da focal, validação e cleanup foram 0.

Sem novas alterações para as notas não bloqueantes: o adaptador não valida a configuração da coleção antecipadamente; na futura camada de fila/log não serializar `exc_info`/`__context__` nem dados brutos do SDK. Erro de transporte e resposta sem conclusão foram verificados só por inspeção (**Não executado** em corrida); fila, ack persistido, rotas e exclusão ponta a ponta não cobertos.

Integrado exclusivamente `packages/ingestion/src/training_ingestion/erasure.py`, byte a byte do candidato revisado; nenhum outro código de ingestão alterado. Não se repetiu a focal, não se executou exclusão de dados reais nem se atribuiu aprovação humana individual.

Árvore completa após a integração: `uv run --offline --no-sync validar-governanca` **Passou**, exit 0 (`16 mudança(s), 56 tarefa(s), 65 requisito(s) na spec viva`).
