# Tarefa T-054 — Preparar casos CLI-01–08 (pré-G3)

Você executa avaliacao-observabilidade, Google, via Orca/Antigravity. Leia AGENTS.md, governanca/pipeline.md, governanca/papeis/avaliacao-observabilidade.md, tarefas/T-054.md, delta.md e evidencias/T-053/proposta-habilitacao-cli-pos-g4.md da mudança 2026-12-11-teto-calibracao-deepseek. G1/G2 literal registrado; G3 pendente. Não implementar lançador.

## O que fazer

Preparar testes executáveis novos `evals/tests/test_t054_cli_calibracao.py` e, se necessário, novo suporte exclusivamente de teste. Cobrir integralmente CLI-01–08 da proposta: subprocesso entrada pública real; reconcile-only sem runner/rede; guarda pré-bootstrap e ambiente; tabela/limites inválidos; fluxo real sandbox descartável com reserva durável pré-I/O um-a-um e liquidação; exaustão/tentativas/prazo; corrida única/concorrência; restrições/cleanup/sanitização. Dublês só em arquivos de teste e na fronteira externa, nunca substituir runner ou guarda na prova positiva. Não copiar simplesmente chamadas diretas da função como prova da CLI.

Embeddings: registrar task_type efetivo no payload de transporte (documento/consulta), não inferir por ordem ou rótulo da guarda. Conferir hipótese 22 documento/6 consulta, 3 juízos e 48 DeepSeek contra triagem real e traçado, sem mudar números até passar. Divergência precisa ser reportada, bloqueando pacote numérico, não mascarada. Não mudar corpus, limiar, casos congelados nem transporte de aplicação.

Antes de agir conferir snapshot.sha256 copiado pelo coordenador; arquivos ausentes são erro de preparação, relatar com caminho exato, sem fabricar substitutos. Nenhum .env/segredo é fornecido. Operar sem credenciais reais. Negar rede externa fisicamente nos testes/subprocessos, admitir apenas serviços locais descartáveis quando necessário. Não carregar .env. Não instalar dependências.

Pode criar exclusivamente casos/suporte novos e evidências próprias de T-054: `casos-g3.md` com seletores e matriz requisito→caso, manifesto SHA-256, `relatorio-preparacao.md`. Não editar tarefa/governança canônica; coordenador integra.

## Verificação autorizada

Não executar build/lint/formatador/suítes. Pode executar uma coleta focal dos novos casos (`uv run --no-sync pytest --collect-only -q evals/tests/test_t054_cli_calibracao.py`) apenas depois de garantir imports sem efeitos de rede/segredos; documentar saída literal. Não executar casos conhecidos vermelhos para reconfirmar recusa CLI atual. Não executar fluxo positivo pré-correção nem corrigir produto. Se coleta não for segura, Bloqueado com motivo e pré-condição concreta. Estados exatos: Passou/Falhou/Não executado/Bloqueado/Não se aplica com motivo. Validador será executado pelo coordenador após integração.

## Pronto quando

CLI-01–08 concretos e coletáveis, segurança pré-correção documentada, hashes e pacote G3 disponíveis, sem produto/casos aprovados alterados, sem rede paga e sem commit. Não aprovar G3/G4, pacote operacional, limites 79 envios/84 min ou corrida paga. Reportar arquivos, hashes, resultado exato da coleta, limites e gate humano pendente. Não ficar parado aguardando arquivos: todos os caminhos acima devem existir no snapshot; informar falta imediatamente.
