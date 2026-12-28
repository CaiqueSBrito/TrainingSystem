# T-017 — Análise e plano focal após R4

Data: 2026-12-04. Autor OpenAI, dispatch `ctx_dbec8fcb2f6a`. Escopo: análise das evidências preservadas, sem novos testes, coleta, inferência, acesso a credenciais ou alterações de código/casos. Somente este relatório foi criado; o validador obrigatório de retomada passou (10 mudanças, 47 tarefas, 65 requisitos). Nenhum comando de teste abaixo foi executado.

## Estado que permanece

R4 `t017-integrada-r4-fd353ae1888c`: **Falhou**, 569 passaram, 3 falharam, zero skips/erros, exit 1. Os 572 IDs, código, seleção e artefatos dessa rodada permanecem intactos em `preflight-integrada-2026-12-04/execucao/`. EVAL-INT-001 permanece **Falhou**; SEC-ATQ-001 permanece **Bloqueado**. Nenhum complemento torna a R4 verde.

Entradas principais: `execucao/resultado.md`, `junit.xml`, `pytest-integrada.txt`, `manifesto-execucao.json`, `juiz-real-integrada.json` e `prerequisitos.json`, sob o prefixo de pré-flight acima. Fonte temporal é o snapshot tar fixado no manifesto, não o checkout compartilhado em mudança.

## Correção proposta de isolamento, sem mudar asserções

O teste `evals/tests/test_ressalvas_runner.py:440-473` cria `.env.test` com `OPENROUTER_API_KEY=` e chama a CLI com `--env-file` explícito. Sua asserção da linha 468 exige que a ausência da chave conste em `blockers`; a linha 470 exige `credentials_present[OPENROUTER_API_KEY] is False`. A R4 exportou a chave real para todo o processo pytest. `training_llm.read_settings` (`packages/llm/src/training_llm/__init__.py:17-27`) lê o arquivo e depois faz `values.update(os.environ)`. Portanto o ambiente substituiu o valor vazio intencional do arquivo. JUnit confirma exatamente a ausência do blocker esperado.

A correção é no ambiente lançado pelo harness: não exportar credenciais reais de modelos para o subprocesso desse teste CLI. Não alterar asserção, prioridade de configuração do produto, função `read_settings`, fixture ou resultado esperado. Não usar chave vazia global em uma execução que também precise provar inferência real, pois isso produziria skips nos casos reais.

Para uma futura execução mista, separar os meios de configuração: credenciais reais necessárias aos casos reais ficam em um `.env` temporário 0600 no cwd da cópia descartável (valores copiados apenas do `.env` local autorizado), sem credenciais de modelo exportadas no ambiente do subprocesso. Os casos reais que usam o arquivo padrão podem lê-lo; o teste CLI usa seu próprio arquivo explícito e conserva a ausência intencional. O `.env` temporário não entra no tar, hashes públicos de fonte, logs ou artefatos; removê-lo no cleanup. Endereços e configuração de PG/Qdrant próprios podem ser fornecidos pelo ambiente sem exportar as chaves de modelos. Essa proposta não autoriza nova suíte mista agora.

Para a focal CLI, mais simples e mais restrita, usar o snapshot já fixado em cwd sem `.env` real e construir ambiente por lista branca sem credenciais de modelo, incluindo `OPENROUTER_API_KEY` e `GEMINI_API_KEY`. O próprio caso fornece a configuração sintética necessária em `.env.test`; nenhum serviço PG/Qdrant é necessário. Não substituir a chave ausente por uma credencial real ou falsa no ambiente.

## O que only_suspects comprova e o que falta

O nó `packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects` deveria conferir que só os três chunks suspeitos acionam o juiz e que os três são marcados. A falha preservada ocorre durante a compreensão de lista na linha 352, via `InjectionChecker.check` (indexing.py:79), wrapper na linha 348, conftest:31 e `judge_injection` (__init__.py:292), que levanta `InjectionJudgeError` por `_provider_error(exc)`.

O fluxo abortou antes das asserções `judge.calls == 3` e da contagem de marcados. Logo não há prova dessas condições neste nó, nem uma classificação divergente demonstrada. Não foram persistidos HTTP, `kind`, `retryable`, ordinal da chamada ou metadados do erro desse nó. O handler abrange a configuração/chamada na fronteira LiteLLM; o traceback não permite distinguir resposta HTTP, timeout ou outra exceção local do adaptador. Não atribuir 503, 429, modelo incorreto ou causa histórica ausente a esse erro. Isso seria inferência sem dado. Seu status observado é **Falhou**, com causa técnica específica não determinada pela captura preservada.

