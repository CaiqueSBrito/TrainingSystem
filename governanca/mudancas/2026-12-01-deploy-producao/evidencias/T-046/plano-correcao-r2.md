# T-046 (R2) — Plano final refinado e casos propostos para G3

- **Base:** reprovação da revisão independente OpenAI ([revisao-openai.md](revisao-openai.md)) e refinamento de G3 (`ctx_0fd5975b6d05`).
- **Natureza desta rodada:** somente planejamento e especificação de casos comportamentais (nenhum arquivo de produto, nenhum dos 7 testes congelados e nenhum teste novo foram editados; nenhum CI, push ou deploy foi acionado).

---

## 1. Plano pontual de correção por frente

### 1.1 Borda Caddy — minimização real do log JSON (`DEP-AUD-001` / C1)
- **Causa raiz:** Go canoniza cabeçalhos (`X-CSRF-Token` → `X-Csrf-Token`) e o `filterencoder` do Caddy compara chaves literalmente; além disso, o log padrão inclui todos os cabeçalhos, query string e IPs (`remote_ip`/`client_ip`).
- **Correção em `infra/Caddyfile`:**
  - Remover grupos inteiros de dados sensíveis no `format filter { wrap json; fields { ... } }`:
    - `request>headers delete` (remove todos os cabeçalhos de requisição — `Cookie`, `X-Csrf-Token`, `X-File-Name`, `Authorization`, `User-Agent`, etc. — imune à canonicalização de capitalização do Go);
    - `resp_headers delete` (remove todos os cabeçalhos de resposta, incluindo `Set-Cookie`);
    - `request>remote_ip delete` e `request>client_ip delete` (sem IP em claro na borda; a correlação de origem em HMAC permanece no log de segurança estruturado da API);
    - `request>uri query` / `request>uri regexp "\\?.*$" ""` (preserva o path sem query string, eliminando parâmetros sensíveis na URI);
    - manter `log_credentials` ausente.
  - Garantir que campos de mensagem (`msg`, `error`) e `request.uri` não exponham canários nem dados pessoais, validado sobre o JSON realmente emitido pelo Caddy `2.10.2-alpine`.

### 1.2 Retenção sem promessa falsa e clareza sobre alertas (`DEP-AUD-001` / C1)
- **Correção em `docs/operacao/deploy.md` (§11.1 e §11.2):**
  - Descrever exatamente o comportamento do `filewriter` do Caddy:
    - `roll_size 10MiB` rotaciona por tamanho; `roll_keep 10` limita a 10 arquivos rotacionados (~100 MiB, podendo encurtar o histórico abaixo de 30 dias sob tráfego intenso);
    - `roll_keep_for 720h` (30 dias) expira **apenas arquivos já rotacionados** — o arquivo ativo `/var/log/caddy/access.log` não expira sozinho em baixo tráfego até atingir `10MiB` ou sofrer rotação externa agendada pelo operador.
  - Declarar explicitamente em §11.2 que **não há motor ou agente de alerta instalado na pilha básica** e que os limiares documentados destinam-se à configuração de monitoramento externo pelo operador.

### 1.3 Scanner OCI imutável (contrato real confirmado) e publicação em duas fases: candidata → promoção (`DEP-SUP-001` / C5 e C6)
- **Contrato real da imagem OCI do OSV-Scanner (inspecionado diretamente no GHCR em `2026-12-03`):**
  - Referência imutável: `docker://ghcr.io/google/osv-scanner-action:v2.7.1@sha256:3fa25659351c9a5527b30d73b6f3c2ee0bcac106d6220948211d87379d08f243` (index OCI multi-arch da release `v2.7.1`, criada em `2026-11-09` / publicada em `2026-11-11`, > 7 dias de carência; aceita nativamente por `test_dep_ci_workflow.py:429-434`).
  - `Config.Entrypoint` real da imagem: `["bash", "/root/exit_code_redirect.sh"]`, com binário `/root/osv-scanner` no `PATH`.
  - **Contrato GitHub Actions para `uses: docker://...`:** **não aceita `with.scan-args`** (que existe apenas no wrapper `action.yml`); aceita exclusivamente `with.entrypoint` e `with.args`.
  - Além disso, `/root/exit_code_redirect.sh` converte `exit 128` ("nenhum pacote/lockfile encontrado") em `0` quando `--allow-no-lockfiles=false` não é passado. Invocar diretamente com `with: { entrypoint: /root/osv-scanner, args: ... }` elimina o mascaramento de `exit 128` e garante falha fechada tanto em vulnerabilidade (`exit 1`) quanto em arquivo/imagem ausente ou inválido (`exit 128`).
