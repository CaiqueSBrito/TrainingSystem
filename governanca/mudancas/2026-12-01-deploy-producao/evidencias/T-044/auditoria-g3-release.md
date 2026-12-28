# Auditoria pré-G3 de release — T-044 e T-047

Auditoria de 2026-12-13, base `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. A conferência usou um worktree destacado e temporário com cópia das tarefas, emendas de ADR, casos, documentos e manifestos presentes no workspace do despacho, inclusive os arquivos ainda não rastreados. `sha256sum --strict -c` confirmou as 15 entradas dos quatro manifestos. Os hashes da origem também conferiram na cópia.

| Verificação | Estado |
| --- | --- |
| Integridade dos quatro manifestos e das 15 entradas | **Passou** por SHA-256 |
| Coerência do oráculo BD-11/BD-12 com a ADR-0020 | **Falhou** por inspeção. O `search_path` exigido diverge. |
| Testes, coleta, validador, typecheck, lint, build e provas operacionais | **Não executado**, conforme o escopo somente leitura |
| T-044 e T-047 | Ambas em `planejar`, com `casos_aprovados: []`, `evidencias: []`, `bloqueio: null` e G3 pendente |

## Versões e decisões aplicáveis

| Registro | Alcance |
| --- | --- |
| Google `ctx_80d75e6689b2`, revisão de `389738b` | ADR-0021 aprovada para C4/C10. Primeira emenda da ADR-0020, §6, reprovada por gatilhos diferíveis disparando após a saída da função privilegiada. O parecer também apontou a necessidade de uma fonte de recibos posterior ao backup restaurado. Relatório em `evidencias/T-044/revisao-adr-google.md`. |
| Google `ctx_19bfb5840095`, após ajuste documental OpenAI `ctx_8d07da0dcd2f` | **Passou** para o desenho dos diferíveis e da restauração. A versão ajustada valida eventos pendentes com sinal vazio, mantém as três constraints imediatas durante a cascata e limpa o sinal antes do retorno. Relatórios em `evidencias/T-044/ajuste-adr0020-diferidos.md` e `evidencias/T-044/reavaliacao-adr-google.md`. |
| Google `ctx_7add3079050b` → Google `ctx_f8492bb75397` | A primeira revisão da fila **Falhou**. A R2 dos deltas de desenho e casos propostos **Passou** por inspeção, com UUID novo após apagar versão e reserva, tratamento explícito sem versão, logging fechado, retomada transacional de `failed` e contratos/OpenAPI no escopo. Os dois resultados estão em `tarefas/T-044.md`. |
| Google `ctx_16d6fef24271` → Google `ctx_d95467ba9057` | **Passou** por inspeção das emendas vigentes da ADR-0012 e da ADR-0020, entregues em `ctx_d74b1550fda8`. Depois, **Passou** por inspeção dos casos materializados de contratos R2-15, entregues em `ctx_540d03b23e83`. A tarefa registra os pareceres. Os pacotes de backend e infra, de `ctx_e7f173d9a2d4` e `ctx_425c879827fa`, respectivamente, têm registro de materialização e integridade. O histórico consultado da tarefa não registra parecer independente específico sobre esses dois conjuntos de arquivos executáveis. |
| OpenAI `ctx_bb865d72039f` → ajustes `ctx_c48e2c064697` → OpenAI `ctx_6ed2a596e34a` | A primeira revisão web apontou lacunas de mensagem após navegar e semântica de 202. A reavaliação inspecionou o pacote vigente de 13 casos (6 documento, 4 conta, 3 sessões), deu os achados por fechados e o considerou apto a G3. O caso CTA-02 desmonta a origem, monta `LoginForm` com a URL efetivamente capturada e exige aviso de pendência. O registro está em `tarefas/T-047.md`. |

Os pareceres mais recentes sobre fila, emendas, contratos e web estão resumidos nas tarefas. Os manifestos indexam os arquivos de cada pacote. Os manifestos históricos `planejamento.sha256`, `planejamento-fila.sha256` e `planejamento-r2.sha256` também conferiram, com seis entradas documentais. A ordem de leitura é casos iniciais → suplemento de fila → `deltas-desenho-r2.md` e `casos-bloqueantes-r2.md` → emendas vigentes nas ADRs 0012/0020 → pacotes materializados abaixo. Os nomes de arquivos sugeridos no planejamento histórico cedem aos caminhos dos quatro manifestos atuais.

SHA-256 das decisões lidas na cópia, para identificar a versão de referência da auditoria.

```text
9266d935c82e8da9a8a3c299a1050cc3b6a6058e9a2bd3ed7d63bfd15d97b7d7  docs/adr/0012-fila-procrastinate-postgres.md
b22f86894c556220b5afc24cace8e41153ec43684825c3b27bf655461ac53cf5  docs/adr/0020-papeis-banco.md
84a808f12cb170e81a2fea209c1ceafea19589f7fe0859bbbf9514f0c1b80b93  governanca/mudancas/2026-12-01-deploy-producao/delta.md
```

O delta, em `DEP-LGPD-001` (linhas 73–78), exige exclusão efetiva no PostgreSQL e no Qdrant. A ADR-0020 §§6.1/6.5 e a emenda da ADR-0012 especificam o momento da aceitação. A API retorna `202`, `Cache-Control: no-store` e `{receipt_id, status: "cleanup_pending"}` após o commit que confirma cascata, recibo e obrigação na mesma conexão e transação. A conclusão Qdrant requer confirmação da limpeza e ack persistido. O worker existente usa a fila `erasure`, recupera `doing` órfão, preserva `failed` para retomada restrita e purga só depois de `succeeded`. Documento sem versão tem obrigação explícita `none`, sem chamada ao Qdrant. O UUID novo protege reenvios e recadastros, e o trabalho antigo continua sujeito à coordenação por locks/fencing ou recusa de processamento ativo. Sem consulta pública por recibo. As ADRs 0011, 0013 e 0014 vinculam os tipos web à API real. A ADR-0017 define o uso e a recuperação do CSRF. Para `DEP-SEN-001` (delta, linhas 80–84), o `POST /auth/logout-all` existente responde `204` e preserva a sessão atual.

## Lacunas verificáveis

1. **T-044, divergência antes do congelamento de infra.** A ADR-0020 §6.1, linha 117, e `casos-g3.md`, BD-11, linha 43, exigem `pg_catalog, public, pg_temp`. O caso executável `infra/tests/test_dep_lgpd_grants_migrate_t044.py:201` exige exatamente `pg_catalog, pg_temp` depois de remover espaços. BD-12 restaura esse segundo valor na linha 286, também reproduzido em `pacote-g3-infra.md:20`. O manifesto confere com os bytes atuais. O oráculo e a ADR continuam incompatíveis. Resolver com o orquestrador e os donos de infra e da ADR antes do G3 desse pacote. Se prevalecer o texto vigente, alinhar o teste ainda pré-G3 e atualizar o pacote/manifesto de infra, submeter a nova revisão e reapresentar os hashes. Uma alteração da ADR exige decisão humana.
2. **T-047, os dois arquivos novos entram no typecheck de projeto.** `apps/web/tsconfig.json:33–42` inclui `**/*.ts` e `**/*.tsx` e exclui apenas `node_modules`. `apps/web/package.json:12` executa `tsc --noEmit`. `apps/web/tests/exclusao-conta-sessoes-t047.test.tsx:133` e `:456` contêm imports literais de `../src/components/auth/DeleteAccountForm` e `../src/components/auth/SessionsPanel`. Esses módulos estão ausentes no snapshot. Estarem dentro de `await import(...)` adia o carregamento em execução, mas o compilador ainda resolve os módulos durante a checagem. A consequência esperada por inspeção é TS2307 se o projeto incluir esses casos sem os componentes. `DocumentsPanel` e `LoginForm` existem. O CI chama typecheck antes do Vitest e antes do build em `.github/workflows/ci.yml:146–159`. O contexto da imagem exclui os testes em `.dockerignore:23,29–32`, então o caminho do Docker não serve para verificar esse bloqueio do checkout. Preservar a preparação e o congelamento em worktree isolado e integrar os casos intactos com os componentes reais depois do G3. Uma prova inicial isolada, se autorizada, deve distinguir ausência de módulo ao compilar de falha comportamental ao executar. Estado do typecheck nesta auditoria **Não executado**.
3. **G2 registrado e descrição de escopo da T-044 precisam ser conciliados no despacho.** `tarefas/T-044.md:24` lista API, lineage e remoção em retrieval/ingestion. A autorização literal R2 está nas decisões, e `deltas-desenho-r2.md:71–82` distribui também worker, contratos, infra, runbook e sincronização web entre donos. Registrar os limites por papel na tarefa ou nos despachos autorizados antes de construir. Preservar o contrato inalterado de `infra/migrate/migrar.py::_apply_grants_and_verify(conn, app_user, expected_head)`. Reservar a próxima revisão Alembic e alinhar a constante `WORKER_REVISION`, hoje `0008` em `apps/worker/src/training_worker/app.py:9`.
4. **A conclusão e sua prova precisam aparecer no registro.** O delta não explicita a janela eventual do Qdrant. Registrar sua interpretação ou ajuste autorizado com requisitos e orquestrador, incluindo o que 202 prova e o que exige evidência posterior, sem reduzir a obrigação de exclusão. O caso R2-14 usa dublê de Docker e leitura do runbook em `infra/tests/test_dep_lgpd_restore_t044.py:22,94,244`. Ele verifica a barreira de tráfego, e fica pendente provar em pilha descartável a reaplicação de um recibo posterior ao dump, a criação/retomada da obrigação e a drenagem real com uma fonte recente e chave. O restore atual restaura o backup e sobe a pilha em `infra/backup/restaurar-host.sh:87–98`. Para R2-15, os casos de contrato verificam modelos e schemas, os casos API verificam a resposta HTTP e os web usam dublê de rede. A equivalência do OpenAPI real e dos tipos gerados, a navegação no navegador e o cookie real ficam para prova integrada.
5. **T-043 é dependência da T-047.** Nesta base, a rota existe em `apps/api/src/training_api/app.py:179` e o POST está em `apps/web/openapi.json:1075`; os caminhos `/documents/{pedido_id}` e `/users/me` só têm GET no artefato atual. `tarefas/T-043.md` ainda marca `construir`, com revisão Anthropic reprovada, A1 registrado como resolvido em `3440a25` e decisões A2–A4 registradas. `tarefas/T-042.md` marca `revisar`. A existência de `logout-all` satisfaz uma dependência de interface, e o orquestrador precisa conferir o estado das dependências antes de integrar a T-047.
6. **Política de tentativas ainda proposta.** A ADR-0020 §6.5, linha 187, mantém cinco tentativas por ciclo e backoff de 30/60/120/240 segundos como proposta a aprovar com os casos. `apps/worker/tests/test_worker_erasure_t044.py:114–137` já fixa esses números. Incluir a decisão material no G3 da T-044. O SQL vendorizado da Procrastinate 3.12.0 conferiu com o hash previsto `224a8d0fcaf5ff862aa7d9149169a1733687cf90a3b2494c630ae6d7a500e98b` e prevê `doing` e `failed` em `retry_job_v2` (linhas 403 e 420). A operação R2 para `failed` segue o desenho revisado de substituição atômica. A leitura do SQL vendorizado não verifica o catálogo de uma instância.

## Inventário para congelamento

Caminhos relativos à raiz. Cada linha foi conferida no worktree isolado. Registrar em `casos_aprovados` cada arquivo de caso e o helper de backend com `{ arquivo, sha256, em }` após G3, usando a data real. Anexar à decisão os hashes dos quatro manifestos e dos documentos que eles indexam. O inventário de infra abaixo identifica precisamente o pacote atual em divergência. Se ele for corrigido antes do G3, o registro deve usar os hashes revistos.

### Manifestos

```text
6b95f3738bfcf9ff63577628ec86a31292758c0bac80b896865f818455295254  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/backend-g3.sha256
89bb8bf3bd831bd99fb5d58c4013837d4d3c105a83ac8a1dc66f4f9cc5ebc3c8  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/infra-g3.sha256
b2ab767382ca1cd4aeee13e722ab25722dddcafa5424de0438df668896a3f3c9  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/contratos-g3.sha256
0c0fb49a8f2bdeb05a67bc3beaaffcc453a8111a265ada95e08aee2ccc66f19b  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-047/web-g3.sha256
```

### T-044 backend

```text
0e35f9a70e18f73b5c67a1398e4fa202f05675b7b7b8d4262982d51bad2b43c8  packages/lineage/tests/erasure_support_t044.py
993f20270e1cd6f13980c997e83dd4001565841002d7ee862d21983e24cbc0c4  packages/lineage/tests/test_erasure_t044.py
d3879d20360350fd27d5dbe94d78c1069fd96bc501c4d05899dec4d383862aa5  apps/api/tests/test_api_erasure_t044.py
1621d5b81936adb319da87c71c07e2cf3775fbab73d63d403ebe82a0d6798867  apps/worker/tests/test_worker_erasure_t044.py
a13517e3ef41389f717b3734a8f32043c2336f2299d4dcf04f2c71f60137bc5e  apps/worker/tests/test_queue_logging_t044.py
e79eece2dd2e1c2c179dce99caa404f05af2b669115739880b12352f353f7b5a  packages/ingestion/tests/test_erasure_qdrant_t044.py
0dd1cad12e3a7df5442ddf542a49a24a65aa7d40308202ef55d6b56bdce791e1  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-backend.md
```

### T-044 infra

```text
727667cbbf5789e81964ba1caf71784fc1b98da7af718a56d3b918c52997367d  infra/tests/test_dep_lgpd_grants_migrate_t044.py
339f3083818ac1d87cb78f1a62d17e5ca08b44faf9588bf47fd8242965909262  infra/tests/test_dep_lgpd_restore_t044.py
5359ad4ed072bd961af706b35b1d92c8377307b7c4ec7b005673277b05eeae56  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-infra.md
```

### T-044 contratos

```text
93055d6c7d133729fb4d3fbfa70012b17d26873afa3a0c0859082c50fef6b95c  packages/contracts/tests/test_erasure_contracts_t044.py
68fb26c3ca5786f4bdf19939930f7aad9d2a0d6e83b330f44abce0fe075db3e3  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-contratos.md
```

### T-047 web

```text
99b5fb93f1cdc830c81d5ccf59c4d2cedb6fc9bb9498a91ec4d79dcfd24b7f99  apps/web/tests/exclusao-documentos-t047.test.tsx
7c47abf5abeca989f8777b8f917f0f47d9d3a134b91c182196909faff7e888bf  apps/web/tests/exclusao-conta-sessoes-t047.test.tsx
c0c367035fbbe3e82dcbb0eb351b4bcf8174a4d99c1847e63cf2ed07cb832eb9  governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-047/pacote-g3-web.md
```

## Registro literal do humano

- G2 em ambos os frontmatters, em 2026-12-02: “continue as implementações em loop, como anteriormente, de forma autônoma, após o deploy estar pronto, faça uma revisão de segurança com base na OWASP”.
- Delegação anterior em `governanca/progresso/progresso.md`, em 2026-12-01: “Continue a implementação em loop, ate ter uma aplicação pronta para deploy, caso precise tomar decisões, considere as regras de negócio busque na internet algo e resolva de forma autônoma”.
- Decisão sobre a recuperação da T-044 em `tarefas/T-044.md`: “Sim, utilize a fila existente e continue em loop”.
- Autorização do escopo R2 da T-044 em `tarefas/T-044.md`: “Sim, autorizo o escopo da T-044, continue em loop”.

Frases propostas para obter a decisão. Registrar o texto efetivamente recebido, a data e a referência da mensagem em cada tarefa, com os hashes dos materiais efetivamente aprovados.

> T-044, após resolver a divergência de infra: “Aprovo o G3 da T-044 para os casos de backend, infraestrutura e contratos identificados no inventário apresentado, com os SHA-256 aprovados, incluindo o helper de lineage. Aprovo cinco tentativas por ciclo, com backoff de 30, 60, 120 e 240 segundos. A resposta 202 registra aceitação durável com limpeza pendente. A conclusão exige confirmação Qdrant e ack persistido. Autorizo a construção no escopo R2 pelos papéis e arquivos registrados.”

> T-047: “Aprovo o G3 da T-047 para os dois arquivos de casos identificados no manifesto web apresentado, com os SHA-256 aprovados. Autorizo a construção em apps/web após a disponibilidade dos contratos e rotas reais da T-043 e da T-044. A interface deve informar limpeza pendente após HTTP 202 e preservar a sessão atual após HTTP 204 no encerramento das outras sessões.”

## Ordem de integração por papel

1. **Orquestrador + requisitos.** Resolver BD-11/BD-12 e registrar o alcance do G2 por papel, a semântica de DEP-LGPD-001 e a política de tentativas. Conferir os estados de T-042/T-043, fixar o ponto de partida da T-044 e da T-047, coordenar a nova cabeça Alembic e a janela para `apps/api/src/training_api/{app,auth,security}.py`. Apresentar as versões ao humano e registrar o G3 por tarefa antes da construção. Se o humano aprovar somente parte do material, registrar o subconjunto explícito e manter pendente a parte restante.
2. **Arquiteto (Anthropic → Google).** Entregar `training_contracts.erasure.ErasureRequest` e `ErasureAccepted` com exports públicos em `packages/contracts`, conforme R2-15. Fixar com backend as assinaturas e limites da ADR-0020, e combinar com avaliação/observabilidade um único editor de `docs/operacao/deploy.md`.
3. **RAG backend (OpenAI → Anthropic).** Integrar migração aditiva, linhagem e adaptador de remoção em Qdrant. Coordenar a revisão Alembic e contratos de integração com infra e worker. Integrar fila, retomada, purga e logging antes de disponibilizar a aceitação pela API. Montar os dois DELETE na API real com autenticação, CSRF, reautenticação e resposta tipada. Preservar o comportamento de `logout-all` da T-043 e comunicar ao frontend a versão real montada da API.
4. **Avaliação/observabilidade (Google → OpenAI).** Integrar `infra/postgres/grants.sql` e `infra/migrate/migrar.py` depois de fixadas assinaturas/revisão. Em paralelo aos adaptadores da T-044, preparar restauração em `infra/backup/`, observabilidade da obrigação e o runbook com o arquiteto. Juntar migração, grants/verificador, worker e API antes da prova focal da T-044. Incluir explicitamente os casos de `infra/tests/`, pois `pyproject.toml:24` não os inclui na seleção padrão. Vincular a prova por requisito aos resultados e provar a restauração em pilha descartável.
5. **Frontend (Google → OpenAI).** Após o G3 da T-047 e a integração das rotas reais, gerar `apps/web/openapi.json` pela API e `apps/web/src/api/schema.d.ts` pelo OpenAPI. Integrar cliente e componentes reais junto aos casos congelados da web. Fazer as provas da T-047, incluindo checagem de projeto e navegador para conta, documento, sessões e cookie real. O isolamento pré-G3 permite manter o fluxo de CI e a configuração TypeScript como estão.
6. **Orquestrador.** Conferir cada requisito, integrar as revisões independentes pelos provedores efetivos e encaminhar a revisão obrigatória do `security-reviewer` em ambas as tarefas. Registrar G4 somente com aceite humano. Commit, push, merge e deploy seguem autorização humana.
