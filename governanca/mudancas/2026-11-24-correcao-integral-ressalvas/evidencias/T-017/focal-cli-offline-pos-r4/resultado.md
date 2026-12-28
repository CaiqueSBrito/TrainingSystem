# T-017 — Focal offline CLI após R4

Status: **Passou**.

Execução única do nó `evals/tests/test_ressalvas_runner.py::test_cli_help_schema_and_preflight_dry_run_without_llm`, no snapshot fixado, sem alterar produto, asserções, casos ou arquivos congelados: {'tests': 1, 'failures': 0, 'errors': 0, 'skipped': 0}, exit 0.

Ambiente criado por lista branca, sem credenciais reais e sem ler o `.env` local; HOME temporário, cwd sem `.env`, importações do snapshot, rede/DNS bloqueados e zero tentativas de rede. A configuração sintética de `.env.test` foi produzida pelo caso original, sem edição. Nenhum serviço PG/Qdrant ou modelo foi iniciado. Todos os hashes de fonte permaneceram iguais.

A focal prova o isolamento necessário ao caso CLI; **a R4 permanece Falhou (569/3)**. Não altera o diagnóstico desconhecido de only_suspects nem os HTTP 503 observados em A04/A08; não houve corpus, only_suspects, RAGAS ou nova suíte. Não há fechamento de EVAL-INT-001 por composição de rodadas.

Manifesto, saída, JUnit e verificações de isolamento preservados nesta pasta; harness externo documentado em `harness-offline.txt`. Diretório temporário próprio removido após a coleta. Sem commit ou deploy.
