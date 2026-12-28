# T-017 — integração do runner focal, somente offline

Despacho `ctx_1df52a7a3fa1`, tarefa Orca `task_e7754c6d5fa1`, executor OpenAI, 2026-12-11. A instrução recebida registra aprovação Google `ctx_5eceaafeb91d` da focal anterior; essa aprovação não é atribuída automaticamente a esta integração. **Pacote entregue para revisão independente, sem execução real.**

## Resultado

**Passou** — 23 cenários em `run-3` (56,93 s), mais dois casos novos focais em `run-4` (5,01 s), total de **25 cenários distintos**. Os testes usam o snapshot original, rede bloqueada antes dos imports, dados/chave sintéticos e subprocessos finitos. Não houve GET/POST real, sonda real, inferência paga ou alteração de casos/produto/dependências.

**Passou** — preservados os 180 arquivos históricos inventariados; snapshot com 301 fontes conferidas antes/depois; observador V2 copiado byte a byte com SHA-256 aprovado `67d6471871683301eac205a6a71d6227b1c4c4c5df8fc2684fccf106c8fff75e`. `execution_guard.py` é idêntico à versão já revisada. Evidência em `integridade-final.json` e `historico-antes.json`.

**Passou** — `budget-history.json` reconcilia os dois ledgers reais existentes: **US$ 0,00000050**, sem reserva histórica pendente; gasto novo **US$ 0**. Nenhum ledger sintético foi incorporado à história financeira real: os arquivos de teste ficam em diretórios temporários e seus resultados são preservados como JSON de simulação, sem o nome canônico `ledger.jsonl` sob T-017.

## Integração entregue

`runner.py` integra `ExclusiveSession`, `FinancialHarness`, preflight e o observador aprovado. O CLI padrão somente gera plano local (`plano-only-suspects.json` e `plano-corpus.json` foram gerados sem rede); não lê `.env`, não inicia serviço e não instala a guarda de envio nesse caminho. A execução real tem ramo explícito `--execute-reviewed`, reservado a novo despacho autorizado depois da revisão; **esse ramo não foi acionado com rede ou credenciais reais**.

No ramo preparado para execução futura, o runner:

1. Confere hashes do snapshot e do observador; exige diretório novo de evidência dentro da raiz T-017 e confirmação de exclusividade operacional.
2. Adquire o lock global por raiz T-017 **antes** de ler `.env`, abrir ledger, iniciar preflight/serviços ou transmitir. O ambiente do processo de execução é reduzido à lista permitida; os parâmetros canônicos do juiz são conferidos pelo mesmo fingerprint do snapshot e `attempts=1`.
3. Extrai o snapshot sem alteração, confere as 301 fontes e a origem de import. Reconcilia todo o histórico, incluindo reservas abertas, sem reiniciar o teto de US$ 5.
4. Prepara/verifica metadados e `countTokens` em `v1alpha`; somente após sucesso habilita os limites na guarda. O ramo futuro inclui uma sonda única HTTP 200 antes da focal e contabiliza sua reserva/uso em ledger próprio sob o mesmo lock, somando ao total da focal; ela foi **somente simulada** no teste do runner completo.
5. Executa **um único nó exato** por invocação, `only_suspects` ou corpus, nunca a suíte de 572 nós. Instala/restaura a guarda externa e o escopo lógico apenas para a seleção correspondente. Carrega o observador por `-p t017_observer`, preservando seus bytes e seu comportamento original. Guarda exit do pytest, comando, JUnit, diagnósticos, custos, história reconciliada e manifesto mesmo em falha capturada.
6. A seleção corpus prepara Postgres próprio descartável; a fixture congelada mantém a responsabilidade pelo Qdrant próprio. Nenhum container foi iniciado neste despacho. Limpezas futuras se limitam aos recursos desse runner; não encerra processos alheios.

