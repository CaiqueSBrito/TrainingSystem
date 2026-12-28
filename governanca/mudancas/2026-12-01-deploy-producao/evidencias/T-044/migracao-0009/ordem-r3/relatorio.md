# T-044 — ordem de aquisição de locks e fencing

O recorte de código foi implementado em `repository.py` e `0009_erasure.py`. A única focal desta rodada **Falhou** com exit 1 e a remoção do contêiner **Passou** com exit 0. O oráculo funcional de commit versionado continua **Não executado**. Sem integração.

## Candidata para revisão Google

- Base Git `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. [Diff exato sobre a R2](recorte.patch) conferido com `git apply --reverse --check --whitespace=error` e `git diff --check`. A 0009 já estava fora do índice na entrada. [Hashes da candidata](candidate.sha256) e [manifesto do handoff](sha256.txt).
- `begin_reconciliation` resolve o SHA da versão do titular, disputa o slot único `(owner_id, source_sha256)` e assume `FOR UPDATE` na reserva antes da versão. Revalida vínculo, titular e SHA, e calcula lease e revisão depois das travas. O savepoint abrange a criação do slot e do job. Um conflito de unicidade fora do slot segue como erro.
- `reserve` e `begin_reconciliation` reutilizam `DocumentRequestRepository.lock_owner` antes de procurar ou abrir o slot. O lock transacional de upload por titular já era usado pela 0009. Assim a criação do slot fica serializada com a passagem da 0009 pelas reservas, inclusive quando ainda não há linha. As operações sobre reservas existentes continuam com fencing por reserva e geração.
- A 0009 adquire reserva → versão → job → chunk. O SQL conserva `FOR UPDATE` na versão para excluir linhas que têm FKs imediatas. Os caminhos de criação de jobs e persistência do documento existente usam `FOR NO KEY UPDATE` na versão. A auditoria adquire `FOR KEY SHARE` na versão antes de travar o chunk, inclusive na chamada sem reserva. Aquela FK é imediata. Checkpoint adquire `KEY SHARE` antes do job e dos chunks, e mantém CAS/revisão/cursor. O ack toma reserva e versão antes do chunk, e checa a revisão sob lock. A projeção ordena o lote por ID do chunk. No fluxo normal de chat, reservas e chunks são travados antes da persistência e as FKs de candidato e citação apontam ao chunk e aos pais do chat.
- As funções de exclusão mantêm as assinaturas, os predicados R2 e os DELETEs filho→pai da ADR-0020 §6.1–6.3. A recusa por processamento usa o titular e o SHA real da versão também para pedidos sem versão. O DELETE de pedidos versionados segue o vínculo com a versão. A lista dos três gatilhos diferidos tem a posição anterior ao primeiro DELETE.
- Alterações anteriores do worktree foram preservadas. [Conferência de integridade dos arquivos](preservacao.txt), com os artefatos históricos R2 em `r2.sha256`. Os arquivos desta rodada estão fora do worktree, em `/tmp/t044-ordem-fencing.33gGhu`.

## DEP-LGPD-001

| Status | Requisito e prova | Limite |
| --- | --- | --- |
| Passou | Catálogo 0009 em PG 17.11, com assinaturas e retorno UUID, dono `training_migrator`, `SECURITY DEFINER`, `search_path`, sem EXECUTE de PUBLIC, ordem reserva → versão → job → chunk, DELETE filho→pai, seleção de pedidos pelo SHA e FKs imediatas relevantes | Inspeção do catálogo e do ponto de chamada do chat. Grants e execução como `training_app` ficam para o recorte próprio |
| Passou | SQL efetivamente emitido em `begin_reconciliation` com slot novo ou reserva ativa, `create_reconciliation_job` idempotente e `commit_parsed` com versão existente. Conferidos geração/revisão iniciais, caminho busy, identidade histórica, rollback da tentativa de sobrescrever e persistência idempotente dos chunks | Chamadas em sequência, sem disputa. Criação de versão nova via `commit_parsed` não exercitada |
| Falhou | A entrada sintética `IngestionAuditEvent` omitiu `supersedes_decision_id`, exigido na validação do contrato. A execução parou no preparo da auditoria com `ValidationError` | Script e saída congelados após a execução. Sem repetição |
| Não executado | Auditoria com/sem reserva, CAS de auditoria, ack, checkpoint/projeção, ready, barreira do chat, reabertura em nova geração, recusa de geração/revisão obsoletas, lease expirada, titular/versão ausentes e slot divergente | Pontos conferidos no código e no catálogo quando aplicável. Pendentes as asserções funcionais |
| Não executado | Commit versionado com pedidos ativos de outro hash/titular e sobrevivência de pedidos do mesmo hash sem vínculo | A assinatura de `DocumentRequestRepository.finish` foi verificada antes da rodada. O oráculo chama o método com `MotivoPedido.ERRO_INTERNO`, mas a parada anterior impediu alcançar a chamada. Os resultados históricos da R2 mantêm seus estados |
| Passou | Cleanup removeu o contêiner próprio, com `Mounts=[]`, tmpfs e publicação em loopback | Inspeção após a remoção retornou `No such container` |
| Falhou | Validador executado com o Python já instalado, código local e sem sync. Exit 1 antes e depois, com a mesma referência ausente a `evidencias/T-044/focal-qdrant.txt` | A referência antecede este recorte e fica fora dos dois arquivos autorizados |

[Script de ambiente](run.sh), [oráculos](proof.py), [saída bruta](proof.raw.log), [exit](exit.txt), [cleanup](exit-cleanup.txt), [validador inicial](validator-before.log) e [validador final](validator-after.log).

## Pendências para o coordenador e a revisão independente

- A prova desta rodada foi consumida. O roteiro funcional pós-falha exige nova autorização e dados sintéticos de auditoria que passem pelo contrato. O resultado desta rodada permanece exit 1.
- O caminho sem reserva fica coberto pelo lock de upload dos caminhos de criação acima. A 0009 ainda depende da aplicação para confirmar conta/pedido, compartilhar a coordenação de upload, impedir trabalho antigo fora desses caminhos, tratar continuidades de chat e enfileirar a obrigação na mesma transação, conforme §6.5. Escritas diretas que pulam os repositórios não foram auditadas como caminhos válidos. Nenhuma disputa, reprodução de deadlock ou prova de garantia global foi executada.
- Grants/migrate, execução como `training_app`, fila/API, Qdrant, migrações compartilhadas e os casos históricos que fixam a cabeça `0008` ficam em recortes próprios. Revisão Google pendente sobre o diff e a evidência parcial.
