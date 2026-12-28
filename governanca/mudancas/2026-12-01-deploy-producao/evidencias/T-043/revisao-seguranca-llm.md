Revisão de `SegT043` sobre a entrega anterior à correção A2–A4; parecer original preservado.

# Relatório de revisão de segurança da T-043: log de eventos de segurança, lista de senhas comuns, logout-all e /healthz

## Veredito: **Falhou**

O motivo principal é o C3: a lista de senhas comuns não cumpre o que a correção prometia. Os demais achados são de severidade Baixa ou Informativa. Os outros itens pedidos passaram: dado pessoal e segredos fora do log, injeção de log, CSRF e isolamento do logout-all, `/healthz` e `openapi_url` em produção.

Não rodei nada: a revisão foi só de leitura. Onde algo depende de execução, marquei **[INFERENCE]**.

## Conferência ponto a ponto

| Item | Status | Base |
|---|---|---|
| Log sem e-mail, senha, token, cookie, CSRF ou IP em claro | **Passou** | `security.py:55-64` grava um esquema fixo com 6 campos: `timestamp`, `event`, `result`, `status`, `user_key` e `origin_key`. `user_key` é um HMAC do e-mail (`limits.py:17-18`, `126`; `auth.py:200`). `origin_key` é um HMAC da rede /32 ou /64 (`limits.py:21-32`). Corpo, cabeçalho, caminho e `detail` nunca entram no log. O access log do Uvicorn está desligado (`compose.prod.yaml:147`). |
| Injeção de log (quebra de linha, caracteres de controle) | **Passou** | Nenhum valor do log vem do usuário. `event` sai de `_ACTIONS` (`security.py:14-20`) ou de literais em `request.state.security_refusal` (`csrf.py:24,33`; `browser.py:20,29`). O caminho é o template da rota, não a URL bruta (`security.py:37-38`). As chaves são hex de 64 caracteres. Além disso, `json.dumps` escapa caracteres de controle. |
| Volume de log como vetor de DoS | **Falhou parcialmente (Baixa)** | Ver F3. O disco está protegido pela rotação, mas um flood anônimo apaga a evidência antiga. |
| Eventos completos para investigação | **Falhou parcialmente (Baixa)** | Ver F2. As recusas perdem a ação e o cadastro não gera evento. |
| Lista de senhas aplicada no cadastro e na troca | **Passou na aplicação, Falhou no conteúdo (Média)** | Cadastro: `auth.py:97`. Troca: `app.py:230`. O conteúdo da lista é o F1. |
| Sem vazamento por tempo de resposta | **Passou** | A checagem (`auth.py:83-86`) é uma consulta em `frozenset` mais busca de substring, em tempo independente da lista. No cadastro ela roda antes da busca do e-mail (`auth.py:97-98`), então não cria oráculo novo; a enumeração pelo cadastro já foi aceita no C11. Na troca, só roda depois de verificar a senha atual (`app.py:220-230`). A recusa já informa o motivo no 400, então o tempo não revela nada a mais. |
| logout-all com CSRF | **Passou** | `app.py:179` tem `dependencies=[Depends(require_csrf)]`. `require_csrf` depende de `current_user` e compara digests em tempo constante (`csrf.py:13-34`). |
| logout-all sem encerrar sessões de outro usuário | **Passou** | O `DELETE` filtra por `AccessToken.user_id == user.id`, com o usuário vindo da sessão autenticada; não há ID no corpo nem na URL (`app.py:192-195`). O usuário é travado com `FOR UPDATE`, o mesmo lock do login e da troca de senha, e a sessão atual é preservada pelo digest do cookie. |
| `/healthz` sem informação interna | **Passou** | `app.py:105-107` devolve só `{'status':'ok'}`, sem tocar no banco, sem versão e com `include_in_schema=False`. O healthcheck de produção usa `/healthz` (`compose.prod.yaml:205`). |
| `openapi_url` desligado em produção | **Passou** (com ressalvas no F4) | `app.py:78-80` zera docs, redoc e openapi quando `docs_enabled=False`. A produção fixa `API_DOCS_ENABLED: "false"` (`compose.prod.yaml:194`), e o Caddy ainda devolve 404 em `/openapi.json` (`Caddyfile:47-48`). |

