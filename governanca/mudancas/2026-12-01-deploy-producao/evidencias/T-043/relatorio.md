# T-043 — C1 API, C3, C8 e C9

Executor: openai, 2026-12-03. Sem commit, dependência nova, alteração de frontmatter ou de casos congelados. G3 por delegação consta no despacho; `apps/api/tests/test_api_security_t043.py` foi criado antes da implementação. Casos ASGI suplementares em `apps/api/tests/test_security_events_t043.py`.

## Entrega

- `security.py`: logger dedicado `training_api.security`, nível INFO e saída JSON por resposta relevante, esquema fechado (`timestamp` UTC, `event`, `result`, `status`, `user_key`, `origin_key`). Não registra corpo, caminho recebido, cabeçalhos, mensagens de exceção ou credenciais. Identidade da conta pelo HMAC existente `attempt_key`, origem por `origin_key`; identidade indisponível antes de autenticar é `null`, sem inferir usuário do cookie. Falhas de origem sem endereço válido têm origem `null`.
- Eventos de login (sucesso/falha), 429, 401, 403, CSRF/origem recusados, 404 autenticado, troca de senha, logout e logout-all. Os templates de DELETE `/users/me` e `/documents/{pedido_id}` também são cobertos centralmente, para integração com a frente T-044; sua implementação real pertence àquela tarefa. Um 404 autenticado é registrado genericamente sem consultar se o recurso existe para outro dono.
- `data/common_passwords.txt`: lista local versionada, embarcada via recursos do pacote, sem acesso externo. Cadastro e troca recusam as entradas sem distinguir caixa, bem como senhas contendo o e-mail inteiro ou `training`. A lista é uma seleção finita de senhas/padrões comuns, não uma base completa de vazamentos.
- `POST /auth/logout-all`: CSRF obrigatório; lock do usuário e revalidação da sessão dentro do lock; apaga somente tokens do mesmo dono diferentes do atual. Preserva sessão atual e sessões de outros donos; resposta 204 sem cache.
- Documentação desligada também desliga OpenAPI; `/healthz` dedicado fora do schema. Só o URL do healthcheck da API foi alterado em `infra/compose.prod.yaml`.

## Prova focal única

Comando executado uma vez:

```sh
uv run --no-sync --env-file .env pytest -q apps/api/tests/test_api_security_t043.py apps/api/tests/test_security_events_t043.py apps/api/tests/test_api_auth.py
```

Saída integral: `pytest.txt`. Exit 1: **6 passed, 53 errors in 24.51s**. Os 53 erros são de preparação da fixture `app`: `ValueError: Defina API_ATTEMPT_KEY_SECRET`; os fluxos HTTP não chegaram à execução. O banco descartável foi criado/migrado pelas fixtures; isso não comprova os endpoints. Nenhuma repetição, build, lint ou teste intermediário foi executado. O validador obrigatório de início de sessão passou (10 mudanças, 47 tarefas, 65 requisitos).

| Escopo | Status | Evidência / limite |
| --- | --- | --- |
| DEP-AUD-001, esquema fechado e eventos de exclusão/403/404 | Passou | 6 casos ASGI em `test_security_events_t043.py`; handlers de teste, sem alegar exclusão real |
| DEP-AUD-001, login/429/CSRF/origem/troca/logout na API real | Bloqueado | 2 casos novos e regressão HTTP sem fixture por segredo de teste ausente |
| DEP-SEN-001, cadastro/troca | Bloqueado | 8 casos novos sem fixture por segredo de teste ausente |
| DEP-SEN-001, encerrar outras sessões | Bloqueado | caso novo sem fixture por segredo de teste ausente |
| C9, healthz e docs | Bloqueado | caso novo sem fixture por segredo de teste ausente; healthcheck alterado por inspeção |
| Regressão HTTP congelada de autenticação | Bloqueado | 41 casos existentes sem fixture por segredo de teste ausente |
| Compose em execução, imagem instalada e revisão independente | Não executado | Fora desta prova focal e sem revisão do próprio executor |

## Pendências

