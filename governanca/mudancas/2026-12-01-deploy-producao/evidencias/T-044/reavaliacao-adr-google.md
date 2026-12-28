# T-044 — reavaliação Google da emenda à ADR-0020

Revisor Google (`ctx_19bfb5840095`), autor efetivo OpenAI (`ctx_8d07da0dcd2f`). Veredito técnico: **Passou**. Escopo: análise estática da ADR-0020 §6 e das migrações 0001–0008, sem edição, testes ou commit.

- **Gatilhos diferíveis:** passar as três constraints para imediato antes da cascata, com o sinal vazio, valida eventos pendentes sem exceção. Os gatilhos da cascata executam ainda no contexto da função e não ficam pendentes no commit (`docs/adr/0020-papeis-banco.md:122,130–138,146,150,153`).
- **Restrição da exceção:** só DELETE de `document_request_content`, com sinal ativo e identidade de dono da tabela; a checagem anterior do pedido mantém o vínculo ao titular. A exceção não se aplica a INSERT/UPDATE (`:123–128`).
- **Prova e restauração:** a ADR exige commit pelo papel de execução e prova de rollback; os recibos posteriores ao backup vêm de uma exportação mais recente preservada antes da restauração (`:167–174,187`).

Implementação e prova operacional da T-044: **Não executado** nesta revisão. O parecer não é aceite G4.
