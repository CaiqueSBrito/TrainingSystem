# T-056 — Recuperação das provas da parcela elegível após interrupção por cota

O Google/Antigravity `ctx_90e1d92abc0e` foi interrompido por cota, sem relatório de conclusão recuperado. Preservados os insumos e as seis alterações candidatas (quatro Dockerfiles e dois `models-requirements.txt`) na worktree Orca `T-056-remediacao` (`wt2:local:1bb537c9-dfe1-4063-b6aa-d3f10584b7ea`), **sem integrar produto**. Não houve repetição de prova, alteração de distro, substituição/recompilação de binário, mudança do scanner ou operações de release. O CI original no checkout principal mantém os SHA-256 registrados no marco de repasse T-055.

## O que efetivamente ficou provado

As linhas `exporting manifest` dos quatro builds conferem com os digests `linux/amd64` do [inventário recuperado](sondas-e-inventario-raw.json); os quatro índices OCI no daemon local conferem com os IDs desse inventário. Os manifestos abaixo são diferentes dos da T-046. Os logs e saídas originais foram copiados byte a byte do worktree, sem copiar caches ou artefatos OCI para o repositório. A captura do OSV identifica os respectivos `/scan/<imagem>.tar` e os quatro arquivos de saída do comando registram `1`. Nas imagens Python, a camada de pesos da API tem um arquivo que o scanner reportou pular pelo limite de tamanho; não se infere cobertura além do modo vigente.

Os SHA-256 calculados nos quatro tarballs retidos conferem **4/4** com `archive_tar_sha256` do inventário (`sha256sum -c`). Isso vincula os bytes dos arquivos nomeados no scan aos artefatos locais recuperados, não prova publicação nem proveniência remota.

| Imagem | Manifesto amd64 do artefato parcial | Build | OSV local novo |
| --- | --- | --- | --- |
| API | `sha256:02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` | **Passou**, [exit 0](build-api.exit) | **Falhou**, [exit 1](osv-scan-image-api.exit); [121 achados, 3 críticos](osv-scan-image-api.txt) |
| Worker | `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993` | **Passou**, [exit 0](build-worker.exit) | **Falhou**, [exit 1](osv-scan-image-worker.exit); [134 achados, 4 críticos](osv-scan-image-worker.txt) |
| Web | `sha256:2bc9e34ac219c1b5131299e588999547bb6ac3225ed10e84b4a6eb75b8256141` | **Passou**, [exit 0](build-web.exit) | **Falhou**, [exit 1](osv-scan-image-web.exit); [78 achados, 2 críticos](osv-scan-image-web.txt) |
| Backup | `sha256:f2b740b0edbf96c8c393beeea399f9c1ce2dc4103d7a624027cf7f1c4b9016d9` | **Passou**, [exit 0](build-backup.exit) | **Falhou**, [exit 1](osv-scan-image-backup.exit); [100 achados, 0 críticos](osv-scan-image-backup.txt) |

| Requisito | Status | Evidência e limite |
| --- | --- | --- |
| DEP-IMG-002 — parcela elegível | **Passou** quanto à seleção examinada | [Pré-voo oficial](preflight-metadados.json) e logs dos builds: Python 3.13.18 Bookworm; `filelock` 4.3.3 com hashes nos dois estágios de modelos; pins corretivos do mesmo ecossistema para Debian/Alpine. A seleção integral permanece **Bloqueado** pelos [remanescentes por imagem](opcoes-remanescentes.md). |
| DEP-IMG-003 — provas parciais | **Passou** para builds, inventário, OpenAPI/web e importações offline do worker | O [inventário](sondas-e-inventario-raw.json) registra os UIDs efetivos não-root, ausência de `orjson` e `diskcache` nos quatro artefatos, fontes de `pip` e `filelock` do runtime, e a identidade/módulos dos binários Go do backup. O worker não foi provado em toda a jornada. |
| DEP-IMG-003 — inicialização de recuperação na API | **Falhou** na primeira sonda | A captura carrega os pesos do reranker offline, mas `create_app()` sem `settings` causa `TypeError`; isso não comprova inicialização saudável nem defeito de produto. Não há artefato de sonda corrigida. Serviu só para delimitar a lacuna, sem repetir o comando. |
| DEP-IMG-003 — backup/restauração reais e Compose sem build para os novos digests | **Não executado** como prova registrada; fechamento **Bloqueado** | Não foi encontrado log/exit de backup e restore, resultado de consulta Pós-restore (conta, documento e linhagem), render do Compose ligado aos novos digests, relatório focal ou mensagem de conclusão. Build do backup, UID `70:70`, catalogação Go e casos propostos não substituem execução. A cota interrompeu a prova; não se afirma que uma tentativa parcial nunca ocorreu. |
| DEP-SUP-005 — matriz estrita | **Falhou** | Saída bruta e exit 1 dos quatro artefatos parciais acima. A imagem backup não passa mesmo com zero críticos. Os scans históricos da T-046 também continuam `Falhou`; nem aqueles nem estes são evidência de digest publicado. |

[Casos propostos](../../casos-propostos/README.md) preservados sem criar aprovação G3. SHA-256: `926b16f93e4d7269695215d6f1d4c267204579ce7e687545b4c98a02a56daf9e` (README), `3c377a4f5e3efd6ca94c5b43875eb2872e64e6feceac0ccdfe4e279ccb1a2270` (pytest). A presença de bytecode na worktree não prova execução nem resultado dos casos.

## Retenção e pendências

- Escopo da inspeção de cleanup: nenhum container com nome/prefixo T-056 ou imagem candidata T-056, nem rede/volume com nome T-056 apareceu no daemon. Não é auditoria de recursos sem identificação da tarefa. Quatro imagens etiquetadas `training-local-t056-remed/<nome>:20261213-remed` e os quatro tarballs de `/tmp/t056-remed-artifacts` (diretório de propriedade do usuário local) permanecem retidos como evidência, sem remoção, sem publicar e sem tocar em recursos compartilhados.
- A revisão independente OpenAI da T-056 está **Não executado**; a entrega do executor foi interrompida, e não houve novo despacho de provedor na recuperação. Código e provas permanecem isolados para revisão. Sem importar patch, repetir scans ou inferir G4.
- O observador do terminal expirou sem confirmar saída do processo; na observação final, Orca ainda mostrava `ready`/`input_accepted`, `live` porém `idle`, e terminal `active`. Isso não é conclusão da tarefa nem evidência de retomada. Não houve encerramento manual nem novo despacho.
- Decisões: esperar os corretores elegíveis no escopo atual, ou aprovar separadamente comparação limitada de distro e avaliação de binários de backup. O tracker upstream e a carência descritos nas [opções](opcoes-remanescentes.md) não dão aval para adotar estes candidatos; qualquer prova remota exigirá decisão própria.

SHA-256 dos seis arquivos candidatos mantidos isolados: API Dockerfile `61594b848ca39792d961d889a4261a0f62cb6cb2dd9a213d2d42cbd2e9e0a0e1`; web Dockerfile `eef90d494d14993bdca80fb457492649b4ddc444583d694ec11704ddf78d0b6e`; worker Dockerfile `1378dd44eebafd55be06cb7109322125522f916f19d7747d993534b4290b53c7`; backup Dockerfile `d49c6575a610c5dda6b1b6c3793b5b41acf7552e3fe2e944456e2c7f79fedf56`; `models-requirements.txt` API `0b3c4bef72a00e383e53db100e4d28c94de83b4917b97363972a905c25916cc2`, worker `1b07bd497303fc81df65195c107bbb071ec21912f42b4c582c07b8c6a3700bd2`.
