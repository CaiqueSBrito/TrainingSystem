# T-053 — Revisar a proteção financeira offline, sem implementar

Provedor revisor: OpenAI/Codex, distinto do Google/Antigravity que construiu. Leia `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/avaliacao-observabilidade.md`, a [tarefa T-053](../../tarefas/T-053.md), seu [delta](../../delta.md), o [despacho de construção](spec-worker-google-implementacao.md), os [casos congelados](casos-g3.md) e o plano congelado T-048 referenciado pela tarefa. Revise apenas a implementação nova sob `evals/` no snapshot da T-053 e as provas de implementação/integração registradas na tarefa; os demais deltas do checkout fazem parte do snapshot de referência, não desta entrega.

## O que fazer

- Compare EVAL-FIN-001–009 com a implementação e os resultados focais. Separe requisitos provados, lacunas de cobertura e defeitos confirmados, sem confundir dublês no fio, integridade de histórico congelado ou um parecer com prova de cobrança/qualidade real. Priorize achados que possam liberar um envio fora do teto, trocar identidade/rota/perfil, aceitar documento de aprovação autodeclarado, reaproveitar uma autorização ou produzir evidência enganosa.
- Verifique especificamente: guarda anterior a bootstrap e transportes alternativos; limite sobre tentativa física (inclusive redirects/SDK retries e concorrência); preservação do payload e da política DeepSeek; identidade/configuração, teto de tokens/unidades e cálculo Decimal conservador; conciliação e durabilidade na perda do processo; reserva retida/assentamento conclusivo, idempotência e discrepância; prazo, isolamento e teardown; integridade T-053/T-048 e ausência de execução não autorizada. A evidência de cobertura do trajeto real deve distinguir bootstrap, ingestão/reconciliação, embeddings de documento e consulta e RAGAS DeepSeek.
- Nada de reescrever a implementação, casos ou tarefa. Confira os manifestos a partir da raiz; se um teste focal adicional for indispensável, use só o intérprete resolvido, sem instalação, `.env` real ou rede de provedores, com a classe de dublês dos casos congelados. Não execute suíte ampla. Se notar erro no caso congelado, cite linha, impacto e opções sem alterá-lo. Nenhuma aprovação humana é inferida.

## Entrega

Um veredito explícito (`aprovado`, `aprovado com ressalvas` ou `reprovado`), achados ordenados por severidade com `arquivo:linha`, requisito, consequência e condição de correção, matriz por requisito com os status exatos da governança e referência à evidência; evidências de sua revisão realmente executadas e lacunas. Pode criar somente `evidencias/T-053/revisao-openai.md` desta mudança na worktree filha ou devolver o parecer no Orca. O coordenador registra a revisão e o estado da tarefa; não atribua G4.

Não pode executar inferência, sondas, rede paga, E10, baseline, diff RAGAS real, promoção, commit, push, merge, deploy ou operações destrutivas. Por si só, esta revisão não autoriza nenhuma corrida real.
