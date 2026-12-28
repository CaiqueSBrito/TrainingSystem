# Runners de avaliação

O juiz vigente e os artefatos históricos GPT-6.1 Sol continuam sob ADR-0006. A T-048 adiciona um candidato isolado; conectividade e conformidade de schema não promovem o candidato nem calibram o juiz E10.

## Candidato DeepSeek da T-048

Somente o ID exato `openrouter/deepseek/deepseek-v4.1-flash-1017` interpreta as variáveis seguintes. Devem ser fornecidas explicitamente na configuração isolada de uma futura prova autorizada, sem editar a seleção vigente:

| Variável | Contrato |
| --- | --- |
| `EVAL_JUDGE_ENDPOINT_SLUG` | Exatamente `sail-research/fp4/us` |
| `EVAL_JUDGE_MAX_TOKENS` | Inteiro positivo, teto por requisição |
| `EVAL_JUDGE_MAX_CALLS` | Inteiro não negativo, teto de toda a corrida |
| `EVAL_JUDGE_TIMEOUT_SECONDS` | Número finito e positivo, timeout por requisição |

O teto do `CallBudget` deve coincidir com `max_calls`; em Faithfulness, o argumento de corrida também deve coincidir. Precisão, Recall e os controles pareados compartilham um único orçamento por corrida; as duas etapas de Faithfulness também compartilham seu orçamento. A admissão antecede cada envio, inclusive aquele que termina com erro. Zero chamadas bloqueia antes do HTTP. Não elevar o limite durante a corrida: rota, política e limites participam do fingerprint.

O transporte DeepSeek usa Instructor `JSON_SCHEMA`, fecha todos os objetos do schema (inclusive `$defs`/listas), exige todos os campos e valida o JSON recebido estritamente antes de o SDK descartar campos extras. O POST usa `provider.only=["sail-research/fp4/us"]`, `require_parameters=true`, `allow_fallbacks=false`, `zdr=true`, `data_collection=deny`; Instructor e LiteLLM recebem retries zero. O transporte confere modelo e provedor retornados e não atribui ao retorno um slug que ele não fornece. O orçamento, hashes de schema, uso e custo efetivamente informado pelo provedor ficam em observações sanitizadas; custo ausente permanece `Bloqueado`, nunca zero inferido.

Os manifestos DeepSeek incluem rota/política/limites e versões. Comparações exigem presença e igualdade dos campos; Faithfulness confere também a identidade duplicada entre `config` e `config.judge`. O payload Sol mantém seus nove campos legados e o fingerprint histórico. Os campos aditivos não entram no `model_dump` dos manifestos Sol, preservando o hash da calibração. Precisão/Recall Sol mantêm `TOOLS` e retries legados; Faithfulness Sol mantém seu transporte e orçamento anteriores.

`--preflight` é determinístico, sem score: explicita que elegibilidade atual, suporte remoto aos schemas e acesso da chave dependem de prova separada. Calibração DeepSeek é `executar-avaliacao-ressalvas --calibrate`, com o protocolo/limiares/corpus já aprovados; não é o subcomando de calibração do E10. `--execute` exige calibração compatível `Passou`; a saída real DeepSeek precisa de arquivo novo, sem sobrescrita. Baseline nova, diff, autorização de custos, snapshots de elegibilidade e promoção dependem da etapa remota/revisão/decisão registradas na governança.

Para testes offline do transporte, o LiteLLM instalado requer `LITELLM_LOCAL_MODEL_COST_MAP=True` no ambiente do comando antes do primeiro import, para não tentar atualizar seu catálogo de custos por HTTP síncrono. Isso usa dados empacotados do próprio SDK, não substitui respostas do juiz ou a cadeia real. O catálogo local não comprova preço, elegibilidade ou disponibilidade do endpoint. A fixture dos casos congelados continua proibindo toda rede real.


## Vínculo de provedor, ID e custo após revisão B1–B3

`PROVIDER_CATALOG_BINDING` vincula o `provider_name` esperado ao modelo, slug, horário e hashes dos GETs públicos reais em `evidencias/T-048/correcao-b1-b3/catalogo/`. As observações carregam esse vínculo; o nome do provedor não é inferido de resposta de teste. O snapshot confirma identidade e anúncio de parâmetros/ZDR, mas não demonstra disponibilidade ou acesso da chave. Antes da prova remota é preciso revalidar os catálogos e conferir o mesmo vínculo; divergência exige nova revisão. O snapshot de 2026-12-05 contém status -5 e uptime recente zero na entrada ZDR: não libera uma prova paga.

Cada resposta recebe `response_id`, `response_id_sha256` e `response_id_status` antes de validar modelo/provedor/schema. IDs `gen-*` ASCII limitados são guardados para correlação com a OpenRouter; outros ficam somente como `sha256:<digest>`, sem persistir conteúdo hostil. ID ausente ou no formato ambíguo `chatcmpl-UUID` sintetizado pelo LiteLLM bloqueia: o runner não apresenta um ID gerado pelo SDK como evidência remota. O slug observado continua nulo se não for retornado.

O LiteLLM 1.109.1 já acrescenta `usage={"include": true}` ao POST OpenRouter e copia `usage.cost` retornado para o metadado usado pelo runner. Não é preciso adicionar parâmetro ao contrato nem outra chamada para registrar esse valor. Cada observação declara `cost_source=openrouter.usage.cost` quando presente; ausência permanece `cost_status=Bloqueado` e `cost_observed=null`, inclusive no agregado. A prova offline com custo sintético verifica apenas encanamento; não é custo real nem economia comprovada. Nenhum preço de catálogo, contador de tokens ou cálculo local vira custo observado. Consulta posterior de estatísticas por ID exigiria outra requisição e fica fora desta rodada.
