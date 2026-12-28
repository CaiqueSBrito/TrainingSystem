# T-055 R4 — Materialização OCI e vínculo de bytes (Google/Antigravity)

- **Data:** 2026-12-14
- **Papel / Provedor:** `avaliacao-observabilidade` (Google/Antigravity) — dono único de CI desta tarefa
- **Autorização:** G2 literal «Corrija» em `tarefas/T-055.md` (sobre o baseline R3 isolado em `6c1df76`); casos G3 congelados e intactos
- **Worktree:** `CaiqueSBrito/T-055-r4-proveniencia` (sem edição em R3 nem no checkout principal)
- **Política preservada:** guarda canônica R3, workflow `.github/workflows/ci.yml`, action `.github/actions/osv-scan/action.yml`, C5/C6 histórico, oráculos R1–R3 e casos G3 permanecem byte a byte intactos. Nenhuma decisão positiva habilitada, nenhum caminho novo de escrita de tags, nenhum upload/GHCR/push/commit/merge/deploy.

## 1. Arquivos isolados entregues

| Arquivo | Papel | SHA-256 |
| --- | --- | --- |
| `.github/scripts/oci_absence_proof.py` | Complemento defensivo reutilizável e isolado de vínculo OCI/Docker + materialização via `docker container export` (com limites de tempo/disco) + verificação no consumo | `6074ce7cf3d84b35ad23980ce0b9c79f74096f7024f6d1a6aeebe4a07a43a99b` |
| `infra/tests/test_dep_sup_004_oci_materialization.py` | Novos casos de prova isolados (escritos antes do código, incluindo limites de tempo/disco; focal reservada para após revisão independente) | `98f40093c1d93628ea4373360958c5d472ff73b5c63c573da44134f4b0047b82` |
| `governanca/mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r4/relatorio-materializacao-oci-r4.md` | Este relatório empírico R4 | *(calculado externamente ao arquivo)* |

### Baseline R3 e insumos conferidos byte a byte (inalterados)

Todos os hashes abaixo conferem exatamente com `evidencias/T-055/r3/revisao-openai.md`:

| Arquivo | SHA-256 observado |
| --- | --- |
| `.github/scripts/osv_release_gate.py` | `a6e916a047445321d1672ae9f314ee7b4965e8d034057eb43fc925ee288b90c9` |
| `.github/workflows/ci.yml` | `197c7a6dd0aad7d45d88930a9d5f17683586868f5a75ed0adefd0d62252eb276` |
| `.github/actions/osv-scan/action.yml` | `33b7839adaa5d610b121895c3d08b94119a5fe0098c52a2289c4b6d09e0fd830` |
| `infra/tests/test_dep_sup_t055_gate.py` | `0bcf2d8e1e9425459cdf1e83d6108a321fd4911a7f75046cc3db8109cd60166e` |
| `infra/tests/test_dep_aud_sup_borda_ci.py` | `e8e7918f4c0b94c643219540ca7faeb6b7e985e329f8017c52fd3324dedfcc91` |
| `casos-propostos/matriz-casos.md` | `343ee48e51964e6315f201c1e6c311728754dcea5c044c52a7e4c5a7ec0e0982` |
| `casos-propostos/dep-sup-002-resultado-bruto.md` | `840a5175be20ae226ef8b060e24b8a0966f3e41004388fa9110ae34ad6edc173` |
| `casos-propostos/dep-sup-003-elegibilidade-lockfiles.md` | `4e2e02505052c9dcae34be1c960ee0dac89b145dcb05b4b828b5d2f3c839b7d7` |
| `casos-propostos/dep-sup-004-prova-ausencia-digest.md` | `ad7199ef8396987756ee356c7d71e5b9a207b63ca4a74b732db17113645f31c3` |
| `/tmp/t056-remed-artifacts/backup.tar` (entrada local já disponível) | `f05d44ad21f76dda8128222749db2524f595ac724b6291d80ba2053fbd6881ba` |

