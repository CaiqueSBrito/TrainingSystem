# Casos focais do runner externo — definidos antes da integração

1. Caso original only_suspects do snapshot: três payloads idênticos, três escopos lógicos, três envios simulados; sem alterar seu corpo nem configuração do juiz.
2. Quarta chamada lógica recusada antes de medição/envio.
3. Dois envios HTTP dentro da mesma chamada lógica: segundo recusado antes de medição, mesmo se o primeiro falhou ou é reconstruído com corpo diferente.
4. Tentativa explícita maior que um no CallBudget do snapshot recusada.
5. Chamada sem escopo lógico em modo only_suspects recusada.
6. Corpo idêntico no modo corpus continua recusado na segunda chamada lógica.
7. Escopos/chamadas concorrentes e processos com mesmo lock recusados.
8. Reconciliação dos ledgers históricos soma US$0,00000050 sem duplicar carry; reserva aberta preservada; ledger truncado e mudança após medição bloqueiam.
9. Preflight aceita somente limites/modelo/versão esperados e countTokens v1alpha positivo dentro da janela; não chama inferência; falhas não admitem envios.
10. Observador aprovado carregado pelo runner: captura falha sanitizada no nó exato e preserva pytest exit 1; inicialização inválida impede execução antes de qualquer envio.
11. Default do runner somente prepara plano local; execução não habilitada neste despacho.
12. Focal verifica 301 hashes do snapshot e origens reais Gemini/LiteLLM/HTTPX, ambiente sintético e rede bloqueada; nenhuma credencial real ou POST real.

Dublês, inclusive o serviço autouse de infraestrutura do nó original, ficam restritos aos arquivos de teste da focal; nenhuma avaliação sintética é apresentada como prova real de T-017.
