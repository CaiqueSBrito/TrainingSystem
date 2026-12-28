# T-044 — propostas para os quatro bloqueantes, R2

Estado: **Não executado** (somente desenho). Fonte: despacho `ctx_7c43d1ce8058`, que pede tratar os quatro bloqueantes de `ctx_7add3079050b`. O parecer completo desse dispatch não está entre os arquivos locais consultados; este documento trata explicitamente os quatro temas descritos no despacho, sem atribuir aprovação ao revisor. Não altera ADR aceita, produto, testes ou documentos anteriores. Autorizações humanas: “Sim, utilize a fila existente e continue em loop”; G3 continua pendente.

## 1. Texto proposto para ADR-0020 §6.1

Substituir o parágrafo que exige somente commit após retorno da função por:

> Cada exclusão usa transação dedicada na mesma conexão física. Cancelamento e remoção dos jobs de ingestão elegíveis ocorrem antes da função de exclusão, sob os locks do escopo. A função valida os eventos diferidos antes da cascata, limpa o sinal antes de retornar e mantém as três constraints em modo imediato até o término da transação. Após retornar receipt_id, admite-se exclusivamente o enqueue de uma obrigação de limpeza Procrastinate na mesma conexão e transação, seguido de commit; nenhum outro DML de domínio é admitido. A obrigação recebe o receipt_id retornado, não tem FK para o usuário ou pedido apagados e não é apagada pela cascata. Falha no enqueue ou rollback desfaz conjuntamente cascata, recibo, cancelamentos e obrigação. Worker não vê a obrigação antes do commit. Não se usa segunda conexão, callback pós-commit ou tarefa em memória para garantir durabilidade.

Sem mudança nas assinaturas `erase_document(text, uuid, text, text)` e `erase_owner(text, text)`, no esquema imutável do recibo, na validação dos HMACs, no search_path nem na lista de SECURITY DEFINER autorizadas. As operações de fila já concedidas bastam; não conceder DELETE geral no histórico nem leitura geral do recibo.

## 2. Texto proposto para ADR-0020 §6.5

> As duas rotas exigem sessão, CSRF e senha atual no corpo; não aceitam owner_id do cliente. `P0002` vira 404 uniforme, `55006` vira 409. Depois do commit que confirma exclusão PostgreSQL, recibo e obrigação de limpeza, a API retorna 202 com `{receipt_id: UUID, status: "cleanup_pending"}` e `Cache-Control: no-store`. O 202 significa aceitação durável, não conclusão Qdrant. Em exclusão de conta limpa o cookie; nenhuma sessão do titular é necessária para executar ou retomar a obrigação. Falha antes de commit não gera aceitação; resultado de commit desconhecido não é declarado rollback garantido.
>
> Documento com versão: a primeira varredura Qdrant usa `owner_id AND document_version_id`, com `wait=true`, antes da função; o worker repete o mesmo filtro depois do commit, de forma idempotente. Conta: filtro por owner_id, nunca por e-mail. Após apagar uma conta, cadastro posterior, mesmo com o mesmo e-mail, recebe UUID novo. Upload posterior ao apagamento de versão/reserva do mesmo conteúdo recebe novo UUID de versão, de modo que um retry antigo não afete o novo conteúdo. A geração de IDs continua interna e não permite reutilizar IDs fornecidos pelo cliente. Locks/fencing contra trabalho antigo continuam obrigatórios: UUID novo não impede que um worker antigo tente ressuscitar uma versão apagada.
>
> Documento sem `document_version_id`: apagar somente pedido e bytes, conforme §6.1; nunca executar filtro Qdrant por owner inteiro. O mesmo HTTP 202 é usado, com obrigação `cleanup_kind="none"`, que não contém owner/versão e não chama Qdrant; o worker apenas confirma a etapa sem efeito externo. Não há consulta posterior ao pedido apagado nem tentativa de inferir versão por hash/nome. Pedido em processamento é recusado antes de escolher esse caminho. Nenhuma ausência inesperada de versão em payload `cleanup_kind="version"` pode cair no caminho none: é erro de validação fechado.
>
> A tarefa `training.erasure.cleanup`, em fila lógica `erasure` no Postgres existente, é executada pelo serviço worker existente. Envelope operacional fechado: `schema_version=1`, `receipt_id`, `cleanup_kind` em `owner|version|none`; owner exige `owner_id`, version exige `owner_id` e `document_version_id`, none não admite esses campos. Sem senha, sessão, e-mail, hash de conteúdo, texto, arquivo ou lista de chunks. Lock e queueing_lock usam somente `erasure:<receipt_id>`. O recibo permanente não armazena IDs operacionais brutos.
>
> Tarefa só retorna após confirmação Qdrant com wait=true, ou após validar none. A fila persiste succeeded; a purga específica remove somente cleanup succeeded e seus eventos na passagem periódica/partida seguinte. Não apagar o próprio job antes do ack, não aplicar delete_jobs=always e não purgar failed/doing/todo. Falha antes do ack permite repetição idempotente. Cinco tentativas por ciclo e backoff 30/60/120/240 segundos são propostas a aprovar com os casos. Failed permanece para alerta e retomada administrativa; doing órfão tem recuperação de heartbeat na partida e periodicamente, incluindo explicitamente esta tarefa.
>
> Eventos de aceitação, tentativa, falha, confirmação Qdrant e ack persistido têm significados separados. Só o ack observado no banco comprova finalização da obrigação. Recibo comprova exclusão PostgreSQL; ausência de job após purga não comprova sozinha conclusão. Logs usam esquema fechado, sem args brutos e sem traceback. 202 da API nunca gera evento de exclusão integral concluída. Não se cria endpoint público de consulta autorizado só pelo receipt_id.

