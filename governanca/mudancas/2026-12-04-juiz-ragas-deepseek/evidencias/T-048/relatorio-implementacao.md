# T-048 — implementação para revisão independente

2026-12-05 · despacho `ctx_1ca1c33c131a` · autor OpenAI · revisão Anthropic pendente.

**Implementação e prova focal offline: Passou. Calibração/prova remota: Bloqueado**, por instrução desta rodada. Não há promoção, aceite G4 ou declaração de qualidade/economia a partir de respostas HTTP sintéticas de teste.

## Entrega

| Arquivo | Mudança |
| --- | --- |
| `evals/runner_ressalvas.py` | Configuração exclusiva do ID DeepSeek, validação de entrada env/CLI, fingerprint aditivo, manifestos compatíveis com Sol, orçamento único por corrida, vínculo de calibração, comparação estrita, falha sem métricas incompletas e saída real sem sobrescrita |
| `evals/runner_geracao.py` | Mesmo transporte candidato para as duas etapas de Faithfulness, igualdade de tetos, metadados e identidade coerentes no comparador; caminho E10 preservado |
| `evals/deepseek_judge.py` | RAGAS/Instructor/LiteLLM reais com rota fixa/ZDR, JSON Schema estrito recursivo e validação estrita local da resposta, limites, admissão antes do transporte, retries zero e observações sanitizadas |
| `evals/judge_transport.py` | Extração dos contratos existentes de erros/orçamento/redação para compartilhar sem import circular; admissão protegida por lock |
| `evals/README.md` | Parâmetros obrigatórios, alcance do pré-flight, transporte, comparação, restrições de baseline e preparação offline |

Não foram modificados casos congelados, datasets, limiares, prompts, artefatos Sol, dependências, credenciais, ADRs ou código em `packages/generation`/`packages/llm`. O checkout já continha mudanças de outros workers; elas foram preservadas. Este worker não alterou a tarefa nem o progresso da governança.

O candidato exige `sail-research/fp4/us`, `only` com slug completo, `require_parameters=true`, `allow_fallbacks=false`, `zdr=true` e `data_collection=deny` no POST. O schema fecha raiz, objetos aninhados, definições referenciadas e listas, sem alterar as classes/prompts compartilhadas. Instructor/LiteLLM recebem retries zero; orçamento esgotado não vira erro genérico nem score. Identidade retornada divergente bloqueia; o slug solicitado não é apresentado como slug observado. Tokens/timeout/rota/política participam do fingerprint, a chave não.

A nova configuração usa `EVAL_JUDGE_ENDPOINT_SLUG`, `EVAL_JUDGE_MAX_TOKENS`, `EVAL_JUDGE_MAX_CALLS` e `EVAL_JUDGE_TIMEOUT_SECONDS`, sem defaults silenciosos no candidato. Outros juízes ignoram esses campos novos. Calibração, recuperação e Faithfulness usam o mesmo teto configurado por corrida; chamadas observadas são consumo, não um segundo teto. Calibração incompatível/incompleta impede avaliação DeepSeek; não se reutiliza a calibração Sol. Não há alteração dos seis controles positivos e seis negativos pareados, de seus limiares ou da regra de proveniência.

## Duas evidências distintas, sem sobrescrita

1. **Prova original — Falhou:** executada uma vez conforme `implementacao-r1/plano-focal.md`; **106 passed, 54 failed**, exit 1. Os 54 casos interromperam no import do LiteLLM, que tentou baixar seu catálogo de custos por HTTP síncrono; a fixture offline bloqueou antes do envio. O relatório fechado e o log original estão em `implementacao-r1/relatorio-r1.md` e `implementacao-r1/pytest-focal.txt`. Esse resultado permanece Falhou.
2. **Nova prova focal com ambiente corrigido — Passou:** autorização específica do coordenador `msg_e355f6b7d298`, após aviso `msg_d338f814cde4`. Plano anterior à execução em `prova-import-offline/plano-focal.md`; mesmo alvo, mesmos bytes e mesmo snapshot de código. Comando executado uma vez:

```sh
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --no-sync pytest -q governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/test_t048_juiz_ragas.py --tb=short
```

Resultado: **160 passed, 1 warning**, exit 0, 4,56 s. Log `prova-import-offline/pytest-focal.txt`, código `pytest-exit-code.txt`. A única advertência é a depreciação de `langchain-community` importado pelo RAGAS. A variável usou exclusivamente o catálogo empacotado no SDK antes do primeiro import, sem alterar `.env`, código, dependência ou casos. A fixture continuou proibindo DNS/sockets/HTTP síncrono e substituindo apenas o envio HTTP assíncrono por respostas sintéticas dentro do teste. Nenhuma chamada externa/paga foi feita nas provas.

