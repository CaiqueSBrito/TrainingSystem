# T-054 — revisão independente OpenAI pós-G3

2026-12-12. Revisor: OpenAI; construção Google `ctx_93c34428bb75`; revisão Orca `ctx_c009dfd930c6`, tarefa de despacho `task_7e389fc9bf3c`.

## Veredito

**Diff mínimo aprovado tecnicamente por inspeção. Entrega integral da T-054 não aprovada: prova focal Falhou (31 passaram, 14 falharam, exit 1).** A correção encaminha a opção pública ao núcleo protegido e remove somente a recusa transitória autorizada. Não encontrei mudança adicional de produto contra o snapshot pós-G3. Isso não aprova os casos como prova suficiente de todos os requisitos, não aceita os resultados vermelhos e não concede G4 ou autorização operacional.

As falhas são compatíveis com configuração administrativa Postgres não fornecida pelo suporte de teste, somada ao uso de `.env` implícito pelo runner. **Não há remoção de `APP_POSTGRES_*` pelo isolador ou por `GuardSession`.** O diagnóstico exato da exceção não está nos logs sanitizados; abaixo separo constatação, inferência de código e o que permanece sem prova.

## Escopo e método

Lidos `AGENTS.md`, progresso, dez commits recentes, pipeline, papel, tarefa T-054, delta, proposta de habilitação T-053, pacote pré-G3, relatório do construtor e provas TXT/JUnit/exit pós-G3. G1/G2/G3 humanos constam no frontmatter da tarefa; o texto antigo de G3 pendente no corpo e nos documentos pré-G3 é histórico, não uma revogação do frontmatter. Tarefa canônica e evidências anteriores permanecem intactas.

Somente inspeção de fontes/artefatos, comparação SHA-256 e leitura XML/JSON com stdlib. Não importei módulos da aplicação, não executei pytest, coleta, build, lint, formatador, validador, Docker, SQL, chamadas externas ou APIs. O validador de início de sessão foi **Não executado**, conforme proibição expressa deste despacho, superior ao procedimento padrão. `validador.txt` existente contém `governança OK: 14 mudança(s), 54 tarefa(s), 65 requisito(s) na spec viva`; é prova anterior, não nova validação desta revisão.

Também li os artefatos já existentes em `/tmp/pytest-of-caique-brito/pytest-6/`, sem executá-los. São evidência complementar temporária, não um pacote durável completo anexado ao repositório; os fatos relevantes dessa leitura estão registrados neste parecer.

## Integridade e delimitação do patch — Passou

Comparei os 250 caminhos de `snapshot-pos-g3.sha256`: **249 idênticos; somente o lançador difere; nenhum ausente**. Para verificar o conteúdo exato da alteração, reverti em memória o hunk publicado no relatório do construtor sobre o arquivo atual: o contexto tem uma única ocorrência, e o resultado recupera exatamente o hash pré-patch do snapshot. Não gravei essa reconstrução.

| Artefato | SHA-256 conferido |
| --- | --- |
| Lançador pré-patch reconstruído | `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec` |
| Lançador atual | `8cfb7e2eeb1008222e5cac92ca1c2ba249128a194439db6115feb99e8dc07f09` |
| `evals/tests/t054_cli_support.py` | `18a51ea15518ec435f5055e563991010dc08db7bd6d0f3c32e53df2357512267` |
| `evals/tests/test_t054_cli_calibracao.py` | `f5efe0ee4b1c511eb0f89f56f88c9117c86f6e493f1855ac63c16e09485b3fe8` |
| `casos-g3.md` | `3017f0612be48b62302b55d0ac81b963f71dcfa3a3050e2fcd8afe04209d9ffd` |

O delta exato é a retirada do bloco `if not args.reconcile_only` que retornava `paid_run_not_authorized_under_t053` e a troca de `reconcile_only=True` por `reconcile_only=args.reconcile_only` na chamada final de `main` (`evals/lancador_teto_calibracao_deepseek.py:1818–1828`). O caminho sem flag passa a chegar à calibração; com flag continua chegando à conciliação. Não há atalho novo fora da guarda.

