# T-054 — integração suporte/casos r8, revisão bloqueada

2026-12-13. Autorização literal para corrigir suporte e casos registrada na tarefa. Não é aprovação dos novos bytes. **Estado: Bloqueado**, não pronto para submissão G3 sem parecer independente.

## Despachos e integridade

Snapshot seletivo antes do primeiro despacho: `snapshot-suporte-r2.sha256`, **268/268 conferidos**, sem `.env` não-exemplo, `.pem` ou `.key`; escopo dessa inspeção documentado no protocolo, não auditoria global do host. Worktree `wt2:local:8d419eb7-8edb-47c8-bd24-e2caefafd0e2` preparada antes Google. Integrações restritas a arquivos novos manifestados; originais/hashes aprovados preservados, variantes r2–r7 e pareceres rejeitados mantidos como histórico. Lançador pós-diff original, runners, produto, dependências/modelos/prompts/T053/T048 não alterados nesta preparação.

R8 Google/Orca `ctx_3ea249987d69`, task `task_0956495209d8`; manifesto `casos-g3-r8.sha256`: **16/16 hashes conferidos** antes integração, incluindo tentativas falhas. 17 arquivos novos (16 entradas e manifesto). Pacote de seletores/diferenças/matriz: `casos-g3-r8.md`, `diferenças-r8.md`, `matriz-r8.md`; 45 seletores originais preservados no histórico, 49 candidatos. `casos_aprovados` e G3 histórico não alterados.

OpenAI independente `ctx_d774bb4e0396`, task `task_25abceda5aa3`: **Bloqueado**, cota indisponível comunicada pelo principal. Sem parecer final r8. Principal determinou registrar bloqueio, não repetir nem trocar provedor. `governanca/papeis/README.md:15–23` só cobre fallback Anthropic→OpenAI, não mudança do revisor OpenAI. Nenhum provedor/modelo alternativo foi acionado. Não converter os repros do construtor em revisão independente.

## Evidência por escopo

| Escopo/requisito | Status | Referência/limite |
|---|---|---|
| A1–A5, preparação do suporte e oráculos EVAL-FIN-001–009 | Não executado quanto à nova focal integrada; revisão Bloqueado | `matriz-r8.md`, fontes novas no manifesto; requisitos históricos preservam seus estados anteriores na tarefa |
| Repros isolados de suporte r8, construtor | Passou | `repro-suporte-r8.cmd/.txt/.exit`: 9 passaram, 1 warning, 31.97 s, exit0; roteiro versionado `test_t054_suporte_repros_r8.py`; tentativas falhas preservadas |
| Dois defeitos altos r7 comprovados em interfaces concretas | Falhou no r7; detectores Passou | `repro-pos-r7.md/.cmd/.txt/.exit`, 2 detectores passaram; opening emitido lançador sem run_id no evento e NameError during_daemon na função integral lifecycle |
| Focal histórica CLI-01–08 | Falhou | 31 passaram/14 falharam, 45 casos, exit1; evidência original intacta |
| Nova focal CLI completa / teardown real integrado | Não executado / Bloqueado | Exige revisão, G3 novos bytes e autorização expressa; repros offline não comprovam infraestrutura real |
| Identidade efetiva embeddings 22 documento/6 consulta | Bloqueado | Produto não envia task_type; nenhum tipo/prefixo usado como substituto de identidade, sem alterar modelos/semântica |
| Inferência paga, corrida T048, promoção, commit/push/merge/deploy | Não executado | Sem autorização aplicável nesta unidade |

## Conflitos e próximos gates

- Posição vencida histórica: isolador não remove APP_POSTGRES; faltava mapa administrativo no suporte. Não enfraquecer isolamento nem atribuir exceção histórica específica sem traceback.
- Repros verdes não aceitam r7/r8 como entrega integral. Revisões r2–r7 rejeitaram contratos de suporte, preservadas. Acordo escrito Google `ctx_1a003a12b83b`/OpenAI `ctx_dc14f46f5d16` autorizou tecnicamente somente opção2 nos helpers de teste, não G3.
- Primeiro desbloqueio: disponibilidade do revisor OpenAI e parecer independente dos bytes r8; troca de revisor exigiria autorização humana explícita, não inferida. Depois G3 humano dos novos hashes e autorização expressa de uma única focal completa; resultados/revisão/G4 separados.
- Mesmo com suporte revisado, identidade22/6 continua bloqueio material sem decisão própria de escopo/semântica; não forçar verde. T054 é frente separada da verificação geral de deploy, sem dispensar prova de qualidade exigida para release.
- Validador final: saída literal em `validador-suporte-r8.txt` e exit em `validador-suporte-r8.exit`.