Autorizar uma prova focal adicional com segredos efêmeros de teste (`API_ATTEMPT_KEY_SECRET` e `API_CSRF_SECRET`) explicitamente configurados, sem alterar casos congelados nem versionar valores de segredo. Os testes não dependem dos segredos de produção. A ausência de `API_CSRF_SECRET` não foi atingida nesta execução, mas ambas as configurações são obrigatórias. Depois, revisão anthropic e segurança pelo coordenador; não há alegação de conclusão integral ou aceite G4.

## Focal complementar R2 — 2026-12-03

Autorização explícita do coordenador no despacho `ctx_a229bdac74ca`: executar uma focal complementar com os dois segredos efêmeros distintos, preservando `pytest.txt`. Executado exatamente o mesmo conjunto de arquivos da primeira focal, uma vez, com `API_ATTEMPT_KEY_SECRET` e `API_CSRF_SECRET` gerados em memória por `secrets.token_hex(32)` (32 bytes aleatórios cada, 64 caracteres), conferidos distintos e passados somente ao ambiente do subprocesso. Nenhum valor foi impresso ou gravado em arquivo de configuração.

Saída integral: `pytest-r2.txt`. Exit 0: **59 passed in 26.36s**. O resultado confirma que os erros anteriores eram de preparação; a evidência histórica `pytest.txt` foi preservada. Nenhuma alteração em produto, casos congelados ou dependências nesta complementação; sem commit.

| Escopo | Status atual | Evidência / limite |
| --- | --- | --- |
| DEP-AUD-001, esquema fechado e eventos ASGI de exclusão/403/404 | Passou | 6 casos ASGI; exclusão real continua no escopo da T-044 |
| DEP-AUD-001, login/429/CSRF/origem/troca/logout na API real | Passou | 2 casos novos sobre Postgres descartável e regressão HTTP em `pytest-r2.txt` |
| DEP-SEN-001, cadastro/troca | Passou | 8 casos novos de política, incluindo lista, e-mail e produto, mais regressão |
| DEP-SEN-001, encerrar outras sessões | Passou | sessão alheia revogada, atual e outro dono preservados; CSRF exigido |
| C9, healthz e docs | Passou | healthz 200 com OpenAPI/docs/redoc 404 quando docs desligadas; healthcheck do compose apenas inspecionado |
| Regressão HTTP congelada de autenticação | Passou | 41 casos existentes sem modificações |
| Compose em execução, imagem instalada e revisão independente | Não executado | Não fazem parte desta complementação |

As pendências de preparação da seção anterior ficam resolvidas pela R2. Permanecem revisão anthropic e segurança pelo coordenador, integração das exclusões reais com T-044 e verificação operacional do compose; nenhum aceite G4 foi atribuído pelo executor. Validador de início desta complementação: Passou (10 mudanças, 47 tarefas, 65 requisitos).

## Correções da revisão anthropic — R3, 2026-12-03

Despacho `ctx_538e8ba89c3b`; decisões A2/A3/A4 registradas pelo coordenador em `tarefas/T-043.md`. A1 já resolvido por `3440a25`, sem alteração da web nesta rodada. Sem dependência nova, commit, edição de frontmatter ou alteração de casos congelados.

### A2 — lista pública embarcada

Substituída a seleção local por **46.825 entradas únicas**, todas com ao menos 12 caracteres e normalizadas com `str.casefold()`, mantidas na ordem das fontes. Fonte: SecLists, revisão fixada `081acf4308a0822a92d90fbb044f8393985f00ee`, licença MIT. Arquivos de origem:

- `Passwords/Common-Credentials/xato-net-10-million-passwords-1000000.txt`: 1.000.000 entradas de origem; 46.146 únicas após filtro.
- `Passwords/Common-Credentials/100k-most-used-passwords-NCSC.txt`: 99.840 entradas de origem; 1.197 únicas após filtro, acrescentadas com deduplicação. Este segundo recorte público conserva padrões como `password123456`, já coberto nos testes congelados.

A tentativa inicial com `xato-net-10-million-passwords-100000.txt` resultou em apenas 483 entradas únicas de tamanho suficiente, motivando a lista maior da mesma fonte. O arquivo completo de xato também foi inspecionado na seleção; a entrega usa somente as duas fontes identificadas acima. Não há senhas inventadas ou geradas para completar a contagem.