Runners, suporte/casos G3, casos financeiros T-053, protocolo, datasets, contratos e demais arquivos manifestados são idênticos ao snapshot pós-G3. Os manifestos congelados T-048 `SHA256SUMS` (4 entradas) e `preservados.sha256` (23 entradas) também foram comparados: **27/27 idênticos**, independentemente da asserção não alcançada em CLI-05. O `git status` contém alterações anteriores ao despacho, inclusive runners; o referencial correto desta revisão é o snapshot, não HEAD. Não atribuo essas alterações anteriores ao patch T-054.

| Proteção preservada | Local atual e limite da conclusão |
| --- | --- |
| Subprocesso e limpeza de ambiente | lançador:1755–1761, 1788–1816; bloco inalterado, filho observado nos traces existentes |
| Guarda antes do import/bootstrap | lançador:1647–1654 e 1270–1316; inalterado; CLI-03 positivo para bloqueio de sondas |
| Ledger, conta e reserva anterior ao envio | lançador:930–940, 971–1040; `flush`/`fsync`, ID próprio e admissão inalterados; CLI-05 não alcançou a prova integrada |
| Decimal, teto US$ 5 e limites | lançador:53–55, 415–465, 994–1013, 1590; inalterados; cap > 5 foi recusado na focal, exaustão real não foi exercitada |
| Exclusividade, anti-reset e corrida única | lançador:481–659, 942–954, 1270–1285, 1632–1644; inalterados; CLI-02/07 passaram no recorte executado |
| Rotas, ZDR e ausência de fallback | lançador:57–69 e 660–746; política estrita inalterada; payload DeepSeek integrado não foi observado nesta focal |
| Retenção, liquidação e encerramento | lançador:1042–1109 e 1327–1336; inalterados; cenários CLI de retenção falharam antes do envio |
| Sandbox e teardown próprio | runner_ressalvas:1744–1883; bit a bit preservados; cleanup focal usa dublês e não prova sucesso real completo |
| Protocolo e modos | lançador:1666–1675 e 1784–1786; somente `calibrate`/`safe_retriever`, sem E10, baseline ou promoção |

“Preservada” significa ausência de alteração pelo patch e inspeção do mecanismo; não é uma nova aprovação integral de cada garantia de T-053.

## Prova literal pós-G3 — Falhou

TXT: `14 failed, 31 passed, 1 warning in 59.66s`; exit: `1`. JUnit: `tests="45" failures="14" errors="0" skipped="0" time="59.660"`. Extraí as contagens do XML existente, sem nova execução; coincidem com o relatório do construtor.

| Grupo | Passaram / falharam | Status literal | Alcance da evidência |
| --- | --- | --- | --- |
| CLI-01 | 0 / 1 | Falhou | Filho e import real observados; fluxo completo não concluído |
| CLI-02 | 1 / 0 | Passou | Conciliação sem runner/envio e valores idempotentes |
| CLI-03 | 4 / 0 | Passou | Sondas pré-bootstrap e limpeza das chaves/proxies enumerados |
| CLI-04 | 12 / 1 | Falhou | Pré-condições majoritariamente recusadas; teste de fixture no transporte real não chegou ao motivo esperado; ressalva de oráculo em A3 |
| CLI-05 | 0 / 1 | Falhou | Sem controles, contagens, vínculo 1-a-1 ou liquidação integrados; oráculo de identidade insuficiente em A2 |
| CLI-06 | 1 / 11 | Falhou | Prazo zero passou; envelope, quatro limites e seis retenções não chegaram ao cenário pretendido |
| CLI-07 | 2 / 0 | Passou | Lock real entre processos e histórico sem segunda corrida no recorte executado |
| CLI-08 | 11 / 0 | Passou | Resultado literal preservado; rotas e cleanup têm limites materiais em A3/A4 |

Hashes das provas existentes, conferidos e iguais ao relatório:

- TXT: `b572854967f4928b9aad1dce945682981c9a7f9825331f50ebf8c4d0db7447ac`.
- JUnit: `b0925095b4669a04780cf82779fc5b7970ed5acb01632fc88e853cb90600a958`.
- Exit: `4355a46b19d348dc2f57c046f8ef63d4538ebb936000f3c9ee954a27460dd865`.

