# T-046 (R3) — Plano pontual de correção e provas comportamentais

- **Base:** revisão independente `ctx_69f08774befe` sobre a R2 da T-046.
- **Natureza desta rodada:** somente planejamento (nenhum arquivo de produto, nenhum teste novo e nenhum teste congelado — inclusive `infra/tests/test_dep_img_imagens.py` — foram editados; nenhum CI remoto, push ou deploy foi acionado).

---

## 1. Plano pontual de correção

### 1.1 CI — artefatos visíveis, erro em ausência, validação prévia dos 4 digests e linguagem honesta (`.github/workflows/ci.yml`)
1. **Caminho visível e falha fechada no `upload-artifact` (`publish-candidates`):**
   - `actions/upload-artifact` v4+ (v7.0.2) exclui arquivos ocultos (`.*`) por padrão (`include-hidden-files: false`) e apenas emite aviso quando nada casa (`if-no-files-found: warn`).
   - Gravar o digest em caminho visível `digests/digest-${IMAGE_NAME}.txt` (sem ponto inicial) e configurar explicitamente `if-no-files-found: error` no `actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2`.
   - Em `promote-release`, baixar os 4 artefatos em `digests/` (`path: digests`) via `actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2`.
2. **Validar todos os 4 artefatos e digests ANTES de promover qualquer tag (`promote-release`):**
   - **Fase 1 (validação total):** verificar com `test -f` a presença dos 4 arquivos (`digests/digest-api.txt`, `digests/digest-worker.txt`, `digests/digest-web.txt`, `digests/digest-backup.txt`) e validar todos os 4 digests contra `^sha256:[0-9a-f]{64}$`. Se qualquer arquivo faltar ou qualquer digest for inválido, falhar imediatamente (`exit 1`) **antes** de invocar `docker buildx imagetools create` para qualquer serviço.
   - **Fase 2 (promoção sequencial):** somente após a Fase 1 aprovar todos os 4, executar `docker buildx imagetools create -t ...:${COMMIT_SHA} -t ...:latest ...@${dig}` para `api`, `worker`, `web` e `backup` (sem reconstruir) e gravar o conjunto dos 4 digests no `$GITHUB_STEP_SUMMARY`.
3. **Sem promessa falsa de atomicidade de tags:**
   - Como as 4 promoções no GHCR são chamadas sequenciais de `imagetools create` (não uma transação atômica do registry), remover qualquer menção a "promoção atômica" em `.github/workflows/ci.yml` e `docs/operacao/deploy.md`, descrevendo exatamente: **validação prévia dos 4 digests seguida de promoção sequencial sem rebuild**.

### 1.2 Restore — usar o digest restaurado no próprio `backup` e persistir a configuração em `ENV_FILE` (`infra/backup/restaurar-host.sh`)
1. **Pré-checagem completa antes de derrubar a pilha ou tocar em `ENV_FILE`:**
   - Validar `BACKUP_AGE_IDENTITY_FILE`, existência e permissão de escrita no diretório de `ENV_FILE` (para atualização atômica posterior), `manifest.json`, `image_tag` (SHA-40) e todos os 4 `image_digests.{api,worker,web,backup}` (`^sha256:[0-9a-f]{64}$`, zero fallback por tag em produção).
   - Se qualquer checagem falhar, sair com código != 0 sem executar `compose down`, `docker volume rm` nem modificar `ENV_FILE`.
2. **Não misturar conjuntos durante a restauração:**
   - Executar o próprio contêiner `backup` (`compose --profile ops run --rm ... backup restaurar.sh`) **com os 4 digests e `IMAGE_TAG` restaurados exportados** (`BACKUP_IMAGE_DIGEST="${RESTORE_BACKUP_DIGEST}"`, etc.), garantindo que a restauração rode exatamente na versão registrada no manifesto (e não na versão eventualmente mais nova presente em `ENV_FILE`).
3. **Persistir os 4 digests + `IMAGE_TAG` em `ENV_FILE` para próximos `up` e `backup-host.sh`:**
   - Após `restaurar.sh` concluir com sucesso e antes do `compose up -d --wait` final, atualizar atomicamente `ENV_FILE` (arquivo temporário no mesmo diretório com `umask 077` / `chmod 0600` + `mv`), substituindo exclusivamente as 5 chaves (`IMAGE_TAG`, `API_IMAGE_DIGEST`, `WORKER_IMAGE_DIGEST`, `WEB_IMAGE_DIGEST`, `BACKUP_IMAGE_DIGEST`) e preservando intactas todas as demais variáveis, comentários e segredos.
   - Assim, tanto o `compose up -d --wait` final quanto qualquer `docker compose up` ou `backup-host.sh` subsequente utilizam o conjunto exato restaurado, sem misturar conjuntos nem regredir para a versão anterior.

### 1.3 Alinhamento do runbook (`docs/operacao/deploy.md`)
1. **§4.4 (prova local com override de desenvolvimento):** atualizar o comando para `docker compose -f infra/compose.prod.yaml -f infra/compose.dev.yaml --env-file <arquivo> up -d --build --wait`, evitando reutilização silenciosa de imagens locais antigas.
2. **§7.4 e §9.2 (restauração):** documentar que `restaurar-host.sh` executa o contêiner `backup` no `BACKUP_IMAGE_DIGEST` do manifesto e atualiza atomicamente (modo `0600`) as 5 variáveis de imagem/digest em `/etc/training-system/.env.production` para que próximos `up` e `backup-host.sh` permaneçam consistentes.
3. **§11.1 (rotação do Caddy):** remover a sugestão imprecisa de `caddy reload` para forçar expiração por tempo em baixo tráfego; documentar o mecanismo real (em baixo tráfego, se houver exigência estrita de expiração temporal do arquivo ativo antes de atingir `10MiB`, usar rotação externa como `logrotate` com `copytruncate` sobre o volume `caddy_logs`).
4. **§11.2 (ausência de IP na borda):** alinhar a tabela de limiares de alerta à ausência de `remote_ip`/`client_ip` no Caddy: no log da borda (`/var/log/caddy/access.log`) os limiares são **agregados por status/rota (sem IP)**; a correlação **por origem (`origin_key` em HMAC)** é feita exclusivamente sobre o log estruturado de segurança da `api` (`docker compose logs api`).
5. **§11.3 (CI):** refletir validação prévia dos 4 digests seguida de promoção sequencial sem rebuild (sem prometer atomicidade de tags no GHCR).

