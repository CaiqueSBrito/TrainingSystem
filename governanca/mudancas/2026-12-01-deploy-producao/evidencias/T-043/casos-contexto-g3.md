# T-043 — consumidores F2/F5 para G3

Estado: **Não executado**. Apenas materialização de casos novos, sem pytest,
coleta, build, validador, serviço, chamada de modelo ou mudança de produto.
Arquivo proposto: `apps/api/tests/test_security_context_t043.py`.
Manifesto: `casos-contexto-g3.sha256`; não representa aprovação humana.

## Contrato proposto

DEP-AUD-001 permanece obrigatório: um registro por resposta relevante, sem
amostragem/supressão de 401, 403, 429 ou demais eventos exigidos. `event` mantém o
motivo atual; `action` acrescenta contexto de enumeração fixa, proveniente de
método/template reconhecido, nunca de URL, corpo, cabeçalho ou valor arbitrário
de state. Cadastro passa a gerar `event=register`, `action=register`, inclusive
na falha 400. Caminho desconhecido usa `action=unknown`. O esquema destes casos
é exatamente `timestamp,event,action,result,status,user_key,origin_key`.

`origin_key` é HMAC da origem ASGI normalizada, sem aceitar o IP de cabeçalhos
como identidade; origem ausente/inválida fica null. `user_key` é HMAC de
`lower(email)` do PostgreSQL, compatível com busca/índice/reservas existentes;
antes da resolução de identidade fica null. Recusa de origem em `/auth/csrf`
ocorre antes de autenticar: ter cookie não autoriza inventar `user_key`.
Não propomos NFKC/casefold nem migrar dados/chaves existentes.

## Casos novos (25 instâncias previstas por leitura dos parâmetros)

| Caso | Instâncias | Consumo e resultado esperado |
| --- | ---: | --- |
| `test_DEP_AUD_001_F2_http_action_survives_reason` | 11 | API real: login sucesso/falha, origem recusada no login/cadastro/CSRF-read, logout sem CSRF, 401 anônimo, documento inexistente 404, logout, logout-all e troca de senha; ação distinta do motivo, HMAC correto, ausência de e-mail/senha/token/CSRF/IP/ID alvo/origem brutos, esquema fechado e UTC |
| `test_DEP_AUD_001_F2_registration_is_audited` | 2 | Cadastro real 201/400, um evento com ação de cadastro e HMAC de origem |
| `test_DEP_AUD_001_F2_rate_limit_retains_action` | 2 | Quarta tentativa de login/cadastro recebe 429; todas as quatro respostas aparecem, mantendo ação e motivo de limite somente na última |
| `test_DEP_AUD_001_F2_required_anonymous_events_are_not_sampled` | 1 | Doze 401 geram doze eventos, chave de usuário null e origem correlacionável; não prova comportamento sob carga arbitrária |
| `test_DEP_AUD_001_F5_postgres_identity_across_login_and_session` | 2 | Conta real ASCII e Unicode: cadastro, consulta à identidade persistida, login errado/correto, CSRF recusado, logout-all e logout; mesmo HMAC calculado pelo consumidor com SELECT lower no banco real, reserva da falha preservada após sucesso |
| `test_DEP_AUD_001_F2_asgi_closed_schema_origin_and_untrusted_reason` | 6 | Middleware real em harness ASGI de DELETE conta/documento com resposta 403: origens válida/ausente/inválida, motivo/action arbitrários em state recusados, fallback forbidden e ação do template, nada dos canários de headers/ID/query/detalhe em log |
| `test_DEP_AUD_001_F2_unknown_action_is_constant_and_body_is_not_read` | 1 | ASGI real com receive que acusa qualquer leitura: 401 de rota não mapeada gera ação unknown, não revela alvo/query/detalhe e não lê corpo para obter contexto |

Os testes HTTP reaproveitam fixtures de banco descartável real e cliente da API;
não implementam normalização, logger ou produto alternativo. O harness ASGI é
restrito ao arquivo de teste, como o consumidor legado, e não alega exclusão
real nem implementa as rotas da T-044. Não há skips, xfail ou relaxamento para
passar no produto atual. Contagem acima é estática, sem coleta executada.

## Consumidores e congelados preservados

- Reutilizar futuramente, sem editar nesta etapa: dois HTTP de auditoria em
  `test_api_security_t043.py`, os seis ASGI de
  `test_security_events_t043.py`, A4 em `test_api_security_review_r3.py`,
  `test_A5_account_hmac_uses_postgres_normalization` do hardening e
  `test_N2_authentication_dependencies_commit_before_return` em auth_r4.
- **Conflito de G3 explícito:** os seis casos congelados de
  `test_security_events_t043.py` exigem exatamente seis campos; a proposta
  adiciona `action` e não poderá ser integrada com esses seis verdes sem
  autorização para atualizar a asserção e registrar novo hash. O A4 de R3
  também exige seis campos; não foi editado, nem presume aprovação para editá-lo.
- `test_api_security_t043.py`, `test_security_events_t043.py` e
  `tests/conftest.py` mantêm os hashes do registro anterior, conferidos por
  leitura/hash, sem execução de testes. Os testes novos dependem da captura
  já descoberta pelo `apps/api/conftest.py`, sem `-p`.
- Arquivos de T-044 (incluindo testes/manifestos) e produto, README, runbook,
  ADRs, frontmatter de tarefa e provas anteriores não foram alterados.
  A proposta é para o envelope atual da T-043; não antecipa o envelope
  `erasure_accepted`/`receipt_id` da T-044, cuja integração exige coordenação.

## Limites e próximo gate

F3 permanece **Não executado** como correção e limitação operacional aberta:
rotação por bytes não garante retenção mínima; nenhum coletor, amostragem ou
monitoramento foi implementado. Estes casos não alegam retenção de 30 dias.

Para executar futuramente: G3 dos novos casos, autorização separada para os
consumidores congelados afetados e janela de edição de auth/security com T-044;
segredos de teste efêmeros distintos, Postgres descartável e uma seleção focal
pela descoberta padrão. Ausência de ambiente será Bloqueado, não Passou.
Sem declaração de aprovação independente ou G4.
