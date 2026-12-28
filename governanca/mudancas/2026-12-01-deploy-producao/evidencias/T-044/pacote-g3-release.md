# T-044 — pacote vigente para decisão humana G3

**G3 pendente.** Ajustes pré-G3 de infraestrutura revisados por OpenAI (`ctx_5bd15b071f56`), distintos da autoria Google (`ctx_acb733ce1acc`, `ctx_1606fb332fe9`). A [auditoria inicial](auditoria-g3-release.md) preserva o hash anterior e o conflito; para submissão vale o manifesto infra abaixo. A [reavaliação](reavaliacao-infra-g3-release.md) registra **Passou** por inspeção com as negativas de ACL preservadas e `pg_catalog, public, pg_temp` exatamente na ordem definida pela ADR-0020. Consulta direta do orquestrador ao [PostgreSQL 17 estável](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/backend/utils/adt/acl.c#L5482) confirmou a grafia `public` do pseudo-papel no argumento das duas funções; nenhum banco foi executado para essa conferência.

## T-044 — arquivos a congelar

| Manifesto vigente | SHA-256 do manifesto | Conteúdo |
| --- | --- | --- |
| [backend-g3.sha256](backend-g3.sha256) | `6b95f3738bfcf9ff63577628ec86a31292758c0bac80b896865f818455295254` | Seis arquivos de casos/apoio e o pacote backend |
| [infra-g3.sha256](infra-g3.sha256) | `6073831e939d08a0e4ff53fb51e1970758cc652fa8bfcaf60e42a8ed411fc9e2` | BD-11/BD-12/R2-13, restore R2-14 e documento; caso grants revisto `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` |
| [contratos-g3.sha256](contratos-g3.sha256) | `b2ab767382ca1cd4aeee13e722ab25722dddcafa5424de0438df668896a3f3c9` | Caso R2-15 e pacote de contratos |

Os nove arquivos de teste/apoio somados nesses manifestos, incluindo o helper de lineage, são os caminhos a registrar em `casos_aprovados` com seus próprios hashes e data real. As três entradas documentais identificam o escopo da deliberação. Mantenha PR/commit/push/deploy fora da autorização de G3.

> Proposta de decisão, sem valor de aprovação: “Aprovo o G3 da T-044 para os arquivos e hashes dos três manifestos vigentes acima, incluindo o helper de lineage. Aprovo cinco tentativas por ciclo, com backoff de 30, 60, 120 e 240 segundos. O HTTP 202 confirma a aceitação durável com limpeza pendente; a conclusão depende da confirmação Qdrant e de ack persistido. A construção segue o escopo R2 já autorizado nos limites por papel.”

**Ordem depois de G3:** contratos e assinatura de migração com versão fixada → lineage/SQL/Qdrant e grants/migrate → fila existente e integração API/worker → restore com recibos posteriores e prova de drenagem real antes de tráfego. Coordenar `apps/api/{app,auth,security}.py` com F2 da T-043 e usar um único dono de runbook. As lacunas de prova operacional de restore e OpenAPI real permanecem **Não executado**; nenhum teste foi coletado ou executado e nenhum produto foi implementado.

## T-047 — decisão independente

O inventário [web-g3.sha256](../T-047/web-g3.sha256), SHA-256 `0c0fb49a8f2bdeb05a67bc3beaaffcc453a8111a265ada95e08aee2ccc66f19b`, permanece intacto. São dois arquivos de testes web e seu pacote. O G3 humano separado deve aprovar esses hashes e o comportamento 202 pendente/204 mantendo a sessão atual, não a decisão de infra T-044. Construção e integração só depois de G3 e das rotas/contratos reais de T-043/T-044: as importações literais dos futuros componentes não devem entrar em CI/typecheck antes disso. Não alterar `tsconfig` nem afrouxar build para incluir candidatos pré-G3.
