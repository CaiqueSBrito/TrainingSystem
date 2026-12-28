# T-046 — revisão independente OpenAI

Revisor `ctx_b1617c2a272a`, autor Google. Revisão por inspeção, sem testes, workflow, build ou deploy. Veredito: **Falhou**.

| Critério | Status | Evidência e correção necessária |
| --- | --- | --- |
| Privacidade do log | Falhou | `infra/Caddyfile:33`: Go canoniza o cabeçalho para `X-Csrf-Token`; o filtro compara chaves literalmente. O teste em `infra/tests/test_dep_aud_sup_borda_ci.py:86` só confere a grafia errada. O JSON também inclui cabeçalhos, URI e IP; limitar os campos ao necessário. |
| Retenção e alerta | Falhou | `infra/Caddyfile:24` e `docs/operacao/deploy.md:434`: limite de idade só atinge arquivos rotacionados e limite de quantidade pode encurtar o histórico. Os limiares de alerta estão documentados; não há prova de alerta instalado. |
| Gatilhos e permissões | Passou | `.github/workflows/ci.yml:3,7,164,182,233,239,240`: varredura em PR e push; publicação com permissão de escrita só em push para main, condicionada às varreduras. |
| Imutabilidade e imagem varrida | Falhou | `.github/workflows/ci.yml:171,218`: o wrapper está fixado por SHA, mas chama a imagem do scanner por tag. Linhas 207, 217 e 273: a imagem publicada é reconstruída separadamente; não há igualdade provada com o artefato varrido. |
| Compose e transição por digest | Falhou | Compose usa digest; o fluxo de rollback e restauração ainda depende de `IMAGE_TAG` em `docs/operacao/deploy.md:393,411` e `infra/backup/restaurar-host.sh:38,98`; `infra/backup/backup.sh:143,151` não guarda os digests. O helper de build usa override local, mas `infra/tests/test_dep_top_compose.py:180,194` não o usa para subir migrate; `infra/tests/test_dep_jornada_prod.py:334,400` herda digests sintéticos. |
| GHCR, SBOM, proveniência e stack por digest | Bloqueado | Configuração inspecionada; execução externa não demonstrada. Os 75 testes da focal não provam estas etapas. |

Fontes primárias: [encoder do Caddy](https://github.com/caddyserver/caddy/blob/v2.10.2/modules/logging/filterencoder.go), [canonicalização do Go](https://github.com/golang/go/blob/go1.25.0/src/net/textproto/reader.go), [rotação do Caddy](https://github.com/caddyserver/caddy/blob/v2.10.2/modules/logging/filewriter.go), [wrapper OSV fixado](https://github.com/google/osv-scanner-action/blob/32d3cd482bdadfb38b186c0ad1b031902d55d932/osv-scanner-action/action.yml).