Os 160 resultados são parametrizações das 20 funções pytest congeladas; não representam execução de todos os roteiros manuais/remotos C01–C22.

## Evidência por requisito e limites

| Requisito / alcance | Status | Evidência |
| --- | --- | --- |
| EVAL-JUI-001: parsing real env/CLI, requisição vinculada à rota/política, schema completo de precisão/Recall/duas etapas Faithfulness, falhas sanitizadas, ausência de retry e budget | Passou | `prova-import-offline/pytest-focal.txt`, C01–C08/C12 e casos C06 parametrizados; controles positivos antes das falhas |
| EVAL-JUI-001: elegibilidade/disponibilidade atual, acesso da chave, comportamento/custo remoto | Bloqueado | Rede e chamadas pagas fora da autorização desta rodada; pré-flight explicita esse limite |
| EVAL-JUI-002: identidade incompatível/ausente recusada, identidade duplicada Faithfulness consistente, compatibilidade histórica Sol | Passou | Mesmo log, C08–C11/C13/C19/C22; hash Sol `971ac792457900a8fbb8a8919004be7028e5600c53bf52bb88845194c282f099`, calibração histórica admitida e diff idêntico Passou |
| EVAL-JUI-002: calibração real do candidato, nova baseline e diff real | Bloqueado | Precisam de etapa remota isolada, autorização numérica própria e revisão; não foram produzidos artefatos reais DeepSeek |
| Transporte histórico Sol nos dois runners | Passou | C22/N1 positivo, erro/recuperação legada de precisão/Recall, ambas etapas Faithfulness e budget zero; modo TOOLS, parâmetros/schemas e políticas de retry/budget preservados |
| Pacote G3 e 23 arquivos protegidos antes/depois das duas provas | Passou | `implementacao-r1/hashes-*` e `prova-import-offline/hashes-*` |
| Snapshot dos quatro módulos idêntico nas duas provas | Passou | `implementacao-r1/snapshot-prova.sha256`; `snapshot-prova-depois.txt`; `prova-import-offline/snapshot-antes.txt` e `snapshot-depois.txt` |
| Compilação e whitespace | Passou | `compileall` dos quatro módulos exit 0; `git diff --check -- evals` exit 0, `prova-import-offline/diff-check.txt` |
| Validador | Passou | `prova-import-offline/validador.txt`: 12 mudanças, 49 tarefas, 65 requisitos na spec viva |
| C14–C21 manuais e parte operacional C22 | Não executado | Default global de retries conflitante, concorrência, snapshots remotos de elegibilidade, CLI com entradas hostis, captura operacional completa, protocolo remoto e baseline exigem suas provas específicas; não alegar cobertura integral a partir deste pytest |
| Revisão independente, G4 e promoção | Não executado | Fora desta entrega; revisão deve ser Anthropic conforme T-048 |

As versões instaladas, sem sync/instalação: RAGAS 0.4.4, LiteLLM 1.109.1, Instructor 1.17.0, Pydantic 2.14.3, HTTPX 0.28.1, OpenAI SDK 3.3.0 (`implementacao-r1/versoes.json`). Hashes de entrega dos cinco arquivos em `prova-import-offline/entrega.sha256`. O arquivo congelado foi executado no próprio destino aprovado, SHA-256 `0195417691952edccddb3e6aa5e91ed9e1326d16b7cb497608ae01330e029b27`; não entrou na coleta padrão.

## Próxima etapa

Revisar código e evidências por Anthropic, incluindo os roteiros ainda sem prova automatizada. Depois, seguir o plano congelado `casos-propostos/plano-prova-real-isolada.md`, com autorização remota própria, snapshots atuais da rota/ZDR/schema, ambiente isolado privado, tetos explícitos e corpus autorizado. Calibração e baseline usam o mesmo fingerprint/teto; qualquer controle abaixo do limiar permanece Falhou, indisponibilidade permanece Bloqueado e nenhum resultado promove automaticamente o candidato. O preço de catálogo não é custo observado; ausência de custo segue Bloqueado para conclusão sobre economia.

Não houve `.env` real, commit, push, merge, deploy, promoção ou chamada paga nesta entrega. A seleção vigente e o juiz E10 foram preservados.
