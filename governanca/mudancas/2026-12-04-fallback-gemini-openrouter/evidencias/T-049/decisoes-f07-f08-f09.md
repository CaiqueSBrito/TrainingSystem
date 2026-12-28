# T-049 — decisões aprovadas para F07, F08 e F09

Em 2026-12-05, em resposta às três expectativas destacadas, o humano declarou: “Os 3 estão aprovados”. Referência: pacote revisado R3, `casos-propostos/casos.sha256` (SHA-256 `5406f1a17d028c4bfd729fc9fd693b901cc09845a5e8f4a0200655ad87cdb040`).

- **F09:** manter o teste de perda da credencial após inicialização. Verificar a credencial antes da troca; sem chave, não enviar ao OpenRouter nem recuperá-la por cache ou ambiente. O caso não comprova rotação operacional de segredos.
- **F07:** `SAFETY` não dispara fallback nem retry. Para a resposta com conteúdo válido do cenário, preservar a semântica por adaptador: a primária Google e o E2 direto aceitam o contrato; o ADK secundário retorna `blocked`.
- **F08:** `LLM_TIMEOUT_SECONDS` limita cada tentativa, também limitada pelo saldo do prazo do turno. A troca não reinicia o prazo.

Este registro cobre as três decisões destacadas, não os demais casos dos pacotes T-049 e T-048. Testes: Não executado.