## Achados

### F1 — Média — Lista de senhas comuns pequena demais; o C3 não está corrigido de fato
- **Arquivos:** `apps/api/src/training_api/data/common_passwords.txt:3-56` e `apps/api/src/training_api/auth.py:78-86`.
- **Problema:**
  - A lista tem 54 entradas. Umas 20 têm menos de 12 caracteres (`123456`, `password`, `qwerty`, `admin`, `letmein`, `password123`...). Elas nunca são consultadas, porque o tamanho mínimo de 12 (`config.py:47`; `auth.py:78`) já recusa essas senhas antes. Sobram cerca de 30 entradas que fazem efeito.
  - A comparação é por igualdade exata depois de `casefold`.
  - As "palavras do contexto" se resumem a `'training'` e ao e-mail **completo**. A parte local do e-mail (`alice2024alice!`) passa.
- **Senhas fracas de 12 ou mais caracteres que hoje passam:**
  - `Password@123`, `password@1234`, `123456789abc`
  - `aaaaaaaaaaaa`, `abcdefghijkl`
  - `minhasenha123`, `Brasil@12345`
  - `qwerty1234567`, `senha123456789`
  - e variações com espaço no fim
- **Por que importa:** a decisão do C3 era "lista embarcada das senhas mais comuns". O ASVS 5.0 V6.2.4 pede no mínimo as ~3000 mais comuns que obedecem à política de tamanho. Com o MFA adiado (C4), a força da senha é o controle principal contra password spraying.
- **Correção sugerida, sem dependência nova** (é só um arquivo de dados):
  - Embarcar uma lista pública de senhas comuns com milhares de entradas, já filtrada para 12 ou mais caracteres.
  - Recusar senhas que contenham a parte local do e-mail e senhas de um caractere só repetido.
  - Aplicar `strip` e NFKC antes do `casefold`.

### F2 — Baixa — Eventos incompletos para investigação
- **`security.py:42-49`:** quando o status é 429, 401, 403 ou 404, o `event` da ação (`login`, `logout_all`, `password_change`, `account_delete`) é substituído por `rate_limit`, `unauthorized`, `csrf_rejected`/`forbidden` ou `resource_not_found`. O esquema fixo (`security.py:55-64`) não tem um campo de ação ou rota. Com isso, um 429 no login não se distingue de um 429 no cadastro, na troca de senha, no chat ou no upload. Um `csrf_rejected` em `logout-all` também fica igual a um em `DELETE /users/me`. Dá para correlacionar com o log do Caddy só pelo horário, e não há request-id.
- **`security.py:14-20`:** `('POST','/auth/register')` não está em `_ACTIONS`. A criação de conta, com sucesso ou falha 400, não gera evento; só os 403 e 429 do cadastro aparecem.
- **Correção sugerida:** acrescentar um campo `action`, vindo do template mapeado, separado de `event`/`reason`, e incluir o cadastro.

### F3 — Baixa — Flood anônimo empurra os eventos antigos para fora da rotação
- **Origem dos eventos:**
  - Todo 401 gera uma linha, inclusive sem cookie: `auth.py:190-191` recusa antes de qualquer limite ou consulta ao banco, e `security.py:44-45` registra.
  - O 403 `origin_rejected` no login e no cadastro também gera linha (`browser.py:18-30`), e acontece antes de `reserve_login` e `register_attempt`.
  - Nenhum desses caminhos tem limite.