### FIL-16: fundamento do isolamento por UUID novo

Evidência estática existente, não prova operacional:

- `packages/lineage/src/training_lineage/repository.py:335–348`: `reserve()` consulta versão por owner/hash; se não encontra versão anterior, escolhe `str(uuid4())` para document_version_id. Uma reserva existente pode vencer o INSERT ON CONFLICT: por isso a cascata deve remover **também ingestion_reservation** do escopo, não somente document_version. Sem remoção da reserva não vale a conclusão de UUID novo.
- `packages/lineage/src/training_lineage/migrations/versions/0001_ingestion.py`: unicidade por owner/hash vale apenas para linhas existentes; não deriva versão do hash nem reserva para sempre o ID apagado.
- `apps/api/src/training_api/database.py:22–24`: `User.__init__` gera uuid4 para id quando ausente; cadastro público usa esquema seguro, não deve aceitar ID do cliente. Repetição de e-mail após exclusão não reutiliza UUID anterior.
- `packages/ingestion/src/training_ingestion/indexing.py:181–182,204–205`: filtros existentes associam owner e versão; o novo cleanup deve manter essa conjunção, nunca filtrar só por conteúdo/sha256. Pontos novos de V2 permanecem enquanto retry antigo mira V1, com V2 diferente de V1; conta nova O2 também difere de O1.

Consequência proposta: não bloquear reenvio novo enquanto cleanup antigo está pendente, desde que a transação tenha removido versão/reserva antigas e os fluxos públicos usem UUIDs novos. FIL-16-R2 testa esses fatos, inclusive a possibilidade de reserva antiga indevida. Comparar apenas request_id novo não basta, pois a versão é a chave do filtro. Duplicatas anteriores ligadas à versão apagada continuam todas na cascata. Locks/rejeição 409/fencing devem impedir escritor da geração antiga de sobreviver ao sucesso; esse é um requisito distinto da proteção de V2 contra filtro de V1.

## 3. Texto proposto para ADR-0020 §6.6 e nota ADR-0012

Adicionar a §6.6:

> Backup PostgreSQL inclui jobs cleanup ainda pendentes ou failed, cujo payload mínimo ainda contém IDs operacionais; esses dados seguem a mesma retenção cifrada dos backups. Na restauração, obter e preservar antes recibos posteriores ao backup de fonte mais recente, conforme regra existente. Antes de abrir tráfego, reaplicar exclusões PostgreSQL ausentes e criar a obrigação na mesma transação; para recibo já presente, localizar/retomar cleanup existente e executar varredura idempotente dos alvos restaurados, sem repetir cascade indevidamente. Drenar ou resolver as obrigações restauradas, failed e doing órfãs. Se faltar fonte de recibos recentes, chave ou prova da limpeza Qdrant, manter tráfego fechado. Não presumir que um backup antigo contém os jobs criados depois dele, nem que receipt_id prova término no Qdrant.
>
> A reaplicação trabalha em pilha isolada, como operador autorizado, calculando HMACs dos IDs restaurados para localizar alvos. Duplicidade de tarefa é aceitável sob idempotência; perda de obrigação não. O runbook registra explicitamente o que foi reaplicado, por receipt_id e contagens, sem exportar IDs brutos em relatório. Receipts e logs sanitizados permanecem após a purga do payload ativo; backups antigos só expiram pela retenção documentada.