`FinancialHarness` mantém a prova de custo por janela completa: 1.048.576 tokens de entrada mais até 65.536 tokens de saída/thinking, preços preservados, reserva máxima padrão de **US$ 0,360448** por chamada; faz medição e reconciliação novamente antes de cada admissão. Reserva incerta não é liberada. A prova não depende de subestimar schema/steering pela contagem duplicada. Timeout por request, timer de inferência e teto cumulativo anteriores foram preservados; o preflight acrescenta prazo duro de 45 s para suas duas operações.

## Três payloads idênticos, sem liberação de retries

`logical_calls.py` envolve externamente a entrada real `GeminiModels.judge_injection` somente no nó `only_suspects`. Cada entrada recebe um ordinal 1–3 e mantém um escopo em `ContextVar` até a saída da chamada. Um lock não bloqueante impede entradas simultâneas; a quarta entrada é recusada antes de qualquer medição/envio. Configuração e política de uma tentativa são verificadas a cada entrada.

Na fronteira HTTP, a guarda exige esse escopo e o `CallBudget` **real do snapshot**, com `attempts == 1`. O primeiro request válido consome o direito de envio lógico **antes da medição**. Um segundo request dentro do mesmo escopo é recusado, mesmo com corpo diferente e mesmo se houve 503, erro de contagem ou outra falha anterior. Não depende de `CallBudget.call_id`, ausente nesta versão congelada; o ordinal pertence ao wrapper externo e nunca vai para o prompt ou corpo HTTP.

O campo `logical_call` é ligado ao `call_id` financeiro no evento `admitted`, junto do SHA-256 original do request. Assim, os três hashes idênticos legítimos podem ter ordinais 1, 2 e 3, com uma tentativa cada, sem acrescentar tokens, headers, parâmetros ou marcadores ao request.

**O corpus continua com a identidade por SHA-256 do corpo.** `bind_logical(..., 'corpus')` não instala o wrapper, e uma repetição idêntica continua recusada na segunda chamada. `harness.diff` contém apenas o ponto de extensão da identidade e seu registro; reservas, medição, verificação de rota/timeout, bloqueio assíncrono, deadline e tratamento de uso não foram afrouxados.

## Provas pelo caminho do snapshot

- `run-3/results/native_three.json`, `native_three-junit.xml` e `native_three-pytest-capture.txt`: o runner executa o **nó original congelado**, sem editar seu corpo; os três chunks suspeitos chegam ao cliente real Gemini, ao import real do LiteLLM, à transformação Gemini e ao HTTPX, resultando em três admissões de mesmo hash e ordinais `[1, 2, 3]`. A fixture real de pacing de seis segundos é mantida. Somente a fixture autouse de infraestrutura Qdrant é substituída no plugin **de teste**, pois o nó não acessa esse serviço; todas as respostas HTTP são dublês exclusivos do arquivo de teste. O PASS desse nó é uma prova de integração offline, **não** uma avaliação real do juiz.
- `run-3/results/runner_full.json` e arquivos `runner_full-*`: exercitam o orquestrador `execute_prepared` completo, incluindo leitura de `.env` **sintético**, lock, reconciliação de cópias dos ledgers, extração/imports do snapshot, preflight, sonda **simulada**, instalação da guarda, execução do mesmo nó e manifesto final. As três chamadas têm o mesmo hash, ordinais distintos e configuração original. Os custos contidos nesse JSON são contabilidade **simulada**, não gasto real.
- `hidden_retry`, `changed_body_retry`, `retry_attempt_two`, `missing_scope`, `fourth_denied`: comprovam as recusas de envio adicional, inclusive reconstrução com outro corpo, tentativa explícita >1, ausência de escopo e quarta entrada. `run-4/results/retry_after_503.json` e `retry_after_count_error.json` acrescentam as recusas após falha de inferência e da medição; respectivamente um e zero envios de inferência simulada, sem nova medição no retry.
- `corpus_duplicate`: duas entradas reais com mesmo payload, somente a primeira admitida, segunda com `repeat_request_denied`. Não há exceção por conteúdo repetido no corpus.
- `process_lock`, `runner_lock_before_credentials`, `logical_concurrent`: segundo processo, runner concorrente e entrada lógica concorrente são recusados; o runner concorrente nem cria diretório/ledger nem lê ambiente. `history_balance`, `history_truncated`, `history_changed` cobrem carry sem dupla contagem, reserva aberta, histórico inválido e nova reserva detectada depois da medição, antes da inferência.
- `observer_failure` e `observer_existing_file`: o observador aprovado captura HTTP 503 **sintético**, sanitizado, e mantém pytest exit 1; arquivo existente provoca exit 4 antes de qualquer envio e permanece intacto. Não há `INTERNALERROR`, segredo sintético ou substituição do report.

