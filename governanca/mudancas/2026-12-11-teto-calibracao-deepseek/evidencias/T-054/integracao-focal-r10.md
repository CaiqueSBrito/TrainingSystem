# T054 — única focal integrada r10: Falhou

Executada sob dispensa G1–G4 vigente e ordem expressa do principal, após parecer OpenAI `ctx_f3475e56a54a` Passou no alcance offline. Não repetir. R10 Google `ctx_01e68f01802c`,10/10 hashes conferidos antes integração. Histórico e casos_aprovados antigos preservados. Dispensa não é aceite de falhas nem redução de critérios.

## Pré-condições e execução

Docker local observado29.9.2; imagens locais postgres:17.11-alpine e qdrant/qdrant:v1.20.2 confirmadas sem pull. Processo pytest recebeu ambiente vazio por `env -i` com PATH explícito, HOME privado,PYTHONPATH worktree,LITELLM_MODE=PRODUCTION e T054_R10_EVIDENCE_DIR absoluto; não recebeu .env/credenciais reais. Fixture real com --pull=never,loopback,credenciais sintéticas próprias; transportes externos sintéticos e guardas dos testes intactos. Rede Python negada não equivale a firewall global do daemon/host.

Comando substantivo único: Python3.13 da .venv existente `-m pytest -vv --tb=short --junitxml=<focal-r10>/pytest.xml evals/tests/test_t054_cli_calibracao_r10.py`. Captura privada com umask077,sem -x,sem retries,seletor integral intacto.

**Resultado: Falhou**,49casos,44passaram/5falharam,0erros,0skips,exit1,166.531s. `focal-r10/pytest.txt`,`.xml`,`.exit`;493arquivos de bundles.496arquivos de evidência copiados e fixados em `focal-r10/manifest.sha256`. Checagem de sentinelas conhecidas das fixtures não encontrou valores nas capturas/bundles copiados; limitada aos valores e artefatos examinados,não auditoria global de segredos.

## Separação causal

| Falha | Natureza | Resultado observado |
|---|---|---|
| CLI01 private_cwd_env_precedence_and_docker_ownership_guards | Suporte | Regex pattern did not match |
| CLI05 full_positive_calibration… | Identidade efetiva do produto, não suporte | Bloqueado A2: wire_task_type_present inválido/falso na observação1;22/6 não comprovado. Não preencher por prefixo/ordem/ledger nem mutar task_type/modelos. |
| CLI06 operation_call_limit…gemini_ingestion_judge | Suporte/perfil de evidência | A5 rejeitou unexpected_ledger_admitted e unexpected_present_artifact:wire_trace |
| CLI06 operation_call_limit…gemini_embedding_document | Suporte/perfil de evidência | A5 missing_required_wire_trace |
| CLI08 telemetry_allowlist_and_durable_evidence_export… | Suporte | NameError DEEPSEEK_MODEL não definido |

Os quatro defeitos de suporte podem receber correção pontual e parecer independente sem repetir esta focal. A quinta falha permanece condição material22/6; não prometer pacote verde mantendo-a. EVAL-FIN-001–009 não recebem aprovação integral nova: a matriz de seletores/requisitos continua no pacote r10, e estes cinco resultados limitam a prova.44passagens não são aceite da entrega inteira.

## Cleanup observado

Relatório admin real em `focal-r10/bundles/admin_postgres_teardown_9d1a75e63f.json`: conclusive=true,admin_absent_after_teardown=true,cleanup_errors=[],daemon_verified_before_cleanup=true; container próprio t054-r10-pg-admin-9f93262170b7 removido por ID3fac7cfb3b66. Sentinelas/lifecycle dos fluxos reais têm inventários duráveis nos bundles. Inventário Docker pós-focal não mostrou recursos T054 residuais; PG eQdrant compartilhados continuaram ativos/healthy e recursos alheios preservados por identidade no relatório. Isso não demonstra ausência global fora dos recursos/inventários examinados.

## Estado e próximos passos

- Focal não será repetida nem seletivamente refeita até verde.
- Correção pontual4defeitos Google `ctx_bce6230f19e1`,sem produto/pago/alteração22/6; revisão independente posterior obrigatória.
- Alternativa técnica separada limite28 só pode ser proposta condicionada à mesma tarifação/cota e reserva durável por envio sem perda de garantia. Não aplicada nem política vigente alterada.
- T054 é frente separada de deploy/remediação de imagens. Nenhuma prova de qualidade de release dispensada. Operacional pago/promoção/commit/push/merge/deploy Não executado nesta unidade.
- Validador final posterior à integração das correções/evidências.
