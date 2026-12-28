# T-054 — Revisão independente OpenAI pré-G3 do suporte r2

2026-12-12 · Construtor Google `ctx_9cf4b6f48cf9` · Revisão OpenAI `ctx_6bef86c1600f`.

**Pacote r2 rejeitado na revisão estática — Falhou.** O caso de endpoint divergente exige uma fronteira que a CLI real não alcança, o ambiente de teste ainda permite leitura do `.env` da worktree e a exportação das execuções reais perde os inventários de teardown. A execução focal r2 fica **Não executado**. A comprovação da identidade efetiva 22/6, a consolidação operacional e o gasto permanecem **Bloqueado**.

## Integridade e cobertura examinadas

Li a tarefa, a proposta A1–A5, o parecer histórico, o pipeline e o papel. Comparei os diffs dos dois originais aprovados com seus pares r2 e li a fixture nova, as fronteiras do produto e os manifestos. Conferi os seletores por leitura da AST das funções/parametrizações, sem importar os módulos, e cruzei cada ID com `diferenças-r2.md:27–85` e a listagem anexada pelo construtor em `casos-g3-r2.md:42–106`. A coleta `48 tests collected` e exit 0 são registros do construtor. Esta revisão fez inspeção e hashing de arquivos, sem pytest, coleta, focal, build, lint, formatação, validador, API, leitura de `.env` real ou provisionamento.

| Verificação SHA-256 | Resultado |
| --- | --- |
| `snapshot-suporte-r2.sha256` | **Passou**, 268/268. Manifesto `e1c1a0f9de671a127d310dc710e0254ed565397b27f0608fb145d317e1f2a7de` |
| `casos-g3-r2.sha256` | **Passou**, 5/5. Manifesto `eac4805a79568fb9aeeb55254df9e70fa03f3f22b5bdd84a19bf770e7d006311` |
| `casos-g3.sha256` (T-054 histórico) | **Passou**, 4/4, incluindo os três hashes do frontmatter de T-054 e o relatório de preparação |
| `T-053/casos-g3.sha256` e `T-048/casos-propostos/{SHA256SUMS,preservados.sha256}` | **Passou**, 3/3 e 4/4 + 23/23. Casos, fixtures e artefatos congelados conferidos |

| Arquivo ou artefato | SHA-256 conferido |
| --- | --- |
| `evals/tests/t054_cli_support.py` | `18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267` |
| `evals/tests/test_t054_cli_calibracao.py` | `f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8` |
| `casos-g3.md` | `3017f0612be48b62302b55d0ac81b963f71dcfa3a3050e2fcd8afe04209d9ffd` |
| `evals/tests/t054_postgres_support_r2.py` | `7ae3f5e078bc25cc59228f80865d21a06beb8c58551bc88570f8cc76981582b8` |
| `evals/tests/t054_cli_support_r2.py` | `af9bf59a122fbca1eafde9cd8a439711fe2911eb6bdc4a81d0b3cee0cabc0058` |
| `evals/tests/test_t054_cli_calibracao_r2.py` | `62386f375ee0bd1db81bd5eeabe23628cd604fa55f88fb477fea3084a1fe0e6d` |
| `casos-g3-r2.md` | `04d6551651bce1c4c4c74ba95c9b8a8880480bdc435f23f09eacaa1f6caa912d` |
| `diferenças-r2.md` | `3dc610165ce35054961d9906541d96a51e0b10aa6ea47f57beb2cacbf116633e` |
| `evals/lancador_teto_calibracao_deepseek.py` | `8cfb7e2eeb1008222e5cac92ca1c2ba249128a194439db6115feb99e8dc07f09` |
| `evals/runner_geracao.py` | `4614cd2a784a389e8aba0c0e2c60e58c0350eadfa2e8f736171dc3771a12baaf` |
| `evals/runner_ressalvas.py` | `70f6cf8f18b9314df366867482aa071b4593839848218aeb43939850908755ad` |
| `pytest-cli-pos-g3.txt` | `b572854967f4928b9aad1dce945682981c9a7f9825331f50ebf8c4d0db7447ac` |
| `pytest-cli-pos-g3.xml` | `b0925095b4669a04780cf82779fc5b7970ed5acb01632fc88e853cb90600a958` |
| `pytest-cli-pos-g3.exit` | `4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865` |

