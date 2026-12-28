# T-045 · Focal defensiva R6 no snapshot pós-transporte

Executor OpenAI, papel rag-backend, despacho Orca `ctx_5cc40b9c83db`. Complemento técnico de DEP-LLM-001 no escopo da ordem humana “Faça então” registrada na T-045. Esta evidência segue para revisão independente Google.

| Verificação | Status | Evidência |
| --- | --- | --- |
| Identidade do produto pós-transporte e do pacote R6 | Passou | Os quatro hashes de produto solicitados e as quatro entradas do manifesto R6 conferem no checkout principal. A cópia seletiva de 74 arquivos, incluindo o manifesto de prompts, conferiu antes e depois. Os 40 registros de preservação dos dois checkouts também conferiram ao final. [Snapshot](snapshot.sha256) · [Execução](execucao.jsonl) |
| Isolamento do procedimento e sondas dos serviços | Passou | Namespace Docker exclusivo com interface `lo`, sem rota IPv4 ou portas publicadas no host. PostgreSQL 17.11 respondeu à sonda autenticada. Qdrant respondeu HTTP 200 em `/readyz` na porta efêmera do preflight. |
| Coleta focal | Passou | Uma invocação coletou 4 instâncias de E10 e 30 de referências, todas nos dois arquivos R6. [Seleção](selecao.tsv) |
| Processo pytest | Falhou | Exit 1, 34 erros de preparação na fixture `sandbox`, 34 encerramentos sem falha e zero corpos de teste chamados. [Registro sanitizado](execucao.jsonl) |
| Integração atual de E8–E10 com PG/Qdrant | Bloqueado | O `psycopg` não carregou `libpq.so.5` na imagem Ubuntu usada pelo executor. A falha aconteceu na criação do engine SQLAlchemy, antes de conectar os casos ao banco, antes da migração e antes de exercitar o dublê de transporte. [Diagnóstico](diagnostico-libpq.txt) |
| Limpeza e preservação | Passou | A sonda e as duas instâncias de Qdrant das fixtures foram removidas pelo controlador. A remoção do executor e do PG foi verificada pelo identificador exclusivo do despacho local. A listagem final do rótulo ficou vazia e o diretório temporário foi removido. |
| Baseline anterior, fixture cruzada R4, R5, focais históricas de 181 e 8, suíte e validador | Não executado | Escopo restrito à única focal dos dois arquivos R6. Os módulos auxiliares forneceram funções e fixtures; seus casos ficaram fora da coleta. |
| Aceitação remota, RAGAS, G3 e G4 | Não executado | A autorização desta rodada cobre a prova técnica local. |

## Identidade, procedimento e isolamento

O checkout principal forneceu os bytes de produto e teste em `/home/caique-brito/Documentos/Caique/Training System`, branch `main`, HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. As alterações fora de commit foram identificadas por SHA-256. A árvore parcial no worktree também tinha esse HEAD e recebeu somente esta pasta de evidências. As origens absolutas, os hashes e os módulos carregados constam nos registros JSONL. A montagem do snapshot foi somente leitura sobre uma cópia seletiva em `/tmp`, fora dos dois checkouts. O preflight confirmou 45 origens próprias e o pytest confirmou 40, todas nessa cópia. O interpretador Python 3.13.18 e `site-packages` foram montados separadamente em somente leitura. O runner usou `-ISB`, lista de origens explícita e autoload de plugins desativado. Arquivos `.pth` do ambiente existente ficaram inativos.

O controlador usou o Docker local apenas para orquestrar contêineres novos, com imagens já presentes e fixadas por ID, `--pull=never` e armazenamento em tmpfs nos serviços. O processo de teste entrou no contêiner executor sem privilégios, com raiz somente leitura, ambiente limpo, sem montagem dos checkouts, do diretório pessoal real ou do socket do Docker. Os serviços ingressaram no namespace `--network none` do executor. Os três processos tiveram o mesmo identificador de namespace, distinto do host. A ausência de interface externa impediu tráfego até provedores ou instâncias compartilhadas. O runner acrescentou um bloqueio de aberturas `.env`, subprocessos fora da cadeia da fixture, conexões fora de loopback e resolução externa. O registro reteve duas recusas de subprocesso e nenhuma recusa de conexão ou resolução de nomes. O PostgreSQL usou um usuário, banco e senha gerados para a rodada. A senha não foi registrada.

O [cliente Docker da fixture](docker) encaminhou pelo socket Unix privado exclusivamente as operações esperadas de criação, consulta da porta e remoção do Qdrant descartável. O controlador manteve a lista de IDs sob sua própria gestão. O pedido literal da fixture para publicação em porta efêmera foi atendido com um listener Qdrant real em porta efêmera no loopback **do namespace isolado**. O cliente devolveu esse endereço a `docker port`; não houve publicação no host. A sonda usou o mesmo caminho da fixture. Usuários, portas e endpoints preexistentes ficaram fora dos comandos.

## Comandos e diagnóstico

Comandos a partir da raiz do worktree. Os registros têm nomes de testes, tipos de exceção e caminhos com linha; mensagens de exceção, argumentos, logs de aplicação e dumps de configuração foram descartados.

```bash
evidencia=governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/focal-r6-snapshot-release
"$evidencia/executar.py" --preflight-only > "$evidencia/preflight-inicial.jsonl"
"$evidencia/executar.py" > "$evidencia/execucao.jsonl"
"$evidencia/diagnosticar-libpq.sh" > "$evidencia/diagnostico-libpq.txt"
```

O primeiro preflight parou com `PermissionError` ao tentar verificar `.env` dentro de `/root` no executor sem privilégios. O roteiro passou a verificar a inacessibilidade desse diretório e as montagens somente leitura. Esse preflight não chamou pytest. Na invocação seguinte, a coleta dentro do namespace ficou limitada a estes caminhos com os plugins `terminal` e `cacheprovider` desativados:

```text
packages/generation/tests/test_e10_isolation_t045_r6.py
packages/generation/tests/test_ref_isolation_t045_r6.py
```

O diagnóstico posterior usou somente importação local em contêineres `--network=none`, sem carregar produto ou casos. A venv tem `psycopg` 3.3.9 e não inclui os módulos `psycopg_c` e `psycopg_binary`. Na imagem Ubuntu 24.04 usada pela focal, falharam a abertura de `libpq.so.5` e a importação de `psycopg.pq`. Em `pgvector/pgvector:pg16`, imagem já local fixada por ID no script de diagnóstico, carregaram a biblioteca e o backend Python de `psycopg.pq` com a mesma venv. Uma futura execução autorizada pode usar essa imagem como base do executor, com entrada explícita, armazenamento temporário para o volume padrão e as mesmas verificações de rede e origem. A focal não foi repetida. A interação entre o transporte atual e o dublê original segue sem resultado.

Os arquivos históricos e a tarefa permanecem byte a byte como estavam. Sem alteração de produto ou casos, dependências, chamada real, pagamento, publicação, commit ou deploy. A evidência histórica R6 continua vinculada ao seu snapshot.