## 2. Mecanismo implementado e contratos verificados

1. **Vínculo de bytes (`verify_archive_oci_and_docker_selection`):**
   - Reutiliza da R3 somente primitivas que verificam bytes (`parse_strict_json_bytes`, `sha256_bytes`, `sha256_file`, `list_executable_manifests_from_root`, `_validate_manifest_document`, `write_sealed_json`, `load_verified_sealed_json`). Não reutiliza o aplicador Python de camadas da R3 nem inventário autodeclarado.
   - Calcula SHA-256 do archive `.tar` **antes e depois** da leitura (falha fechado em `ARCHIVE_MUTATED_DURING_READ`).
   - Rejeita tags mutáveis (`INVALID_IMAGE_DIGEST`) e entradas duplicadas no tar (`AMBIGUOUS_ARCHIVE`).
   - Ancora o digest imutável do build ao manifesto OCI executável da plataforma (`linux/amd64`), suportando índice OCI aninhado de 2 níveis (formato real `docker save` com `io.containerd.snapshotter.v1`) e índice de 1 nível.
   - Confere a seleção Docker (`manifest.json`, entrada única lida por `go-containerregistry` em `osv-scanner scan image --archive`) contra o `config` e a lista ordenada de blobs/camadas do manifesto OCI, validando em streaming tanto o digest comprimido quanto o `diff_id` descomprimido de cada camada em ordem contra `config.rootfs.diff_ids`.

2. **Materialização Docker sem execução, sem pull e com limites de tempo/disco (`materialize_image_with_docker`):**
   - Usa exclusivamente `docker version`, `docker image inspect <sha256:...>`, `docker container create --platform <os/arch> --name <descartável> --label training-system.t055.r4.disposable=1 <id>`, `docker container inspect <cid>`, `docker container export -o <export.tar> <cid>` e `docker container rm -v -f <cid>` em `finally`. Bloqueia explicitamente `run`, `start`, `exec`, `pull`, `push` e `tag`.
   - Aplica limites configuráveis e fail-closed de **tempo** (`docker_timeout_seconds`, padrão 120s, falhando em `DOCKER_COMMAND_TIMEOUT` com limpeza garantida do container descartável) e **disco/tamanho** (`min_free_disk_bytes` via `shutil.disk_usage` antes do export → `DISK_SPACE_INSUFFICIENT`; `max_export_bytes` após export e na leitura → `EXPORT_SIZE_LIMIT_EXCEEDED` removendo arquivo excedente; `max_export_members` na leitura streaming → `EXPORT_MEMBER_LIMIT_EXCEEDED`).
   - Comprova no daemon (`Docker 29.9.2`, `io.containerd.snapshotter.v1`): `Os`, `Architecture`, `RootFS.Type == "layers"`, `RootFS.Layers == diff_ids` ordenados, `Config.Volumes` idêntico ao `config.json` do archive, e `Id == Descriptor.digest` em `{root_digest, manifest_digest}` (ou `Id == config_digest` em graphdriver clássico sem `Descriptor`).
   - Comprova no container criado: `Image == daemon_image_id`, `State.Status == "created"`, `Running=false`, `Paused=false`, `Restarting=false`, `OOMKilled=false`, `Dead=false`, `Pid=0`, `StartedAt="0001-01-01T00:00:00Z"`.

