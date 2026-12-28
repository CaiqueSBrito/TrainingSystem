# T-048 — correção B1/B2 e análise B3

2026-12-05 · despacho `ctx_83b766ed9db9` · autoria OpenAI · revisão independente posterior pendente.

**Correção e prova focal offline: Passou. Disponibilidade/custo real: Bloqueado.** A revisão recebida está preservada sem edição em `revisao-base.md`; seus resultados e as provas anteriores da T-048 não foram sobrescritos.

## B1 — identidade ligada a catálogo real

Foram feitos dois GETs públicos, sem chave/Authorization/POST, ao [catálogo do modelo](https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints) e ao [catálogo ZDR](https://openrouter.ai/api/v1/endpoints/zdr). Bytes em `catalogo/endpoints.json` e `catalogo/zdr.json`; extração em `catalogo/vinculo-provedor.json`; hashes em `catalogo/SHA256SUMS`. Horário registrado: `2026-12-05T16:55:49.646524+00:00`, da conclusão da gravação do segundo snapshot.

Ambos vinculam exatamente `model_id=deepseek/deepseek-v4.1-flash-1017`, `tag=sail-research/fp4/us` e `provider_name=Sail Research`, com anúncio de `response_format` e `structured_outputs`; a entrada ZDR tem `safety_retention=false`. A comparação com a resposta agora usa `PROVIDER_CATALOG_BINDING["provider_name"]`, junto aos URLs, hashes, horário, modelo e slug da evidência real, em `evals/deepseek_judge.py`. Cada observação carrega o vínculo. O nome coincidir com o antigo dublê não é a fonte desta validação; o complemento deriva o esperado diretamente dos snapshots reais e confere hashes e seleção exata nos dois catálogos.

**Limite operacional:** os snapshots mostram `status=-5` para a rota e uptime recente zero na entrada ZDR. Isso não comprova disponibilidade nem acesso da chave. O vínculo de identidade não é uma liberação remota; a futura etapa deve revalidar os catálogos, conferir o vínculo e bloquear divergências antes do POST, sem escolher outro endpoint. O coordenador foi avisado em `msg_8620074d6248`.

## B2 — correlação por response.id sem persistir entrada hostil

Cada observação começa com ID/custo ausentes. Logo após o retorno do transporte, antes de conferir modelo/provedor/schema, o runner registra `response_id`, `response_id_sha256` e `response_id_status`. IDs no formato ASCII limitado `gen-*` são preservados para correlação com a OpenRouter; outros valores ficam apenas como `sha256:<digest>`. Nunca se guarda o conteúdo hostil original nesses campos ou em mensagens de erro. Provedor divergente bloqueia a corrida mantendo a correlação já sanitizada.

ID ausente/inválido bloqueia sem inventar identificador. O SDK instalado gera `chatcmpl-UUID` quando falta um ID na resposta; esse formato ambíguo também é bloqueado, para não atribuir ao provedor um ID criado pelo LiteLLM. Essa limitação é deliberada e está documentada no README. O teste com `id=null` atravessa o SDK real e verifica essa recusa; os testes com texto privado/URL/quebra de linha verificam o hash e ausência do conteúdo na evidência/logs. Slug observado continua nulo: não se afirma que o servidor retornou o slug solicitado.

## B3 — custo sem estimativa e sem outra chamada

Não foi acrescentado parâmetro ao POST pelo código desta correção. A inspeção do LiteLLM **1.109.1**, `llms/openrouter/chat/transformation.py:170`, mostrou que ele **já** acrescenta `usage={"include": true}` quando ausente. O complemento capturou o POST final da cadeia real nos dois runners e confirmou esse campo. Portanto, a hipótese da revisão de que o POST final não pediria uso não se confirmou nesta versão; não é preciso mudar o contrato para solicitá-lo.

A mesma transformação do SDK, linhas 215–241, copia `usage.cost` retornado para `llm_provider-x-litellm-response-cost`, que o runner já lia. A correção explicita agora em cada observação:

- Retorno com custo válido: `cost_status=Passou`, valor retornado e `cost_source=openrouter.usage.cost`.
- Custo ausente: `cost_status=Bloqueado`, `cost_observed=null`, `cost_source=null`; o agregado também permanece Bloqueado/null.
- Zero só é aceito quando foi efetivamente retornado; nenhuma ausência vira zero.

O complemento percorreu respostas HTTP sintéticas sem custo, com zero e com custo positivo, em precisão, Recall e nas duas etapas de Faithfulness. Isso comprova o caminho do dado, **não** observa custo real ou comprova economia. Não foram usados tokens × preço, catálogo de preços ou o custo calculado pelo LiteLLM como substituto do custo retornado.

A [referência oficial](https://openrouter.ai/docs/api_reference/overview) documenta `usage.cost` como opcional e a possibilidade de consultar estatísticas pelo ID depois da geração. A opção compatível com esta rodada é aproveitar apenas o custo da própria resposta já recebida, mantendo Bloqueado quando ausente. A consulta posterior de estatísticas seria outra requisição; não foi implementada/executada, nem será feita como recuperação automática. Se o custo não vier na futura prova, qualquer nova forma de obtenção exige autorização própria, sem repetir geração nem relabelar estimativa. Hashes das três fontes SDK inspecionadas em `fontes-sdk.sha256`.

## Prova focal e integridade

Plano registrado antes da execução: `plano-focal.md`. Comando executado exatamente uma vez após as correções:

```sh
PYTHONDONTWRITEBYTECODE=1 LITELLM_LOCAL_MODEL_COST_MAP=True uv run --no-sync pytest -q governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/test_t048_juiz_ragas.py governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/correcao-b1-b3/test_t048_b1_b3.py --tb=short
```

**180 passed, 1 warning, 5,02 s, exit 0.** São os 160 casos parametrizados congelados e 20 complementos B1–B3. A advertência é a mesma depreciação de `langchain-community` importado pelo RAGAS. Fixtures bloqueiam rede real, DNS/sockets e HTTP síncrono; só o HTTP assíncrono do teste é substituído, com RAGAS/Instructor/LiteLLM reais. Não houve rede externa durante pytest. Os GETs públicos dos snapshots são uma atividade distinta anterior à prova, registrada acima.

| Verificação | Status | Evidência |
| --- | --- | --- |
| B1: vínculo ao provedor real e recusa de divergência | Passou | `pytest-focal.txt`, teste de snapshots/hashes e três variantes de divergência |
| B2: ID normal/hostil/ausente e correlação antes da recusa | Passou | Mesmo log, testes por precisão/Recall/Faithfulness e ID ausente |
| B3: pedido de usage existente e custo retornado/zero/ausente | Passou | Mesmo log, nove variantes nas métricas/etapas reais; respostas exclusivamente de teste |
| Regressão de todos os casos congelados, inclusive fingerprint/calibração/baseline e transporte Sol | Passou | Os 160 casos originais no mesmo comando |
| G3 e 23 arquivos protegidos intactos | Passou | `hashes-g3-antes.txt`, `hashes-g3-depois.txt`, `hashes-preservados-antes.txt`, `hashes-preservados-depois.txt` |
| Snapshot da prova | Passou | `snapshot.sha256`, `snapshot-depois.txt` |
| Runners e contratos compartilhados iguais à entrega anterior | Passou | `legado-inalterado.txt` compara bytes com `implementacao-r1/snapshot-prova.sha256` |
| Catálogos capturados intactos | Passou | `hashes-catalogo.txt`, `catalogo/SHA256SUMS` |
| Whitespace e validador | Passou | `diff-check.txt` e `validador.txt` |
| Disponibilidade/acesso, custo/economia e calibração remotos | Bloqueado | Não foram feitas chamadas de inferência; catálogo não comprova disponibilidade |
| Revisão independente desta correção / G4 / promoção | Não executado | Próxima etapa do coordenador |

## Escopo preservado e ressalvas herdadas

Apenas `evals/deepseek_judge.py`, `evals/README.md` e novas evidências desta pasta foram alterados neste despacho. Os três outros módulos da entrega anterior permanecem byte a byte iguais. Nada foi alterado em Sol/E10, configuração, seleção de modelo, prompts, corpus, limiares, casos G3, `.env`, dependências ou lock. Nenhum commit, push, deploy ou promoção. Não houve chamada paga, GET autenticado, geração nem consulta posterior de custo.

A diferença de diagnóstico Sol já apontada como R1 na revisão anterior permanece uma ressalva herdada: este despacho não alterou o classificador compartilhado. R2 (Faithfulness não constitui promoção sem decisão sobre calibração), R3/R4 e os roteiros manuais não contemplados também não são apresentados como resolvidos por B1–B3. O `__pycache__` preexistente na pasta congelada continua fora do versionamento e dos hashes aprovados; esta prova usou `PYTHONDONTWRITEBYTECODE=1` e não criou bytecode novo. Removê-lo antes de eventual commit continua uma pendência de preparação, sem alterar os casos.

Próximo passo: revisão Anthropic das correções e decisão explícita sobre a prova remota, incluindo disponibilidade, o mesmo teto de configuração e a possibilidade de custo Bloqueado. Os relatórios antigos permanecem válidos somente para seus próprios snapshots, e esta evidência não promove o candidato.