As 14 falhas estão nos seletores listados em `pytest-cli-pos-g3.txt:717–730`: CLI-01, CLI-04 fixture real, CLI-05, envelope insuficiente, quatro limites por operação e seis retenções. Retornaram `calibration_execution_blocked`, em vez de conclusão positiva ou motivo financeiro esperado. Não reclassifico essas falhas como sucesso porque houve bloqueio fechado. Os comportamentos posteriores ao bootstrap permanecem **Bloqueado** por falta de configuração de ambiente; não foram demonstrados.

## Achados

### A1 — Alta: suporte pressupõe configuração administrativa não fornecida

**Arquivos/linhas:** `evals/tests/t054_cli_support.py:166–186,872–891,939–952`; `evals/tests/t053_financeiro_fixtures.py:164–198`; `evals/runner_ressalvas.py:1824–1835`; `packages/lineage/src/training_lineage/config.py:10–33,47–49`.

O helper chamado é `write_isolated_env_file` (não há necessidade de supor outro `write_test_env`): `setup_cli_workspace` cria `isolated.env` com sentinelas Gemini/OpenRouter e configuração de modelos/Qdrant, sem os obrigatórios `APP_POSTGRES_DB`, `APP_POSTGRES_USER`, `APP_POSTGRES_PASSWORD`. Conferi somente os nomes das chaves dos arquivos sintéticos preservados de CLI-01/05: nenhum `APP_POSTGRES_*`. A worktree não possui `.env`.

O runner recebe `env_file`, mas abre o engine administrativo com **`create_lineage_engine()` sem argumento**, antes de `ModelSettings.from_env(str(env_file))`. O default da linhagem é `.env` relativo ao cwd; `run_public_cli` fixa o cwd na raiz da worktree. `database_url` lê apenas `APP_POSTGRES_*` do arquivo recebido e do ambiente, com ambiente prevalecendo; não lê `DATABASE_URL` nem carrega automaticamente o arquivo passado à CLI. `_parse_env_file` do lançador apenas retorna um dicionário, não exporta valores. Logo, mesmo acrescentar as chaves somente a `isolated.env` não corrigiria a conexão administrativa atual.

**Não se perde no isolador:** `_build_clean_subprocess_env` copia o ambiente e exclui a lista de chaves em suporte:94–120; `_clean_operational_env` faz o mesmo com lançador:83–101; nenhuma lista contém `APP_POSTGRES_*`. `GuardSession._install_guards` (lançador:1111–1116) remove somente proxies e fixa o mapa local de custos. A guarda do processo pytest (fixtures:143–161) também não remove essas chaves. Se existissem no ambiente inicial, o código inspecionado as preservaria. Não há fundamento para corrigir a falha relaxando a limpeza de segredos/proxies.

**Evidência e grau de certeza:** os traces existentes de CLI-01/05 mostram pai, filho `--_in-isolated-child`, `runner_imported=true` na saída do filho e nenhuma chave sensível da lista; os ledgers desses casos contêm somente `opening` com valores zero, sem `admitted`/`settled`. Não há wire externo. Isso sustenta entrada no núcleo protegido e bloqueio anterior ao primeiro envio. O construtor informa falha em `create_lineage_engine`; o contrato inspecionado explica essa falha por configuração ausente. Porém `present_sensitive_env_keys` não inclui `APP_POSTGRES_*` e os logs/JUnit não preservam a exceção interna: a frase exata `ValueError("Defina APP_POSTGRES_DB no ambiente ou no .env")` em `relatorio-implementacao.md:166` é **inferência determinística se o ambiente estava vazio como relatado**, não traceback observado nesta revisão. Não se pode reconstruir retrospectivamente o ambiente do processo encerrado nem excluir todas as outras exceções sob o mesmo motivo genérico.

Classificação: lacuna de preparação do pacote de testes/ambiente e acoplamento preexistente do runner, revelados pela habilitação CLI; não uma regressão introduzida pelas duas mudanças do patch. Preservar as 14 falhas. Sem conexão configurada, a prova do fluxo real está **Bloqueado**.

### A2 — Alta: CLI-05 aceita ausência de identidade efetiva de embeddings