- **Separação entre tag candidata e release aprovada + promoção atômica dos 4 digests sem reconstruir (`.github/workflows/ci.yml`, sem nova dependência):**
  1. `osv-scan` (`push` e `pull_request`, `permissions: { contents: read }`): roda o scanner OCI por digest com `entrypoint: /root/osv-scanner` e `args: scan source --lockfile=uv.lock --lockfile=apps/web/package-lock.json`.
  2. `build-images` (`push` e `pull_request`, `permissions: { contents: read }`, matrix das 4 imagens): constrói cada imagem sem push (`outputs: type=docker,dest=.osv-image-${{ matrix.name }}.tar`), varre o `.tar` com o scanner OCI por digest (`entrypoint: /root/osv-scanner`, `args: scan image --archive .osv-image-${{ matrix.name }}.tar`) e remove o `.tar` em `if: always()`.
  3. `publish-candidates` (somente `push` em `main`, `needs: [governanca, python-tests, web, osv-scan, build-images]`, `permissions: { contents: read, packages: write }`, matrix das 4 imagens):
     - Publica **apenas** em uma **tag candidata** (`ghcr.io/caiquesbrito/training-system/${{ matrix.name }}:candidate-${{ github.sha }}`), com `provenance: mode=max` e `sbom: true`, **nunca** escrevendo `:${{ github.sha }}` nem `:latest` nesta etapa.
     - Puxa exatamente o digest publicado (`ghcr.io/caiquesbrito/training-system/${{ matrix.name }}@${{ steps.publish.outputs.digest }}`), exporta via `docker save` para `.osv-candidate-${{ matrix.name }}.tar` e varre **exatamente esse artefato** com o scanner OCI por digest (`entrypoint: /root/osv-scanner`, `args: scan image --archive .osv-candidate-${{ matrix.name }}.tar`), removendo o `.tar` em `if: always()`.
     - Somente se a varredura passar, grava o digest verificado em um artefato efêmero (`digest-${{ matrix.name }}.txt`) via `actions/upload-artifact` fixado por SHA (40 hex, com carência ≥ 7 dias).
  4. `promote-release` (somente `push` em `main`, **sem matrix**, `needs: [publish-candidates]`, `permissions: { contents: read, packages: write }`):
     - Só executa **após todas as 4 varreduras de `publish-candidates` passarem**.
     - Baixa os 4 artefatos de digest (`actions/download-artifact` fixado por SHA), valida que todos os 4 (`api`, `worker`, `web`, `backup`) existem e casam com `^sha256:[0-9a-f]{64}$`.
     - **Sem reconstruir nenhuma imagem**, promove os 4 digests verificados para as tags de release aprovada (`:${{ github.sha }}` e `:latest`) usando `docker buildx imagetools create -t ghcr.io/caiquesbrito/training-system/${svc}:${{ github.sha }} -t ghcr.io/caiquesbrito/training-system/${svc}:latest ghcr.io/caiquesbrito/training-system/${svc}@${digest}` (preservando o exato manifesto, proveniência e SBOM).
     - Declara o **conjunto completo dos 4 digests** (`API_IMAGE_DIGEST`, `WORKER_IMAGE_DIGEST`, `WEB_IMAGE_DIGEST`, `BACKUP_IMAGE_DIGEST`) em bloco único no `$GITHUB_STEP_SUMMARY`.
  - **Compatibilidade com `test_dep_ci_workflow.py` (congelado):** tanto `publish-candidates` quanto `promote-release` têm `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`, `permissions: { contents: read, packages: write }`, referenciam `ghcr.io`, `github.sha` e as imagens `api`/`worker`/`web`/`backup`, e dependem (direta ou transitivamente) de `governanca`, `python-tests` e `web`.

