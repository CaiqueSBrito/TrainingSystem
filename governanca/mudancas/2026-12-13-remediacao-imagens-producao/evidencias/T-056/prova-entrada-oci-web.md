# T-056/T-055 — Prova local do vínculo de entrada dos quatro archives OCI

2026-12-14. Leitura somente de `/tmp/t056-remed-artifacts/web.tar` e do [inventário](sondas-e-inventario-raw.json), sem scanner, build, container, pull ou operações remotas. O objetivo foi comprovar a identidade dos bytes que seriam selecionados, não aprovar a varredura nem inferir o que o processo histórico realmente leu.

- Primeira invocação: **Falhou**, exit 1, antes de abrir o archive como tar. Comparou SHA-256 hexadecimal sem prefixo com o valor `sha256:…` do inventário; a conferência por `sha256sum` confirmou a igualdade depois de normalizar o formato.
- Invocação corrigida: **Passou**, exit 0. `python3` (stdlib `gzip`, `hashlib`, `json`, `tarfile`) verificou o hash do archive antes e depois, presença única de cada entrada lida, tipo regular, tamanho e SHA-256 dos descritores. Selecionou o único manifesto `linux/amd64`, exigiu a mesma config e a mesma lista ordenada de blobs em `manifest.json` (seleção Docker) e validou o `diff_id` de cada stream descomprimido contra a config, em ordem. Resultado observado:

```json
{"status":"Passou","target":"web","archive_sha256":"sha256:e31841c5042ed00db801e265955c6d3339d792e3d85806aa74956e3a47c4e1ea","index":"sha256:1b26c615d421d14440c9fb0603918f3b999fd03865bfcb5b9f6c5f6855a77a1d","manifest_amd64":"sha256:2bc9e34ac219c1b5131299e588999547bb6ac3225ed10e84b4a6eb75b8256141","config":"sha256:06fadb4ae21b2340d96be5989d33cd0de3a26cb00a4ebd4f128d68a2f5200b45","layers_verified":10,"docker_manifest_selects_identical_bytes":true}
```

O `docker image inspect` também registrou nenhuma declaração de volumes nas imagens API/worker/web e `/var/lib/postgresql/data` declarada no backup. Uma prova da visão final não pode confundir o volume montado com o filesystem da imagem. Aqui não houve materialização final nem verificação de cobertura por fonte/pacote. **Bloqueado:** vínculo da invocação histórica, cobertura do scanner e promoção. Os quatro resultados OSV permanecem **Falhou**.

A mesma verificação foi estendida aos três archives ainda não verificados. **Passou** sem operação no daemon; todos os descritores, blobs comprimidos e `diff_ids` ordenados conferem:

| Serviço | SHA-256 do archive | Manifesto OCI `linux/amd64` | Camadas verificadas |
| --- | --- | --- | ---: |
| API | `140219967903d3dc601aab6a91f6e5ef898c17f7f5effceb7444a0df89c1cc6f` | `02342408345175dd871838a7dc2c50da3c2e5605b6de8767d8dbdb0def3bee95` | 11 |
| worker | `a81f8979373ce9cb068ad0a969d8d1aa4a9f099841d4a76d020e0c2a1f53d72d` | `3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993` | 9 |
| backup | `f05d44ad21f76dda8128222749db2524f595ac724b6291d80ba2053fbd6881ba` | `f2b740b0edbf96c8c393beeea399f9c1ce2dc4103d7a624027cf7f1c4b9016d9` | 14 |

