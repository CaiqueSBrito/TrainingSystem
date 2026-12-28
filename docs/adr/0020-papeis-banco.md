# ADR-0020 — Papéis do Postgres da aplicação: migração separada da execução

Estado: **Aceita** (por delegação do humano, 2026-12-01: "Continue a implementação em loop, ate ter uma aplicação pronta para deploy, caso precise tomar decisões, considere as regras de negócio busque na internet algo e resolva de forma autônoma"; registro em `governanca/progresso/progresso.md`). G1 da mudança `2026-12-01-deploy-producao`. Requisito: DEP-BD-001. Responde ao achado S8 da revisão de segurança da T-028. Emendada em 2026-12-03 (item 6 novo, exclusão pelo titular; por delegação do humano, T-044, requisito DEP-LGPD-001).

## Contexto

Hoje um único papel do Postgres da aplicação (`APP_POSTGRES_USER`, o superusuário criado pela imagem oficial) aplica as migrações e também é usado pela `api` e pelo `worker`. Esse papel é dono de todas as tabelas.

As invariantes de integridade do projeto estão em gatilhos e funções do banco:

- imutabilidade de `document_version`, `chunk` e das tabelas de histórico do canônico, da auditoria e do chat (gatilhos `BEFORE UPDATE OR DELETE` e `BEFORE TRUNCATE`, migrações 0001–0005);
- dono coerente entre turno, plano, candidatos e citações (gatilhos `*_owned`, `chat_citation_canonical`, 0004);
- protocolo do pedido de documento (`document_request_transition`, `document_request_no_delete`, `document_request_no_truncate`, `document_request_content_no_truncate` e o gatilho adiado de integridade, 0008), que garante que nenhum pedido termina com bytes e que nenhum pedido ativo fica sem bytes íntegros (DOC-ARM-001).

O achado S8 da T-028 aponta o limite disso: como o papel de execução é **dono** das tabelas, ele pode `ALTER TABLE … DISABLE TRIGGER`, `DROP`, `TRUNCATE` (desligando antes o gatilho) e criar objetos. As invariantes protegem contra bug, não contra comprometimento da `api` ou do `worker` (por exemplo, injeção de SQL ou execução de código num deles). Isso vale para todo o projeto, não só para a T-028.

Fatos do Postgres 17 que sustentam a decisão:

- `ALTER TABLE` (inclusive `DISABLE TRIGGER`), `DROP`, `CREATE TRIGGER` sem o privilégio `TRIGGER` e `GRANT` sobre um objeto exigem ser **dono** do objeto ou superusuário.
- `TRUNCATE`, `TRIGGER` e `REFERENCES` são privilégios separados de `SELECT/INSERT/UPDATE/DELETE`.
- `SET session_replication_role = replica` (que desliga gatilhos de usuário) exige superusuário ou privilégio `SET` concedido sobre o parâmetro.
- Funções nascem com `EXECUTE` concedido a `PUBLIC`.
- As funções da Procrastinate (esquema vendorizado `procrastinate-3.12.0-schema.sql`) e os gatilhos do projeto **não** usam `SECURITY DEFINER` (S8): rodam com os direitos de quem chama, então quem as executa precisa de DML nas tabelas que elas tocam. O disparo de um gatilho não confere `EXECUTE` na função do gatilho; confere os privilégios nas tabelas que o corpo da função lê ou escreve.
- No Postgres 15 ou superior, `CREATE` no esquema `public` não é mais concedido a `PUBLIC` por padrão; o dono do banco é dono do esquema `public` (`pg_database_owner`).

## Decisão

### 1. Três papéis, cada um com um uso

