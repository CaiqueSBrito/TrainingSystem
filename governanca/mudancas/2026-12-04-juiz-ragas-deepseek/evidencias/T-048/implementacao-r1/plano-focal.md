# Plano focal explícito — implementação T-048 R1

2026-12-05. Escopo: os bytes G3 em `../casos-propostos/test_t048_juiz_ragas.py`, executados no local aprovado, sem copiar/mover/alterar o arquivo. O caminho não entra na coleta padrão. Será feita exatamente uma execução de pytest após a implementação, sem repetir para obter sucesso.

Comando: `uv run --no-sync pytest -q governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/test_t048_juiz_ragas.py --tb=short`.

A fixture congelada bloqueia sockets reais e HTTP síncrono e substitui somente HTTP assíncrono por respostas de teste, passando pela cadeia RAGAS/Instructor/LiteLLM. Os arquivos temporários privados usam chaves inertes dos próprios casos; não será lido/editado o `.env` real. Não haverá chamadas pagas, dependências novas, sincronização, calibração remota, promoção, commit ou deploy.

Antes e depois: conferir `SHA256SUMS` e `preservados.sha256` da pasta G3. Registrar stdout/stderr, código de saída, versões instaladas e hashes dos quatro módulos do snapshot. Executar o validador de governança. Qualquer falha original será mantida; uma nova prova exigirá outro plano focal explícito. Os roteiros manuais/remotos C14–C21 e a parte operacional de C22 não serão apresentados como executados por estes testes.
