# Tarefa T-053 — Casos offline para submissão ao G3

Você executa o papel `avaliacao-observabilidade` (Google), exclusivamente na etapa 4. Antes de agir, leia no checkout coordenador `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/avaliacao-observabilidade.md`, `governanca/instrucoes/teste-primeiro.md`, a tarefa T-053, seu delta e a spec viva de avaliação. Leia também a T-048 e seu pacote congelado, com atenção ao plano da prova real isolada e manifestos. G2 consta na tarefa; G3 não foi aprovado.

## Fonte e isolamento

O checkout coordenador, somente leitura para você, fica em `/home/caique-brito/Documentos/Caique/Training System`. A worktree filha parte do Git, mas T-048/T-053, runners e transportes relevantes incluem mudanças não commitadas no checkout coordenador. Use essa árvore como referência, não o HEAD sozinho. Mantenha suas entregas na worktree filha. Se precisar testar, use um espelho seletivo descartável externo à worktree e sem copiar credenciais; nunca sobrescreva arquivos do checkout coordenador. Descreva a árvore efetivamente usada e qualquer desvio. Não imprima segredos nem carregue `.env` real; desabilite saída de rede dos casos (somente loopback indispensável ou interceptação da fronteira).

## O que fazer

1. Escreva casos executáveis pytest separados sob `evals/` para todos os cenários EVAL-FIN-001–009. Faça o teste percorrer os runners reais e SDKs efetivos, verifique a fronteira de transporte sync/async; dublês estritamente nos testes, somente em fronteiras externas. Para o lançador ainda ausente, os casos devem poder ser coletados e falhar pelo comportamento ausente, sem skip, xfail ou implementação de brinquedo. Defina apenas o contrato mínimo de invocação/observação necessário ao teste e reporte lacunas de execução ou de contrato. Valores fictícios em fixtures não são tarifas, cotas ou defaults autorizados.
2. Cubra (001) reserva durável anterior a cada envio para ingestão/reconciliação, embeddings de documento e consulta e juiz RAGAS DeepSeek, com comparação de corpos, schema, rota/ZDR e limites; (002) fronteira Decimal 4,99 + 0,01 e recusa do próximo 0,00000001, recusa antes do primeiro Gemini; (003) custos demonstráveis, vetores inválidos e ausência de teto no corpo coberta por limite efetivo documentado ou recusa sem tráfego; (004) chamadas idênticas e tentativa prevista com identidades distintas, retries inesperados, redirect e fallback bloqueados sem fases posteriores; (005) retenção integral sob timeout, 429/503, resposta inconclusiva, cancelamento e queda, inclusive na conciliação; (006) liquidação comprovada com parcelas faturáveis, idempotência e bloqueio por excesso; (007) competição entre processos, histórico e raiz invariantes à saída, persistência e integridade falhando antes de enviar, reabertura sem segunda corrida; (008) prazo desde o bootstrap, isolamento, parâmetros não aprovados, artefatos sanitizados e teardown só do sandbox próprio; (009) hashes dos artefatos congelados e regressão focal verificável dos dois runners, incluindo Sol e compatibilidade, sem E10, baseline ou promoção.
3. Entregue o mapa EVAL-FIN → seletores pytest exatos, caminhos e SHA-256 de todos os candidatos G3, modo de coleta e prova vermelha esperada, lacunas/ambiguidades e referências das fronteiras efetivas. Se executar checagens, somente coleta/prova vermelha focal estritamente offline, relatando o comando, status e razão reais. Não rode suíte ampla. O coordenador fará integração e validação de governança.

## Pode editar

Somente novos casos/fixtures sob `evals/` e relatório/manifestações de casos sob `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/`, na worktree filha. Não edite o frontmatter da tarefa.

## Não pode

Não implemente lançador, não altere aplicação, runners, transportes, casos aprovados, dataset, protocolo, modelos, dependências ou lock. Não faça inferência paga, sonda externa, E10, baseline, diff, promoção, commit, push, merge ou deploy. Não registre aprovação de gate. Não use ledgers de T-017. Não deduza limites reais nem tome decisões reservadas ao humano.

## Pronto quando

Os casos ou as lacunas concretas estão entregues, rastreados por EVAL-FIN e com seletores e hashes. Separe coleta, falha esperada pela falta do lançador, pendências e checagens não executadas. O comportamento do lançador e a prova paga permanecem sem evidência de sucesso. Pare antes de G3 e reporte ao orquestrador.