**Arquivos/linhas:** `evals/tests/test_t054_cli_calibracao.py:503–550`; `evals/tests/t054_cli_support.py:617–640,688–692`; `packages/llm/src/training_llm/__init__.py:200–225`; `evals/lancador_teto_calibracao_deepseek.py:695–699`.

O observador registra literalmente `wire_task_type`, mas a asserção só compara tipos quando `wire_tt is not None`. A separação 22/6 passa a ser contada por `payload_text_kind`, derivado do prefixo textual, e cruzada com a operação da guarda, também derivada do prefixo. `EmbedContentConfig` não informa `task_type`. Assim, mesmo um eventual CLI-05 verde com `None` não comprovaria a identidade efetiva documento/consulta exigida para consolidar o pacote numérico. Um tipo não nulo diferente dos dois tipos conhecidos também não é rejeitado por esse bloco.

Nesta focal, CLI-05 parou em `returncode` antes dessas asserções: **não foi observada contagem de embeddings**, nem 3/22/6/48, nem 79 envios. A lacuna de oráculo é estática e independente de A1. Divisão 22/6 e pacote operacional: **Bloqueado**. A aprovação G3 registrada não converte prefixo ou rótulo financeiro em identidade efetiva, nem autoriza mudar casos, contagens ou produto para obter sucesso.

### A3 — Média: alguns casos verdes aceitam bloqueio alheio ao requisito

**Arquivos/linhas:** `evals/tests/test_t054_cli_calibracao.py:414–422,938–959`.

`CLI-04[missing_operation_tariff]` exige apenas motivo não vazio e ausência de OpenRouter. Os dois casos de troca de rota de CLI-08 tampouco exigem o motivo específico ou evidência de chegada à fronteira relevante. Os manifestos temporários existentes desses três casos mostram `calibration_execution_blocked`; os filhos importaram o runner e não produziram envio externo. Portanto passaram literalmente sem provar que tarifa ausente/rota divergente causou a recusa. Não atribuo necessariamente a mesma exceção interna aos três: o caso de endpoint usa `allow_loopback=False`, por exemplo, e pode parar antes do engine.

A contagem JUnit permanece 31/14; não a altero. A interpretação de cobertura desses cenários está **Bloqueado**, e “CLI-08 Passou” não pode ser ampliado para validação efetiva completa de rotas. Correção futura do oráculo necessita decisão humana sobre casos G3.

### A4 — Média: cleanup focal usa dublês locais; não comprova teardown real após sucesso

**Arquivos/linhas:** `evals/tests/t054_cli_support.py:471–585,707–727`; `evals/tests/test_t054_cli_calibracao.py:985–1049`; `relatorio-implementacao.md:181–188`.

Somente o caso focal CLI-08 habilita `install_sandbox_boundary_spy=True`: substitui start/stop Qdrant, engines SQLAlchemy/linhagem e migração dentro do processo de teste. Os eventos preservados mostram criação/remoção de banco e start/stop como registros desses dublês, não execução real dessas operações. Os nomes “foreign” são sentinelas de asserção, não recursos alheios efetivamente provisionados nesse caso.

Há um único registro wire nos 45 diretórios temporários: neste cleanup, um GET **local** para `/collections/.../exists`, com zero reservas. Como `allow_loopback=False`, o transporte sintético captura esse GET e lança a exceção-sentinela. Isso prova sanitização e o caminho focal de finally com dublês, não retenção de envio faturável. Não confundir esse registro local com embedding ou inferência externa.

CLI-01/05 não habilitam o spy e tentam o sandbox real; falharam antes de concluir sua preparação. O teardown de produção está preservado no código. O construtor relata inventários Docker/Postgres iguais antes/depois, mas os inventários literais não estão anexados no pacote pós-G3: não confirmei independentemente a contagem de containers ou a comparação de recursos compartilhados. **Cleanup real completo após sucesso: Bloqueado**. O resultado focal com dublês continua **Passou** no alcance declarado.

### A5 — Baixa: limite de auditabilidade do diagnóstico e da ausência de segredos

**Arquivos/linhas:** `evals/tests/t054_cli_support.py:94–120,358–370,872–891`; `evals/lancador_teto_calibracao_deepseek.py:1690–1704`; `relatorio-implementacao.md:160–167,183–188`.