O snapshot anterior ao despacho r2 é a referência de preservação. Entre os caminhos alterados no checkout em `evals/`, `packages/`, `apps/`, `infra/` e `uv.lock`, somente os três arquivos de teste r2 ficaram fora do snapshot conferido. Lançador pós-diff, runners, produto, protocolo, tarefa T-054 e T-053 com G4 histórico conferem com o snapshot nos caminhos registrados. O hash `ec0c7872…` do lançador em `T-053/implementacao-google/SHA256SUMS` corresponde à fase anterior ao diff mínimo T-054, como documentado em `revisao-openai-pos-g3.md:19–33`. A prova histórica continua **Falhou**, com 45 casos, 14 falhas, 31 aprovações, zero erros ou skips no XML e exit 1.

**Seletores — Passou na preservação de nomes e IDs.** CLI-01 a CLI-08 somam `1/1/4/13/1/12/2/11` no original e `1/1/4/13/2/12/2/13` no r2. Os 45 pares da tabela foram conferidos individualmente e na mesma ordem relativa, com troca apenas do módulo no seletor. Os três adicionais são `test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type`, `test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts` e `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets`. Não encontrei skip/xfail nos módulos r2. A preservação dos seletores não resolve as lacunas de oráculo abaixo.

## A1–A5

| Achado | Revisão estática | Prova r2 | Referência principal |
| --- | --- | --- | --- |
| A1 — Postgres administrativo privado | **Falhou** | **Não executado** | `evals/tests/t054_postgres_support_r2.py:143–174,228–344`, `evals/tests/t054_cli_support_r2.py:1403–1434,1498–1506` |
| A2 — Identidade de embeddings | **Passou** no oráculo de ausência e na separação das contagens. Ressalva de entrada malformada abaixo | **Não executado**. Identidade 22/6 **Bloqueado** | `evals/tests/t054_cli_support_r2.py:216–278,1106–1159`, `evals/tests/test_t054_cli_calibracao_r2.py:782–958` |
| A3 — Causalidade das recusas | **Falhou** | **Não executado** | `evals/runner_ressalvas.py:351–409`, `evals/tests/test_t054_cli_calibracao_r2.py:1343–1431` |
| A4 — Cleanup real e sentinelas | **Falhou** na completude do oráculo e da evidência | **Não executado**. Comprovação integrada **Bloqueado** | `evals/tests/test_t054_cli_calibracao_r2.py:179–282,1506–1583`, `evals/tests/t054_postgres_support_r2.py:391–494` |
| A5 — Telemetria e evidência durável | **Falhou** | **Não executado** | `evals/tests/t054_cli_support_r2.py:203–213,281–348,571–601,1498–1536`, `evals/tests/test_t054_cli_calibracao_r2.py:1586–1668` |

### A1 — Alta · caminho para `.env` real e daemon herdado

A fixture gera Postgres `postgres:17.11-alpine` com nome e credenciais sintéticas exclusivos, `--pull=never`, porta dinâmica em `127.0.0.1`, `pg_isready` e `SELECT 1`. O subprocesso recebe as cinco `APP_POSTGRES_*` validadas. Isso corrige a omissão administrativa histórica no caminho nominal. Porém `run_public_cli` fixa `cwd=REPO_ROOT` (`t054_cli_support_r2.py:1498–1506`). O runner chama `create_lineage_engine()` sem argumento (`evals/runner_ressalvas.py:1824–1831`) e `database_url()` lê `.env` se existir **antes** de aplicar o ambiente (`packages/lineage/src/training_lineage/config.py:10–33,47–49`). Logo, com arquivo real nessa raiz, ele pode ser lido ou falhar no parse apesar das credenciais privadas injetadas. A revisão não verificou seu conteúdo. O mapa é validado antes de `extra_parent_env` (`t054_cli_support_r2.py:1431–1434`), que pode sobrescrevê-lo. `docker` roda com ambiente/contexto herdados (`t054_postgres_support_r2.py:143–169`, `evals/runner_ressalvas.py:1744–1767`), sem comprovar que o daemon é local. O bloqueio Python não controla esses subprocessos nem o driver nativo.

