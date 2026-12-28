# Delta — Tratar riscos aceitos sem ocultar o resultado do OSV

Spec afetada: `governanca/specs/operacao/spec.md` (prevista na mudança `2026-12-01-deploy-producao`; incorporar este delta depois dela).

## ADICIONA

### DEP-SUP-002 — Resultado bruto observável
QUANDO o CI executar o OSV nos lockfiles `uv.lock` e `apps/web/package-lock.json`, o sistema DEVE tornar visíveis a saída original e o resultado real da varredura, sem supressão de avisos e separadamente do veredito de elegibilidade de release.

- Cenário: Dada uma varredura que reporta os cinco avisos da ADR-0022 e sai com código 1, Quando o gate avaliar a execução, Então os cinco avisos, a saída original e o status `Falhou` permanecem visíveis mesmo que o veredito da política permita prosseguir.

### DEP-SUP-003 — Elegibilidade exata dos lockfiles
QUANDO o CI decidir se a varredura dos lockfiles permite a publicação de candidatos, o sistema DEVE permitir esse passo somente mediante relatório íntegro, válido e completo dos dois lockfiles da mesma execução e revisão, com conclusão do scanner verificável e sem erro operacional, contendo zero achados ou exatamente as cinco associações aviso–pacote–versão do `uv.lock` aceitas na ADR-0022.

- Cenário: Dado um relatório válido e completo que confirma ambos os lockfiles sem achados e término limpo, Quando o gate avaliar o relatório, Então a condição de elegibilidade dos lockfiles passa sem exceção.
- Cenário: Dado um relatório válido e completo com somente PYSEC-2026-4403, PYSEC-2026-4404, PYSEC-2026-4405 e PYSEC-2026-4406 para `orjson` 3.13.0 e PYSEC-2026-2447 para `diskcache` 5.6.3, todos no `uv.lock`, Quando o gate avaliar o relatório, Então a condição de elegibilidade dos lockfiles passa pela exceção, sem contar aliases conhecidos da ADR-0022 como avisos distintos nem tratar associação ambígua como equivalente.
- Cenário: Dado um aviso adicional, um subconjunto não vazio, uma associação divergente de aviso, lockfile, pacote ou versão, dados ambíguos, relatório ausente, inválido, incompleto ou de outra execução/revisão, erro do scanner ou inconsistência entre relatório e conclusão, Quando o gate avaliar o resultado, Então a publicação de candidatos não é habilitada.

### DEP-SUP-004 — Prova de ausência por digest
QUANDO o CI decidir se pode promover um release elegível pelos lockfiles, o sistema DEVE bloquear a promoção salvo se `api`, `worker`, `web` e `backup` tiverem, cada uma, varredura de imagem aprovada pela política vigente e evidência íntegra e verificável da ausência de `orjson` e `diskcache` na imagem final de produção, ambas vinculadas à identidade e ao mesmo digest candidato que será promovido, na mesma execução e revisão.

- Cenário: Dados os quatro candidatos com varreduras aprovadas e provas de ausência para os respectivos digests, Quando o gate avaliar a promoção, Então essa condição passa para aquele conjunto exato, sem substituir os demais gates existentes.
- Cenário: Dada qualquer imagem candidata com um dos pacotes presente ou com varredura/prova ausente, incompleta, ambígua, adulterada ou de outra imagem, digest, execução ou revisão, Quando o gate avaliar a promoção, Então não promove nenhum release desse conjunto.

## MODIFICA

## REMOVE
