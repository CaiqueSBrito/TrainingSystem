# Nova prova focal — catálogo LiteLLM local antes do import

Autorização do coordenador `msg_e355f6b7d298`, recebida após a prova original e antes desta execução. A evidência original **Falhou (106/54)** permanece integral em `../implementacao-r1/`; o relatório R1 foi fechado antes deste plano. Não há alteração dos quatro módulos, casos ou oráculos.

Será executado exatamente uma vez: `LITELLM_LOCAL_MODEL_COST_MAP=True uv run --no-sync pytest -q governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/test_t048_juiz_ragas.py --tb=short`.

A variável existe somente no ambiente desse comando, antes do primeiro import. O SDK usa seu próprio catálogo empacotado; a fixture continua bloqueando sockets, DNS e HTTP síncrono, e o único dublê externo permanece o HTTP assíncrono congelado no teste. Sem leitura/edição do `.env`, alteração de dependência, chamada externa/paga ou repetição adicional. Capturar stdout/stderr e exit code próprios, versões e hashes antes/depois. Qualquer nova falha será classificada separadamente e preservada.