### 1.4 Backup, restauração e rollback pelo conjunto dos 4 digests (`DEP-SUP-001` / C6)
- **`infra/compose.prod.yaml` (serviço `backup`):** adicionar `API_IMAGE_DIGEST`, `WORKER_IMAGE_DIGEST`, `WEB_IMAGE_DIGEST`, `BACKUP_IMAGE_DIGEST` em `environment:` (preservando intacto o `healthcheck` da `api`).
- **`infra/backup/backup.sh`:** gravar `image_digests: { api, worker, web, backup }` em `manifest.json` (mantendo `image_tag` como metadado complementar).
- **`infra/backup/restaurar-host.sh`:**
  - **Fail-closed antes de derrubar a pilha:** extrair e validar os 4 digests (`image_digests.api`, `.worker`, `.web`, `.backup`) contra `^sha256:[0-9a-f]{64}$` **antes** de `compose down` ou `docker volume rm`.
  - **Nenhum fallback por `IMAGE_TAG` em produção:** se `image_digests` estiver ausente, incompleto ou inválido (mesmo com `image_tag` SHA-40 válido), o script falha com código != 0 sem tocar na pilha nem nos volumes.
  - Na subida final (`up -d --wait`), exportar `IMAGE_TAG` e os 4 `API_IMAGE_DIGEST`, `WORKER_IMAGE_DIGEST`, `WEB_IMAGE_DIGEST`, `BACKUP_IMAGE_DIGEST` extraídos do `manifest.json`.
- **`docs/operacao/deploy.md` (§7.2, §7.4, §9.1 e §9.2):**
  - Atualizar rollback (§9.1) e restauração (§7.4 / §9.2) para o conjunto dos 4 digests (mantendo intactos os requisitos de `test_dep_runbook_consistencia.py`).
  - **Procedimento documentado para backups legados (apenas com `image_tag`):** documentar em §7.4/§9.2 que backups anteriores à T-046 não são restaurados por fallback automático de tag; para recuperá-los, o operador deve obter os 4 digests correspondentes àquele commit a partir de fonte confiável (resumo imutável do run `promote-release` no GitHub Actions ou inspeção autenticada no GHCR verificando a proveniência do commit SHA) e injetá-los explicitamente em um manifesto verificado/ambiente auditado, sem nunca remover a exigência de digest do `compose.prod.yaml`.

### 1.5 Distinção entre stack local com override e deploy real por digest (`DEP-SUP-001` / C6)
- **Recomendação mantida explícita: Opção B** (transparência total, sem magia implícita em `run_compose()`):
  - `run_compose()` em `infra/tests/conftest.py` continua operando **exclusivamente** sobre `infra/compose.prod.yaml` puro (deploy por digest, sem `build:`).
  - Os testes locais que constroem ou sobem imagens locais por tag passam `extra_files=(COMPOSE_DEV, ...)` explicitamente — distinguindo de forma inequívoca **stack local com override de desenvolvimento** de **deploy real por digest**.
  - **Nenhum dos 7 arquivos congelados foi tocado nesta rodada**; a implementação da Opção B aguarda autorização expressa do coordenador para atualizar os hashes desses 7 arquivos.
- **Honestidade nas evidências (`relatorio.md`):** a execução externa no GHCR (build, SBOM, proveniência, promoção de tags e subida de stack real por digest) permanece registrada como **`Bloqueado`** até a execução real do CI em `main`.

---

## 2. Casos propostos para G3 (comportamento observável — `infra/tests/test_dep_aud_sup_borda_ci.py`)

Todos os casos abaixo verificam **comportamento observável** (saída real do Caddy, configuração compilada pelo `caddy adapt`, resolução real do `docker compose config`, execução real de `restaurar-host.sh` com dublê de `docker` no teste, e análise estrutural do grafo YAML do CI), evitando asserções frágeis por substring em texto de código/configuração:

1. **`test_c1_caddy_adapt_compila_rotacao_e_remocao_de_grupos` (comportamento real via `caddy adapt` no contêiner `caddy:2.10.2-alpine`):**
   - Executa `caddy adapt --config /etc/caddy/Caddyfile --adapter caddyfile` no contêiner real `caddy:2.10.2-alpine` (somente leitura, sem rede) e inspeciona o JSON compilado pelo próprio Caddy:
     - `logging.logs.*.writer` é `file` apontando para `/var/log/caddy/access.log` com `roll_size`, `roll_keep` e `roll_keep_for` configurados;
     - `logging.logs.*.encoder` é `filter` com `wrap.format == "json"` e filtros ativos para `request>headers`, `resp_headers`, `request>remote_ip`, `request>client_ip` e sanitização de `request>uri`;
     - `log_credentials` não está habilitado na árvore compilada.
2. **`test_c1_caddy_real_emite_json_sanitizado_sem_canarios_em_nenhum_campo` (`@pytest.mark.stack`, prova real com Caddy `2.10.2-alpine` e canários inertes):**
   - Sobe o contêiner real `caddy` com `infra/Caddyfile` (`read_only: true`, volume `/var/log/caddy`) e um upstream probe local (dublê no teste, sem cliente/segredo real) que devolve `Set-Cookie: __Host-probe=canary-setcookie-006; Path=/; HttpOnly; Secure`.
   - Envia duas requisições HTTPS reais (uma `200` e uma `404` para também exercitar campos de erro/mensagem) com canários inertes em `Cookie: __Host-probe=canary-cookie-001`, `X-CSRF-Token: canary-csrf-002`, `X-File-Name: canary-file-003.pdf`, `Authorization: Bearer canary-auth-004` e query string `?probe=canary-query-005`.
   - Lê `/var/log/caddy/access.log` de dentro do contêiner, faz `json.loads()` de cada linha emitida e comprova:
     - JSON válido com metadados mínimos (`status`, `request.method`, `request.uri`, `duration`);
     - busca recursiva sobre todos os valores (incluindo `msg`, `error`, `request.uri`) confirma que **nenhum** dos 6 canários inertes aparece em nenhum campo;
     - `request.headers`, `resp_headers`, `request.remote_ip` e `request.client_ip` estão ausentes no objeto JSON emitido;
     - `request.uri` contém apenas o path limpo (sem `?` nem `canary-query-005`).
3. **`test_c1_runbook_descreve_limites_reais_retencao_e_alerta_externo` (verificação documental focada):**
   - Confere na seção 11 do runbook que estão documentados: (a) rotação por tamanho/quantidade e que a expiração por idade só atinge arquivos rotacionados (não o arquivo ativo), (b) ausência de motor de alerta na pilha básica (limiares para monitoramento externo), e (c) limiares objetivos para `429`/falhas de login, `401`/`403` e `404`.
4. **`test_c5_c6_ci_grafo_scanner_oci_candidata_e_promocao_sem_rebuild` (análise estrutural do grafo YAML do CI):**
   - Carrega `.github/workflows/ci.yml` como objeto estruturado (e executa `actionlint` se instalado) e comprova:
     - Toda invocação do scanner OSV usa `uses: docker://ghcr.io/google/osv-scanner-action...@sha256:<64 hex>`, passa `with.entrypoint` e `with.args` (contrato real de `uses: docker://`) e **nunca** `with.scan-args`;
     - `osv-scan` varre `uv.lock` e `apps/web/package-lock.json`; `build-images` cobre as 4 imagens (`api`, `worker`, `web`, `backup`);
     - `publish-candidates` (matrix das 4 imagens, só em `push` para `main`) publica com `provenance` + `sbom: true` **apenas** tag candidata (`candidate-${{ github.sha }}`), sem `:latest` nem tag de release, e executa pull pelo `outputs.digest` + `docker save` + scanner OCI por digest sobre esse exato artefato antes de exportar o digest;
     - `promote-release` (sem matrix, `needs: [publish-candidates]`, só em `push` para `main`) **não** executa build (`docker/build-push-action` / `docker build`), promove os 4 digests via `docker buildx imagetools create` para `:${{ github.sha }}` e `:latest`, e emite o conjunto completo dos 4 `*_IMAGE_DIGEST`.