**Correção em teste.** Usar cwd privado sem `.env` real, mantendo módulo e argumentos absolutos resolvíveis. Fixar a precedência da injeção privada, cobrir a remoção de `APP_POSTGRES_*` herdadas com sentinelas e usar o mesmo daemon local verificado para a fixture, o runner e o inventário. Falta de Docker/imagem deve produzir **Bloqueado** também nos casos de sandbox real que usam a fixture administrativa sem passar pela criação da sentinela Qdrant. O prazo do `docker run` atual abre outro intervalo sem cleanup (`t054_postgres_support_r2.py:241–267,413–434`). Cobrir falha/timeout desde a tentativa de criação, confirmando a propriedade antes da remoção e relatando teardown inconclusivo.

### A2 — Alta · bloqueio de identidade preservado

`training_llm` configura dimensão e HTTP, sem `task_type` (`packages/llm/src/training_llm/__init__.py:200–225`). A CLI-05 mantém controles, triagem real, 3 juízos, 28 embeddings totais, 48 DeepSeek, 79 envios, vínculo 1-a-1, liquidação, política DeepSeek e os 27 hashes T-048 antes da asserção 22/6. O oráculo rejeita ausência, `None` e valor desconhecido textual de forma explícita, sem derivar tipo do prefixo, ordem ou rótulo do ledger. Um enum literal conhecido comprova apenas a declaração no pedido observado. Não há prova de default do provedor nem tipo sintetizado pelo teste. Se a execução alcançar a asserção de identidade com o payload hoje previsto, o caso deve falhar explicitamente. Nenhuma contagem foi observada nesta revisão.

**Ressalva de robustez.** `t054_cli_support_r2.py:235–250,1134–1138` testa pertinência em `frozenset` sem validar o tipo e pode levantar `TypeError` para JSON lista/objeto. O oráculo também aceita presença/lote omitidos quando o primeiro valor conhecido está preenchido. Validar forma e cardinalidade da observação de ponta a ponta e cobrir payload malformado/lote parcial na prova do oráculo, conservando o literal quando válido e a falha explícita quando a identidade não puder ser comprovada.

### A3 — Alta · recusa pré-bootstrap do endpoint e lacunas nos negativos

`CLI-08[divergent_endpoint_slug]` exige `sandbox.create_lineage_engine=ok` e exceção de `judge_config.validate_candidate` (`test_t054_cli_calibracao_r2.py:1364–1386`). A CLI chama `EvalJudgeConfig.from_env` antes de abrir o sandbox (`evals/lancador_teto_calibracao_deepseek.py:1654–1672`). `from_env` chama `from_mapping`, que rejeita slug inválido com `EvalConfigError("EVAL_JUDGE_ENDPOINT_SLUG ausente ou inválido para DeepSeek")` (`evals/runner_ressalvas.py:374–395,405–409`). A fronteira exigida é inalcançável para esse vetor. O observador atribui `endpoint_slug_mismatch` a qualquer exceção de `validate_candidate` se o atributo divergir (`t054_cli_support_r2.py:957–989`), sem distinguir o ramo real. Envolver `from_mapping` ou `from_env`, reconhecer a classe e o motivo fixo reais sem registrar a mensagem bruta, e exigir zero envios, nenhuma admissão e nenhum bootstrap. Restaurar a exigência de `wire_trace == []` do caso original (`evals/tests/test_t054_cli_calibracao.py:956–957`). O Postgres não é pré-condição desse vetor.

