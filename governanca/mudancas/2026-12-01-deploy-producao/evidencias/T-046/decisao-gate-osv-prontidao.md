# T-046 — decisão necessária para o gate OSV de release

**Estado:** proposta de decisão, não autorização, implementação ou aceite. A ADR-0022 continua vigente. O aceite humano dos cinco riscos não autorizou suprimir avisos nem mudar o CI.

## Evidência e caminho crítico

- Os hashes `uv.lock` `5f9affd20e40032241f23a0788bddd11cb7d13f5f8f2f77461d123607e776cf8` e `apps/web/package-lock.json` `05d2568886626a6eb8bf2dacd52878ebacd0cb3d158c3c9edd3006c9cb4deb5a` conferem com a R4. A execução histórica do scanner continua **Falhou**, exit 1; não foi repetida para confirmação. O índice PyPI consultado na retomada não indicou versões mais recentes que `orjson` 3.13.0, `diskcache` 5.6.3 e `ragas` 0.4.4.
- `.github/workflows/ci.yml` usa `osv-scan` para ambos os lockfiles nas linhas 161–173 e exige sucesso em `publish-candidates` (222–231). `promote-release` depende de `publish-candidates` (312–317). Enquanto a saída permanecer 1, não há candidatos publicados, promoção nem conjunto remoto de quatro digests. O `build-images` é independente (175–220): prova local pode avançar, mas não libera publicação.
- O build/test do CI, atestações de proveniência/SBOM, varredura do digest candidato remoto exato e publicação/implantação são etapas separadas. Digest OCI local, ID Docker e digest de manifesto/índice GHCR não são intercambiáveis.
- A [prova posterior](prontidao-release/relatorio-prontidao-local.md) confirmou ausência dos dois pacotes nos quatro artefatos locais, mas as quatro varreduras de imagem saíram 1 por **outros** avisos, incluindo críticos. Há um bloqueio adicional e independente em `build-images`. A [triagem de remediação](triagem-bases-release.md) não pede exceção para avisos das imagens; uma eventual decisão do gate de lockfiles não os cobre.

## Escolha humana

1. **Preservar o gate atual:** não há release até existir atualização corretiva elegível e aceita, ou nova decisão explícita. Nenhuma alteração ao CI.
2. **Recomendação, sujeita a autorização específica:** abrir escopo separado para política de admissão de release, manter o scanner dos dois lockfiles completo, com achados e exit reais publicados/visíveis (incluindo `Falhou`), e manter os gates e varreduras estritos das imagens. A decisão humana aprovaria preparar a mudança e seus casos, **não** publicar, fazer push/deploy, nem aprovar G3/G4.

A política proposta só pode tratar os cinco achados abaixo como riscos conhecidos de avaliação, nunca como scan limpo:

| Origem | Pacote exato | Identidades canônicas permitidas |
| --- | --- | --- |
| `uv.lock`, PyPI | `diskcache` `5.6.3` | `PYSEC-2026-2447` (`GHSA-w8v5-vhqr-4h9v`, `CVE-2025-69872`) |
| `uv.lock`, PyPI | `orjson` `3.13.0` | `PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406`; aliases canonicalizados somente conforme ADR-0022 |

Admissão ordinária exige scan completo limpo; no caminho excepcional, exigir classificação inequívoca do conjunto de achados, verificações das quatro imagens (`api`, `worker`, `web`, `backup`) e inventário de runtime demonstrando ausência dos dois pacotes. Vincular inventário, scan e cada imagem ao mesmo snapshot/run e digest: para permitir publicação de candidato, comprovar as imagens construídas no CI; se a etapa de publicação reconstruir durante o fluxo atual, repetir inventário e scan do artefato puxado por digest antes de promoção. Uma prova local prévia não substitui nenhum desses vínculos. Não enfraquecer o `needs` por `always()` permissivo ou ignorar status pelo número 1. Qualquer aviso fora das tuplas, entrada nova no lock npm, pacote nas imagens, ferramenta/JSON/artefato ausente, erro operacional, resultado parcial/ambíguo, divergência de SHA, falta de uma das quatro provas ou falha de outro job fecha o gate. Versão corrigida elegível, mudança de identidade/versão, aparecimento em runtime ou revisão humana invalida a política até reavaliação. Os pins de `filelock` 4.2.11 em `models-requirements` não entram nessa exceção; se identificados por uma varredura das imagens, são achados próprios a tratar estritamente.

**Formulação material sugerida:** “Autorizo propor e preparar os casos de um gate de release separado para os cinco avisos exatos da ADR-0022, preservando a saída integral e o status do OSV, exigindo ausência comprovada nas quatro imagens e falhando fechado para qualquer outro resultado. Não autorizo ainda a implementação do CI, supressão, publicação, push ou deploy.” Pela trilha padrão, registrar G1/G2 de escopo, apresentar casos positivos/negativos e hashes ao G3, e só então implementar e revisar. Não há aprovação registrada nesta evidência.