Procedência ao lado dos dados em `apps/api/src/training_api/data/common_passwords.provenance.json`: URLs imutáveis, revisão, licença, SHA-256 de cada origem e do resultado, contagens e receita de transformação. Aviso e texto MIT preservados integralmente em `SecLists.LICENSE`. A comparação usa `COMMON_PASSWORDS`, um `frozenset` carregado uma vez dos recursos UTF-8 do pacote, sem rede em execução. O leitor agora trata linhas iniciadas por `#` como dados válidos, pois a lista pública não contém cabeçalho de comentários.

### A3 — contexto do e-mail

A política recusa e-mail inteiro, trecho local inteiro e partes locais com 4 ou mais caracteres, sem distinguir caixa. Partes são segmentos separados por caracteres não alfanuméricos ou sublinhado (inclui ponto, hífen e `+`). O trecho local completo é considerado mesmo quando curto; partes isoladas de menos de 4 caracteres não são usadas. Casos cobrem cadastro e troca, caixa mista, endereço com `+`, ponto, hífen e sublinhado, além de controle aceito com parte curta.

### A4 — logger isolado

`training_api.security` agora tem `propagate=False`, handler próprio nomeado `training_api.security.json` e formatter explícito `%(message)s`; cada mensagem emitida pelo middleware já é o JSON de esquema fechado. A instalação verifica o nome do handler para evitar duplicação em recarga. Caso HTTP com handler raiz adicional confirma exatamente uma linha JSON no handler próprio e nenhum evento de segurança na raiz.

`apps/api/tests/security_capture_t043.py` é um plugin de teste novo, carregado explicitamente com `-p security_capture_t043`: liga o handler do `caplog` diretamente ao logger e o remove ao terminar, sem reativar propagação nem editar casos congelados. Novos casos em `test_api_security_review_r3.py`, escritos antes das correções (um exemplo de senha pública foi ajustado durante a seleção dos dados, antes da execução, sem alterar caso congelado).

### Prova focal única desta rodada

Executado uma vez, com dois segredos efêmeros distintos gerados por `secrets.token_hex(32)` e passados somente ao ambiente do processo. `PYTHONPATH` aponta também para `apps/api/tests` para carregar o plugin de captura:

```sh
uv run --no-sync --env-file .env pytest -q -p security_capture_t043 apps/api/tests/test_api_security_review_r3.py apps/api/tests/test_api_security_t043.py apps/api/tests/test_security_events_t043.py
```

Saída integral: `pytest-r3.txt`, exit 0, **37 passed in 13.27s**. `pytest.txt`, `pytest-r2.txt` e as provas anteriores foram preservadas. Sem build, lint, repetição de teste ou alteração de produto após a focal.

| Correção / controle | Status | Evidência |
| --- | --- | --- |
| A2, volume, normalização, procedência e rejeição em cadastro/troca | Passou | 7 casos novos; contagem e hash do recurso carregado conferidos |
| A3, trecho local/partes e controle de partes curtas | Passou | 11 casos novos HTTP sobre Postgres descartável |
| A4, JSON próprio e ausência de propagação/duplicação | Passou | 1 caso novo HTTP com handler raiz adicional |
| Regressão dos casos congelados T-043 | Passou | 18 casos originais, sem alterações, usando captura direta |
| Validador de início de sessão | Passou | 10 mudanças, 47 tarefas, 65 requisitos |
| Nova revisão independente e operação do compose | Não executado | Encaminhar ao coordenador; fora desta focal |

Hashes dos casos congelados conferidos antes da focal: `test_api_security_t043.py` = `49a1a96d27721e6183652b72d5ca954033425b98d9a79d34dfc0fc234c3d2c36`; `test_security_events_t043.py` = `e38264aae67b5bc779e8dc39236962e43109b231a14ccbebb75dfd0a43e02493`. A evidência histórica da R2 sobre a seleção local reduzida fica substituída pela lista pública e pela prova R3 quanto a A2/A3/A4; revisões e aceite final continuam com o coordenador.