Todos os dublês ficam em `test_*.py`; o runner não possui opção para injetá-los em execução real. Testes e artefatos finais indicam zero tentativa de socket/DNS e zero POST real.

## Preflight preparado, ainda não executado online

`preflight.py` permite exclusivamente GET do modelo exato em `/v1alpha/models/gemini-3.1-flash-lite` e a contagem correspondente por `_count(..., 'v1alpha')`; nenhum endpoint de inferência é chamado por essa função. Exige modelo/nome, janela de entrada e limite de saída exatos; alteração ou ausência bloqueia, sem fallback para `v1beta`. A contagem inicial usa um conteúdo mínimo sintético para verificar o endpoint; **cada envio real subsequente continua medindo seu próprio corpo nativo completo na guarda**, sem aproveitar a contagem mínima como prova de custo do corpus.

**Passou, somente offline** — `preflight_ok`, `preflight_wrong_limits`, `preflight_bad_count`, `preflight_http_error`, `preflight_timeout`: validam sucesso, limites divergentes, contagem inválida, erro HTTP e interrupção dura; nenhuma inferência é admitida pelo preflight. Não são prova de disponibilidade/contrato do endpoint real.

**Não executado** — confirmação online dos limites, `countTokens v1alpha` real e sonda real. **Bloqueado** — execução real até revisão independente desta integração, confirmação operacional de exclusividade e novo despacho autorizado. O lock é cooperativo: processos antigos que ignorem `ExclusiveSession` precisam estar quiescentes por confirmação do coordenador; nenhum foi encerrado aqui.

## Execuções preservadas e reprodução

- `run-1`: **Falhou**, 14/20 passaram; detectou uso indevido do atributo `CallBudget.call_id` inexistente no snapshot e carregamento antecipado do plugin com opção `required` na pré-análise de argumentos. Correções: identidade externa própria e plugin pela opção `-p`, sem alterar o observador. Não houve envio real.
- `run-2`: **Passou**, sete focais corrigidas, 13 desmarcadas, 27,60 s.
- `run-3`: **Passou**, 23 cenários, 56,93 s, exit 0.
- `run-4`: **Passou**, os dois novos casos de retry após erro, 23 desmarcados, 5,01 s, exit 0. Não houve mudança em runtime após `run-3`; apenas acréscimo desses casos offline.

Para reproduzir os 25 cenários atuais, usar diretório novo:

```sh
T017_RUNNER_RESULTS=/caminho/novo/results PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -B -m pytest -q --noconftest -p no:cacheprovider --tb=short --junitxml=/caminho/novo/junit.xml governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017/runner-focal-offline-20261211-5/test_runner_offline.py
```

O teste bloqueia rede antes dos imports e limita cada subprocesso a 45 s; nenhum serviço real é necessário. Os casos foram definidos em `casos-offline.md` antes da integração e complementados pelos testes executáveis.

**Passou** — `uv run validar-governanca`, em `validador.txt`. **Não executado** — revisão independente deste pacote, avaliação real do juiz, suíte integrada, commit, push, merge e deploy. R4 e o corpus históricos permanecem **Falhou**; nenhum G4 ou fechamento de EVAL-INT-001 foi atribuído à simulação.