### 1.4 Alteração mínima proposta no congelado `infra/tests/test_dep_img_imagens.py` (NÃO TOCADO NESTA RODADA)
- **Arquivo congelado (T-033):** `infra/tests/test_dep_img_imagens.py` (`sha256: 06ce83660f98399d6487b5e779a222140f4255e580d7c937a44d67f9421404ba`) — não constava na lista dos 7 arquivos autorizados na Opção B.
- **Por que precisa de ajuste mínimo (apenas nos 2 testes `@pytest.mark.image_build`):**
  - Nas linhas **105–109** (`test_imagem_construida_nao_roda_como_root_nem_contem_segredos_ou_testes`) e **170–174** (`test_imagem_api_carrega_reranker_sem_rede_externa`), o teste chama `run_compose(env_file, ["build", ...])` sem `COMPOSE_DEV` (que agora falha porque `compose.prod.yaml` não tem `build:`) e depois lê `image` de `resolve_compose_config(tmp_path)` (que agora retorna o digest sintético `@sha256:1111...` em vez da tag local construída por `COMPOSE_DEV`).
- **Diff mínimo proposto (mediante autorização expressa antes de editar):**
  1. Importar `COMPOSE_DEV` de `conftest` e `yaml`.
  2. Nas linhas 105–109 e 170–174, passar `extra_files=(COMPOSE_DEV,)` no `run_compose(..., ["build", ...])` e resolver `image` via `run_compose(env_file, ["config"], extra_files=(COMPOSE_DEV,), ...)` (obtendo a tag local efetivamente construída).
  3. **Nenhuma asserção** (não root, sem segredos, sem testes, sem ferramentas de build, reranker offline) é alterada ou afrouxada.

---

## 2. Provas comportamentais propostas (sem CI remoto nem deploy)

Todas as provas abaixo rodam localmente em `infra/tests/test_dep_aud_sup_borda_ci.py` (sem CI remoto, push ou deploy):

1. **Comportamento observável de `promote-release` (executando o script real do step contra stub de `docker` em `PATH` temporário):**
   - Extrai o `run:` real do step de promoção em `.github/workflows/ci.yml` e executa em `tmp_path` com um stub gravador de `docker` e `GITHUB_STEP_SUMMARY` temporário:
     - **Ausência de 1 artefato (`digests/digest-web.txt` ausente):** falha com exit != 0 e comprova **0** chamadas a `docker buildx imagetools create`.
     - **3 digests válidos + 1 inválido (`digests/digest-web.txt` = `latest`):** falha com exit != 0 e comprova **0** chamadas a `docker buildx imagetools create` (prova que nenhum serviço é promovido antes de todos os 4 serem validados).
     - **4 digests válidos:** retorna 0, comprova 4 chamadas a `docker buildx imagetools create` (para `api`, `worker`, `web`, `backup` com `:${COMMIT_SHA}` e `:latest`) e verifica o bloco completo dos 4 `*_IMAGE_DIGEST` gravado em `GITHUB_STEP_SUMMARY`.
   - Confere também na estrutura YAML de `publish-candidates` que o `path:` de `upload-artifact` não contém componente oculto (`.*`) e declara `if-no-files-found: error`.
2. **Comportamento observável de `restaurar-host.sh` (executando o script real contra stub de `docker` + `ENV_FILE` com digests divergentes):**
   - `ENV_FILE` inicia com digests da "versão nova" (`sha256:aaaa...`, `bbbb...`, `cccc...`, `dddd...`) e modo `0600`.
   - **Negativos (legado sem `image_digests`; 1 digest inválido):** exit != 0, **0** chamadas a `down`/`volume rm`, e `ENV_FILE` permanece **byte-a-byte intacto**.
   - **Positivo (manifesto com 4 digests da "versão antiga" `1111...`..`4444...`):**
     - comprova que a chamada `backup restaurar.sh` recebeu `BACKUP_IMAGE_DIGEST == sha256:4444...` (digest do manifesto, não o `dddd...` do `ENV_FILE` anterior);
     - comprova que `ENV_FILE` em disco foi atualizado com os 4 digests + `IMAGE_TAG` restaurados, mantendo modo `0600` e todas as demais variáveis/segredos intactos;
     - comprova que o `compose up -d --wait` final recebeu os 4 digests restaurados.
3. **Coerência do runbook + Caddy real:**
   - Mantém as provas reais já existentes (`caddy adapt` + JSON emitido pelo Caddy `2.10.2-alpine` com canários inertes) e verifica o alinhamento de §4.4 (`--build`), §7.4/§9.2 (persistência de `ENV_FILE`), §11.1 (rotação externa sem `caddy reload`), §11.2 (agregado sem IP na borda vs `origin_key` HMAC na API) e §11.3 (sem promessa de atomicidade).

---

## 3. Dependências e escopo
- **Nova dependência:** nenhuma.
- **Autorização necessária antes da implementação da R3:** aprovar este plano R3 e autorizar a alteração mínima no arquivo congelado `infra/tests/test_dep_img_imagens.py` (seção 1.4).
