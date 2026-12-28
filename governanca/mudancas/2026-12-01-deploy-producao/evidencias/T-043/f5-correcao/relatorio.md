# T-043 — F5: normalização única PostgreSQL

Autorização: ordem humana “Resolva”, registrada no corpo de T-043 em 2026-12-04;
despacho `ctx_6a14bccffbd9`. Escopo restrito à correção do pseudônimo do requisito
existente DEP-AUD-001; este relatório não registra G3 nem G4.

## Correção

`limits.account_key` executa exatamente `select(func.lower(email))` na sessão
recebida e aplica o mesmo `attempt_key` HMAC-SHA256 já usado pelo orçamento.
`reserve_login` reutiliza o helper dentro da transação curta existente; não há
mudança no algoritmo/segredo/chave persistida da conta, lock, reserva ou expiração.
A coluna `app_user.email` não declara collation específica; o índice único e a
busca usam `lower(email)` com a collation do banco. O helper mantém a mesma
expressão PostgreSQL parametrizada que já sustentava a limitação por conta.

`current_user` calcula a chave pelo mesmo helper, quando a conta está ativa,
antes do commit da sessão já usada na autenticação. Não usa mais Python
`str.lower()` nem executa SQL após esse commit; sessões inválidas/inativas
continuam recebendo 401, com a autenticação encerrada antes de retornar.
O custo adicional é um SELECT curto na transação autenticada já existente.
Não há cache, conexão nova mantida para auditoria, migração ou normalização
alternativa de dados persistidos.

O diff desta rodada está em `alteracao-f5.diff`, relativo às cópias `.antes`;
ele separa a correção das alterações de senha que já existiam em `auth.py`.

## Evidência

| Verificação | Status | Resultado / arquivo |
| --- | --- | --- |
| Focal offline única, sem `-p` | Passou | 8 casos, exit 0, em `pytest.txt`; seleção exata em `commande.json` |
| F5 técnico ASCII/Unicode | Passou | Consumidor isolado `test_security_f5_evidence_t043.py`: login errado/correto, CSRF recusado, logout-all/logout; HMAC igual ao `SELECT lower(email)` da conta real e à reserva de falha persistida |
| HMAC de login existente | Passou | `test_A5_account_hmac_uses_postgres_normalization`, sem edição |
| Ciclo de dependências | Passou | Duas variantes de `test_N2_authentication_dependencies_commit_before_return`, sem edição, verificam `transaction_open=False` |
| Login real e privacidade dos eventos | Passou | Caso existente de sessão/cookie e os dois HTTP existentes de auditoria, sem edição |
| Validador na retomada e no final | Passou | Final em `validador.txt` |
| Preservação de contexto/congelados | Passou | `antes.json`/`depois.json`: `security.py`, os dois módulos congelados T-043, `tests/conftest.py` e `test_security_context_t043.py` byte a byte intactos |
| Revisão independente | Não executado | Encaminhar ao coordenador; executor não se revisa |

A evidência técnica nova isola F5 no envelope atual de seis campos. Não altera
nem executa o pacote proposto `test_security_context_t043.py`, que depende de
F2/action; também não declara aprovação de seus casos ou do consumidor técnico.
Provas anteriores foram preservadas; esta foi a única invocação de pytest desta
rodada, sem repetição de falha ou ampliação posterior.

Os dois segredos de API foram gerados com `secrets.token_hex(32)`, distintos,
em memória e enviados apenas ao subprocesso. `uv run --no-sync` não resolve
novas dependências. `PROMPT_SOURCE=t043-f5-offline-no-model` foi definido apenas
no subprocesso para impedir composição de modelos; a configuração falha antes
de criar clientes de serviços de chat. API e Postgres locais reais, bancos de
teste descartáveis. Sem chamada a modelo, rede paga ou mudança de dependência.

F2/F3 não foram tratados: nenhum campo action, supressão/amostragem de eventos,
coletor ou alegação de retenção/monitoramento. Não foram editados contratos,
migrações, documentação operacional, arquivos da T-044 ou frontmatter de tarefa.
Sem commit, push, deploy ou aceite final.
