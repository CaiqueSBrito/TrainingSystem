# T-055 — Proposta de atualização do oráculo histórico C5/C6

**Estado:** proposta documental, não aplicada. O caso histórico `infra/tests/test_dep_aud_sup_borda_ci.py::test_c5_c6_ci_grafo_scanner_oci_candidata_e_promocao_sem_rebuild` e os quatro arquivos G3 da T-055 ficam intactos. Nenhuma execução é atribuída a esses oráculos propostos.

## Incompatibilidade constatada

O teste histórico extrai e executa isoladamente o shell de promoção. No cenário positivo ele cria quatro `digests/digest-*.txt` e espera quatro chamadas ao Docker dublado sem fornecer a decisão da etapa anterior nem os outputs canônicos do verificador (`infra/tests/test_dep_aud_sup_borda_ci.py:604–698`). A [R2 foi verde nesse teste](r2/c5-c6-historico.md), mas o [parecer independente](r2/revisao-openai.md) reprovou o caminho alternativo que promovia por leitura direta dos arquivos quando faltava o controle. Nesse cenário, o comportamento correto do gate da T-055 é bloquear: a ausência da decisão não pode ser interpretada como autorização. O sucesso histórico vale para o snapshot e a premissa testados, não como contrato para manter uma promoção sem decisão.

## Oráculos propostos para uma eventual revisão de casos

| Caso | Arranjo e ação offline | Oráculo observável |
| --- | --- | --- |
| C5/C6-P | Verificador real produz a decisão positiva e os quatro outputs de digest a partir de um conjunto completo de entradas locais benignas; executar o passo versionado de promoção com o ambiente definido pelo workflow e dublê apenas na fronteira `docker`. | Saída 0; exatamente quatro chamadas, uma por serviço esperado, cada referência com o digest canônico correspondente emitido pelo verificador; nenhuma chamada de build; resumo usa o mesmo conjunto. |
| C5/C6-N1 | Quatro referências bem formadas existem como arquivos, mas decisão ausente, vazia ou negativa. Executar o mesmo passo versionado. | Saída não zero e zero ações de promoção; a existência dos arquivos não substitui a decisão. |
| C5/C6-N2 | Há decisão positiva, mas falta um dos quatro outputs canônicos ou um deles é inválido. Parametrizar cada serviço sem alterar os outros três. | Saída não zero e zero ações de promoção, inclusive quando o output inválido corresponde ao último serviço; validação do conjunto antes da primeira escrita. |
| C5/C6-N3 | Um dos registros externos exigidos tem identidade, digest, revisão ou tentativa divergente. Acionar a fronteira real verificador → promoção; valores de fixture válidos nos demais campos. | O verificador não produz decisão positiva; nenhuma ação de promoção. Isolar cada associação divergente, sem usar erro genérico de formato como oráculo. |

Manter as asserções históricas de scanner OCI fixado, dois lockfiles, build sem push, varredura das quatro imagens e do candidato puxado por digest, gates de dependência, SBOM/proveniência, ausência de rebuild e conjunto completo. Testar o consumo usando os outputs do fluxo real, sem preencher manualmente a decisão no cenário positivo. Fixtures e dublê gravam apenas argumentos localmente; sem payload ofensivo, scanner/Docker/GHCR real, CI remoto, publicação ou promoção.

**Recomendação:** se o caso histórico for formalmente atualizado em uma tarefa própria, mudar sua premissa de entrada e manter o rigor dos positivos e negativos, com registro explícito da versão/hash aprovada e preservação do artefato histórico. Até essa atualização, documentar a incompatibilidade e manter a decisão canônica obrigatória. Esta proposta não muda gates, autorização, hashes ou o resultado histórico publicado na governança.
