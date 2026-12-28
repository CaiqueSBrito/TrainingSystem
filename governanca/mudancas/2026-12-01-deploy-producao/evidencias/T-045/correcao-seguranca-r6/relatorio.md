# T-045 — correção defensiva de E10 e chunk_ref

Executor OpenAI, dispatch `ctx_b36672c90db9`, 2026-12-04.

Autorização: ordem humana “Faça então”, registrada em T-045 e delimitada pelo despacho aos dois defeitos do comportamento existente identificados em `../revisao-seguranca-r4.md`. AGENTS.md, pipeline, progresso, histórico recente e parecer lidos antes da edição. **Este relatório não registra G3, novo requisito aprovado ou aceite final.** R6 foi usado intacto como evidência técnica da correção autorizada.

## Resultado técnico

**Passou** a focal offline: **181 passed, 1 warning, 109,20 s**, exit 0, em `pytest-focal.txt`. Inclui os 34 cenários parametrizados R6 nos dois tipos de item e regressões existentes compatíveis de geração, E9, integração, logging, spans, limites e reparo. Não houve nova tentativa para obter sucesso: foi executada uma única focal depois da correção.

**Passou** o validador de retomada e de fechamento: 10 mudanças, 47 tarefas, 65 requisitos. Saída final em `validador.txt`. **Passou** a conferência de hashes R6 e de todos os testes existentes presentes em `../preservados-seguranca-r6.sha256`; nenhum caso foi editado, afrouxado, marcado skip/xfail ou substituído. `conferencia-escopo.txt` registra a preservação; os manifestos anteriores permanecem intactos.

O único aviso da focal é a depreciação já emitida por langchain-community ao importar o contrato RAGAS de captura em um teste existente. Não representa instalação, execução RAGAS ou chamada a modelo remoto.

## Correção em chat.py

1. **E10 recebe o recorte original por grupo de origem.** O contexto para o juiz deixa de combinar o texto por chunk_id. O construtor local `judge_context` mantém referências para visões exatas do chunk original: chunk_id, texto, página e seção. Recortes distintos do mesmo chunk têm refs distintas apenas no contexto interno do julgamento; visões idênticas podem compartilhar uma ref. Cada item é remapeado somente à visão do seu grupo original, inclusive depois do reparo, antes de chamar o `GenerationService.judge` existente.
2. **Uma chamada E10 por rodada continua suficiente.** O serviço real segue montando um único lote e extrai cada trecho pela ref correta. Não houve mudança de assinatura, schema ou contrato público, nem edição de agents.py. Os itens aceitos e a resposta final preservam suas refs globais originais; as refs de visão ficam somente na cópia para julgamento.
3. **Referências não textuais não são usadas como chave.** O auxiliar `remap_citations` só remapeia chunk_ref quando o valor é texto. Array, objeto, null, número, booleano ou campo ausente permanecem dados brutos para rejeição individual de schema em E9. A guarda é compartilhada pelo lote inicial, pela preparação dos itens enviados ao reparo e pelo retorno do reparo. Referência textual desconhecida mantém a política anterior de falha fechada.
4. **Bruto e privacidade preservados.** Os remapeamentos produzem cópias; o registro da tentativa continua recebendo a saída original antes do remapeamento. Não foi adicionado conteúdo, ref bruta, contexto ou item a logging ou atributos de trace. A linhagem persistente continua guardando os brutos conforme o contrato de auditoria, sem confundi-los com logs/traces.

A união dos grupos para **E8 de reparo** permanece como antes, com contexto limitado aos grupos selecionados, uma entrada por chunk e validação canônica pela alocação original no retorno. As visões separadas são exclusivas de **E10**, corrigindo a evidência do juiz sem ampliar o recorte do reparo, a seleção de itens ou o número de chamadas.

## Cobertura da focal