| Negativos conferidos | Resultado da inspeção causal |
| --- | --- |
| CLI-03, três sondas | Sonda no finder e motivos por transporte em `t054_cli_support_r2.py:676–709` e `test_t054_cli_calibracao_r2.py:439–483` condizem com a guarda (`evals/lancador_teto_calibracao_deepseek.py:964–992,1184–1228`). O caso de ambiente verifica as chaves enumeradas e presença PG, sem efetivamente envenenar `APP_POSTGRES_*` (`test_t054_cli_calibracao_r2.py:493–530`). |
| CLI-04, onze recusas de preparo | Os pares em `test_t054_cli_calibracao_r2.py:95–108,550–655` correspondem aos ramos reais de tabela ausente/JSON/vencimento/unidade/vínculo, limites ausentes/JSON/cap/retry, backend e proxy (`evals/lancador_teto_calibracao_deepseek.py:203–216,281–342,416–449,1505–1578`). |
| CLI-04, tarifa ausente e fixture com `httpx` real | A tarifa é de fato removida pelo escritor congelado e o motivo é o de classificação (`t053_financeiro_fixtures.py:297–304`, lançador `:729–732`). A fixture exige o motivo específico previsto na guarda (`:964–969`). O teste de tarifa confere motivo/fronteira e prefixo Gemini por operação. Ambos devem conferir também o ledger sem admissão do envio indevido. |
| CLI-06, prazo, envelope, quatro limites e seis retenções | Prazo, envelope, limite por operação e timeout/429/503 têm oráculos de motivo exato coerentes com o lançador (`test_t054_cli_calibracao_r2.py:966–1149`, `evals/lancador_teto_calibracao_deepseek.py:760–775,971–1013,1102–1109,1522–1540`). `retained_usd > 0` e igualdade posterior aceitam retenção parcial. Vincular a reserva integral ao ID da última chamada e excluir liquidação/novo envio de qualquer operação após a falha, inclusive nas três variantes DeepSeek. |
| CLI-07, lock e segunda corrida | Motivos específicos, lock real por subprocesso e checagem de hash do ledger anterior preservados (`test_t054_cli_calibracao_r2.py:1157–1273`). |
| CLI-08, seis modos, Sol, rota tarifária e saída existente | Modos/Sol exigem motivos causais (`:1281–1303,1361–1363`). Rota exige o motivo real em `guard.classify_external_request` (`:1387–1406`, lançador `:729–732`), mas só busca `openrouter.ai` no URL e não exclui o host divergente configurado nem admissão para a operação. Exigir somente o prefixo Gemini permitido e ausência de ambos no transporte/ledger. A saída existente ainda aceita qualquer exit não zero (`:1409–1431`). Exigir o motivo existente `output_dir_already_exists` (`evals/lancador_teto_calibracao_deepseek.py:1496–1498`) e provar que a saída e o histórico permanecem intactos. |

### A4 — Média · infraestrutura real prevista com evidência incompleta

CLI-01/05 chamam a CLI pública e preservam o runner, guarda, engine e migração reais. O complemento CLI-08 usa o mesmo sandbox, com loopback passando pelo `httpx` real e exceção injetada na primeira fronteira externa sintética (`t054_cli_support_r2.py:1237–1257,1304–1325`). O caso focal histórico permanece identificado como sanitização/`finally` com dublês (`test_t054_cli_calibracao_r2.py:1434–1503`). O banco e o container sentinela são reais e ficam fora do namespace descartável do runner. O helper compara recursos antes/depois, mas durante guarda apenas nomes de Qdrant e o nome do banco do evento de migração (`:203–281`). Falta identidade Docker própria durante a execução e inventário PG durante, inclusive presença simultânea da sentinela. `:1554–1583` exige motivo não vazio e um wire não loopback. O lançador já fornece `provider_transport_error` para a exceção injetada (`:1102–1109`).

**Correção em teste.** Registrar o sinal fixo de injeção e o motivo real, correlacionar o único wire ao ID admitido e excluir liquidação ou envio após a falha. Capturar ID/estado do Qdrant e nomes de bancos por inventário privado durante o bootstrap. Persistir antes/durante/depois e sobrevivência dos sentinelas até o teardown do runner, incluindo evidência do `finally` da fixture. Preservar inventário de identidade dos containers compartilhados sem conectar a eles nem consultar credenciais. Se a CLI exceder o timeout, registrar a falha, garantir encerramento do pai e filho e registrar a limpeza somente dos recursos próprios identificados. O timeout atual retorna antes da captura de evidência e só gerencia o processo direto (`t054_cli_support_r2.py:1498–1519`).

