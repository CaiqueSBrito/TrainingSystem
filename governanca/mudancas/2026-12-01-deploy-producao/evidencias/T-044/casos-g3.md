# T-044 — casos propostos para G3

Estado: **Não executado**. Preparado em 2026-12-03, conforme `msg_bcaa0b767eb9`; aguarda aprovação humana dos casos e enquadramento do escopo. Este arquivo é a especificação dos casos, não uma suíte pytest nem prova de implementação. Não houve execução, exclusão, edição de casos congelados ou código de aplicação.

Fontes: DEP-LGPD-001, ADR-0020 §6.1–6.6 e reavaliação Google `reavaliacao-adr-google.md`. A aprovação técnica da ADR não substitui G3.

## Ambiente e oráculos comuns

- Prova futura exclusivamente em banco e coleção Qdrant descartáveis, com titulares sintéticos A e B; nunca apagar dados do ambiente compartilhado. Papéis isolados equivalentes a `training_migrator` e `training_app`, com nomes únicos e atributos/grants reais de produção. Preparação e inspeção privilegiadas não contam como execução pelo papel da aplicação.
- Fazer as chamadas das funções por conexão autenticada como papel de execução, comprovar `session_user/current_user`, finalizar COMMIT/ROLLBACK real e conferir o resultado por outra conexão. Um retorno da função sem commit não prova exclusão.
- Construir dados válidos pelos protocolos existentes: pedidos pendentes com bytes, recusados/falhos sem versão, versões prontas com chunks, canônico/spans, proveniência, embeddings, auditoria com autorreferências, estado operacional e turnos completos com candidatos, citações, itens, chamadas/reparos, tentativas, veredictos e continuação. Usar pelo menos dois pedidos de A para uma mesma versão, outra versão independente de A e a mesma origem/conteúdo sob B.
- Comparar snapshots antes/depois das tabelas da cascata da ADR §6.3, sessões, fila e pontos dos dois donos. Verificar ausência física, não apenas invisibilidade pela API. Recibo é a única persistência intencional da operação; tentativas em HMAC seguem a janela de purga da ADR §6.5. Sem chamar modelos pagos.
- Qdrant e Postgres reais na prova de persistência. Injeções controladas de falha/concorrência ficam restritas aos arquivos novos de teste; não substituir persistência por mock nem considerar contagem de chamadas como prova da exclusão.

## API e exclusão pelo titular — DEP-LGPD-001

| Caso | Dado / Quando | Então |
| --- | --- | --- |
| API-01 | A autenticado, CSRF válido e senha atual no corpo chama DELETE `/documents/{pedido_id}` de versão pronta | Sucesso somente após commit e duas varreduras Qdrant confirmadas; somem a versão, todos os pedidos de A ligados a ela, bytes, chunks, estado de ingestão, canônico, auditoria e turnos ligados por candidato **ou** citação, inclusive filhos e continuações. Outro documento/turno independente de A e todos os dados de B permanecem. GET do pedido retorna 404; recuperação/chat não produz fontes da versão apagada. |
| API-02 | A apaga pedido sem versão, parametrizado em pendente com bytes, recusado e falhou | Apaga somente esse pedido e seu conteúdo; commit válido; outros pedidos e pontos preservados. |
| API-03 | B com CSRF e senha válidos pede exclusão do pedido de A, comparado com UUID inexistente | Mesmo 404 e mesmo corpo genérico nos dois casos; nenhum dado, ponto, job ou recibo novo para A; nunca usar dono recebido no corpo. |
| API-04 | DELETE nas duas rotas sem sessão, com sessão inválida, expirada ou revogada | 401; nenhum efeito nos dados, fila, Qdrant e recibos. |
| API-05 | DELETE nas duas rotas com CSRF ausente, inválido ou de outra sessão; origem proibida | 403 conforme proteções existentes, antes de qualquer efeito; nenhum segredo no erro/log. |
| API-06 | DELETE nas duas rotas com senha atual errada, ausente ou corpo inválido | Recusa sem efeito; senha errada segue o contrato de reautenticação existente e corpo inválido a validação da API; nunca verificar apenas presença da senha. Incluir senha alterada em outra sessão antes da exclusão. |
| API-07 | A tem documentos em todos os estados, histórico e múltiplas sessões; pede DELETE `/users/me` com CSRF e senha atuais | Após commit e limpeza Qdrant não sobra dado de A nas tabelas da cascata nem job associado; todas as sessões deixam de autenticar, login antigo falha e cookie é limpo; B permanece íntegro. Sem ponto de A na coleção, incluindo versão órfã de pedido. |
| API-08 | A tenta excluir pedido processando, outro pedido da mesma versão processando ou conta com qualquer pedido processando | 409 com mensagem da ADR; sem exclusão Postgres nem recibo. Verificar estado antes de remover pontos quando possível; não declarar atomicidade entre serviços caso uma varredura já tenha ocorrido. |
| API-09 | Falha de reautenticação ou autorização, e sucesso das duas rotas | Respostas privadas sem cache; logs não contêm senha, cookie, CSRF, e-mail, identificadores brutos nem conteúdo; sucesso produz evento com receipt_id correspondente ao recibo efetivamente commitado. |

