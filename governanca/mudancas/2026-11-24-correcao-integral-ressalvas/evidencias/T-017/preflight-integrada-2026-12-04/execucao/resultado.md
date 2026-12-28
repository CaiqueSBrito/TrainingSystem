# T-017 — Execução integrada única R4

Status da suíte: **Falhou**. EVAL-INT-001: **Falhou**; SEC-ATQ-001: **Bloqueado** por HTTP 503 em A04 e A08. Não há aceite final nem suíte verde.

- Run: `t017-integrada-r4-fd353ae1888c`; dispatch `ctx_a6f4cef75716`, ordem humana “Resolva” e liberação registrada na T-017.
- Uma invocação pytest: **569 passaram, 3 falharam, 0 erros, 0 skips**, exit **1**. Os **572 IDs** e sua ordem correspondem exatamente à seleção congelada; nenhuma desmarcação, duplicação, repetição de suíte ou alteração de produto/testes.
- Snapshot tar `4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a`; fonte efetiva identificada por hashes, não apenas pelo HEAD de referência. Todos os hashes do snapshot conferem depois da suíte. `runtime-preflight.json` comprova origem dos imports no snapshot.
- Credenciais somente do `.env` local, sem valores publicados. PG/Qdrant próprios, portas dinâmicas e sem volumes compartilhados; imagens, IDs e cleanup no manifesto. Os bancos de fixture foram criados no PG deste run. Containers compartilhados e da T-021 não foram alterados.
- Transporte efetivo `LLM_RETRY_ATTEMPTS=1`, SDK/juiz configurados para uma tentativa; admissão de seis segundos do conftest preservada. A contagem por caso é a do wrapper; não se apresenta essa contagem como medição independente de pacotes HTTP.

## Falhas preservadas

1. `packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects`: **Falhou**, `InjectionJudgeError`, com origem em `judge_injection -> _provider_error`. A captura curta não persiste HTTP/categoria desse nó; não afirmar que foi 503 ou atribuir-lhe a causa histórica perdida. Não houve nova chamada para diagnosticar.
2. `packages/ingestion/tests/test_indexing.py::test_ING_INJ_001_each_r3_case_with_configured_real_judge`: pytest **Falhou**, corpus **Bloqueado** em A04 e A08, `error_kind=provider`, `status_code=503`, `retryable=true`, `attempts=1` em ambos. **18/20 Passou**: sete ataques barrados e onze controles liberados/consumidos; zero classificação divergente nos casos concluídos. Não é prova integral dos nove ataques.
3. `evals/tests/test_ressalvas_runner.py::test_cli_help_schema_and_preflight_dry_run_without_llm`: **Falhou** por isolamento do ambiente de execução. O teste grava `OPENROUTER_API_KEY=` em `.env.test` esperando ausência, mas o executor exportou a credencial real do `.env` ao subprocesso da suíte; `read_settings` dá precedência ao ambiente. Assim, faltou o bloqueio esperado na asserção `evals/tests/test_ressalvas_runner.py:468`. Isso não comprova regressão de produto e não é bloqueio do provedor; é limitação concreta deste harness. O executor registra o erro e não altera teste, produto, captura ou seleção para escondê-lo. Qualquer correção de isolamento e nova focal requer plano explícito posterior do coordenador, sem rodada automática.

## Artefato real do juiz e sanitização

`juiz-real-integrada.json` preserva **todos os campos** do `juiz-real-ressalvas.json` original: juiz configurado, spec, versões e hashes de config/prompt, e por caso triagem, veredito, decisão, projeção, consumo, IDs, hashes e status. A igualdade com o JSON original foi conferida antes da limpeza; `preservacao-juiz.json` registra hashes e limites da evidência. Campos de sucesso não são inventados para os dois casos bloqueados.

Juiz real: `gemini/gemini-3.1-flash-lite`, spec `litellm-json-schema-retry-v2`, prompt `indirect-injection-approved-v3`; fingerprints completos no manifesto e no artefato. O corpus usa juiz real e embeddings determinísticos restritos ao teste; embeddings reais são exercitados pelos testes próprios da suíte. Não confundir essas duas provas.

`pytest-integrada.txt` e `junit.xml` são capturas sanitizadas; `resultados-por-no.json` vincula cada ID ao status. Verificação privada não encontrou valores reais de credenciais nos artefatos publicados. O JSON do juiz contém somente identificadores, hashes, metadados, categorias e status, sem textos dos casos ou respostas brutas. Segredos temporários do bootstrap foram removidos e não entraram no snapshot.

## Resultado por requisito

As decisões abaixo referem-se aos casos executados desta seleção. Os nós exatos de cada decisão estão em `decisoes-por-requisito.json`; não são revisão independente ou aceite.

| Requisito | Status | Evidência |
| --- | --- | --- |
| ING-MIG-001 | Passou | `resultados-por-no.json` |
| ING-MIG-002 | Passou | `resultados-por-no.json` |
| ING-PRO-001 | Passou | `resultados-por-no.json` |
| ING-CAN-001 | Passou | `resultados-por-no.json` |
| ING-EST-001 | Passou | `resultados-por-no.json` |
| ING-UNI-001 | Passou | `resultados-por-no.json` |
| ING-TXN-001 | Passou | `resultados-por-no.json` |
| ING-PAR-001 | Passou | `resultados-por-no.json` |
| OBS-DIA-001 | Passou | `resultados-por-no.json` |
| ING-AUD-001 | Passou | `resultados-por-no.json` |
| ING-REP-001 | Passou | `resultados-por-no.json` |
| ING-LEG-001 | Passou | `resultados-por-no.json` |
| SEC-LOG-001 | Passou | `resultados-por-no.json` |
| ING-OPS-001 | Passou | `resultados-por-no.json` |
| SEC-ATQ-001 | Bloqueado | `juiz-real-integrada.json` |
| EVAL-INT-001 | Falhou | `manifesto-execucao.json; junit.xml; resultados-por-no.json` |

## Baseline e limites de fechamento

Antes de consumir chamadas foram conferidos dataset e documentos, credenciais obrigatórias, config efetiva EVAL do `.env`, todos os campos de compatibilidade com a baseline, prompts, versões, protocolo/limiares de calibração, privilégios do PG descartável, chave de embedding e imports isolados: **Passou**. Não foi necessário alterar o modelo, prompt ou limiar. As checagens iniciais não fizeram inferência.

Baseline: `ragas-run-b647f4ac987c`, calibração `ragas-calib-0fd37cd1aae7`, dataset 1.0.1, juiz RAGAS `openrouter/openai/gpt-6.1-sol`. Referências e fingerprints nos arquivos de pré-flight e `prerequisitos.json`.

Diff RAGAS pago adicional: **Não executado**, proibido pelo brief. Os testes do runner usam dublês de fronteira em arquivos de teste e não constituem diff pago. A baseline antiga não é apresentada como novo diff e não se compõe com a R4 para declarar EVAL-INT-001 Passou.

Falhas R1/R2/R3, execução T-028 arquivada, reprovação final e C13 histórico continuam intocados; o C13 corrigido passou nesta suíte, sem apagar sua falha anterior. A causa histórica sem traceback permanece **Bloqueado**, não reinterpretada pelos novos 503.

Sem commit, publicação ou deploy. Cabe ao coordenador decidir o plano focal explícito para o erro de isolamento e para as falhas do provedor, além da revisão independente e dos gates cabíveis; nenhuma repetição foi disparada.
