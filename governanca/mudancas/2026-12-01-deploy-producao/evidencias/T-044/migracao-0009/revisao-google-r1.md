# T-044 — revisão independente Google da migração 0009 R1

**Falhou**, recorte isolado DEP-LGPD-001. Revisor Google/Antigravity `ctx_459270afc964`, mensagem `msg_3719a1508425`; autor OpenAI/Codex `ctx_7b4b07373baa`. A revisão foi somente por inspeção e não repetiu as sondas. Os dois resultados históricos PostgreSQL permanecem separados; o exit 0 parcial não elimina os achados.

| Achado | Severidade | Evidência | Condição de correção |
| --- | --- | --- | --- |
| Ordem de locks da exclusão diverge da ordem comum de ingestão/chat | Alta | `0009_erasure.py:219–224,165`, `repository.py:610–643`, `chat.py:127–129` | Seguir a ordem canônica de aquisição dos locks compartilhados no escopo real; manter a ordem filho→pai das exclusões e o isolamento por titular. Provar o contrato de ordenação defensivamente, sem fabricar/induzir deadlock. |
| Pedido ativo de mesmo conteúdo pode ainda não ter `document_version_id` | Alta | `0009_erasure.py:198–208,287–291` | Identificar o escopo ativo por titular e hash real da versão; recusar processamento com `55006` antes de alterar dados, sem englobar titulares/hash não relacionados nem ampliar o escopo dos pedidos removidos. |

Assinaturas e propriedade das funções, `SECURITY DEFINER`, `search_path`, revogação de `PUBLIC`, recibo HMAC, eventos diferidos, downgrade, metadados e `WORKER_REVISION` foram considerados conformes por inspeção. A revisão pede retificar ambos os achados antes de grants/migrate. Commit como papel de execução, retomadas/retries, fila/API, Qdrant e os oráculos históricos de cabeça 0008 não foram aprovados por esse parecer. Não houve aceite integral nem aprovação humana G3/G4.
