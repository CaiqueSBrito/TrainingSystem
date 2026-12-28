# T-056 — Render do Compose com os digests candidatos locais

**Passou**, exit 0. Prova apenas de renderização/coerência: não executou containers, não resolveu referências no registro e não publicou imagens.

- Fonte: `infra/compose.prod.yaml` da worktree `T-056-remediacao`, SHA-256 `83cba70b7340bd5eb6a34550aa06b9c3414ecc054b0c7beae778ac5a3ba4d341`. O arquivo foi copiado sem alterações para um diretório temporário vazio. `HOME` privado, ambiente limpo (apenas `PATH` e `HOME`) e arquivo explícito de interpolação com valores exclusivos da prova; nenhum `.env` real carregado. Referências vieram de `images.<nome>.oci_platform_manifest_digest` do [inventário local](sondas-e-inventario-raw.json); sem `--resolve-image-digests`.
- Comando no diretório temporário: `/usr/bin/docker compose --env-file interpolation.env -f compose.prod.yaml --profile ops config --format json`.
- Verificações sobre o JSON: oito serviços exatamente (`api`, `app-postgres`, `backup`, `caddy`, `migrate`, `qdrant`, `web`, `worker`); zero chaves `build`; refs `ghcr.io/caiquesbrito/training-system/<imagem>@<digest>` iguais ao inventário, `migrate` com a mesma ref de `api` e ambiente renderizado do `backup` com os quatro digests.

| Imagem | Digest OCI local amd64 injetado |
| --- | --- |
| api | `sha256:02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` |
| worker | `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993` |
| web | `sha256:2bc9e34ac219c1b5131299e588999547bb6ac3225ed10e84b4a6eb75b8256141` |
| backup | `sha256:f2b740b0edbf96c8c393beeea399f9c1ce2dc4103d7a624027cf7f1c4b9016d9` |

Os quatro resultados OSV permanecem **Falhou**. A prova funcional de recuperação e a prova real de backup/restauração continuam pendentes; o render não prova nenhuma das duas nem habilita promoção.
