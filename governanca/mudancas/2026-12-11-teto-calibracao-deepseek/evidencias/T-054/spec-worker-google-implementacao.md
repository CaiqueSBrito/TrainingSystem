# T-054 — Implementar mínimo pós-G3 e prova offline única

Papel avaliacao-observabilidade / Google, worker Orca antigravity. Leia AGENTS.md, governanca/pipeline.md, governanca/papeis/avaliacao-observabilidade.md, governanca/mudancas/2026-12-11-teto-calibracao-deepseek/tarefas/T-054.md, delta.md e evidencias/T-053/proposta-habilitacao-cli-pos-g4.md. G1/G2/G3 humanos registrados. G3 literal «aprovo os casos G3 da T-054, pode continuar». Não aprovar G4 nem pacote operacional.

## Entrada disponível antes do despacho

Snapshot seletivo já copiado, 250/250 hashes conferidos pelo coordenador. Conferir evidencias/T-054/snapshot-pos-g3.sha256. Sem .env, credenciais ou venv copiados. Fontes não commitadas do coordenador presentes, incluindo lançador, runners, contratos, dependências internas e casos G3. Se faltar arquivo, informar caminho imediatamente via Orca, não esperar parado nem fabricar substituto.

## Única alteração de produto permitida

Em evals/lancador_teto_calibracao_deepseek.py, aplicar exatamente o diff da proposta: remover bloco temporário if not args.reconcile_only que devolve paid_run_not_authorized_under_t053; na chamada final de main usar reconcile_only=args.reconcile_only. Não mudar outra lógica. Preservar isolador em subprocesso, limpeza de ambiente, guardas financeiras, ledger, conta, exclusividade, anti-reset, limite US$ 5, reservas, tabela vinculante, retenção e teardown. Nenhum runner, SDK, modelo, prompt, dataset, dependência/lock ou caso aprovado pode mudar. Não contornar task_type ausente ou falhas do teste no produto.

## Prova autorizada, uma única focal pós-patch

Não executar coleta extra, build/lint/formatador nem suítes amplas. Depois de aplicar o patch, executar exatamente uma vez os 45 casos CLI-01–08: pytest -q evals/tests/test_t054_cli_calibracao.py, com saída completa e JUnit em evidencias/T-054/pytest-cli-pos-g3.txt e pytest-cli-pos-g3.xml, exit code em pytest-cli-pos-g3.exit. Não usar -x: coletar todas as falhas, sem repetir para obter sucesso. Casos/suporte G3 são imutáveis (hashes registrados na tarefa), inclusive casos-g3.md. Não alterar ambiente/patches para contornar assertivas.

Reutilizar APENAS ambiente Python já instalado do coordenador sem instalar nada: UV_PROJECT_ENVIRONMENT=/home/caique-brito/Documentos/Caique/Training System/.venv; PYTHONPATH deve priorizar esta worktree e src dos pacotes desta worktree (evitar editable do coordenador). Invocar uv run --no-sync ou diretamente .venv/bin/python. Casos já implementam rede sintética externa, negação física de rede real e Postgres/Qdrant descartáveis. Inspecionar pré-condições e fixtures antes da execução. Postgres/Docker locais existentes podem ser usados pelos testes para recursos privados; não carregar/copiar .env real, não criar infraestrutura compartilhada, não puxar imagem, não chamar API paga. Nenhuma inferência real.

Se ambiente faltar, reportar Bloqueado com motivo concreto. Não modificar os casos, testes antigos ou produto fora do diff mínimo para resolver lacuna. Toda falha observada permanece Falhou; task_type=None não é prova efetiva 22/6. Não inferir pelo prefixo/ordem. Capturar provas e diagnóstico de falhas sem rerodar testes.

## Entrega

Pode editar somente lançador (diff mínimo acima) e criar evidencias/T-054/relatorio-implementacao.md e provas pós-G3 novas. Não editar tarefa/governança canônica, snapshot, casos-g3.md ou evidências históricas; coordenador integra. No relatório: diff, hashes finais de lançador e casos, comando/ambiente, contagem/exit literais, matriz EVAL-FIN-001–009→status exato→provas, falhas/lacunas, cleanup observado e gates ainda pendentes. Sem dependência nova, commit/push/merge/deploy, pacote operacional aprovado, baseline/diff/promoção ou G4. Validador final fica com o coordenador após integrar revisão independente OpenAI. Ao terminar comunicar worker_done via Orca com caminhos dos arquivos e resultado real.
