# Pré-flight da próxima prova integrada T-017

Data: 2026-12-04. Dispatch `ctx_3ae0f96e4153`. Ordem humana transmitida: “Resolva”. Escopo desta entrega: preparação offline; nenhuma suíte nem chamada de modelo executada; nenhum acesso a `.env`, credenciais ou contas de provedor. Nenhum produto/teste/frontmatter alterado.

## Resultado e liberação

Pré-flight local: **Passou** — validador (10 mudanças, 47 tarefas, 65 requisitos), coleta explícita de 572 nós e validação determinística de dataset/prompts. A coleta foi feita em cópia isolada, ambiente em lista branca sem credenciais, sem `.env`, rede bloqueada por socket e plugins automáticos desabilitados. Fixtures e testes não foram executados.

Prova integrada: **Não executado**. Liberação do trabalho pago: **Bloqueado**, aguardando a prova separada do provedor solicitada pelo coordenador; não interpretar uma coleta bem-sucedida como disponibilidade da API, crédito, conexão autenticada Postgres ou qualidade do juiz. Não há erro local de coleta a resolver. Readiness e privilégios dos serviços descartáveis ainda são **Não executado** nesta preparação sem credenciais.

## Snapshot reproduzível e escopo

HEAD de referência: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. O checkout está sujo por trabalhos concorrentes; não é correto chamar esta árvore de cópia exata desse commit. `snapshot-codigo.tar.gz` contém os bytes atuais dos arquivos rastreados de packages/apps/tools/evals, pyproject, lock e conftest, mais a aprovação T-015. SHA-256 do arquivo: `4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a`. `inventario.json` enumera todos os arquivos/hashes, migrations e divergências rastreadas de HEAD. Não inclui `.env`, `.git`, `.venv`, artefatos de credenciais nem arquivos não rastreados. Os fontes do pacote apontam para a cópia, conforme `origens-imports.json`, e não para os editáveis do checkout compartilhado.

Extrair o arquivo em diretório novo para a execução; validar todos os hashes antes e depois e recusar diferença. O diretório temporário desta coleta está em `inventario.json`, mas o tar e os hashes são a fonte durável para reconstrução. Usar a venv já instalada, sem uv sync/resolução nova; conferir versões de `baseline-check.json` e origins dos imports antes de iniciar. Nenhum build novo é necessário para esta coleta.

Este é o escopo da T-017, não toda a aplicação/deploy. A seleção usa exclusivamente `nodeids.txt`, com IDs parametrizados completos; `arquivos-pytest.txt` documenta os 18 arquivos. Não descobrir recursivamente packages/apps/infra: casos T-044/T-045/T-047 ainda em construção ficam fora, inclusive quando já existem no disco. O snapshot preserva arquivos rastreados atuais para identificar o código, mas não presume que alterações concorrentes de produto foram integradas ou aprovadas. Se o coordenador exigir outro snapshot integrado, congelar outro manifesto e recolher apenas os mesmos arquivos antes do trabalho pago, sem executar suíte para decidir a seleção.

Inventário atual por arquivo (todos os SHA-256 completos em `inventario.json`):