Sanitizar exceções é correto. O motivo fixo genérico preserva segredos, mas não identifica estágio/classe da falha; os traces não registram presença booleana de configuração Postgres. O suporte usa cópia do ambiente com exclusões, não uma allowlist completa; o teste de ausência de chaves cobre somente sua lista. Não há base para afirmar que qualquer segredo arbitrário do ambiente pai foi auditado. Nenhum vazamento real foi observado nos artefatos examinados, nenhum `.env` real foi copiado por esta revisão e os env-files gerados pelo suporte usam sentinelas. Essa constatação não é um scanner global de segredos nem prova do ambiente histórico completo.

## Segurança do suporte e das provas

**Passou, por inspeção no escopo:** a execução pública é `subprocess.run([sys.executable, "-m", LAUNCHER_MODULE, ...])`, seguida pelo filho real da CLI; não há chamada manual ao núcleo como contorno. Em CLI-01/05 runner/guarda não são substituídos. `sitecustomize.py` fica no diretório temporário de teste e envolve apenas fronteiras de transporte; dublês HTTP/sentinelas, tarifas fictícias e limites de fixture estão exclusivamente em testes. `isolated.env` é criado com permissão 0600. O spy local de A4 é exceção explícita do teste focal, não prova integrada nem implementação entregue ao produto.

O bloqueador de teste intercepta sockets/DNS/urllib/http.client, e a guarda financeira envolve os transportes sintéticos. Para os casos reais locais, só loopback é liberado; Docker usa imagem local com `--pull=never`, porta loopback e telemetria Qdrant desativada. Nos 45 diretórios de resultados preservados não há registros de `network_violations`; o único wire é o GET local descrito em A4. TXT/JUnit também mostram que as 14 falhas alcançaram a asserção de ausência de violações antes de falhar. **Nenhuma inferência paga observada**; custo zero nos bloqueios examinados significa nenhum envio admitido, não economia fabricada por liquidação incerta.

Limite: o bloqueador Python não é um firewall do sistema para subprocessos nativos/daemon Docker; não se infere uma auditoria de rede do host inteiro. Nesta tarefa não houve novas execuções, leitura de `.env` real, cópia de segredo ou acesso externo pelo revisor. Não há dublê introduzido em código de aplicação pelo patch.

## Status por requisito

“Prova CLI” conserva o resultado executado e a associação do pacote G3, sem alterar os resultados históricos T-053. Todos os mecanismos abaixo foram preservados pelo diff mínimo (**Passou por inspeção da preservação**), o que não substitui prova comportamental.

| Requisito | Prova CLI pós-G3 | Evidência e situação restante |
| --- | --- | --- |
| EVAL-FIN-001 | Falhou | CLI-01/05 falharam; CLI-03 passou. Fluxo real síncrono/assíncrono e reserva 1-a-1: Bloqueado por A1; identidade de embeddings: Bloqueado por A2 |
| EVAL-FIN-002 | Falhou | CLI-04 12/13, CLI-06 1/12; cap > 5 recusado. Envelope Gemini, teto no envio e sequência completa: Bloqueado por A1 |
| EVAL-FIN-003 | Falhou | Fixture com httpx real falhou antes do motivo esperado; validações estáticas passaram no recorte, ressalva A3. Limite demonstrável no transporte real: Bloqueado |
| EVAL-FIN-004 | Falhou | CLI-05 e limites CLI-06 falharam. Identidade por tentativa e bloqueio integrado subsequente: Bloqueado antes da admissão |
| EVAL-FIN-005 | Falhou | Seis retenções CLI-06 falharam antes da reserva; preservação sob timeout/429/503 nesse fluxo: Bloqueado, não Passou por saldo zero |
| EVAL-FIN-006 | Falhou | CLI-05 não chegou a liquidação; relação de custos e liberação comprovada no fluxo CLI: Bloqueado |
| EVAL-FIN-007 | Passou | CLI-02/07: idempotência, lock real e segunda corrida recusada. Alcance focal; não rerodados todos os cenários de corrupção/persistência do legado |
| EVAL-FIN-008 | Falhou | CLI-01/04/05/06 têm falhas; CLI-03/08 passaram literalmente. Sanitização focal com dublês passou; bootstrap completo/cleanup após sucesso: Bloqueado; limites A3/A4 |
| EVAL-FIN-009 | Falhou | Aceitação integrada CLI-01/05 falhou. Preservação de runners/protocolo/27 hashes: Passou por inspeção; modos proibidos e conciliação passaram. Sem nova prova comportamental dos dois runners |

