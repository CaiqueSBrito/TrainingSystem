# T-045 · Complemento da focal R6 com libpq

Despacho Orca `ctx_23dd35dd4d1f`, rag-backend OpenAI. DEP-LLM-001, complemento técnico da ordem humana “Faça então”. O [registro anterior](../focal-r6-snapshot-release/relatorio.md) continua com exit 1, 34 coletados e zero corpos executados por falta de libpq no Ubuntu.

| Verificação | Status | Resultado |
| --- | --- | --- |
| Snapshot, casos e evidência anterior | Passou | Os 74 arquivos da cópia seletiva corresponderam ao manifesto anterior. As quatro entradas do manifesto R6 e os quatro hashes de produto conferiram. Os 11 arquivos de evidência do despacho anterior e os 40 registros de preservação dos dois checkouts foram verificados antes e depois. [Snapshot](snapshot.sha256) · [Execução](execucao.jsonl) |
| Import e sondas no executor definitivo | Passou | A imagem local `pgvector/pgvector:pg16`, ID `sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f`, carregou `psycopg` 3.3.9 com backend Python e `pq.version() == 180007`. A conexão pelo engine real consultou `r6_admin` como `r6_owner` em `127.0.0.1`. O Qdrant respondeu HTTP 200 em `/readyz`. |
| Isolamento | Passou | Preflight e pytest registraram o mesmo executor, UID/GID 1000 e os mesmos namespaces de montagem e rede. O namespace de rede era distinto do host. Somente `lo`, zero rotas IPv4 e zero bindings no host. |
| Coleta | Passou | Uma invocação, quatro instâncias de E10 e 30 de referências, nos mesmos dois arquivos R6. [Invocação](invocacao-pytest.json) · [Seleção](selecao.tsv) |
| Processo pytest | Falhou | Exit 1. Todas as 34 preparações falharam com `IngestionStageError` na ingestão inicial da fixture `sandbox`; 34 encerramentos passaram. Zero corpos de teste foram chamados. |
| Prova defensiva de integração E8–E10 | Bloqueado | A preparação chegou à ingestão depois da criação dos bancos e coleções descartáveis e da migração, pela ordem da fixture. A execução parou antes de exercitar o transporte, o dublê do juiz ou as asserções R6. |
| Limpeza | Passou | Zero bancos de fixture e zero Qdrants ativos antes da remoção do PostgreSQL e do executor. Nenhum contêiner restou com o rótulo exclusivo da execução. Diretório temporário removido. |
| Baseline vulnerável, fixture cruzada R4, R5, focais históricas, suíte, RAGAS e G4 | Não executado | Este despacho abrangeu somente os dois arquivos R6 no snapshot pós-transporte. |

## Procedimento e limites da evidência

O checkout principal e o worktree estavam no HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. O controlador copiou os 74 arquivos do checkout principal para um diretório temporário fora dos checkouts e montou a cópia, o interpretador Python 3.13.18 e os pacotes da venv existente em somente leitura. O runner confirmou 45 origens de módulos próprios no preflight e 41 na execução. O SHA-256 de `snapshot.sha256` é `85783de2d13f7e1db1523aeb6964083975bc764c0a286b8bec488652a094d239`. O SHA-256 do manifesto da rodada anterior é `542316827e90cef3371edeb6d5266c4d2c3ec574c95b0fe5ce657abdfc0ffec7`.

O executor usou a imagem por ID, com entrada explícita, raiz somente leitura, ambiente limpo, zero capacidades efetivas e `no-new-privileges`. PostgreSQL 17.11 e Qdrant 1.20.2 usaram imagens já locais e armazenamento temporário, ingressaram no namespace `--network none` do executor e ficaram fora da rede do host. O socket privado admitiu só o conjunto de operações Docker da fixture para os Qdrants da própria rodada. A única exceção acrescentada à guarda de subprocessos foi `/sbin/ldconfig -p` com ambiente fixo, leitura usada pelo `ctypes` para localizar libpq. Não houve montagem de `.env` real, do checkout ou do socket Docker no executor. Não houve build, pull, instalação de dependências, chamada externa ou acesso a serviços compartilhados.

A partir da raiz do worktree, a execução registrada foi:

```bash
set -o noclobber
evidencia=governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/focal-r6-snapshot-release-libpq
"$evidencia/executar.py" > "$evidencia/execucao.jsonl"
```

A falha em `test_chat_integration.py:113` entrou por `training_ingestion/core.py:335` e saiu em `training_ingestion/protocol.py:110`. Essa linha traduz a exceção de origem e suprime seu encadeamento. O registro sanitizado anotou uma recusa adicional de subprocesso, sem evidência que a vincule causalmente à falha de ingestão. A causa subjacente permanece indeterminada. O resultado foi preservado e o pytest não foi repetido.

Worktree repassado ao R5 após a prova, com produto, casos e evidência anterior preservados. A revisão independente Google deste complemento segue pendente. Nenhum gate foi registrado.