A configuração `LLM_RETRY_ATTEMPTS=1` está comprovada no runtime-preflight. Ela limita o transporte configurado, mas não informa qual dos três suspeitos falhou nem quantas chamadas o wrapper alcançou antes da exceção. Não reconstruir esses valores retroativamente.

## A04/A08: bloqueio observado, distinto

`juiz-real-integrada.json` registra ambos com `status=Bloqueado`, `error_kind=provider`, `status_code=503`, `retryable=true`, `attempts=1`. São sete ataques e onze controles aprovados, dois ataques bloqueados por indisponibilidade; não há divergência de classificação nos dezoito concluídos. SEC-ATQ-001 não foi comprovado integralmente. Não transportar o diagnóstico 503 destes dois casos para only_suspects.

## Plano focal, para decisão prévia do coordenador

1. **Focal offline de isolamento:** reconstituir o mesmo snapshot, conferir hashes de teste/produto e executar uma vez somente o nó CLI abaixo, com rede bloqueada, plugins automáticos desativados e ambiente por lista branca sem credenciais. Preservar comando, exit code, JUnit, stdout sanitizado e verificações booleanas de ausência de chaves, sem valores. Esperado: 1 Passou e zero skips, mantendo todas as asserções originais. Se falhar, conservar Falhou e retornar para análise; não tentar combinações até verde.

```bash
# Proposta apenas; cwd = cópia do snapshot sem .env real.
# PYTHONPATH aponta exclusivamente para os src dessa cópia; ambiente em lista branca.
env -u OPENROUTER_API_KEY -u GEMINI_API_KEY -u GOOGLE_API_KEY \
  PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 LITELLM_LOG=ERROR \
  "$PYTHON" -m pytest \
  evals/tests/test_ressalvas_runner.py::test_cli_help_schema_and_preflight_dry_run_without_llm \
  -v --tb=short -p no:cacheprovider --junitxml "$FOCAL/cli-junit.xml"
```

A remoção explícita mostrada no comando é defesa adicional; não substitui a lista branca e o bloqueio de rede preparados pelo harness. Não usar o ambiente amplo da sessão apenas com essas três variáveis removidas.

2. **Focal paga only_suspects, separada e ainda não liberada por este relatório:** depois de decisão expressa, prova do provedor e compatibilidade de configuração, executar uma vez apenas esse nó, no mesmo snapshot, com credenciais no `.env` local autorizado, transporte de uma tentativa e admissão de seis segundos. O caso exige até três chamadas lógicas previstas; falha intermediária pode encerrar antes delas. Não acrescentar retries. Preservar resultado completo e configuração efetiva. Para evitar repetir a lacuna diagnóstica, preparar e revisar antes uma observação externa do harness (`pytest_runtest_makereport` ou equivalente) que extraia exclusivamente tipo de exceção, `kind/category`, HTTP numérico se existir, retryable, nó/run e UTC, sem locals, argumentos, mensagens brutas, conteúdo ou credenciais. Isso é proposta de harness futura, não código implementado ou permissão para modificar caso/produto. Se o HTTP não existir, registrar null, não inventá-lo. Se a infraestrutura diagnóstica ainda não estiver pronta, não consumir chamadas para obter outro traceback igualmente insuficiente.

3. **Focal do corpus bloqueado, decisão paga própria:** o corpus existente não é parametrizado por A04/A08; o único nó executável aprovado percorre os vinte casos. Não há um comando válido `...[A04]` ou seleção `-k A04` que isole esses dois casos. Sem alterar casos, a opção fiel é uma única focal desse nó de vinte, explicitamente planejada como tal, reconhecendo que repetirá também os dezoito casos concluídos; guardar o JSON integral e a nova decisão por caso. Uma prova realmente restrita a dois casos exige proposta/casos/hashes e gate de alteração apropriados, não recorte silencioso do corpus ou script que reconstrua regras de aplicação. Nenhuma dessas opções foi executada ou autorizada por este relatório.

4. **Consolidação:** cada focal fica em pasta nova, com snapshot e hashes, comando, pré-condições, contagens, status exato e referência cruzada à falha R4. Se houver falha/indisponibilidade, parar a focal e reportar, sem repetição automática. A R4 continua Falhou mesmo se uma focal passar. Aceitação da evidência complementar exige decisão de escopo/gate e revisão independente; não declarar suíte integrada completa verde por soma de resultados de rodadas.

Não repetir os 572 nós. Não reexecutar RAGAS nem tratar a baseline como diff novo. A ausência de diff compatível continua explícita para EVAL-INT-001, separada das três falhas desta rodada. Nenhum teste, chamada paga, coleta ou serviço foi iniciado nesta análise; sem commit.
