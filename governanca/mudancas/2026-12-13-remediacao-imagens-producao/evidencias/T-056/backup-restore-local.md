# T-056 — Prova focal real de backup e restauração em isolamento local (`DEP-IMG-003`)

**Status:** `Passou` (prova focal de backup/restauração de `DEP-IMG-003`; não altera os resultados `Falhou` dos quatro scans OSV de `DEP-SUP-005` nem libera G4 ou publicação).

- **Data (UTC):** `2026-12-14T00:59:49Z` – `2026-12-14T00:59:58Z`
- **Identificador exclusivo / rótulo:** `t056-bkp-a5c8acbf` (`label t056_run=t056-bkp-a5c8acbf`)
- **Contexto Docker:** `default` (daemon local `29.9.2`, driver `overlayfs`, zero pulls, zero builds, zero portas publicadas, zero acesso a recursos compartilhados ou `.env` real)
- **Evidência estruturada bruta:** [backup-restore-evidencia.json](backup-restore-evidencia.json) (SHA-256 `7c4ca13e5896880bae1f9496a614698b27ef592ff68bec5c24561141074f1ae0`)

## 1. Recuperação de estado prévio e pré-condições

1. **Tentativa anterior interrompida (pré-retomada):** havia falhado no `initdb` do Postgres por usar nome de superusuário com prefixo `pg_` (proibido pelo PostgreSQL), sem executar backup nem restauração e com cleanup completo.
2. **Pré-condições verificadas antes da execução:**
   - Contexto local `default`, sem colisão prévia (`containers_t056=0`, `networks_t056=0`, `volumes_t056=0`).
   - Imagens locais conferidas por `docker image inspect` e usadas exclusivamente com `--pull=never` (sem `docker pull`, sem `docker build` e sem `restaurar-host.sh`):