| Papel | Atributos | Usado por | Para quê |
| --- | --- | --- | --- |
| administrador (superusuário da imagem, `APP_POSTGRES_ADMIN_USER`) | `SUPERUSER` | só o contêiner `app-postgres` na inicialização e o operador em emergência | criar os outros dois papéis e o banco; rotacionar senhas |
| **migração** (`training_migrator`) | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS` | só o serviço `migrate` e o backup | **dono do banco, do esquema `public` e de todos os objetos**; aplica o Alembic e os grants; faz `pg_dump` |
| **execução** (`training_app`) | `LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS`, `NOINHERIT`, sem pertencer a nenhum outro papel | `api` e `worker` | só o DML necessário e `EXECUTE` nas funções da Procrastinate que a aplicação usa |

- O papel de execução **não é dono de nada**. Por isso não consegue `ALTER TABLE` (nem `DISABLE TRIGGER`), `DROP`, `CREATE TRIGGER` nem `GRANT`.
- O papel de execução não recebe `TRUNCATE`, `TRIGGER`, `REFERENCES`, `CREATE` em esquema, `TEMPORARY` no banco nem privilégio `SET` em `session_replication_role`.
- O mesmo papel de execução serve à `api` e ao `worker` (ver Alternativas).
- Um limite de conexões por papel (`CONNECTION LIMIT`) protege o banco: execução ≥ soma dos pools da `api` e do `worker` com folga; migração pequeno (5).

### 2. Privilégios do papel de execução

Regra: **nada é concedido por padrão**. Cada tabela recebe só os privilégios que o código usa. A matriz foi levantada no código de `packages/lineage`, `packages/ingestion`, `packages/generation`, `packages/retrieval`, `apps/api` e `apps/worker` (todo `INSERT`, `UPDATE`, `DELETE`, `ON CONFLICT`, `SELECT … FOR UPDATE/FOR SHARE`) e nos corpos das funções de gatilho, que rodam com os direitos de quem chama.

Duas regras do Postgres decidem linhas da matriz, ambas provadas na sonda R2 (`evidencias/T-032/sonda-privilegios-pg17-r2.txt`):

- `SELECT … FOR UPDATE`/`FOR SHARE` exige o privilégio `UPDATE` na tabela bloqueada. Sem ele, o bloqueio é recusado com `42501`.
- `INSERT … ON CONFLICT DO UPDATE` exige `UPDATE`; `ON CONFLICT DO NOTHING` só exige `INSERT`.

| Natureza da tabela | Privilégios | Tabelas | Por quê |
| --- | --- | --- | --- |
| histórico imutável, só anexado | `SELECT, INSERT` | `canonical_text`, `canonical_span`, `chunk_provenance`, `embedding_input`, `ingestion_audit_event`, `chat_turn`, `chat_plan`, `chat_retrieval`, `chat_candidate`, `chat_item`, `chat_citation`, `chat_verdict`, `chat_input_audit`, `chat_generation_call`, `chat_generation_attempt` | só `INSERT` e leitura; gatilhos recusam `UPDATE`/`DELETE`/`TRUNCATE` |
| histórico imutável **bloqueado por linha** | `SELECT, INSERT, UPDATE` | `document_version`, `chunk` | `SELECT … FOR UPDATE` em `document_version` (`repository.py:78`, via `_owned_version(lock=True)`); `FOR UPDATE`/`FOR SHARE OF chunk` em `repository.py:89`, `:558`, `:643`; e o gatilho `t011_audit_insert` (migração 0003) faz `SELECT … FROM chunk … FOR UPDATE` com os direitos de quem insere a auditoria. O `UPDATE` serve **só para o bloqueio**: os gatilhos `document_version_immutable_rows` e `chunk_immutable_rows` recusam qualquer alteração de conteúdo (`23514`), e `DELETE`/`TRUNCATE` continuam sem privilégio |
| só anexado, sem gatilho de imutabilidade | `SELECT, INSERT` | `chat_rate_event` | contagem e `INSERT` (`chat.py:329-333`, `chat_execution.py:64-68`); nenhum código apaga ou altera |
| estado operacional | `SELECT, INSERT, UPDATE` | `document_request` | `FOR UPDATE` (`documentos.py:96`, `:144` com `FOR UPDATE OF r SKIP LOCKED`) e `UPDATE` das transições; `DELETE`/`TRUNCATE` sem privilégio e também recusados por gatilho |
| | `SELECT, INSERT, UPDATE` | `ingestion_reservation`, `reconciliation_job` | `FOR UPDATE` e `UPDATE` (`repository.py:327-404`, `:449-520`); `ON CONFLICT DO NOTHING` da reserva (`:345`) |
| | `SELECT, INSERT, UPDATE` | `effective_chunk_decision`, `index_ack` | `ON CONFLICT DO UPDATE` (`repository.py:280`, `:553`) |
| | `SELECT, INSERT, UPDATE` | `chat_continuation` | `ON CONFLICT (owner_id, session_id) DO UPDATE` (`chat.py:432-435`); não tem gatilho de imutabilidade |
| | `SELECT, INSERT, UPDATE` | `app_user` | cadastro, troca de senha pelo `fastapi-users` e `FOR UPDATE NOWAIT` (`auth.py:117`, `app.py:206`); exclusão de conta não está montada |
| efêmero com purga pela aplicação | `SELECT, INSERT, UPDATE, DELETE` | `auth_access_token` | `UPDATE last_seen_at` (`database.py:79`), logout e revogação (`database.py:90`, `app.py:220`), purga com `FOR UPDATE SKIP LOCKED` (`limits.py:53-57`) |
| | `SELECT, INSERT, UPDATE, DELETE` | `auth_attempt` | reserva e remoção (`limits.py:103`, `:140`); purga com `FOR UPDATE SKIP LOCKED` (`limits.py:44-48`), que exige `UPDATE` |
| | `SELECT, INSERT, DELETE` | `document_request_content` | bytes gravados no envio e apagados no encerramento (`documentos.py:79`, `:124`); nunca alterados |
| fila Procrastinate | `SELECT, INSERT, UPDATE, DELETE` | `procrastinate_jobs`, `procrastinate_events`, `procrastinate_periodic_defers`, `procrastinate_workers` | as funções da fila rodam com os direitos de quem chama e escrevem nessas tabelas |
| controle do Alembic | `SELECT` | `alembic_version` | as apps conferem a revisão e recusam banco diferente (`apps/worker/.../app.py:20`) |

- Sequências das tabelas em que o papel insere: `USAGE, SELECT`.
- Esquema `public`: `USAGE`. Banco: `CONNECT`.
- Esta é a matriz da revisão R2. Na sonda R2 ela foi aplicada ao esquema real migrado até a 0008 e cobriu as 33 tabelas, sem nenhuma tabela sem decisão. A T-033 transcreve a matriz para o arquivo SQL versionado e a prova com a jornada completa (cenário 2 do DEP-BD-001). Toda tabela presente no banco na cabeça do Alembic precisa ter uma linha na matriz; tabela sem decisão faz o `migrate` falhar (ver item 4).
- Migração nova que adiciona `FOR UPDATE`/`FOR SHARE`, `ON CONFLICT DO UPDATE` ou `DELETE` numa tabela precisa revisar a linha dela.

### 3. Funções da Procrastinate

- `REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC` e `ALTER DEFAULT PRIVILEGES FOR ROLE training_migrator REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC`.
- `GRANT EXECUTE` ao papel de execução **só** nas funções que a Procrastinate 3.12.0 chama a partir das consultas da biblioteca, conferidas no `procrastinate/sql/queries.sql` da versão fixada:
  - enfileirar: `procrastinate_defer_jobs_v2`, `procrastinate_defer_periodic_job_v3` (tarefa periódica de reconciliação);
  - executar: `procrastinate_fetch_job_v2`, `procrastinate_finish_job_v1`, `procrastinate_retry_job_v2`, `procrastinate_cancel_job_v1`;
  - ciclo do worker: `procrastinate_register_worker_v1`, `procrastinate_unregister_worker_v1`, `procrastinate_update_heartbeat_v1`, `procrastinate_prune_stalled_workers_v1`.
- As funções de gatilho (do projeto e da Procrastinate) não recebem `EXECUTE`: o disparo não precisa dele, e sem ele o papel de execução não as chama diretamente.
- Atualizar a Procrastinate obriga a refazer esta lista a partir do `queries.sql` da nova versão, na mesma mudança que atualiza o esquema vendorizado.

### 4. Como os grants são aplicados

1. **Criação dos papéis** (uma vez, volume vazio): um script de inicialização do contêiner `app-postgres` (`/docker-entrypoint-initdb.d`), executado pelo superusuário da imagem, cria `training_migrator` e `training_app` com as senhas lidas das variáveis do serviço, cria o banco da aplicação com dono `training_migrator` e revoga de `PUBLIC` o `CONNECT` e o `TEMPORARY` do banco. É idempotente (`IF NOT EXISTS`/`DO` bloco) para poder ser reaplicado à mão pelo runbook.
2. **A cada subida, o serviço `migrate`**, conectado como `training_migrator` (nunca como superusuário):
   1. aplica `training_lineage.migrate(engine, 'head')`;
   2. aplica o arquivo de grants (revogações e concessões do item 2 e do item 3) numa transação, de forma idempotente;
   3. confere que toda tabela e função do esquema `public` tem decisão explícita, e que o papel de execução não é dono de nenhum objeto, não tem `TRUNCATE`/`TRIGGER`/`REFERENCES` em nenhuma tabela e não tem `EXECUTE` em função fora da lista. Se algo falha, o `migrate` termina com erro e `api`/`worker` não sobem (DEP-TOP-001).
3. As senhas vivem só nas variáveis de ambiente do servidor: a do administrador só no serviço `app-postgres`; a de migração só no `migrate` (e no backup); a de execução só na `api` e no `worker`.
4. A rotação de senha é feita pelo administrador com `ALTER ROLE … PASSWORD` seguida do reinício do serviço que usa o papel (runbook).

### 5. Impacto nos testes

- Os testes atuais usam um papel só (o superusuário do `infra/compose.yaml` de desenvolvimento), criam bancos descartáveis com `CREATE DATABASE … TEMPLATE template0` e, em algumas fixtures, usam `DISABLE TRIGGER` (`apps/api/tests/api_documentos_support.py`) ou provam que `TRUNCATE` é recusado. **Esses testes continuam como estão**: a fixture de preparação e de limpeza é papel de administrador por natureza, e os casos aprovados não são alterados.
- A prova do DEP-BD-001 é **nova** e roda contra o mesmo arquivo de grants de produção: num banco descartável migrado por um papel de migração descartável, um papel de execução descartável (papéis do Postgres são do cluster inteiro, então os nomes levam sufixo aleatório e são removidos no fim) tenta `ALTER TABLE document_request DISABLE TRIGGER ALL`, `DROP TABLE`, `TRUNCATE`, `CREATE TABLE`, `SET session_replication_role = replica` e `SELECT` numa função da Procrastinate fora da lista, e o banco recusa cada um com `42501` (privilégio insuficiente ou não é dono); e a jornada completa (cadastro, login, envio, ingestão pelo worker, chat, linhagem, purga de tentativas) roda conectada como esse papel sem nenhuma recusa.
- A pilha de produção local da T-035 já sobe com os três papéis; a jornada pelo Caddy é a segunda prova do cenário 2.

### 6. Exclusão pelo titular por função `SECURITY DEFINER` (emenda de 2026-12-03)

> **Emenda de 2026-12-03**, por delegação do humano ("Continue a implementação em loop, ate ter uma aplicação pronta para deploy, caso precise tomar decisões, considere as regras de negócio busque na internet algo e resolva de forma autônoma"), registrada em `governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-044.md` (Decisões e conflitos, 2026-12-03). Os itens 1 a 5 continuam valendo; este item acrescenta um caminho e não afrouxa nenhum outro.

**Motivo.** O achado C2 da revisão OWASP (ASVS-04; `evidencias/T-042/consolidado.md`) pede que o titular apague um documento e a própria conta (LGPD, art. 18, IV e VI; art. 16). Duas regras do projeto impedem isso hoje. O item 2 nega `DELETE` ao papel de execução nas tabelas de histórico, em `document_version`, `chunk`, `document_request`, `app_user` e nas tabelas operacionais da ingestão. E os gatilhos de imutabilidade das migrações 0001, 0002, 0003, 0004, 0005 e 0008 recusam a exclusão com `23514`. Dar `DELETE` ao papel de execução, ou deixá-lo desligar gatilhos, devolveria o achado S8. A exclusão física passa então por **um caminho único**: funções do banco, de dono `training_migrator`, que só o papel de execução pode chamar.

O *crypto-shredding* (cifrar por titular e destruir a chave) foi descartado. Ainda não há consenso de que ele conte como eliminação (EDPB, Guidelines 02/2025), e ele exigiria cifrar colunas e o índice vetorial.

#### 6.1 Interface

Uma migração aditiva nova em `packages/lineage` (papel `rag-backend`, T-044) cria:

| Objeto | Assinatura | Retorno | Erros |
| --- | --- | --- | --- |
| função | `public.erase_document(p_owner text, p_request uuid, p_owner_hmac text, p_target_hmac text)` | `uuid` do recibo | `P0002` (`no_data_found`): o pedido não existe **ou** é de outro dono, com a mesma resposta nos dois casos; `55006` (`object_in_use`): um pedido do mesmo documento está `processando`; `22023`: HMAC fora do formato |
| função | `public.erase_owner(p_owner text, p_owner_hmac text)` | `uuid` do recibo | `P0002`: não existe `app_user` com `id::text = p_owner`; `55006`: algum pedido do dono está `processando`; `22023` |
| tabela | `public.erasure_receipt(receipt_id uuid PRIMARY KEY, scope text CHECK (scope IN ('document','owner')), owner_hmac text, target_hmac text NULL, erased_at timestamptz, counts jsonb)` | — | imutável: gatilhos recusam `UPDATE`, `DELETE` e `TRUNCATE` sem exceção |

- O "documento" da API é o pedido (`document_request.request_id`, o `pedido_id` de `GET /documents/{id}`). Se o pedido tem `document_version_id`, `erase_document` apaga essa versão e **todos** os pedidos do mesmo dono que apontam para ela, porque são o mesmo conteúdo (`document_version_owner_sha256`). Se o pedido não tem versão (`pendente`, `recusado` ou `falhou` sem versão), apaga só o pedido e o seu conteúdo.
- **Sem dado pessoal no recibo**. `owner_hmac` é o HMAC-SHA256 do `owner_id` e `target_hmac` é o HMAC-SHA256 do `request_id`, ambos em hexadecimal (`^[0-9a-f]{64}$`), calculados pela aplicação com `API_ATTEMPT_KEY_SECRET` e os rótulos `b"erasure-owner-v1:"` e `b"erasure-target-v1:"`. A chave não entra no banco, por isso o HMAC chega pronto como argumento. `counts` traz só o nome de cada tabela e o número de linhas apagadas. O recibo não guarda e-mail, nome de arquivo, texto nem identificador em claro.
- As duas funções são `SECURITY DEFINER`, `LANGUAGE plpgsql`, `SET search_path = pg_catalog, public, pg_temp`, com todo nome qualificado por `public.`. Elas são criadas pela migração rodando como `training_migrator`, que fica sendo o dono. O papel de execução não tem `CREATE` em esquema nem `TEMPORARY` no banco (item 1), então não consegue colocar objetos no caminho de busca.
- Cada exclusão usa transação dedicada na **mesma conexão física**. Cancelamento e remoção dos jobs de ingestão elegíveis ocorrem antes da função de exclusão, sob os locks do escopo. A função valida os eventos diferidos antes da cascata (§6.2), limpa o sinal antes de retornar e mantém as três constraints em modo imediato até o término da transação. Após retornar `receipt_id`, admite-se exclusivamente o enqueue de uma obrigação de limpeza Procrastinate na mesma conexão e transação, seguido de commit; nenhum outro DML de domínio é admitido. A obrigação recebe o `receipt_id` retornado, não tem FK para o usuário ou pedido apagados e não é apagada pela cascata. Falha no enqueue ou rollback desfaz conjuntamente cascata, recibo, cancelamentos e obrigação. O worker não vê a obrigação antes do commit. Não se usa segunda conexão, callback pós-commit ou tarefa em memória para garantir durabilidade.
- A função começa travando as linhas: os pedidos alvo com `SELECT … FOR UPDATE` e, em `erase_owner`, o `app_user` com `FOR UPDATE`. A trava impede que um envio ou uma ingestão concorrente do mesmo dono crie linhas novas no meio da cascata.

#### 6.2 O sinal de exclusão e como os gatilhos o verificam

1. Depois das travas e **antes de qualquer exclusão**, ainda dentro de `SECURITY DEFINER`, a função limpa qualquer sinal fornecido pelo chamador com `set_config('training.erasure', '', true)` e executa `SET CONSTRAINTS public.canonical_partition_complete, public.document_request_integrity, public.document_request_content_integrity IMMEDIATE`. Isso confere retroativamente os eventos já pendentes, com os pais e os spans ainda presentes e sem exceção de exclusão habilitada. Se algum falhar, a função falha sem apagar nada. Só então executa `set_config('training.erasure', p_owner, true)`. O terceiro argumento `true` limita o sinal à transação corrente. Os três gatilhos ficam em modo `IMMEDIATE` durante toda a cascata e até o fim da transação; assim seus eventos rodam no fim de cada comando interno, antes de sair de `SECURITY DEFINER`. Antes de retornar, já sem eventos de exclusão pendentes, a função limpa o sinal com `set_config('training.erasure', '', true)`. Não restaura `DEFERRED` no retorno; a transação exclusiva termina com commit e a próxima transação começa com o modo inicial de cada constraint.
2. As funções de gatilho que hoje recusam a exclusão (`reject_chunk_mutation`, `reject_document_version_mutation`, `t011_immutable`, `chat_reject_mutation` e `document_request_no_delete`) passam a aceitar **só** `TG_OP = 'DELETE'` **por linha**, e só quando as três condições abaixo valem juntas. Nos outros casos elas recusam com `23514`, como antes:
   - `current_setting('training.erasure', true)` não é vazio e é igual ao **dono da linha** (`OLD`);
   - `current_user` é o dono da tabela do gatilho (`pg_class.relowner` de `TG_RELID`). Dentro de uma função `SECURITY DEFINER`, `current_user` é o `training_migrator`. Na sessão do papel de execução não é, então definir `training.erasure` por conta própria não abre nada. Além disso, o papel de execução continua sem `DELETE` nessas tabelas;
   - o dono da linha é obtido da própria linha, quando ela tem `owner_id` (`document_version`, `document_request`, `ingestion_audit_event`, `chat_turn`, `chat_candidate`, `chat_citation`). Nas outras, ele é obtido pela cadeia de pais: `chunk` e `canonical_text` → `document_version`; `canonical_span` → `canonical_text` → `document_version`; `chunk_provenance` e `embedding_input` → `chunk` → `document_version`; `chat_plan`, `chat_retrieval`, `chat_item`, `chat_input_audit`, `chat_generation_call` e `chat_generation_attempt` → `chat_turn`; `chat_verdict` → `chat_item` → `chat_turn`. Se não for possível determinar o dono, a exclusão é recusada.
3. `UPDATE` e `TRUNCATE` continuam recusados sempre, com ou sem o sinal.
4. A função de gatilho `document_request_integrity()` atende a **dois** gatilhos diferíveis da 0008: `document_request_integrity` (`AFTER INSERT OR UPDATE` no pedido) e `document_request_content_integrity` (`AFTER INSERT OR UPDATE OR DELETE` no conteúdo). O segundo dispara na cascata `ON DELETE CASCADE` do pedido. Se o pedido não existe mais, a função aceita (`RETURN NULL`) **somente** para `TG_TABLE_NAME = 'document_request_content'`, `TG_OP = 'DELETE'`, sinal não vazio e `current_user` igual ao dono de `TG_RELID`. O dono do pedido já foi conferido pelo gatilho `BEFORE DELETE` do item 2, com sinal igual a `OLD.owner_id`; os eventos antigos foram drenados antes de habilitar o sinal. O conteúdo deve, portanto, ser removido pela cascata do pedido, sem um `DELETE` separado enquanto o pedido ativo ainda existe. Em todos os demais casos de pedido ausente, inclusive `INSERT`/`UPDATE` pendentes, mantém `23514: pedido ausente`. Se o pedido existe, mantém integralmente a conferência de bytes, tamanho, hash e estado, mesmo com o sinal ligado.

5. **Conferência das migrações 0002–0008:** há exatamente três gatilhos/constraints declarados `DEFERRABLE`, todos `INITIALLY DEFERRED`:

   | Migração | Gatilho | Evento e tratamento |
   | --- | --- | --- |
   | 0003 (`:221–229`, `:471`) | `canonical_partition_complete` → `t011_canonical_complete()` | `AFTER INSERT` no canônico; um INSERT seguido de exclusão na mesma transação deixaria o evento procurando spans já apagados. O passo 1 o executa antes de apagar spans; a exclusão não gera novo evento. Nenhuma exceção de exclusão é adicionada a esta validação. |
   | 0008 (`:108`) | `document_request_integrity` → `document_request_integrity()` | `AFTER INSERT OR UPDATE` no pedido; eventos pendentes são validados antes de remover o pedido. A exclusão do pedido não gera evento neste gatilho. |
   | 0008 (`:109`) | `document_request_content_integrity` → `document_request_integrity()` | `AFTER INSERT OR UPDATE OR DELETE` no conteúdo; eventos antigos são validados antes da cascata; o DELETE da cascata é conferido em modo imediato, sob o sinal e a identidade privilegiada, conforme item 4. |

   Nas migrações 0002, 0004, 0005 e 0006 não há gatilho ou constraint diferível; na 0007 tampouco há, incluindo o SQL vendorizado da Procrastinate 3.12.0. As FKs e constraints de unicidade das 0002–0008 não declaram `DEFERRABLE`; continuam com sua semântica imediata, sem depender do sinal no commit. Os gatilhos ordinários de imutabilidade e validação também não são adiados. Não se usa `SET CONSTRAINTS ALL`, nem se altera o esquema vendorizado. Uma migração futura que acrescente constraint diferível precisa rever esta lista e sua interação com a exclusão.

#### 6.3 Ordem da cascata

A ordem vai **dos filhos para os pais**. Assim cada gatilho ainda encontra o pai para derivar o dono, e nenhuma chave estrangeira fica pendente. Os grupos abaixo valem para as duas funções. Em `erase_document`, o escopo é a versão V do pedido e o conjunto T de turnos de chat do dono que têm candidato ou citação em algum `chunk` de V, porque os itens gerados carregam texto do documento. Em `erase_owner`, o escopo é tudo com aquele dono.

| Passo | Grupo | Tabelas, nesta ordem |
| --- | --- | --- |
| 1 | travas e verificação | `document_request` (e `app_user` em `erase_owner`) `FOR UPDATE`; recusa `55006` se algum pedido do escopo está `processando`; limpa o sinal, confere os três gatilhos com `SET CONSTRAINTS … IMMEDIATE` e só então liga o sinal (§6.2.1) |
| 2 | histórico de chat | `chat_generation_attempt`, `chat_generation_call`, `chat_input_audit`, `chat_verdict`, `chat_citation`, `chat_candidate`, `chat_item`, `chat_retrieval`, `chat_plan`, `chat_continuation` (as que apontam para T), `chat_turn`; em `erase_owner`, também `chat_rate_event` do dono |
| 3 | estado operacional da ingestão | `index_ack`, `effective_chunk_decision`, `reconciliation_job`, `ingestion_reservation` |
| 4 | canônico e auditoria | `ingestion_audit_event`, `embedding_input`, `chunk_provenance`, `canonical_span`, `canonical_text` |
| 5 | conteúdo e pedido | `DELETE` em `document_request`, removendo `document_request_content` por `ON DELETE CASCADE`; `document_request_content_integrity` roda no fim desse comando, ainda dentro da função e com o sinal ligado |
| 6 | versões e chunks | `chunk`, `document_version` |
| 7 | sessões e usuário (só `erase_owner`) | `auth_access_token` (cascata de `app_user`) e `app_user` |
| 8 | recibo | depois de todos os comandos e gatilhos imediatos terminarem, desliga o sinal e insere uma linha em `erasure_receipt`; retorna sem eventos de exclusão pendentes para o commit |

As referências internas de `ingestion_audit_event` e de `chat_generation_call` (`triage_event_id`, `judge_event_id`, `supersedes_decision_id`, `repairs_call_id`) são apagadas num único `DELETE` por tabela, e as chaves estrangeiras são conferidas no fim do comando. A transação inteira é atômica: se qualquer passo falhar, nada é apagado e nenhum recibo é gravado.

#### 6.4 Grants e verificação do `migrate`

- `infra/postgres/grants.sql` ganha `GRANT EXECUTE ON FUNCTION public.erase_document(text, uuid, text, text), public.erase_owner(text, text) TO {app_role}`. O `REVOKE EXECUTE … FROM PUBLIC` que já existe continua tirando o `EXECUTE` padrão de `PUBLIC`.
- A matriz do item 2 ganha a categoria **sem privilégio**, com `erasure_receipt`: o papel de execução não lê nem escreve nessa tabela, e só as funções inserem nela. A linha de `app_user` deixa de dizer "exclusão de conta não está montada" e passa a dizer "exclusão só por `erase_owner`". Nenhuma outra linha muda: o papel de execução **continua sem `DELETE` direto** nas tabelas da cascata.
- A verificação do item 4.2.3 passa a exigir também que:
  - as duas funções existam com essas assinaturas, sejam `prosecdef`, tenham `proconfig` com o `search_path` acima e tenham `training_migrator` como dono;
  - nenhuma outra função do esquema seja `SECURITY DEFINER`;
  - `EXECUTE` nelas seja concedido só ao papel de execução.
  
  Se qualquer uma dessas condições falhar, o `migrate` falha.
- A prova do DEP-BD-001 (item 5) ganha estes casos:
  - o papel de execução, mesmo com `set_config('training.erasure', <dono>, false)` na própria sessão, continua recebendo `42501` ou `23514` em `DELETE` direto;
  - `erase_document` com um pedido de outro dono devolve `P0002` sem apagar nada;
  - depois de `erase_owner`, não sobra nenhuma linha com aquele dono em nenhuma tabela da cascata, e o recibo não contém o `owner_id` em claro;
  - para ambas as funções, o chamador real `training_app` consegue fazer **commit após o retorno**, com o sinal já vazio, incluindo pedido pendente com bytes, pedido terminal e conteúdo com canônico/spans; o sucesso não pode ser medido só pelo retorno da função;
  - INSERTs válidos de canônico/spans e pedido/bytes feitos antes da exclusão na mesma transação são conferidos antes de apagar; uma partição incompleta ou um pedido com bytes inconsistentes faz a função falhar antes da cascata, sem recibo;
  - um DELETE direto de conteúdo de pedido ativo continua falhando na conferência de integridade, inclusive se o chamador definir o sinal; nenhuma exceção admite pedido ausente para evento de INSERT/UPDATE;
  - erro na cascata reverte exclusões, recibo, sinal e mudança de modo junto com a transação; depois de commit/rollback, outra transação mantém as validações normais `INITIALLY DEFERRED` de upload e canônico.

#### 6.5 O que fica para a aplicação (T-044)

Esta atualização incorpora a decisão de `evidencias/T-044/deltas-desenho-r2.md`, revisada por Google em `ctx_f8492bb75397`, com escopo autorizado pelo humano (“Sim, autorizo o escopo da T-044, continue em loop”). É decisão de desenho; não comprova implementação nem aprovação de casos.

- **Rotas e aceitação**: `DELETE /documents/{id}` e `DELETE /users/me` exigem sessão, CSRF (ADR-0017, item 7) e senha atual no corpo; não aceitam `owner_id` do cliente. `P0002` → 404 uniforme, `55006` → 409. Depois do commit que confirma exclusão PostgreSQL, recibo e obrigação de limpeza, a API retorna **202** com `{receipt_id: UUID, status: "cleanup_pending"}` e `Cache-Control: no-store`. O 202 significa aceitação durável, não conclusão Qdrant. Falha antes de commit não gera aceitação; resultado de commit desconhecido não é declarado rollback garantido. Não se cria endpoint público de consulta autorizado só pelo `receipt_id`.
- **Jobs de ingestão**: cancelamento (`procrastinate_cancel_job_v1`, já concedido no item 3) e remoção dos jobs elegíveis do escopo ocorrem antes da função, sob os locks, na mesma transação (§6.1), não em callback pós-commit. Locks, recusa 409 de pedido em processamento e fencing contra trabalho antigo continuam obrigatórios. Um worker que pegue job cujo pedido não existe mais termina sem efeito; um escritor da geração antiga não pode ressuscitar versão apagada.
- **Qdrant com versão ou conta**: documento com versão usa filtro `owner_id AND document_version_id`, com `wait=true`, antes da função; o worker repete o mesmo filtro depois do commit, de forma idempotente. Conta usa filtro por `owner_id`, nunca por e-mail. A falha da função depois da primeira varredura exige repetir a operação inteira; um documento sem pontos fica sem resultados até a nova tentativa. A recuperação posterior ao commit pertence à obrigação durável, sem depender de conta ou sessão excluída.
- **IDs novos**: cadastro posterior à exclusão, mesmo com o mesmo e-mail, recebe UUID novo. Upload posterior ao apagamento da versão **e da reserva** do mesmo conteúdo recebe UUID novo de versão; a cascata inclui `ingestion_reservation`, e não apenas `document_version`. IDs são gerados internamente, sem reutilização de IDs fornecidos pelo cliente. Assim um retry antigo de O1/V1 não apaga O2/V2. Não se bloqueia reenvio enquanto cleanup antigo está pendente se essas condições forem cumpridas. Request novo sozinho não prova isolamento: a versão é a chave do filtro. A proteção dos IDs novos não substitui locks/fencing do trabalho antigo. Todos os pedidos anteriores ligados à versão apagada continuam na cascata.
- **Documento sem versão**: apaga somente pedido e bytes (§6.1), nunca filtra Qdrant por owner inteiro nem infere versão por hash/nome ou consulta posterior ao pedido apagado. Retorna o mesmo 202, com obrigação `cleanup_kind="none"`, sem owner/versão, que não chama Qdrant; o worker apenas valida e confirma a etapa sem efeito externo. Pedido em processamento é recusado antes de escolher esse caminho. Ausência inesperada de versão em payload `cleanup_kind="version"` é erro de validação fechado, nunca conversão para `none`.
- **Envelope de limpeza**: tarefa `training.erasure.cleanup`, fila lógica `erasure`, no Postgres e no serviço worker existentes. Envelope fechado: `schema_version=1`, `receipt_id`, `cleanup_kind` em `owner|version|none`; `owner` exige `owner_id`, `version` exige `owner_id` e `document_version_id`, `none` não admite esses campos. Não carrega senha, sessão, e-mail, hash de conteúdo, texto, arquivo ou lista de chunks. Lock e `queueing_lock` usam somente `erasure:<receipt_id>`. O recibo permanente não armazena IDs operacionais brutos. As operações de fila já concedidas bastam; não se amplia leitura do recibo, DELETE do histórico, assinaturas de `erase_*`, validação de HMAC, `search_path` ou lista de `SECURITY DEFINER`.
- **Execução, ack e purga**: a tarefa só retorna após confirmação Qdrant com `wait=true`, ou após validar `none`. A fila persiste `succeeded`; a purga específica remove somente cleanup `succeeded` e seus eventos na passagem periódica/partida seguinte. Não apaga o próprio job antes do ack, não aplica `delete_jobs=always` e não purga `failed`/`doing`/`todo`. Falha antes do ack permite repetição idempotente. Cinco tentativas por ciclo e backoff 30/60/120/240 segundos permanecem proposta a aprovar com os casos. `failed` permanece para alerta e retomada administrativa; `doing` órfão tem recuperação de heartbeat na partida e periodicamente, incluindo explicitamente esta tarefa.
- **Sessão e tentativas**: `erase_owner` apaga os tokens; após aceitação a resposta limpa o cookie. Nenhuma sessão do titular é necessária para executar ou retomar a obrigação. As linhas de `auth_attempt` guardam HMAC e expiram pela purga da janela; a aplicação pode apagar a chave de conta do e-mail com o DELETE já concedido, antes da função na transação dedicada.
- **Evidências separadas**: eventos de aceitação, tentativa, falha, confirmação Qdrant e ack persistido têm significados distintos. Só o ack observado no banco comprova finalização da obrigação. Recibo comprova exclusão PostgreSQL; ausência de job após purga não comprova sozinha conclusão. O 202 nunca gera evento de exclusão integral concluída. Eventos próprios de segurança (T-043) usam `receipt_id`, sem e-mail ou `owner_id` em claro.

##### Logs da fila

Instalar o adaptador de logging antes do primeiro defer ou execução na API, CLI worker e rotina administrativa. Todo o namespace `procrastinate` e seus descendentes usa handler próprio sem propagação e emissor de esquema fechado. Copiar apenas campos validados: `event` em enum interno, `job_id` inteiro, tarefa/fila em allowlist, `attempt` inteiro, categoria enum e UTC; `receipt_id` somente em emissor próprio validado. Não encaminhar `record.msg`, `args`, `job`, `jobs`, `kwargs`, `call_string`, `result`, `exception`, `exc_info`, `exc_text`, `stack_info` ou extras arbitrários. Construir registro novo, sem converter valores desconhecidos por `str`/`repr`; na ausência de campos seguros, emitir categoria genérica constante preservando o sinal de erro.

Inventariar/remover handlers descendentes no bootstrap, encaminhá-los ao mesmo handler fechado e proteger root/outros sinks contra records Procrastinate originais: filtro no logger pai sozinho não cobre handlers filhos. Configuração posterior da CLI não pode reativar propagação ou handlers crus. A prova deve cobrir DEBUG/INFO/ERROR, defer, claim, sucesso, retry, erro, falha no ack e recuperação, incluindo extras aninhados e tracebacks, sem marcador bruto em qualquer sink. SDKs Qdrant/SQL/HTTP não registram payload em debug nem resposta bruta; falhas são categorizadas na fronteira. A inspeção inclui stdout/stderr e exportação OTel. Não se edita biblioteca instalada/vendorizada nem se depende de regex de UUID para impedir vazamento de conteúdo arbitrário.

##### Retomada administrativa de `failed`

Operação de manutenção em ambiente do servidor por operador autorizado, com credencial operacional existente, sem nova role, serviço, endpoint ou concessão geral de SQL. Não depende de `retry_job_v2` para `failed`.

1. Receber somente `job_id`/`receipt_id` e motivo administrativo em enum. Na mesma transação, travar o job com `SELECT … FOR UPDATE` e conferir nome exato `training.erasure.cleanup`, fila `erasure`, estado `failed`, envelope válido e recibo correspondente. Não aceitar payload arbitrário nem alteração de owner, versão, fila, tarefa ou alvos. Job desconhecido, `doing`, `todo` ou `succeeded` é recusa ou resultado já existente, nunca conversão forçada.
2. Enfileirar novo cleanup pelo defer existente na mesma conexão, copiando e validando payload, `receipt_id` e locks `erasure:<receipt_id>`. O novo job começa com zero tentativas: novo ciclo explícito limitado, sem zerar tentativas automaticamente em loop. Outro `todo` com o mesmo `queueing_lock` causa aborto e conflito sanitizado; o `failed` é preservado.
3. Só depois do enqueue, remover o `failed` antigo e seus eventos na mesma transação com o DELETE de fila já concedido, e confirmar commit. Falha reverte tudo e preserva o job/payload original. Invocações concorrentes serializam pelo lock e apenas uma troca é confirmada. O recibo nunca é alterado ou apagado. Após commit, emitir evento com `receipt_id`, jobs antigo/novo e categoria, sem alvo bruto.
4. Executar o worker existente sem sessão do titular; purgar o novo job somente após `succeeded`. Alerta de `failed` e recuperação de heartbeat continuam separados. O comando não retoma outras tarefas arbitrariamente. A restrição é da ferramenta operacional e do acesso do operador, não uma alegação de ACL de banco por tarefa; não se acrescenta função `SECURITY DEFINER` nem privilégio `EXECUTE`.

#### 6.6 Retenção nos backups

- Os backups cifrados (`age`) do Postgres e dos snapshots do Qdrant seguem a retenção do runbook, `BACKUP_KEEP_DAILY=7` e `BACKUP_KEEP_WEEKLY=4` (`docs/operacao/deploy.md`). Um dado apagado sai de todos os backups em **até 4 semanas e alguns dias**. Até lá ele existe só de forma cifrada, sem acesso da aplicação, e o runbook informa esse prazo ao titular.
- **Dados da fila no backup**: o backup PostgreSQL inclui cleanup pendente ou `failed`, cujo payload mínimo ainda contém IDs operacionais. Esses dados seguem a mesma retenção cifrada dos backups; a purga do payload ativo não remove cópias antigas antes dessa expiração. Recibos e logs sanitizados permanecem após a purga.
- **Fonte dos recibos na restauração**: preservar antes do restore os recibos de `erased_at` posterior à data do backup, obtidos da instância atual ou de exportação/cópia/backup mais recente de `erasure_receipt`. O dump antigo não contém esses recibos nem os jobs criados depois dele. `receipt_id` comprova exclusão PostgreSQL, não término Qdrant.
- **Reaplicação isolada**: operador autorizado trabalha em pilha isolada, com a chave da aplicação, calcula os HMACs de `app_user.id` e `document_request.request_id` restaurados e compara com os recibos para localizar alvos. Antes de abrir tráfego, reaplica exclusões PostgreSQL ausentes por `erase_owner`/`erase_document` e cria a obrigação na mesma conexão/transação (§6.1). Para recibo já presente, localiza/retoma cleanup existente e executa varredura idempotente dos alvos restaurados, sem repetir cascata indevidamente. Restaurar Qdrant segue os filtros do §6.5. Duplicidade idempotente de tarefa é aceitável; perda de obrigação não.
- **Condição para reabrir tráfego**: drenar ou resolver as obrigações restauradas, inclusive `failed` e `doing` órfãs, com retomada administrativa e heartbeat (§6.5). Sem fonte de recibos recentes, chave ou prova da limpeza Qdrant, manter tráfego fechado. O runbook registra o que foi reaplicado por `receipt_id` e contagens, sem exportar IDs brutos em relatório.

**Fontes**: PostgreSQL 17, [SET CONSTRAINTS](https://www.postgresql.org/docs/17/sql-set-constraints.html) (modo imediato retroativo e controle de constraint triggers), [Overview of Trigger Behavior](https://www.postgresql.org/docs/17/trigger-definition.html) (gatilhos AFTER por linha ao fim do comando e rollback conjunto); PostgreSQL 17, *CREATE FUNCTION*, seção "Writing `SECURITY DEFINER` Functions Safely" (`search_path` fixo com `pg_temp` por último, `REVOKE EXECUTE … FROM PUBLIC`), <https://www.postgresql.org/docs/17/sql-createfunction.html>; PostgreSQL 17, *System Administration Functions* (`set_config` com `is_local`), <https://www.postgresql.org/docs/17/functions-admin.html>; EDPB, *Guidelines 02/2025 on processing of personal data through blockchain technologies* (eliminação e o limite da destruição de chave); Lei nº 13.709/2018 (LGPD), art. 16 e art. 18, IV e VI; OWASP ASVS 5.0, V14.2; `evidencias/T-042/owasp-asvs-l2.md` (ASVS-04).

## Alternativas consideradas

| Opção | Por que não |
| --- | --- |
| Manter um papel só (situação atual) | é o achado S8: comprometer a `api` ou o `worker` desliga as invariantes do banco |
| Um papel de execução por app (`training_api` e `training_worker`) | estreita mais (a `api` não precisaria de `fetch_job` nem de escrever o canônico), mas a `api` e o `worker` rodam a mesma base de código e os mesmos pacotes de domínio (ADR-0010), na mesma VM e zona de confiança, e o worker escreve quase tudo que a api escreve; dobra senhas, matriz e provas. Fica como evolução se a `api` ganhar superfície própria que justifique |
| `SECURITY DEFINER` nas funções da fila e dos protocolos, com o papel de execução sem DML direto | muda o esquema vendorizado da Procrastinate e cada função `SECURITY DEFINER` vira superfície de escalada (`search_path`, argumentos); exige reescrever o acesso a dados como funções |
| Row-Level Security por `owner_id` | protege isolamento entre donos, não as invariantes de gatilho do S8; o isolamento já é feito no SQL das apps; pode vir numa mudança própria |
| Grants por `ALTER DEFAULT PRIVILEGES` amplos (todo DML em toda tabela nova) | concede `DELETE`/`UPDATE` em tabelas imutáveis e em tabelas futuras sem decisão; a matriz explícita com verificação no `migrate` faz uma tabela nova sem decisão falhar alto |
| Migrações rodando como superusuário | o superusuário passaria a viver em mais um serviço; o dono do esquema basta para tudo o que as migrações fazem (o `CREATE EXTENSION IF NOT EXISTS plpgsql` do esquema da Procrastinate é inofensivo porque a linguagem já vem instalada) |

## Consequências

- Um comprometimento da `api` ou do `worker` fica limitada ao DML da matriz: não desliga gatilhos, não apaga histórico imutável, não muda esquema. Continua podendo enfileirar tarefas registradas e escrever dados de qualquer dono, o que os testes de isolamento por dono e a revisão de segurança continuam cobrindo.
- Toda migração nova que cria tabela ou função precisa atualizar a matriz de grants na mesma mudança; a verificação do `migrate` e o teste da prova do DEP-BD-001 falham se faltar. Isso entra nas instruções do papel `rag-backend` (dono das migrações) pela mudança que arquiva este delta.
- O backup é feito com o papel de migração (dono de tudo, sem superusuário). Na restauração, o script de inicialização recria os papéis antes do `pg_restore`. O `pg_restore` roda com `--no-owner --no-acl`, e o `migrate` reaplica e verifica os grants (design da mudança, §9).
- Bancos de desenvolvimento existentes continuam com o papel único; produção nasce com os três papéis. Passar um banco existente para este modelo é `REASSIGN OWNED BY <papel antigo> TO training_migrator` seguido do `migrate`, descrito no runbook.
- `APP_POSTGRES_USER`/`APP_POSTGRES_PASSWORD` continuam sendo as variáveis que as apps leem; em produção elas recebem o papel de execução. O `migrate` recebe as credenciais do papel de migração pelas mesmas variáveis no seu próprio ambiente. Nenhuma mudança de código é necessária nas apps.