Não considero qualquer requisito integralmente dispensado: **Não se aplica** não foi usado para esconder falha ou falta de ambiente. Regressão legada completa, RAGAS real, baseline/diff e promoção: **Não executado** nesta revisão e fora da autorização de execução. Operação paga e consolidação numérica: **Bloqueado** pelas condições e decisões ainda ausentes.

## Proposta mínima de correção futura — não aplicada

1. **Resolver A1 no suporte exclusivo T-054**, em `evals/tests/t054_cli_support.py` e, se necessário, fixture nova exclusiva de teste. Provisionar/configurar PostgreSQL local descartável autorizado, com credenciais próprias de teste e ciclo de vida explícito; construir o ambiente do subprocesso com `APP_POSTGRES_*` dessa fixture, validando loopback e sem aproveitar valores herdados do pai. Isso atende o contrato atual `create_lineage_engine()` sem mudar o runner. Não usar fallback para `.env` real, não copiar credenciais reais, não fazer `export` de segredos do pai e não relaxar `_clean_operational_env`, `GuardSession` ou a negação de rede. Acrescentar valores somente a `isolated.env` é insuficiente enquanto o engine administrativo ignora esse arquivo. Nenhuma instalação/download/dependência nova está autorizada por esta proposta.
2. **Resolver A2/A3 mediante revisão humana do oráculo**, em `evals/tests/test_t054_cli_calibracao.py` e documentação do pacote G3: exigir causa/estágio pertinente nos negativos e distinguir identidade efetiva observável de prefixo. `None` deve manter a divisão 22/6 Bloqueado. Não alterar contagens nem configurar `task_type` no produto nesta tarefa. Uma eventual mudança real de semântica de embeddings pertence a outro escopo e depende dos gates aplicáveis.
3. **Completar a prova e sua auditabilidade após autorização:** registrar presença booleana das chaves administrativas e estágio/classe sanitizados no suporte, sem valores/traceback bruto; preservar traces e inventários sanitizados relevantes no pacote autorizado. Manter a focal de cleanup com dublês identificada como tal e exigir prova real de sucesso/falha para conclusões sobre o ciclo completo. A coleta desses dados não foi executada nesta revisão.

**Gate necessário:** os dois arquivos de teste estão congelados por G3. Qualquer alteração, inclusive no suporte, exige decisão humana explícita sobre revisão dos casos, novos hashes/G3 e permissão do escopo pelo coordenador/humano (G1/G2 se houver ampliação). A focal única já foi consumida: esta proposta não autoriza repeti-la; nova execução focal depende de autorização expressa, preservando integralmente o resultado anterior. O acoplamento `runner_ressalvas.py:1825` é candidato a correção separada, se desejada, com sua própria autorização; não deve ser acrescentado ao patch mínimo T-054.

## Decisão e trabalho restante

- Revisão do diff mínimo: **Passou**, aprovação técnica restrita às duas alterações autorizadas.
- Prova focal desta entrega: **Falhou**, sem aceite de regressão pelo revisor.
- Fluxo integrado e comprovação numérica/financeira posterior ao bootstrap: **Bloqueado**; configuração do ambiente e oráculos exigem as decisões descritas.
- G4 T-054: **Não executado**, depende do humano; o parecer não o concede. G4 histórico T-053 não é alterado.
- Pacote operacional, tarifas/tetos vinculantes, cotas/elegibilidade Gemini, divisão efetiva 22/6 e corrida paga T-048: **Bloqueado**, sem aprovação inferida de G3 ou deste diff.
- Nova validação de governança, commit, push, merge e deploy: **Não executado**; nenhum deles foi autorizado por este despacho.

Único arquivo criado pelo revisor: `evidencias/T-054/revisao-openai-pos-g3.md`. Nenhum produto, teste, tarefa canônica ou prova antiga foi ajustado para obter aprovação.