## Banco, privilégios e constraints — ADR-0020 §6.4

| Caso | Dado / Quando | Então |
| --- | --- | --- |
| BD-01 | Papel de execução tenta DELETE direto em cada tabela protegida, com sinal vazio e com `set_config('training.erasure', A, false)` | 42501 ou 23514; nenhuma exclusão. Também não pode ler/escrever recibo nem desligar gatilhos. UPDATE/TRUNCATE continuam recusados, inclusive como dono do objeto com sinal definido. |
| BD-02 | `erase_document(B, pedido_A, HMACs válidos)` e pedido inexistente; `erase_owner` de dono inexistente | P0002 indistinguível e nenhum efeito/recibo; aplicação traduz para 404. |
| BD-03 | Cada função chamada como training_app, parametrizada por pendente/bytes, terminal e pronto com canônico/spans | Função retorna UUID do recibo, sinal já vazio; COMMIT do chamador passa; segunda conexão confirma cascata e recibo. Não executar outros DML depois do retorno na mesma transação. |
| BD-04 | Mesmos dados de BD-03; chamada válida seguida de ROLLBACK explícito | Segunda conexão encontra todos os dados anteriores e nenhum recibo novo. Próxima transação inicia sem sinal residual e com constraints INITIALLY DEFERRED. |
| BD-05 | INSERTs válidos de pedido/bytes e canônico/spans antes da função, na mesma transação exclusiva | Eventos pendentes são drenados com sinal vazio; cascata passa, sinal termina vazio e COMMIT passa para as duas funções. |
| BD-06 | Partição canônica incompleta ou pedido com bytes/hash/tamanho inconsistentes criados antes da chamada, com sinal falsificado pelo chamador | Conferência retroativa falha com 23514 antes da cascata; ROLLBACK conserva dados pré-transação e não grava recibo; não contornar validação por pais já apagados. |
| BD-07 | Papel de execução apaga diretamente bytes de pedido ativo, com e sem sinal falsificado | Integridade recusa no SET CONSTRAINTS/COMMIT com 23514 e rollback restaura bytes; exceção para pedido ausente nunca aceita eventos INSERT/UPDATE. |
| BD-08 | Falha controlada após exclusões parciais da cascata, antes do recibo | ROLLBACK reverte todas as exclusões e recibo; sinal e modo das constraints não escapam. Na próxima transação upload e canônico válidos podem ser completados antes do commit; inválidos continuam falhando no commit. |
| BD-09 | Ambos os caminhos com autorreferências de auditoria e reparos de chamadas e turnos ligados por candidato apenas/citação | Exclusão obedece filhos antes dos pais, sem violação de FK; remove todo o conjunto ligado e preserva os não ligados; counts coincide com diferença real por tabela. |
| BD-10 | Cada argumento HMAC inválido (tamanho, maiúsculas, caractere não hexadecimal e NULL), para ambas as funções | 22023 e nenhum efeito; HMAC válido é SHA256 hexadecimal com secret e rótulos distintos da ADR. Recibo contém somente UUID próprio, scope, HMACs, UTC e contagens; sem owner/request ID, e-mail, arquivo ou texto em claro. Target NULL apenas para owner. |
| BD-11 | Inspeção de catálogo e tentativas de mutação do recibo | Duas assinaturas exatas, dono migrator, prosecdef e search_path `pg_catalog, public, pg_temp`; funções qualificam objetos; nenhum outro SECURITY DEFINER. PUBLIC/papel estranho sem EXECUTE, app sem DML/SELECT no recibo; recibo recusa UPDATE/DELETE/TRUNCATE sem exceção. |
| BD-12 | Migração/grants aplicados duas vezes em banco descartável; corrupção isolada de assinatura, dono, search_path, EXECUTE, prosecdef ou função privilegiada adicional | Configuração correta passa e é idempotente; cada adulteração faz verificador de migrate falhar. Recibo é decisão explícita sem privilégio e tabela nova não enquadrada continua falhando. |