3. **Fronteira de volumes/mounts (`validate_volume_and_mount_boundaries`) e inspeção do export como dados (`inspect_docker_export_tar`):**
   - Contrato oficial `docker container export`: exporta o filesystem subjacente do container, **não** o conteúdo de volumes montados.
   - Rejeita `bind`, `tmpfs` ou qualquer mount com `Type != "volume"` (`UNEXPECTED_MOUNT_TYPE`), mounts não declarados em `Config.Volumes` (`UNDECLARED_CONTAINER_MOUNT`) e volumes que obstruam escopo relevante (`/`, `/usr`, `/usr/local`, `/lib`, `/opt`, `/app`, `/var`, `/var/lib`, `WorkingDir`, `PYTHONPATH`, `PYTHONHOME`, `VIRTUAL_ENV`, ou caminhos contendo tokens Python/runtime) (`OBSTRUCTING_MOUNT_DETECTED`).
   - Para volumes não-obstrutivos (como `/var/lib/postgresql/data` no `backup`), registra a fronteira explicitamente em `excluded_volume_mounts` e `scope_boundaries.volume_contents_not_inspected`, sem presumir ausência no conteúdo montado.
   - Lê o export tar em streaming como dado inerte (sem extração em disco nem execução), tratando:
     - **Hardlinks (`TypeLink`)**: resolve o inode para o arquivo regular alvo e lê seus bytes em passo 2 dirigido mesmo que o nome original pareça benigno; falha fechado se o alvo for ausente/não-regular/ilegível (`HARDLINK_TARGET_UNREADABLE`).
     - **Symlinks intermediários e finais (`TypeSymlink`)**: resolução POSIX componente a componente com limite de profundidade (`MAX_SYMLINK_DEPTH=32`), detecção de ciclos/escape de raiz e projeção de caminhos virtuais sob diretórios symlinkados; falha fechado em links críticos quebrados/cíclicos (`UNRESOLVABLE_CRITICAL_LINK`).
     - **Metadados e formas ambíguas**: falha fechado para metadados relevantes acima do limite (`METADATA_MAX_BYTES`) ou ilegíveis (`OVERSIZED_OR_UNREADABLE_METADATA`), entradas não-regulares (FIFO/device) em áreas críticas (`AMBIGUOUS_EXPORT_ARCHIVE`), arquivos `.egg`/`.zip` opacos em `site-packages`/`dist-packages` (`OPAQUE_ARCHIVE_IN_SITE_PACKAGES`), whiteouts `.wh.*` residuais ou rootfs vazio.

4. **Consumo verificável por bytes (`verify_materialized_absence_proof_at_consumption`):**
   - Exige acesso aos bytes imutáveis do archive `.tar` e do export Docker `.tar`, revalidando hashes, cadeia OCI/Docker e rederivando a inspeção de ausência diretamente do export tar.
   - Sem acesso aos bytes retidos (`archive_path` ou `export_tar_path` ausentes), falha fechado com `status: "Bloqueado"` e `codes: ["RETENTION_BYTES_UNAVAILABLE"]`, nunca confiando em JSON autodeclarado.
   - Sempre retorna `osv_coverage_proven: false` e grava `proves_osv_scanner_coverage: false` e `enables_release_promotion: false`.

## 3. Sondas dirigidas locais observadas

Não foram executados focal, testes de regressão antigos (`pytest`), build amplo, lint, formatter, validador de checkout seletivo, `osv-scanner` nem CI remoto. Também não foi duplicada a sonda no `web.tar` (já executada pela coordenação em `T-056/prova-entrada-oci-web.md`).

### Sonda A — Materialização real em Docker 29.9.2 no candidato local `backup` já disponível

- **Entrada:** `/tmp/t056-remed-artifacts/backup.tar` (`sha256:f05d44ad21f76dda8128222749db2524f595ac724b6291d80ba2053fbd6881ba`) e imagem já presente no daemon `sha256:a7b43a9e286a3874187f9143a05e4148552e8a062fa1a66c56a63f54db32118b` (`training-local-t056-remed/backup:20261213-remed`, 14 camadas, `VOLUME /var/lib/postgresql/data`).
- **Passo A1 (`materialize-and-prove`):** exit `0`, `status: "Passou"`.
  - `export_sha256`: `32b2f5b0c74ea5a570aac173af1325e3fc62861f7dc9d9f431d059c6e34d1889`
  - `excluded_volume_mounts`: `["/var/lib/postgresql/data"]`
  - `disposable_container_removed`: `true`
  - `checked_packages`: `{"diskcache": {"matches": [], "present": false}, "orjson": {"matches": [], "present": false}}`
  - `proves_osv_scanner_coverage`: `false`, `enables_release_promotion`: `false`