Nota aditiva proposta para ADR-0012 (sem trocar decisão de broker/serviço):

> A exclusão pelo titular acrescenta a tarefa de limpeza Qdrant na Procrastinate do banco existente. Seu enqueue e a exclusão PostgreSQL são atômicos por mesma transação/conexão, com entrega ao menos uma vez e efeito idempotente. O worker existente consome a fila lógica erasure, recupera doing órfão e preserva failed até intervenção. Payload mínimo é purgado após succeeded; a política não muda a retenção dos jobs de ingestão. A retomada administrativa de failed é operação de manutenção restrita a essa tarefa, nunca novo endpoint do titular nem nova concessão geral de SQL.

## 4. Redação efetiva de logs e retomada administrativa

### Logs: fechar os caminhos da biblioteca

O worker Procrastinate local constrói `Job ...call_string... ended with status...` e `extra.job = job.log_context()`, que contém args e call_string (`.venv/lib/python3.13/site-packages/procrastinate/{worker,jobs}.py`). Apenas retornar erro sanitizado da tarefa **não** protege mensagens, extras e stack traces da biblioteca. API defer também pode gerar contexto de job. Não editar biblioteca vendorizada/instalada.

Proposta de integração: instalar o adaptador de logging **antes do primeiro defer ou execução**, tanto no processo API quanto CLI worker/rotina administrativa. Para todo o namespace `procrastinate` e descendentes, handler próprio sem propagação, emissor com esquema fechado. Copiar apenas campos validados `event` (enum interno), `job_id` inteiro, tarefa/fila em allowlist, `attempt` inteiro, categoria enum e UTC; receipt_id somente em emissor próprio validado. Não encaminhar `record.msg`, `args`, `job`, `jobs`, `kwargs`, `call_string`, `result`, `exception`, `exc_info`, `exc_text`, `stack_info` ou extras arbitrários. Construir registro novo, sem converter valores desconhecidos por str/repr. Onde não houver campos seguros, emitir categoria genérica constante; não perder o sinal de erro só porque o texto foi descartado.

Filtros de logger pai não cobrem automaticamente handlers de filhos: inventariar/remover handlers descendentes existentes no bootstrap, encaminhá-los ao mesmo handler fechado e proteger handlers root/outros sinks para rejeitar records Procrastinate originais. Não permitir que configuração posterior de CLI reative propagação/handlers crus. Capturar logs em níveis DEBUG/INFO/ERROR no teste, incluindo defer, claim, sucesso, retry, erro, falha no ack e recuperação, com extras aninhados, exception e tracebacks; marcador bruto injetado não pode aparecer em nenhum sink. Para SDK Qdrant/SQL/HTTP, proibir debug de payload e formatar falhas na fronteira por categoria; não copiar resposta bruta. Auditar também stdout/stderr e exportação OTel. Sem redaction por regex de UUID apenas: conteúdo arbitrário pode vazar por repr.

### Failed: procedimento restrito, sem depender de retry_job_v2

Há divergência factual a apresentar ao revisor: o SQL **local vendorizado** `packages/lineage/src/training_lineage/migrations/sql/procrastinate-3.12.0-schema.sql:402–422` seleciona e atualiza `status IN ('doing', 'failed')` em retry_job_v2; a query instalada chama essa função, e `manager.retry_job_by_id_async` não impõe filtro doing. O despacho descreve “retry_job_v2 só doing”. Não usar essa divergência como permissão implícita ou prova de execução; conferir hash/definição real na futura prova. O desenho abaixo funciona sem chamar retry_job_v2 para failed.

Rotina administrativa proposta, executada em ambiente do servidor por operador autorizado com credencial operacional já existente (sem nova role, grant geral, serviço ou endpoint):

