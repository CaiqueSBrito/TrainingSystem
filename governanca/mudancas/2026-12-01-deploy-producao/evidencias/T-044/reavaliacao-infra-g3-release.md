# T-044 — reavaliação OpenAI do pacote de infraestrutura pré-G3

**2026-12-13 · Veredito: Passou por inspeção para os ajustes do pacote.** A candidata resolve a divergência de `search_path` apontada na auditoria pré-G3. Os dois argumentos SQL corrigidos preservam a intenção das asserções de ACL. O pacote de infraestrutura está apto a ser apresentado ao humano com os hashes abaixo.

A revisão é independente da autoria Google (`ctx_1606fb332fe9` e `ctx_acb733ce1acc`). Comparei os arquivos locais da worktree `T-044-caso-bd11-g3-release` com a origem ainda não integrada no checkout principal, ambos em `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. A referência é a versão vigente da ADR-0020 no checkout principal. A conclusão vale para o delta do pacote de infraestrutura e para os bytes identificados neste relatório.

## Achados

1. **BD-11, oráculo de catálogo.** Em `infra/tests/test_dep_lgpd_grants_migrate_t044.py:199–204`, o valor esperado em `proconfig` passa de `pg_catalog, pg_temp` para `pg_catalog, public, pg_temp`. A comparação continua exata após remover espaços e preserva a ordem dos esquemas. O valor coincide com a ADR-0020 §6.1 (linha 117), a exigência do verificador em §6.4 (linha 163) e `casos-g3.md:43`. Assinaturas, retorno, dono migrador, conjunto de funções privilegiadas e asserções de ausência de `DELETE` direto permanecem idênticos na comparação.
2. **BD-12, preparação e restauração.** O mesmo valor é usado na preparação da função adicional (linha 265) e na restauração de `erase_owner` no `finally` (linha 286). A remoção deliberada do `search_path` e a expectativa de `RuntimeError` permanecem idênticas. A preparação mantém o caminho conforme a ADR para que o primeiro cenário isole a presença de uma função privilegiada adicional. A restauração recoloca o oráculo vigente antes dos cenários seguintes. A chamada de três argumentos e os quatro cenários descritos no pacote permanecem idênticos.
3. **BD-11, pseudo-papel `PUBLIC`.** Apenas o primeiro argumento SQL de `has_function_privilege` (linha 171) e de `has_table_privilege` (linha 228) muda de `'PUBLIC'` para `'public'`. Na referência upstream informada no despacho, as duas variantes recebem um argumento `name` e o resolvem por `get_role_oid_or_public`. A comparação literal reconhece `public` como `ACL_ID_PUBLIC`. A grafia maiúscula, passada como valor SQL, segue a busca por um papel pelo nome. A troca mantém as negativas de `EXECUTE` para ambas as funções e as sete negativas de privilégio de tabela do recibo. As consultas do papel de execução, os objetos consultados, os privilégios e os booleanos esperados permanecem idênticos. Conferência direta da fonte upstream **Não executado**. O arquivo não foi localizado nas fontes locais consultadas e a revisão foi offline. [Referências fornecidas de PostgreSQL 17, `acl.c` linhas 1905](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/backend/utils/adt/acl.c#L1905), [3456](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/backend/utils/adt/acl.c#L3456) e [5484](https://github.com/postgres/postgres/blob/REL_17_STABLE/src/backend/utils/adt/acl.c#L5484).
4. **Limites do pacote.** A leitura e a comparação de bytes confirmam que o teste de grants contém somente as substituições acima. `pacote-g3-infra.md:20` muda exclusivamente o valor do oráculo BD-11. `infra-g3.sha256` mantém os mesmos três caminhos na mesma ordem e altera somente os hashes do teste de grants e do documento do pacote. O teste de restore, que contém os casos R2-14, é idêntico byte a byte. R2-13 permanece idêntico dentro do teste de grants. A ADR vigente é idêntica na comparação, e a candidata não traz alteração no script de restore em relação ao seu próprio HEAD.

## SHA-256 antes e depois

**Passou.** `sha256sum --strict -c governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/infra-g3.sha256` retornou código 0 e três entradas `OK` em cada checkout. O hash do próprio manifesto foi calculado à parte.

| Arquivo | Origem no principal | Candidata |
| --- | --- | --- |
| `infra/tests/test_dep_lgpd_grants_migrate_t044.py` | `727667cbbf5789e81964ba1caf71784fc1b98da7af718a56d3b918c52997367d` | `432f2b3947831a05498d34c630a1f8e080bea96f2c29b43668de52811e7a4e92` |
| `infra/tests/test_dep_lgpd_restore_t044.py` | `339f3083818ac1d87cb78f1a62d17e5ca08b44faf9588bf47fd8242965909262` | `339f3083818ac1d87cb78f1a62d17e5ca08b44faf9588bf47fd8242965909262` |
| `pacote-g3-infra.md` | `5359ad4ed072bd961af706b35b1d92c8377307b7c4ec7b005673277b05eeae56` | `becc7fce8b804e50a6f44c3efa765a37b193620b67a3d24bf3276c64247e2e10` |
| `infra-g3.sha256` | `89bb8bf3bd831bd99fb5d58c4013837d4d3c105a83ac8a1dc66f4f9cc5ebc3c8` | `6073831e939d08a0e4ff53fb51e1970758cc652fa8bfcaf60e42a8ed411fc9e2` |
| `docs/adr/0020-papeis-banco.md` | `b22f86894c556220b5afc24cace8e41153ec43684825c3b27bf655461ac53cf5` | `b22f86894c556220b5afc24cace8e41153ec43684825c3b27bf655461ac53cf5` |

## Condição humana de G3

**T-044.** O checkout principal registra `estado: planejar` e `casos_aprovados: []`. O humano ainda precisa aprovar explicitamente os casos e os hashes da candidata que serão congelados para a T-044. A autorização de escopo R2 registrada na tarefa cobre a preparação. O parecer técnico fecha o achado de coerência do oráculo.

**T-047.** A tarefa web também registra `estado: planejar` e `casos_aprovados: []`. Seus casos seguem um G3 humano próprio com `web-g3.sha256`. A menção conjunta a frontend no rodapé preexistente de `pacote-g3-infra.md` deve ser lida como apresentação dos pacotes, com decisões registradas separadamente por tarefa.

**Não executado** para importação, coleta e execução de pytest, PostgreSQL e demais serviços, prova de restore, rede, build, lint e validador geral. O resultado desta rodada é evidência de inspeção e integridade. A prova funcional de BD-11, BD-12 e R2-14 segue pendente.
