# T-044 — casos de contratos R2-15 para G3

Estado: **Não executado**. Materialização autorizada no escopo R2 (“Sim, autorizo o escopo da T-044, continue em loop”), despacho `ctx_540d03b23e83`. A revisão Google `ctx_16d6fef24271` aprovou as emendas documentais; não é aprovação humana dos casos executáveis. Este pacote não declara G3.

## Arquivos propostos para aprovação

- `packages/contracts/tests/test_erasure_contracts_t044.py`: arquivo novo, DEP-LGPD-001 / R2-15, sem editar casos históricos.
- Este documento e `contratos-g3.sha256`: descrição e hashes relativos à raiz do repositório; o manifesto inclui o teste e esta descrição, sem incluir seu próprio hash.

A interface proposta para implementação após G3 é `training_contracts.erasure.ErasureRequest` e `ErasureAccepted`, também exportados por `training_contracts`/`__all__`. Os nomes concretizam o contrato público documentado, sem criar modelos nesta entrega. O módulo ainda não foi entregue; imports ficam na fixture para a ausência de produto gerar erro explícito na futura execução, sem skip, xfail, stub ou fallback. O coordenador deve comunicar estes nomes aos executores de contratos/API antes da integração.

## Oráculos materializados

| Cenário | Prova de contrato |
| --- | --- |
| Pedido comum às duas rotas DELETE | Aceita JSON com `current_password` string; exige o campo e rejeita null, número, booleano, lista ou objeto. Não valida senha real, força ou tamanho, pois isso não foi definido pelo contrato R2-15. |
| Pedido fechado | Rejeita campos de identidade, versão/pedido, e-mail, schema/fila/tarefa/job/locks, envelope operacional e campo arbitrário, mesmo junto de senha válida. |
| Resposta de aceitação | Exige `receipt_id` UUID e `status` literal `cleanup_pending`; roundtrip JSON com UUID em string. Rejeita campo ausente, UUID inválido/null/numérico e status de conclusão ou qualquer outro valor parametrizado. |
| Resposta fechada | Rejeita identidade/fila/envelope, senha, indicador de conclusão e extras arbitrários. Não publica dados operacionais nem credenciais. |
| JSON Schema e exports | Ambos schemas object com `additionalProperties=false`, propriedades e required exatos; senha string, receipt string/format uuid, status constante ou enum unitário cleanup_pending. Os exports públicos apontam para os modelos reais. |

Fontes: ADR-0020 §6.1/6.5/6.6, emenda da ADR-0012, `deltas-desenho-r2.md`, `casos-bloqueantes-r2.md` (R2-15) e interface pública em `pacote-g3-backend.md`. O teste de esquema é executável no futuro, mas não foi importado ou executado nesta entrega.

## Limite da evidência e integração

Estes testes validam os modelos e JSON Schemas reais de contratos. O código 202 e header no-store, senha no corpo com sessão/CSRF, 404/409 e conta sem sessão após exclusão são provas HTTP do backend; geração OpenAPI real, equivalência dos tipos e mensagem de pendência são provas dos papéis API/frontend. Não se simula HTTP no pacote de contratos nem se afirma cobertura integral de R2-15 só com estes testes. O modelo da resposta não representa por si o código HTTP 202. Também não se testa limpeza Qdrant ou fila aqui.

Contratos históricos, API, web, ADRs, produto, dependências e casos existentes não foram editados. Os hashes de todos os arquivos Python históricos diretamente em `packages/contracts/tests` e dos manifestos `backend-g3.sha256` e `infra-g3.sha256` foram comparados antes/depois, sem divergência. Os manifestos de outros papéis não foram regenerados nem ampliados.

Testes, coleta pytest, importação dos casos, validação sintática executável e formatters: **Não executado**, por instrução do despacho. Validador inicial de governança: **Passou** (10 mudanças, 47 tarefas, 65 requisitos); não é prova de comportamento dos modelos. Nenhum commit ou deploy foi feito.

Próximo passo: revisão independente dos casos, coordenação dos nomes públicos entre papéis e submissão dos caminhos/hashes ao G3 humano pelo coordenador; somente depois implementar e executar a prova autorizada. Não se afirma que a coleta ou os casos falham pelo motivo esperado, pois não foram executados.