1. Receber somente job_id/receipt_id e motivo administrativo em enum; nunca payload arbitrário. Na mesma transação, `SELECT ... FOR UPDATE` do job e conferir nome exato `training.erasure.cleanup`, fila erasure, status failed, envelope válido e receipt_id correspondente. Não aceitar alterar owner, versão, fila, nome de tarefa ou alvos; desconhecido/doing/todo/succeeded é recusa ou resultado já existente, nunca conversão forçada.
2. Enfileirar novo job cleanup pelo defer existente usando a MESMA conexão, payload copiado e validado, mesmo receipt_id e locks `erasure:<receipt_id>`, attempts do novo job começa em zero. Isto inicia um novo ciclo explícito limitado, não zera automaticamente tentativas em loop. Se outro todo com queueing_lock existir, abortar sem apagar failed e informar conflito sanitizado; não suprimir erro e perder obrigação.
3. Só depois do enqueue, remover o job failed antigo e seus eventos nessa transação, com DELETE já concedido em procrastinate_jobs; confirmar commit. Se qualquer etapa falhar, rollback mantém failed/payload original e nenhum novo job parcial. Duas invocações concorrentes serializam pelo FOR UPDATE e apenas uma troca é confirmada. Um recibo nunca é apagado nem alterado. Emitir evento de retomada após commit com receipt_id, job antigo/novo e categoria, sem alvo bruto.
4. Rodar worker de serviço; não exige sessão do titular. A purga normal só apaga novo job após succeeded. Manter rotina de alerta para failed e heartbeat separada; não reutilizar este comando para arbitrariamente ressuscitar jobs de outras tarefas. Verificador não ganha função SECURITY DEFINER nem privilégio EXECUTE adicional por essa rotina; acesso de fila já está concedido, então a restrição é da ferramenta operacional e do acesso do operador, não uma alegação de ACL de banco por tarefa.

## Escopo a autorizar por papel e arquivos compartilhados

| Papel | Arquivos / frente | Entrega proposta |
| --- | --- | --- |
| arquiteto | ADR-0020 §6.1/6.5/6.6, nota ADR-0012; `packages/contracts/src/training_contracts/` (novo contrato exclusão, exports), testes de contrato novos | Texto efetivo somente após revisão/decisão; request senha atual, response receipt_id UUID e status literal cleanup_pending, extras proibidos; envelope interno discriminado se compartilhado. Não editar por este worker. |
| rag-backend | `apps/api/`, `packages/lineage/`, remoção Qdrant; extensão `apps/worker/` e novos testes | Mesmo commit de negócio/obrigação, nenhuma versão versus filtro de versão, tarefa, recuperação, purga, CLI administrativa e logging fechado; não alterar testes aprovados. |
| frontend | `apps/web/openapi.json`, `apps/web/src/api/schema.d.ts`, `apps/web/src/api/client.ts`, componentes e testes novos | Regenerar OpenAPI a partir da API/contratos reais e alinhar tipos, sem copiar JSON divergente; exibir 202 como pendência, não conclusão, sem inventar polling público. Segredo só no corpo com CSRF; limpar estado da conta após aceitação. |
| avaliacao-observabilidade | `infra/postgres/grants.sql`, `infra/migrate/migrar.py`, backup/restore e testes novos | Novas erase_* por assinatura exata/dono/search_path/prosecdef; recibo explicitamente sem privilégio; sem função privilegiada extra nem DELETE geral. Verificar tabelas desconhecidas, logs da fila/backlog e restauração com obrigações. |
| arquiteto + avaliacao-observabilidade | `docs/operacao/deploy.md` | Retomada failed restrita, fonte de recibos recentes e bloqueio de tráfego; coordenador designa um único editor do arquivo. |
| orquestrador/requisitos | delta, tarefa, registro de G3 e hashes | Enquadrar semântica 202/cleanup eventual e papéis; reservar app.py/security.py com T-043, cabeça Alembic e arquivos OpenAPI com frontend. |

Esta entrega não modifica esses caminhos; somente propõe a divisão. Não há dependência nova. Próximo passo: revisão destes deltas e dos casos `casos-bloqueantes-r2.md`; depois arquiteto incorpora decisões aceitas e coordenador obtém G3 dos novos arquivos pytest antes de produto. Validador inicial desta rodada: **Passou**; testes operacionais: **Não executado**.