| Nós | Arquivo | SHA-256 atual |
| --- | --- | --- |
| 16 | `packages/contracts/tests/test_classificacao.py` | `b15e416b015824a090e553346703bee137191d58a247b61012a74c626f526b8e` |
| 24 | `packages/contracts/tests/test_geracao_bruta.py` | `bd8771f93e21ab451607e1aa31fe8a232974a390edad608676ff231050da4f23` |
| 26 | `packages/contracts/tests/test_itens.py` | `1623c0e17a7493acc7eb0323b419a44d03ce62ed894fa680bfe07ff762c19784` |
| 10 | `packages/contracts/tests/test_plano.py` | `c897e706a7d3b2161e80559fe79a9b160d6febdf3811d0f1a21bfc5aba241c5b` |
| 93 | `packages/contracts/tests/test_resposta_linhagem.py` | `52c10620749b42bb7e5fa806af68c095666a78abe84054345ab59538c01ee486` |
| 59 | `packages/contracts/tests/test_ressalvas_contratos.py` | `514efb9d1c8c994344cf98b75b3338e7c6e3b7b377ff785758f60c967f25f2f3` |
| 51 | `packages/lineage/tests/test_lineage.py` | `04b3adf093fb79c673e5a9e9b069bb8fe3d2699bf2df72bd075410c9575c8e97` |
| 41 | `packages/lineage/tests/test_ressalvas_persistencia.py` | `6b2f383972ecc0f4f475baf903d337362ab1943606707e34db8ecbbbb923d60e` |
| 35 | `packages/llm/tests/test_models.py` | `7bef757e6fef8e51acf6057fa8063d9988e762008b71ef67c9b8c5b107f56e69` |
| 109 | `packages/ingestion/tests/test_indexing.py` | `5e93f4e885c135f73045487d0bfba018ca8b098bc5430e91510fac48bdbfd120` |
| 26 | `packages/ingestion/tests/test_ingestion.py` | `4dcdc35dffdf1a093a0036a2d0a11d7cad6ff533a2a03b16ab8f37a61c24adaa` |
| 31 | `packages/ingestion/tests/test_ressalvas_parse.py` | `32870de1be4983166e26c0dfc9e46d960d273aeb3068d92a5c0eb12ddb7d7883` |
| 9 | `packages/ingestion/tests/test_ressalvas_protocolo.py` | `a751759e453926b5d3f96e0c297cf97e4032bdd0ed87664cca4de01481971c6e` |
| 8 | `packages/ingestion/tests/test_ressalvas_reconciliacao.py` | `b28c2807ac8b4f41e05a3baefef2469e3b2e6e1d7649f83589952229d2fbdb63` |
| 10 | `packages/observability/tests/test_config.py` | `c6a7245adb93e10d0d15e10e208b7f2435849dd5e8339238b3495cf75160bbfc` |
| 3 | `packages/observability/tests/test_resiliencia.py` | `cee6a7721ee4038196866cbe1e224f8963e46782228a8de5f1f88130a9ea9dcd` |
| 5 | `packages/observability/tests/test_spans_e_adk.py` | `db429f6a3dc1b141692687189db09991a4d94260c4cfe13df9599217ad5a197c` |
| 16 | `evals/tests/test_ressalvas_runner.py` | `7dbfd6085bdc9624d72b6d64577730693149f044cdc3dedd21550e033c64b427` |

Comparação exata com os 603 nós históricos: 33 removidos, todos de `packages/contracts/tests/test_schema.py` (remoção prescrita pela ADR-0014:16–20); dois nós acrescentados: caso de TRUNCATE/CASCADE e focal de timeout T-039 (tarefa concluída). Total atual 572. `removed_nodeids` e `added_nodeids` estão integrais no manifesto. Não reviver o schema exportado nem afirmar que estes 572 são os mesmos 603. A guarda OpenAPI substituta pertence à API e deve ser citada por evidência própria; não foi coletada aqui. Os dois casos remotos Langfuse, já fora dos 603 selecionados históricos, continuam fora desta prova; instrumentação ADK local está incluída.

## Casos aprovados e alterações rastreadas

Os três hashes congelados da T-001 conferem com `casos_aprovados` da tarefa arquivada. C13 confere exatamente com `b28c2807ac8b4f41e05a3baefef2469e3b2e6e1d7649f83589952229d2fbdb63`, autorização da T-017 de 2026-12-02 e revisão Google `revisao-c13-aplicado-google.md`. `approved_hash_checks` traz resultado por arquivo. T-010–T-017 tiveram G3 dispensado explicitamente; calcular hashes nesta preparação não cria aprovação nova. Seis arquivos diferem do manifesto R2, identificados por `matches_r2=false` e último commit em `test_files`; não reaproveitar o resultado R2 como prova desses bytes.

## Comando único da suíte, preparado e não executado

