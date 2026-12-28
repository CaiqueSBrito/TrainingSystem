# T-056 — Composição real da API e reranker em isolamento local

Imagem candidata API: ID `sha256:6370842227f993e4877ecd431ff38bcfc761e52ba148381d8dee370951440fe9`, vinculada ao [inventário OCI](sondas-e-inventario-raw.json). Nenhum Dockerfile, runtime ou teste histórico foi alterado.

- Sonda com `ApiSettings` explícito, mas sem Qdrant: **Falhou**, exit 1. O SDK não conseguiu verificar a versão do Qdrant; a API registrou `Chat indisponível categoria=ResponseHandlingException`; `chat_pipeline_factory` ficou indisponível. Não se repetiu essa configuração. A sonda anterior sem `settings` também permanece histórica.
- Nova sonda com Qdrant real descartável: **Passou**, exit 0. Qdrant `v1.20.2-unprivileged`, ID `sha256:f60765106f26981dabc593d88fe4d0c8138893442c7c59d62257390891b65277`, container `7f1b14843e5d41786bb3d37408260e13ba6f303c344ed185be38bbea734317c2`. `docker run --rm --pull=never --network=none --tmpfs /qdrant/storage:rw,mode=1777` no Qdrant; `docker run --rm --pull=never --network=container:<id> --entrypoint /app/.venv/bin/python` na API. Somente loopback entre os dois; sem portas publicadas, credenciais reais ou dependência baixada. Hugging Face e Transformers em modo offline; telemetria e fallback desligados.
- A sonda esperou `/readyz`, iniciou `create_app(ApiSettings(...))` no `lifespan` real, exigiu a fábrica `chat_pipeline_factory`, instanciou `ChatPipeline` e chamou `LocalReranker.score` com um par do corpus de calibração empacotado. Consultou a listagem de coleções do Qdrant para confirmar a coleção criada pelo startup. Saída observada:

```json
{"pipeline":"ChatPipeline","reranker":"LocalReranker","score":0.9969911575317383,"uid":10001,"collections":["gemini-embedding-2@3072@fmt-v1"]}
```

Cleanup: **Passou**, `docker stop` apenas no ID do Qdrant criado e ausência verificada por `docker container inspect`. Ambos os containers usaram `--rm`.

Limite: não executou um turno de chat, busca E5–E7 sobre documentos, Postgres, chamada de modelo remoto, backup/restauração ou nova varredura OSV. Não altera os resultados `Falhou` anteriores nem autoriza promoção.
