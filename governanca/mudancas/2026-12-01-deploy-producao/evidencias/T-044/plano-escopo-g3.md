# T-044 — plano e coordenação de escopo para G3

Estado: **Não executado** (planejamento; nenhuma implementação ou execução de testes). Instrução vigente: `msg_bcaa0b767eb9`, substituindo a autorização anterior de seguir diretamente à implementação. Casos propostos em `casos-g3.md`; ADR-0020 §6 revisada tecnicamente por Google, sem G3/G4 de implementação.

## Divisão proposta, sujeita ao enquadramento pelo coordenador

| Frente / papel | Arquivos previstos | Entrega e limite |
| --- | --- | --- |
| Backend / rag-backend, T-044 | Migração **nova** em `packages/lineage/src/training_lineage/migrations/versions/`, `packages/lineage/src/training_lineage/tables.py` e módulo novo de exclusão; `apps/api/src/training_api/` com módulo novo de rotas/orquestração e montagem mínima em `app.py`; remoção de pontos em `packages/ingestion/src/training_ingestion/indexing.py` ou módulo próprio | Funções/recibo/gatilhos conforme ADR sem editar migrações históricas; CSRF, reautenticação, transação exclusiva, cancelamento, duas varreduras e falhas explícitas. Sem dependência nova. Confirmar revisão da cabeça Alembic e alinhar metadata. |
| Infraestrutura / avaliacao-observabilidade, **fora do escopo atual T-044** | `infra/postgres/grants.sql`, `infra/migrate/migrar.py`; testes **novos** em `infra/tests/` | EXECUTE por assinatura exata, recibo sem privilégio, inspeção de dono/prosecdef/proconfig/ACL e recusa de qualquer outra SECURITY DEFINER. Hoje migrar.py exige SELECT em toda tabela e compara nomes de funções: precisa decisão explícita para recibo sem SELECT e verificação por identidade/assinatura, sem afrouxar tabela desconhecida. |
| Restauração / avaliacao-observabilidade, **fora do escopo atual T-044** | `infra/backup/restaurar.sh`, `infra/backup/restaurar-host.sh`, eventual utilitário novo em `infra/backup/`; `docs/operacao/deploy.md` em coordenação com arquiteto | Preservar recibos recentes antes de restaurar, comparar HMACs e reaplicar exclusões PG/Qdrant antes do tráfego; ausência da fonte recente bloqueia reabertura. Coordenador autoriza escopo e dono de docs; não editar nesta etapa. |
| Logger / rag-backend, integração T-043 pendente de coordenação | `apps/api/src/training_api/security.py`, testes **novos**, consumidores de `request.state` | Embora apps/api pertença ao papel, security.py está em alteração por outra frente e extensão do esquema é fora da entrega atual de T-044: combinar dono único com T-043. Middleware atual reconhece DELETE `/documents/{pedido_id}` e `/users/me`, mas não serializa receipt_id; acordar campo validado e emitir sucesso só após conclusão real. Não duplicar evento em rota e middleware, nem expor ID do alvo. |
| Worker / rag-backend, **apps/worker fora do escopo atual da tarefa** | `apps/worker/src/` e testes novos somente se necessário | Inspecionar caminho de job sem pedido e fencing. Caso precise mudança, pedir extensão antes de editar. Não inferir segurança de corrida apenas da exclusão no banco. |
| Frontend / frontend, fora de T-044 | `apps/web/` | Titular envia senha atual no corpo e CSRF; informa processamento/retentativa e retenção de backup. Nenhuma edição por este worker. |

## Coordenação de arquivos e ordem

1. Coordenador confirma divisão de papéis, registra G3 e extensão de escopo onde necessária; não alterar frontmatter por este worker. Os caminhos de teste abaixo são propostas, não arquivos já existentes ou evidência.
2. Backend prepara arquivos novos `packages/lineage/tests/test_erasure_t044.py`, `apps/api/tests/test_api_erasure_t044.py` e `packages/ingestion/tests/test_erasure_qdrant_t044.py`; infraestrutura prepara arquivo novo `infra/tests/test_dep_erasure_t044.py` e casos de restore. Reutilizar suporte existente sem modificar casos congelados; helper novo se necessário. Registrar hash dos testes e obter G3 antes de código de produto; não executar ainda.
3. Reservar a revisão Alembic aditiva com os demais workers; um único dono edita migração, metadata e repository de exclusão. Fornecer ao dono de infra assinaturas, tabela sem privilégio, search_path e revisão antes de atualizar grants/verificador.
4. Reservar `app.py`, `auth.py` e `security.py` com T-043: preferir módulo novo e alteração de montagem em janela sequencial; reler diff atual antes de editar, preservar contribuições paralelas. T-044 deve reutilizar orçamento/checagem reais de senha e não alterar lista/política de T-043. Congelar esquema do evento/receipt_id e testes antes da integração.
5. Resolver concorrência com upload/worker/chat e recuperação após commit antes de declarar implementação completa. CQ-08 expõe um ponto a fechar: após commit, usuário/pedido podem não existir para repetir uma requisição autenticada; não criar sucesso fictício nem ampliar a ADR silenciosamente. Se não houver mecanismo permitido suficiente, solicitar decisão registrada ao coordenador.
6. Integrar infra e backend antes da única prova focal. Sem grants/verificador adaptados, migração não comprova produção. Nenhuma exclusão compartilhada; preparar recursos descartáveis e executar uma única seleção focal aprovada, capturada em `evidencias/T-044/pytest.txt` e avaliada por requisito em `relatorio.md`. Não criar pytest.txt nesta etapa porque nenhum pytest foi executado.
7. Revisão independente Anthropic e revisão de segurança pelo coordenador depois da prova; nenhum helper iniciado por este worker. Sem commit/push/deploy.

## Pendências para o próximo gate

- G3 humano dos cenários e posterior congelamento dos arquivos pytest novos, antes da implementação; hashes dos documentos desta entrega em `planejamento.sha256`.
- Enquadrar as frentes infra/grants/migrate, restauração/docs, logger T-043 e eventual apps/worker com responsável e autorização explícitos.
- Fixar mecanismo de recuperação de falha após commit (CQ-08) e coordenação efetiva contra gravações concorrentes tardias (CQ-03/CQ-05), sem acrescentar dependência ou contrariar a ADR.

Validador da sessão inicial: **Passou** antes deste planejamento; não foi reexecutado nesta etapa. Testes/build/lint, prova PostgreSQL/Qdrant e restauração: **Não executado**. O ambiente não foi exercitado; não há alegação de persistência ou segurança operacional comprovada.