## Jobs, concorrência e Qdrant — ADR-0020 §6.5

| Caso | Dado / Quando | Então |
| --- | --- | --- |
| CQ-01 | Pedidos pendentes com jobs aguardando e exclusão válida de documento/conta | Cancelamento ocorre na transação antes da função; após commit, linhas dos jobs/eventos associados são removidas; jobs de B e periódicos preservados. Rollback Postgres também reverte cancelamento. |
| CQ-02 | Worker tenta adquirir pedido durante exclusão; job já retirado da fila referencia pedido apagado | Locks ordenam as operações: se processando, exclusão recebe 409; se exclusão venceu, worker termina sem efeito e sem recriar pedido, versão, chunks ou pontos. Se exigir edição em apps/worker, parar para extensão de escopo. |
| CQ-03 | Upload, ingestão ou gravação de chat do mesmo dono concorre com exclusão, usando conexões reais e barreiras determinísticas | Nenhuma linha/ponto órfão sobrevive ao sucesso; referências não ressuscitam conteúdo; dados de B seguem disponíveis. Provar a coordenação de locks em código, não presumir que FOR UPDATE sozinho bloqueia toda inserção. |
| CQ-04 | Coleção contém pontos de A e B com mesma versão/conteúdo e pontos sem pedido de A | Documento usa filtro conjuntivo owner_id + document_version_id; conta usa owner_id. `wait=true` nas duas varreduras; inspeção por scroll confirma que só alvos desapareceram. |
| CQ-05 | Indexação concorrente grava ponto entre a primeira varredura e commit | Segunda varredura remove o ponto antes de indicar sucesso; nenhuma indexação tardia pode recriá-lo depois da resposta. |
| CQ-06 | Primeira remoção Qdrant falha | Não chama cascata/commit de exclusão nem cria recibo; responde falha sem anunciar sucesso; retry idempotente não atinge B. |
| CQ-07 | Primeira remoção passa, função/commit Postgres falha | Postgres mantém dados e nenhum recibo; Qdrant pode ficar sem resultados conforme ADR, sem alegar rollback distribuído. Nova solicitação inteira completa a exclusão sem afetar B. |
| CQ-08 | Commit passa e segunda varredura ou limpeza posterior de jobs falha | Não anunciar exclusão concluída; recibo commitado preservado e falha operacional explícita, sem log de sucesso falso. Demonstrar recuperação idempotente mesmo após remoção do pedido/usuário e revogação da sessão; se o contrato da ADR não permitir concluir recuperação, registrar bloqueio e pedir decisão antes de implementar. |

## Restauração e evidência futura

| Caso | Dado / Quando | Então |
| --- | --- | --- |
| RS-01 | Backup antigo com A e B, exclusão posterior de A e exportação recente de recibos preservada; restore em pilha isolada | Operador compara HMACs com a chave fora do banco, reaplica exclusões Postgres/Qdrant e confere ausência antes de reabrir tráfego; B preservado, sem identificadores brutos em logs. |
| RS-02 | Mesma restauração sem fonte recente de recibos, chave ou etapa de reaplicação | Restauração não é considerada apta a abrir tráfego; falha fechada documentada. Backup antigo sozinho não prova respeito a exclusões posteriores. |
| RS-03 | Runbook e comunicação de retenção | Prazo documentado de até 4 semanas e alguns dias; aplicação não oferece acesso aos backups cifrados; não alegar eliminação imediata desses backups. |

## Próximo gate

G3 humano: aprovar estes cenários e a divisão de escopo em `plano-escopo-g3.md`. Antes de implementação de produto, materializar os casos aprovados em arquivos pytest novos e registrar seus hashes para congelamento, com aprovação dos arquivos executáveis pelo coordenador/humano conforme pipeline. Nenhum teste aprovado existente será editado. Todos os casos acima permanecem **Não executado**; a prova focal única só será planejada depois de G3 e da integração entre papéis.