### A5 — Alta · exportação omite prova real e sanitiza apenas nomes de campos

Há presença booleana de PG e wrappers com `raise` simples (`t054_cli_support_r2.py:585–601,872–1049`). Uma falha de `_record_boundary` ao gravar JSONL pode substituir a exceção original ou fazer uma função real que retornou com sucesso parecer falhar (`:542–548,571–583`). O exportador recebe `resource_inventory` antes do retorno de `run_public_cli` (`:1522–1535`). CLI-01, CLI-05 e CLI-08 real não o passam e só criam o inventário em `tmp_path` depois do retorno (`test_t054_cli_calibracao_r2.py:303–331,736–764,1523–1552`). Apenas o autocheck A5 injeta um inventário fabricado, também em `tmp_path` (`:1613–1655`). Ativar `T054_R2_EVIDENCE_DIR` hoje não entrega o inventário de nenhum dos três fluxos reais. O bundle copia manifesto e ledger brutos e serializa traces sem projeção de valores, incluindo URL inteira, `target` livre e valores do payload (`t054_cli_support_r2.py:295–346,615–625,1189–1234`). A allowlist de fronteira filtra chaves com valores livres, e sua asserção recebe eventos já filtrados. A asserção antivazamento imprime `forbidden`, inclusive senha sintética se a checagem falhar (`test_t054_cli_calibracao_r2.py:136–152`). Nenhum vazamento efetivo foi observado nesta revisão estática.

**Correção em teste.** Exportar depois de capturar a fase final, inclusive no caminho de falha e antes de perder os temporários. Usar destino explícito da focal autorizada e schema por artefato com valores validados, motivos fixos e URL sem query/userinfo. Incluir resumo, traces, manifesto, relatório de controles sanitizado, ledger, inventário e resultado real do oráculo, distinguindo o status da CLI do status pytest. Manter a exceção original mesmo se o observador falhar e registrar a falha de instrumentação separadamente, sem transformar falta de evidência em sucesso. Verificar o bundle emitido pelo caminho real da CLI, inclusive valores sensíveis em campos permitidos. Evitar reproduzir segredos/sentinelas em mensagens, reprs e diagnósticos de falha.

## Posições vencidas e gates

- Atribuir a omissão histórica de `APP_POSTGRES_*` à limpeza do isolador continua vencido. O r2 injeta essas chaves no ambiente por causa do contrato do runner. A exceção histórica exata continua inferência condicionada, sem traceback histórico observado para confirmá-la. A recusa do endpoint antes do bootstrap está determinada pelo código atual.
- A proposta histórica se descreve como aguardando decisão. A ordem literal «autorizo corrigir o suporte e os casos, pode continuar» está registrada em `tarefas/T-054.md:14` e autoriza a preparação r2. O G3 registrado refere-se aos hashes anteriores. Os documentos r2 precisam corrigir as alegações de validação tardia do endpoint e de exportação durável dos inventários reais.
- Corrigir somente os novos testes/suporte/documentos, preservar os 45 seletores e complementos com a cobertura aprovada, publicar novos hashes e obter revisão estática independente antes de apresentar o **novo G3 humano**. Depois, obter **autorização expressa da focal única completa** CLI-01–08 sobre os bytes aprovados, sem repetir seletivamente falhas conhecidas, sem skip/xfail e com evidência durável. A restrição de identidade deve continuar explícita no caso e no pacote. Anexar o resultado literal, submeter à revisão independente dos resultados e à validação final autorizada, então ao **G4 humano** quando o requisito e seus bloqueios estiverem tratados.
- G3/G4 r2, pacote operacional, corrida paga T-048, baseline/diff e promoção seguem pendentes. Qualquer mudança de semântica de embedding requer escopo e decisão próprios. Este parecer é o único arquivo criado nesta revisão.