- **Rotação dos logs:**
  - Os logs da API rodam por tamanho: 10 MB × 5 (`compose.prod.yaml:12-16`). **[INFERENCE]** Com cerca de 250 bytes por evento, isso dá uns 200 mil eventos de histórico, que um cliente anônimo pode substituir em minutos com `GET /api/users/me` sem cookie.
  - O Caddy não tem limite de taxa, e o `roll_keep 10` em `Caddyfile:23-27` também descarta arquivos antes das 720 h por volume.
- **Efeito:** o disco não enche. O risco é apagar a evidência de um ataque anterior, como credential stuffing.
- **Correção sugerida:** não registrar 401 quando nenhum cookie foi apresentado (é barato e tira quase todo o ruído), ou agregar e amostrar recusas por `origin_key`. Também vale mandar os logs para fora do host, ou tornar a rotação por volume compatível com a retenção de 30 dias do runbook.

### F4 — Baixa — Contrato do OpenAPI inconsistente entre teste, docs e default
- **`apps/api/tests/test_api_auth_hardening.py:189`:** ainda afirma `client.get('/openapi.json').status_code == 200` com `docs_enabled=False`. Isso contradiz `app.py:80` e `test_api_security_t043.py:100-102`. **[INFERENCE]** Esse teste vai falhar.
- **`.env.example:91` e `apps/api/README.md:61`:** ainda dizem que `/openapi.json` "permanece disponível".
- **`config.py:43`:** o default é `docs_enabled=True`, então a configuração falha aberta se `API_DOCS_ENABLED` faltar. Em produção isso está coberto por `compose.prod.yaml:194`, `test_dep_seg_env.py:69,156` e pelo bloqueio no Caddy.
- **Correção sugerida:** atualizar o teste e os dois textos. Vale considerar um default `False`; nesse caso o `playwright.config.ts:35`, que espera `/openapi.json`, precisaria definir `API_DOCS_ENABLED=true` explicitamente.

### F5 — Informativa — `user_key` pode divergir para e-mail não ASCII
- **Problema:**
  - No login, a chave vem do `lower()` do Postgres (`limits.py:123-126`).
  - No caminho autenticado, vem de `str.lower()` do Python (`auth.py:200`).
  - **[INFERENCE]** Com collation C ou e-mail com caractere não ASCII, o mesmo titular recebe duas chaves diferentes. Isso quebra a correlação entre login e ações.
- **Correção sugerida:** usar a mesma normalização nos dois pontos.

### Fora do escopo `apps/api`, mas ligado ao C1
- `infra/Caddyfile:28-36` filtra os cabeçalhos `Cookie`, `Set-Cookie`, `X-CSRF-Token` e `X-File-Name`, mas grava `remote_ip`/`client_ip` em claro no access log da borda. O filtro do Caddy (`ip_mask` ou `hash`) resolveria. Vale confirmar se manter o IP inteiro na borda por 30 dias é uma decisão consciente.

## O que revisei
- **`apps/api/src/training_api/`:**
  - `security.py`, `app.py`, `auth.py`, `csrf.py`, `browser.py` e `limits.py`, todos inteiros.
  - `config.py`: campos, validações e `from_env`.
  - `database.py`: `TokenDatabase`, linhas 55-95.
  - `data/common_passwords.txt`, inteiro.
- **`apps/api/tests/`:** os testes da T-043, `test_api_security_t043.py` e `test_security_events_t043.py`; e o trecho conflitante de `test_api_auth_hardening.py`.
- **Infra, para confirmar o contexto de produção:** em `infra/compose.prod.yaml`, o comando, o ambiente, o healthcheck e o logging do serviço `api`; e o `infra/Caddyfile` inteiro.
- **Origem dos achados:** o `consolidado.md` da T-042, itens C1, C3, C8 e C9.
- Não li o `.env` e não executei nada.

**Checagens que o agente principal pode rodar:**
- `pytest apps/api/tests/test_api_auth_hardening.py::test_I1_no_store_and_I2_docs_optional`, para confirmar o F4.
- `pytest apps/api/tests/test_api_security_t043.py apps/api/tests/test_security_events_t043.py`.
- `uv run validar-governanca`.