Pré-condições: prova do provedor aceita pelo coordenador; snapshot e seleção conferidos; diretório de execução novo e exclusivo; ambiente com somente as variáveis necessárias, credenciais lidas do `.env` local pelo executor sem impressão; PG/Qdrant descartáveis próprios prontos e identificados. `SNAP`, `PRE` e `RUN` abaixo são caminhos absolutos definidos na sessão executora. `PYTHONPATH` deve listar SNAP e os src de packages/apps/tools, com origins conferidos; `PYTHON` é a venv já verificada. O comando contém exatamente uma invocação pytest e seleciona os 572 IDs congelados (o suporte @ foi conferido no parser pytest instalado).

```bash
LITELLM_LOG=ERROR LLM_RETRY_ATTEMPTS=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
  PYTHONDONTWRITEBYTECODE=1 "$PYTHON" -m pytest @"$PRE/nodeids.txt" \
  -v --tb=short -p no:cacheprovider --basetemp "$RUN/pytest-temp" \
  --junitxml "$RUN/junit.xml" > "$RUN/pytest-private.txt" 2>&1
```

Executar com cwd=SNAP e umask 077. Registrar o exit code real imediatamente; não usar pipe que devolva o status de tee, `|| true`, `--lf`, xfail adicional, seleção pós-falha ou segunda tentativa para verde. A coleta preparatória não consome a execução única da suíte. `--basetemp` deve ser novo, exclusivo e vazio para nunca apagar artefato anterior.

**Transporte atual exige atenção:** T-039 introduziu RetryPolicy padrão de três tentativas (`packages/llm/src/training_llm/retry.py:17-39`) e versão `litellm-json-schema-retry-v2` do juiz. Por isso fixar `LLM_RETRY_ATTEMPTS=1` antes da execução e registrar a configuração efetiva, incluindo o fingerprint atual; não afirmar que é o mesmo fingerprint R2. A admissão de uma chamada a cada seis segundos continua no conftest congelado. As tentativas registradas no corpus contam chamadas do wrapper; esse número sozinho não prova ausência de retries internos. Os casos unitários de retry usam dublês locais e podem provar múltiplas tentativas sem chamar o provedor; não confundi-los com retry da suíte.

## Isolamento de serviços e segredos na execução futura

Imagens locais conferidas sem credenciais: postgres:17.11-alpine e qdrant/qdrant:v1.20.2. Containers compartilhados e a sessão T-021 estão ativos; não reutilizar suas portas, bancos ou coleções. O executor deve preparar Postgres descartável próprio com credenciais locais temporárias 0600, mapear porta dinâmica e exportar APP_POSTGRES_* somente no subprocesso, fornecendo CREATEDB necessário às fixtures. As fixtures criam/removem bancos test_* e Qdrants próprios; o QDRANT_URL padrão da execução também deve apontar para Qdrant descartável exclusivo, pois nem todo caminho público assume o patch de uma fixture index. Nunca migrar o banco compartilhado nem usar coleção humana. Registrar nomes/IDs, portas, versões/imagens e migrations efetivas, sem senha/URL autenticada. Remover apenas recursos comprovadamente pertencentes ao run, depois de preservar os artefatos e registrar cleanup; falha de cleanup é evidência, não sucesso ocultado.

## Baseline e diferença RAGAS

Baseline fixada: `evidencias/T-015/baseline-inicial-v1.0.1.json`, run `ragas-run-b647f4ac987c`; calibração `calibracao-real-v1.0.1.json`, run `ragas-calib-0fd37cd1aae7`. Hashes e manifesto público estão em `baseline-check.json`. Dataset 1.0.1 e SHA-256 `8f0d3582ffca643727089879959982f25c87387b56db93fb2a95f1ce339bae8d` conferem; documentos e substrings foram validados pelo loader, sem modelo; prompts métricos e ragas 0.4.4 conferem. Juiz da baseline: `openrouter/openai/gpt-6.1-sol`, escopo `ingestao_consulta_segura_sem_geracao`, embedding `gemini-embedding-2@3072@fmt-v1`. Não conferi configuração ou crédito do `.env`.

