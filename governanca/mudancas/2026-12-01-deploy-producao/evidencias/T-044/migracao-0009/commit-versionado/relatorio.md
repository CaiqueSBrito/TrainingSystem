# T-044 — commit da exclusão versionada na candidata R3

**Passou.** Uma chamada de `public.erase_document` retornou um recibo e o commit concluiu com exit bruto 0. Uma nova conexão confirmou a exclusão da versão, dos dois pedidos que apontavam para ela e dos registros de linhagem preparados. Exatamente quatro pedidos sem vínculo sobreviveram, com todos os seus campos preservados.

| Pedido preservado | Estado observado |
| --- | --- |
| Mesmo titular e hash, sem versão | `pendente`, com conteúdo preservado |
| Mesmo titular e hash, sem versão | `falhou` com motivo `erro_interno`, sem conteúdo |
| Mesmo titular, outro hash | `processando`, com conteúdo preservado |
| Outro titular, mesmo hash | `processando`, com conteúdo preservado |

O UUID retornado corresponde ao único recibo persistido, com escopo `document`, HMACs derivados pela fixture para o titular e o pedido alvo, e horário posterior à preparação dos pedidos vinculados. As contagens por tabela coincidem com as linhas observadas antes e depois do commit, inclusive zero conteúdos removidos, pois os pedidos vinculados já estavam terminais. A migração também removeu um chunk, um texto canônico, três spans canônicos, um registro de proveniência, uma entrada de embedding, três eventos de auditoria e uma decisão efetiva.

## Preparação e escopo

A prova reutilizou `erasure_support_t044.py` para usuários, pedidos, enfileiramento de preparação, HMAC e chamada SQL. Os builders de `test_ressalvas_persistencia.py` criaram dados sintéticos persistidos pelo `LineageRepository` real. A primeira e única decisão tinha `supersedes_decision_id` explicitamente `NULL`, confirmado na linha gravada antes da exclusão. O encerramento do pedido sem vínculo passou `EstadoPedido.FALHOU` e `MotivoPedido.ERRO_INTERNO` ao repositório real.

O banco descartável PostgreSQL 17.11 usou a imagem local `postgres:17.11-alpine` com `--pull=never`, tmpfs, `Mounts=[]` e porta em loopback. A cadeia Alembic foi aplicada até `0009` e o commit foi exercitado como `training_migrator` sem superusuário. A remoção do contêiner teve exit 0 e a inspeção posterior confirmou sua ausência. O Python leu as dependências instaladas no ambiente principal com escrita de bytecode desativada e fontes do worktree.

A prova cobre exclusivamente o commit versionado no recorte SQL de DEP-LGPD-001, como migrador. Grants e execução como `training_app`, integração e o requisito integral seguem pendentes de evidência própria. Nenhuma sonda de ordem, slot, busy ou disputa foi repetida. O aceite permanece no fluxo de governança e a revisão de código Google segue independente.

## Integridade e reprodução

Os hashes da candidata coincidem com o manifesto R3 antes e depois. Os hashes do suporte e dos artefatos históricos de R2 e R3 conferem, e o estado Git observado ao final coincide com o inicial. Todos os artefatos novos estão neste diretório temporário.

Na sessão inicial, `uv run --no-sync validar-governanca` saiu 2 porque faltava o entrypoint no worktree e criou uma `.venv` vazia, removida em seguida. O validador do worktree rodou com as dependências já instaladas e saiu 0, com 10 mudanças, 47 tarefas e 65 requisitos.

- [Comandos](commands.txt), [ambiente](run.sh), [oráculo](proof.py) e [inspeção sem banco](inspect.log)
- [Saída bruta](proof.raw.log), [exit bruto](exit.txt) e [registro de limpeza](exit-cleanup.txt)
- [Hashes da candidata](candidate.sha256), [conferência posterior](candidate-after.log), [conferência do suporte](suporte-check.log), [conferência do histórico](historico-check.log) e [manifesto da evidência](sha256.txt)
- [Validador](validator.log) e [exit do validador](validator.exit)
