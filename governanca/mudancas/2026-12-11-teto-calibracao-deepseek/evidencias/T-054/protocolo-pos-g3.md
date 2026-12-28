# T-054 — protocolo de construção pós-G3

2026-12-12. G3 literal humano registrado na tarefa: «aprovo os casos G3 da T-054, pode continuar». G1/G2 existentes; T-053 concluída preservada. Pacote operacional, G4, rede paga, baseline/diff e promoção não autorizados nesta unidade.

## Antes do despacho

- Worktree Orca criada sem agente/setup: `/home/caique-brito/orca/workspaces/Training System/T-054-implementar`, identidade `wt2:local:2ef3d660-0f95-413f-94a7-5418cdb8c28e`.
- Snapshot não commitado copiado seletivamente por lista de arquivos: manifesto anterior de fontes públicas, casos G3 novos e documentos públicos da mudança; sem cópia global, `.env`, credenciais, cache ou venv. `snapshot-pos-g3.sha256`: 250/250 hashes verificados, saída completa em `snapshot-pos-g3-verificacao.txt`.
- Os três hashes G3 foram conferidos contra a tarefa antes da cópia (suporte, casos executáveis e `casos-g3.md`). Apenas exemplos `.env*.example` públicos preexistentes do checkout; busca de arquivos `.env`/não-exemplos e `*.pem`/`*.key` não encontrou credenciais. Não se alega scanner de segredos sobre todo conteúdo.
- Primeiro comando de cópia com `python` não executou: executável ausente. Repetido somente esse passo com `python3`; cópia e 250 hashes concluídos. A assertiva de inspeção de nomes classificou inicialmente `.env.production.example` público como credencial; inspeção corrigida para separar exemplos públicos, sem repetir cópia nem testes.
- Despacho posterior à preparação: Google/Orca `ctx_93c34428bb75`, task `task_bd0d02465e78`, run `run_348c26508c8d`, recibo `ready`. Spec `spec-worker-google-implementacao.md`.

## Contrato de execução

Alteração única de produto é o diff mínimo da proposta: remover recusa temporária e usar `reconcile_only=args.reconcile_only` na chamada final de `main`. Isolador/guardas intocados. Casos G3 e evidências históricas imutáveis.

Autorizada uma única focal pós-patch dos 45 casos CLI-01–08, sem `-x`, sem repetir falhas, com captura integral/JUnit/exit. Rede externa sintética e bloqueio físico nos testes; sandbox Postgres/Qdrant privado; sem carregar `.env` real, instalar dependências ou puxar imagens. Ambiente Python existente pode ser reutilizado sem copiar segredos. Falha de ambiente é Bloqueado; falha observada é Falhou. Nenhum contorno de task_type ausente ou assertiva em produto/testes.

Revisão independente OpenAI será somente leitura sobre código e provas, sem nova execução focal. Validador final é posterior à integração. Resultado deste protocolo não antecipa resultado dos testes nem revisão/G4.