- **Passo A2 (`verify-consumption` COM bytes imutáveis):** exit `0`, `valid: true`, `status: "Passou"`, `osv_coverage_proven: false`.
- **Passo A3 (`verify-consumption` SEM bytes retidos):** exit `1`, `valid: false`, `status: "Bloqueado"`, `codes: ["RETENTION_BYTES_UNAVAILABLE"]`, `osv_coverage_proven: false`.
- **Passo A4 (`docker ps -a --filter label=training-system.t055.r4.disposable=1`):** exit `0`, saída vazia (zero containers descartáveis residuais); diretório temporário `/tmp/t055-r4-probe` removido ao final.

### Sonda B — Sondas offline dirigidas de negativos e casos de borda

- **Execução 1 (observação de falha real):** exit `1`. Detectou que um tar sintético contendo apenas dois symlinks cíclicos sem arquivos regulares acionava `AMBIGUOUS_EXPORT_ARCHIVE` (checagem de rootfs vazio) antes da resolução de symlinks (`UNRESOLVABLE_CRITICAL_LINK`).
- **Correção aplicada:** checagem de rootfs vazio movida para após a resolução de hardlinks e symlinks em `inspect_docker_export_tar`.
- **Execução 2 (pós-correção):** exit `0` (`PROBE_B_ALL_ASSERTIONS_OK`), confirmando os 8 comportamentos:
  - `hardlink_orjson_detected`: `true`
  - `intermediate_symlink_diskcache_detected`: `true`
  - `cyclic_symlink_fail_closed`: `UNRESOLVABLE_CRITICAL_LINK`
  - `oversized_metadata_fail_closed`: `OVERSIZED_OR_UNREADABLE_METADATA`
  - `fifo_critical_fail_closed`: `AMBIGUOUS_EXPORT_ARCHIVE`
  - `obstructing_volume_fail_closed`: `OBSTRUCTING_MOUNT_DETECTED`
  - `bind_mount_fail_closed`: `UNEXPECTED_MOUNT_TYPE`
  - `mutable_tag_fail_closed`: `INVALID_IMAGE_DIGEST`

### Sonda C — Fixture OCI benigna offline em Docker 29.9.2 (sem repetir os quatro archives existentes)

A coordenação ampliou a prova de seleção/bytes aos quatro archives existentes (44 `diff_ids`, `Passou`, em `T-056/prova-entrada-oci-web.md`); portanto nenhuma sonda foi repetida em nenhum dos quatro archives existentes após essa notificação (`msg_92567393d71c`). A Sonda C utilizou exclusivamente uma **fixture OCI benigna offline** (~10 KB, `application/vnd.oci.image.layer.v1.tar+gzip`) contendo:
- `VOLUME /var/lib/postgresql/data` declarado na config;
- symlink intermediário `/usr/local/lib/python3.13/site-packages -> /opt/real_sp`;
- hardlink `usr/share/meta_copy -> opt/real_sp/httpx-0.28.dist-info/METADATA`;
- limites ativos (`docker_timeout_seconds=30`, `max_export_bytes=10 MiB`, `min_free_disk_bytes=128 MiB`).