- R6 E10: payload JSON do `GenerationService.judge` real, mesmo chunk com dois recortes canônicos distintos, Flashcard e Question, sem reparo e com reprovação de um item de cada uma das duas seções; contexto por item exato, uma chamada por rodada e IDs/históricos estáveis.
- R6 referências: valores JSON não textuais em lote inicial e reparo, correção válida ou falha persistente, erro de schema isolado, demais itens preservados, bruto auditado, um reparo e nenhuma terceira geração; reparo malformado não chega ao segundo juiz.
- Existentes: gerações e juízes ADK/LiteLLM com transporte dublado, E9/E11 reais, erros sanitizados, logs, spans sem conteúdo, persistência/ownership, contexto filtrado, envelope inválido consumindo reparo global, integração CLI e auditoria de chamadas.
- R4 compatíveis: consulta de 20 itens em quatro lotes nos dois tipos, reparo de até seis com omissões explícitas e reparo de envelope no mesmo orçamento global.

Comando exato, sem instalação/sincronização de dependências:

```sh
uv run --no-sync pytest -q --tb=short \
  packages/generation/tests/test_e10_isolation_t045_r6.py \
  packages/generation/tests/test_ref_isolation_t045_r6.py \
  packages/generation/tests/test_chat_integration.py \
  packages/generation/tests/test_geracao_agentes.py \
  packages/generation/tests/test_geracao_validacao.py \
  packages/generation/tests/test_geracao_logging.py \
  packages/generation/tests/test_chat_limits_t045_r4.py::test_r4_consulta_twenty_items_four_batches_one_judge_and_audit \
  packages/generation/tests/test_chat_limits_t045_r4.py::test_r4_one_repair_first_six_failed_and_explicit_excess_omissions \
  packages/generation/tests/test_chat_limits_t045_r4.py::test_r4_envelope_repair_consumes_same_global_allowance
```

As integrações usaram Postgres/Qdrant descartáveis reais e dublês de modelos apenas nos testes; não foi executado teste real de modelo, chamada paga ou acesso remoto ao provedor. Os recursos descartáveis foram encerrados pelas fixtures. Os serviços compartilhados não foram excluídos.

## Escopo e limites da evidência

Somente `packages/generation/src/training_generation/chat.py` foi alterado no produto desta execução. `agents.py`, `settings.py` e `packages/llm/.../retry.py` foram comparados com o snapshot inicial e permanecem byte a byte iguais. Não houve alteração de contratos, admissão, intervalo, timeout, tentativas, modelos, prompts versionados, dependências, arquivos web ou de outros papéis, tarefa/frontmatter ou índices de governança.

`antes.json` e `antes/` preservam o estado recebido; `depois.json` e `mudancas.diff` registram o delta exclusivo desta execução, separado das alterações anteriores do workspace. `manifesto.sha256` permite verificar os artefatos novos. Nenhum resultado anterior foi reescrito.

| Item fora desta prova | Status | Motivo |
| --- | --- | --- |
| Suíte integral do repositório | Não executado | Focal delimitada aos defeitos e regressões existentes compatíveis |
| Preflight R5 de admissão/prazo e metadata combinada geral | Não executado | Novos cenários/política fora da autorização corretiva; nenhum código de admissão ou timeout alterado |
| Fixture R4 de citação cruzada anteriormente incompatível | Não executado | Caso preservado, sem autorização específica para mudar sua preparação; falha histórica não reinterpretada |
| Avaliação remota e diff RAGAS | Bloqueado | Condições anteriores de crédito/provedor preservadas; chamadas pagas proibidas neste despacho |
| Revisão independente da correção | Não executado | Encaminhar o diff e esta focal a outro provedor; autoria desta execução é OpenAI |
| G3/aceite final de novos requisitos | Não executado | A execução foi corretiva e técnica, sem registrar gates ou aprovação humana inexistentes |

Sem commit, push, merge ou deploy. Próximo passo: revisão independente da correção, mantendo as demais pendências da T-045 separadas desta evidência focal.
