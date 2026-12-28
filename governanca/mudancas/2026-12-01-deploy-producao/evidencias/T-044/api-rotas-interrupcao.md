# T-044 — interrupção do recorte API real

- Orca `task_84fa16529060`, despacho OpenAI/Codex `ctx_0f86ac21fc68`, terminal `term_4610d618-0947-48d5-8eda-f5da511cca8e`; worktree isolada `T-044-rotas-erasure`. Em 2026-12-14, evento com `stopReason: errored` e aviso `Worker stopped on an error without reporting`. `worker-read --dispatch ctx_0f86ac21fc68 --source terminal` mostra cota do executor esgotada. Não houve `worker_done` nem entrega candidata.
- Pré-voo Docker `image inspect` reportou status 1; terminal parcial não comprova a causa nem autoriza repeti-lo. A focal da API é **Não executado**: sem execução/resultado pytest, log focal ou relatório encontrados no scratch nominal. Revisões e integração: **Não executado**. Sem repetir ambiente falho, trocar modelo/provedor, gastar ou aprovar o candidato incompleto. Retomada só no mesmo executor autorizado após disponibilidade, verificando as referências do ambiente e imagens locais antes de qualquer prova.

## Inventário content-addressed, sem integração

As quatro alterações abaixo foram observadas tanto no terminal do worker quanto na worktree; o SHA-256 cobre o conteúdo completo do arquivo isolado, inclusive linha de base onde aplicável. A worktree permanece intacta. Alterações alheias de T-043/T-045/linhas de base presentes no status da worktree não são entrega deste despacho.

| Arquivo | SHA-256 |
| --- | --- |
| `apps/api/src/training_api/app.py` | `40973e275a392d0b8f96a70c05a6e0e7189fe7911b4a94bc12c53495dde1766e` |
| `apps/api/src/training_api/document_routes.py` | `b33c0dc83d2ea1f79cd5b49d212d300b87f0bcb945ec8a69ec3197c0a90d6c12` |
| `apps/api/src/training_api/erasure_routes.py` | `c2bc4f8086131917817cb0d94a35e237c492b471f5552c5cae31b86d0dffe7fd` |
| `apps/api/src/training_api/security.py` | `1e2d99df4dc42b59915538f7524fcdc84486df6571bbf7d1d36e95d1bc367133` |

Caso focal preservado na worktree: `apps/api/tests/test_api_erasure_t044.py`, SHA-256 `d3879d20360350fd27d5dbe94d78c1069fd96bc501c4d05899dec4d383862aa5`. Código parcial não prova segurança, semântica, contrato HTTP ou prontidão operacional; nenhum OpenAPI/tipo foi gerado a partir dele. T-047 continua **Bloqueado** pela integração real das rotas T-043/T-044, geração e verificação de contratos. O pacote anterior da fila mantém 63/63 **Passou** exclusivamente no escopo revisado da fila.