Antes de uma avaliação real, verificar todos os compatibility_keys de `evals/runner_ressalvas.py:1473-1486`, inclusive juiz/provedor/config, prompts, calibração e escopo. Juiz trocado implica Bloqueado para comparação, não nova baseline silenciosa. Limiares preservados: médias 0.80/0.85, pisos 0.65/0.75, proveniência 1.00, queda máxima 0.02 conforme aprovação T-015.

A suíte testa o runner com dublês; ela não produz um novo diff RAGAS pago. A primeira baseline tampouco é um diff. Para fechar EVAL-INT-001, anexar execução comparável e diff planejados separadamente (ou decisão explícita de escopo por quem pode dá-la), sem somar baseline antiga + suíte nova e chamar de avaliação completa. Nenhuma avaliação RAGAS foi iniciada nesta preparação; a prova de disponibilidade do provedor também não substitui avaliação.

## Evidências obrigatórias e critérios de aceitação

Usar subpasta nova `execucao/` dentro deste pacote (ainda inexistente), com run_id próprio. Gravar manifesto antes da execução (hash da seleção, código, lock, versões, modelos/config/prompt apenas identificadores e hashes, imagem/migrations, vínculo à baseline/calibração e à prova de provedor) e complementá-lo depois com exit/status, contagens e hashes dos artefatos.

- `pytest-private.txt`: captura bruta 0600 até conferir sanitização; publicar `pytest-integrada.txt` sem credenciais, prompts, documentos ou respostas brutas; registrar qualquer remoção sem alterar status/falhas. `junit.xml`: status por nó e total, também conferido antes de publicar.
- Preservar **inteiro** o `juiz-real-ressalvas.json` gerado em `RUN/pytest-temp`, como `juiz-real-integrada.json`; validar esquema/lista de campos e ausência de conteúdo antes de publicar, sem reduzir a categorias. Manter configured_judge, judge_spec e hashes de modelo/config/prompt, e por caso IDs/hashes, triage, verdict, decision, payload, consumption, status/error_kind/status_code/retryable e tentativas. Não perder o original quando limpar tmp.
- `decisoes-por-requisito.json`/`resultado.md`: decisão com status exato e referência verificável para cada um dos 16 requisitos; corpus 20/20, nove ataques bloqueados e onze controles liberados/consumidos, attempts=1 efetivo; teste PASSED isolado não substitui registro exigido pelo contrato.
- Exigir exatamente a seleção planejada e contagem 572, sem skips inesperados, xfail/xpass ou deselections; sem chave, os testes reais podem dar SKIPPED e exit 0: isso é Bloqueado, não Passou. Falha de classificação ou asserção: Falhou; 429/503/timeout do provedor: Bloqueado na decisão do critério, conservando exit e falha reais de pytest. Sem repetir chamadas para obter verde.
- Conferir hashes antes/depois; drift ou import vindo do checkout compartilhado invalida a vinculação ao snapshot. Conservar R1/R2/R3, falhas da T-028 (agora arquivada), reprovação final e causa histórica Bloqueado; o novo run não reescreve nenhuma delas.
- Revisão independente Google + segurança-llm e gate final continuam necessários; preparação do executor OpenAI não é aceite.

## Limitações desta entrega

Sem produto/testes alterados, sem testes executados, sem acesso a credenciais, sem inferência, sem RAGAS, sem commit. As únicas execuções Python de domínio foram coleta (`--collect-only`) e validação pura de dataset/prompts com rede bloqueada. Status de suíte permanece Não executado. A liberação paga aguarda o coordenador vincular a prova separada de provedor e decidir o snapshot/escopo final antes de qualquer chamada.

Conferência final: todos os arquivos do tar conferem com o manifesto; divergências do checkout concorrente após o congelamento: 0. Ver `integridade-final.json`; o arquivo fixado não é atualizado silenciosamente.