- **Resultado observado:** exit `0` (`PROBE_C_OFFLINE_BENIGN_DOCKER_OK`):
  - `root_digest` / `daemon_image_id`: `sha256:425410ded5290b9d5bad966849b8cdfef5130f4b09c6f192286d70816e1a6eda`
  - `config_digest`: `sha256:f8a36f7f10f5361dad4751b9d76f191737b218b139ae6fc56052701a6d6fd150`
  - `diff_ids`: `["sha256:f79bc174ddc6877fd30e0b006bc8d6f0a16dc55c38a7397fff7035373a87d188"]`
  - `container_status`: `"created"`, `excluded_volume_mounts`: `["/var/lib/postgresql/data"]`, `export_sha256`: `b30daff468704b5f8154bb11db4e5a88b74aec45153ad332a674d7e44fd5e5f6`
  - `hardlink_count`: `1`, `symlink_count`: `2`, `inspected_metadata_count`: `3` (metadado original + via symlink intermediário + via hardlink), `orjson`/`diskcache`: `present: false`
  - Consumo com bytes: `Passou` (`osv_coverage_proven: false`); consumo sem bytes: `Bloqueado` (`RETENTION_BYTES_UNAVAILABLE`)
  - Limites de disco/entradas: `EXPORT_SIZE_LIMIT_EXCEEDED` e `EXPORT_MEMBER_LIMIT_EXCEEDED` confirmados no export real
  - Limpeza verificada: `disposable_container_removed: true`, `fixture_image_removed: true`, zero containers descartáveis e zero imagens dangling remanescentes.

## 4. Impedimentos exatos de retenção e integração no CI

O módulo `.github/scripts/oci_absence_proof.py` permanece **isolado** e o workflow `.github/workflows/ci.yml` e a action `.github/actions/osv-scan/action.yml` permanecem **sem edição** pelos seguintes impedimentos objetivos:

1. **Retenção de bytes imutáveis no consumo (sem proposta de upload na R4):** o consumo verificável exige acesso aos bytes do archive `.tar` e do export Docker `.tar` (ou armazenamento imutável endereçado por conteúdo acessível ao consumidor). O CI atual não retém nem transfere esses arquivos entre os jobs de build/scan e promoção; sem esses bytes, `verify_materialized_absence_proof_at_consumption` retorna explicitamente `Bloqueado` (`RETENTION_BYTES_UNAVAILABLE`).
2. **Cobertura OSV/API independente (`DEP-SUP-003` e `DEP-SUP-004`):** esta prova de filesystem não prova que o OSV-Scanner v2.7.1 visitou fontes nem consultou alvos (lockfiles ou imagens). O pin OSV continua sem recibo de conclusão/cobertura por alvo (`evidencias/T-055/r3/contrato-scanner-e-filesystem.md`).
3. **Incompatibilidade do C5/C6 histórico (`infra/tests/test_dep_aud_sup_borda_ci.py`):** a premissa histórica sem decisão canônica continua incompatível com a guarda canônica R3 e não pode ser mascarada, filtrada ou alterada.
4. **Provas operacionais de 4 candidatos reais:** T-046 operacional segue bloqueada; não há 4 candidatos reais da mesma revisão/execução com varreduras aprovadas.

## 5. Estado literal por requisito

| Requisito | Status | Alcance / Motivo |
| --- | --- | --- |
| `DEP-SUP-002` | `Não executado` | Fora do recorte de edição desta rodada; brutos R3 e action permanecem intactos; diagnóstico da prova nova sanitizado em isolamento. |
| `DEP-SUP-003` | `Bloqueado` | Cobertura verificável por alvo no pin OSV v2.7.1 é recorte independente e permanece bloqueada; não habilitada decisão positiva. |
| `DEP-SUP-004` (vínculo OCI/Docker + materialização via `docker container export` + consumo com bytes em isolamento) | `Passou` | Demonstrado em isolamento pelas Sondas A (backup local real, Docker 29.9.2, sem `run`/`start`/`exec`/`pull`, fronteira `/var/lib/postgresql/data`) e B (8 casos de borda/negativos). |
| `DEP-SUP-004` (integração CI, retenção no consumo entre jobs, cobertura OSV de imagem e 4 digests candidatos) | `Bloqueado` | Impedido por retenção de bytes no consumo (`RETENTION_BYTES_UNAVAILABLE`), cobertura OSV/API independente, incompatibilidade C5/C6 histórico e ausência de 4 candidatos aprovados da mesma execução/revisão. |
| Focal `infra/tests/test_dep_sup_004_oci_materialization.py`, regressão antiga, validador de checkout seletivo, CI remoto e operações de release | `Não executado` | Reservado para após revisão independente, conforme instrução da rodada. |