5. **`test_c5_npmrc_carencia_e_rotina_no_runbook`:**
   - Confere `before=AAAA-MM-DD` válido (≥ `2026-11-26`) em `apps/web/.npmrc` e rotina de atualização documentada em `docs/operacao/deploy.md`.
6. **`test_c6_compose_prod_puro_exige_digests_sem_build_e_passa_digests_ao_backup` (comportamento real via `docker compose config`):**
   - Resolve `infra/compose.prod.yaml` (sem `compose.dev.yaml`):
     - nenhum serviço declara `build:`;
     - `migrate`, `api`, `worker`, `web`, `backup` resolvem para `@sha256:<64 hex>`;
     - `backup` recebe os 4 `*_IMAGE_DIGEST` em `environment`;
     - omitir qualquer um dos 4 `*_IMAGE_DIGEST` faz `docker compose config` falhar nomeando a variável;
     - combinar `-f infra/compose.dev.yaml` adiciona `build:` aos 5 serviços apenas para uso local.
7. **`test_c6_restaurar_host_falha_fechado_sem_derrubar_pilha_e_repassa_quatro_digests` (comportamento observável executando `restaurar-host.sh` com dublê de `docker` em `PATH` temporário):**
   - Executa `infra/backup/restaurar-host.sh` contra um `docker` stub gravador em `tmp_path`:
     - **Manifesto legado (só `image_tag` SHA-40, sem `image_digests`):** falha com exit != 0 (sem fallback por tag) e o log do stub comprova **zero** chamadas a `down` ou `volume rm`;
     - **Manifesto com 1 dos 4 digests inválido (ex.: `latest` ou sha truncado):** falha com exit != 0 e **zero** chamadas a `down` ou `volume rm`;
     - **Manifesto válido com 4 `image_digests` (`sha256:<64 hex>`):** completa o fluxo do stub e comprova que o comando final `compose up -d --wait` recebeu exatamente os 4 `API_IMAGE_DIGEST`, `WORKER_IMAGE_DIGEST`, `WEB_IMAGE_DIGEST`, `BACKUP_IMAGE_DIGEST` do manifesto no ambiente.
   - Confere também que `backup.sh` serializa `image_digests.{api,worker,web,backup}` em `manifest.json` e que `docs/operacao/deploy.md` (§7.4 / §9.1 / §9.2) documenta os 4 digests e o procedimento para backups legados via fonte confiável.

---

## 3. Inventário dos 7 arquivos congelados (Opção B recomendada), escopo e dependências

- **Arquivos congelados afetados pela Opção B (nenhum tocado nesta rodada; aguardam autorização do coordenador):**
  1. `infra/tests/conftest.py` (T-033)
  2. `infra/tests/test_dep_top_compose.py` (T-033)
  3. `infra/tests/test_dep_bd_papeis.py` (T-033)
  4. `infra/tests/test_dep_bkp_backup.py` (T-033)
  5. `infra/tests/test_dep_r2_hardening.py` (T-033)
  6. `infra/tests/test_dep_r2_n1_n2.py` (T-033)
  7. `infra/tests/test_dep_jornada_prod.py` (T-035)
- **Arquivos congelados NÃO afetados:** `test_dep_prx_caddy.py`, `test_dep_seg_env.py`, `test_dep_img_imagens.py`, `test_dep_r4_models_lock_e_isolamento.py`, `test_dep_ci_workflow.py`, `test_dep_runbook_consistencia.py`.
- **Escopo de produto:** sem ampliação necessária (todos os arquivos de produto pertencem ao escopo de `T-046.md`).
- **Nova dependência:** **nenhuma** (`actions/upload-artifact` e `actions/download-artifact` são actions oficiais do GitHub fixadas por SHA com carência ≥ 7 dias; nenhuma biblioteca, serviço ou ferramenta externa nova).