| Papel | Referência usada (`--pull=never`) | Image ID local verificado | Manifesto OCI `linux/amd64` (candidato T-056) |
| --- | --- | --- | --- |
| `api` / `migrate` | `training-local-t056-remed/api:20261213-remed` | `sha256:6370842227f993e4877ecd431ff38bcfc761e52ba148381d8dee370951440fe9` | `sha256:02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` |
| `backup` | `training-local-t056-remed/backup:20261213-remed` | `sha256:a7b43a9e286a3874187f9143a05e4148552e8a062fa1a66c56a63f54db32118b` | `sha256:f2b740b0edbf96c8c393beeea399f9c1ce2dc4103d7a624027cf7f1c4b9016d9` |
| `app-postgres` | `docker.io/postgres:17.11-alpine@sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | `sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0` | Pin de `infra/compose.prod.yaml` |
| `qdrant` | `docker.io/qdrant/qdrant:v1.20.2-unprivileged@sha256:f60765106f26981dabc593d88fe4d0c8138893442c7c59d62257390891b65277` | `sha256:f60765106f26981dabc593d88fe4d0c8138893442c7c59d62257390891b65277` | Pin de `infra/compose.prod.yaml` |

- **SHA-256 dos insumos de runtime verificados na worktree (sem edição):**
  - `infra/backup/backup.sh`: `05d284e1ba861c76a123ebc1d2bd22474ffec1e6d7b6fd78c099957d53a292a5`
  - `infra/backup/restaurar.sh`: `6030fc76446591d402b0eafbe63ee3a7c76ebd11fa42f709065a59c58f4c9a4a`
  - `infra/postgres/initdb/10-papeis.sh`: `3a88dbafe558d0a84fed8fc565420e93e9639fe63910f88e5a2405d93adfa67f`
  - `infra/migrate/migrar.py`: `14cd4f58b8548da4d057944840d4dd61d20c53c7877d190ff42fe42407b1a474`

> **Observação de protocolo:** antes da execução bem-sucedida `t056-bkp-a5c8acbf`, três ajustes puramente operacionais do roteiro efêmero foram observados e corrigidos sem tocar em código de produto, com cleanup integral em cada falha: (a) `pg_hba.conf` (B7) bloqueou superusuário via TCP na checagem de prontidão (corrigido para testar prontidão com o papel `ts_migrator`); (b) Qdrant em `--read-only` requer o volume `/qdrant/snapshots` além de `/qdrant/storage` (como em `infra/compose.prod.yaml`); (c) `backup.sh` grava em `/backup/<TS>` com `umask 077` sob UID 70 (adotado volume Docker exclusivo `t056-bkp-a5c8acbf-vol-bkp`, montado `:rw` no backup e `:ro` na inspeção/restauração, removível via `docker volume rm`).

## 2. Protocolo e resultados por etapa (`t056-bkp-a5c8acbf`)

Ambiente do processo host reduzido a `PATH` e `HOME`; credenciais sintéticas efêmeras e par de chaves `age` gerados em memória durante o ensaio e nunca gravados em relatórios ou evidências. Todas as redes criadas com `--internal` (sem egress externo), sem portas publicadas, sem `host` network e sem Docker socket nos contêineres.

| # | Etapa | Exit | Evidência observada |
| --- | --- | --- | --- |
| 1 | `create_isolated_networks_and_volumes` | `0` | 2 redes `--internal` (`t056-bkp-a5c8acbf-net-a`, `t056-bkp-a5c8acbf-net-b`) e 7 volumes exclusivos rotulados com `t056_run=t056-bkp-a5c8acbf`. |
| 2 | `stack_a_healthy_and_identity_verified` | `0` | `t056-bkp-a5c8acbf-pg-a` e `t056-bkp-a5c8acbf-qd-a` saudáveis; `.Image` de ambos conferido contra os IDs fixados. |
| 3 | `stack_a_migrate_candidate_api` | `0` | `training-local-t056-remed/api:20261213-remed` (`--read-only`, papel `ts_migrator`): `migrate OK: alembic=0008, grants verificados para papel de execução`. |
| 4 | `stack_a_seed_and_verify_markers` | `0` | Seed real em Postgres (`ts_app`) + Qdrant (`gemini-embedding-2@3072@fmt-v1`, ponto `1056`): `t056.a5c8acbf@example.invalid\|pronto\|1\|trace-t056-a5c8acbf` e `chunk_id=chk-t056-a5c8acbf`. |
| 5 | `age_keygen_disposable_candidate_backup` | `0` | Par descartável gerado pela imagem `backup` candidata (`--network none`, UID efetivo `70`, chave pública `age1mursjp7ack6e...`). |
| 6 | `stack_a_backup_sh_and_manifest_verify` | `0` | `backup.sh` sob UID `70`, `--read-only`, `--cap-drop ALL`, apenas chave pública: `backup OK: /backup/20261214T005953Z (alembic=0008, qdrant=1.20.2, encryption=age)`. |
| 7 | `stack_b_pre_restore_empty_oracle` | `0` | Pilha B privada (rede e volumes separados): Postgres com **`0` tabelas** em `public`; Qdrant com **`[]` coleções**. |
| 8 | `stack_b_restaurar_sh_migrator_role` | `0` | `restaurar.sh /backup/20261214T005953Z` sob UID `70`, `--read-only`, papel `ts_migrator`, `/backup:ro`, identidade `age` efêmera em `tmpfs`: `restauracao OK: /backup/20261214T005953Z (qdrant=1.20.2)`. |
| 9 | `stack_b_post_restore_migrate_candidate_api` | `0` | `migrar.py` real na Pilha B com imagem `api` candidata: `migrate OK: alembic=0008, grants verificados para papel de execução`. |
| 10 | `stack_b_post_restore_causal_oracle` | `0` | Consulta SQL como papel de aplicação `ts_app` devolveu `t056.a5c8acbf@example.invalid\|pronto\|dv-t056-a5c8acbf\|1\|trace-t056-a5c8acbf`; Qdrant devolveu coleção `gemini-embedding-2@3072@fmt-v1` e ponto `1056` (`chunk_id=chk-t056-a5c8acbf`, `owner_id=11111111-1111-4111-8111-111111111056`). |

### Verificação dos artefatos cifrados gerados por `backup.sh` (`20261214T005953Z`)

Inspecionados em `/backup:ro` via imagem `backup` candidata (`--network none --read-only`, UID `70`):

| Artefato no manifesto | Tamanho (bytes) | Modo | SHA-256 (confere com `manifest.json`) | Cabeçalho `age-encryption.org/v1` |
| --- | --- | --- | --- | --- |
| `app-postgres.dump.age` | `191026` | `0600` | `16fdecfe220ab0e2d3befa101096618c277a60de8559793b97658665fcd0bd9d` | Verificado |
| `qdrant/gemini-embedding-2@3072@fmt-v1.snapshot.age` | `120024` | `0600` | `42e52bcda2e6426d042ef6c3813d5f6eed50c73739f0577f10b617347bf7ad45` | Verificado |

## 3. Cleanup exclusivo observado

- **Status:** `Passou`.
- **Removidos exclusivamente pelo rótulo `t056_run=t056-bkp-a5c8acbf`:** 4 contêineres (`pg-a`, `qd-a`, `pg-b`, `qd-b`), 2 redes `--internal` (`net-a`, `net-b`) e 7 volumes (`vol-pg-a`, `vol-qd-a`, `vol-qds-a`, `vol-pg-b`, `vol-qd-b`, `vol-qds-b`, `vol-bkp`), todos com exit `0`.
- **Verificação pós-cleanup no daemon:** `containers_t056=0`, `networks_t056=0`, `volumes_t056=0`.
- **Preservados intocados:** nenhum `prune` executado; as quatro imagens candidatas `training-local-t056-remed/{api,worker,web,backup}:20261213-remed` e os recursos compartilhados permanecem intactos.

## 4. Limites e lacunas

- Prova focal limitada ao ciclo de backup/restauração local (`DEP-IMG-003` cenário 2) entre duas pilhas descartáveis privadas com dados sintéticos.
- Não executa `restaurar-host.sh` em host de produção, não substitui jornada HTTP/SSE completa de `api`/`worker`/`web` nem prova recuperação com embeddings/LLM remotos.
- Não altera o status **`Falhou`** das quatro varreduras OSV de `DEP-SUP-005` (nem dos scans históricos T-046), não substitui revisão independente OpenAI nem aceite humano G4, e não autoriza commit, push, publicação no GHCR, promoção ou deploy.
