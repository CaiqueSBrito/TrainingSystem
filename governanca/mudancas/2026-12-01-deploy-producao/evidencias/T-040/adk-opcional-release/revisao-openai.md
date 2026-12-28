# T-040 — revisão independente do patch de ADK opcional

**Veredito do patch: Passou.** Revisão estática OpenAI da entrega de Google (`ctx_102d595b130e`), em 2026-12-13, sob `DEP-OBS-001` e o escopo pontual registrado em `escopo-observability.txt`. Parecer técnico para integração pelo orquestrador. O aceite G4 cabe ao humano.

## Integridade e conflito

| Artefato conferido | SHA-256 |
| --- | --- |
| `setup.py` antes do patch, no checkout principal | `30bb41ad7ed6e12a2c24b8f6866b316e44117deb3e40b18d14d0d0827724e304` |
| `setup.py` após o patch, na worktree Google | `b119fc82c15441f915f22dbe4af0eee0162549b5cb87ba90d812991855fae057` |
| `instrument_google_adk.patch` | `cb007701806c488c584b91b006b8b5a78b533d29dc5f56589b6a9b800b42e06c` |

O diff unificado recalculado a partir dos dois arquivos coincide byte a byte com o patch. Há um único hunk em `packages/observability/src/training_observability/setup.py`, dentro de `instrument_google_adk`. A checagem de aplicabilidade sem escrita passou no sentido direto no principal e no sentido inverso na worktree Google. O arquivo pós-patch coincide com o blob de `HEAD` `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. Patch, relatório Google e log também coincidem com as cópias já presentes no principal.

O conflito é com a alteração local do checkout principal na própria função. Ela define `GoogleADKInstrumentor()` como valor padrão avaliado na definição e remove a guarda para `None`. Quando o ADK falta, `configure_observability` passa `instrumentor=None` explicitamente, o que deixa o padrão sem efeito e leva a `None.instrument(...)`. O patch corrige esse erro de inicialização. Nenhum achado bloqueante no hunk e nenhum conflito de aplicação na baseline conferida.

## Runtime, mascaramento e ciclo de vida

- O `apps/worker/Dockerfile` usa `uv sync --frozen --no-dev --no-editable` com `training-worker`, `training-ingestion`, `training-llm` e `training-observability` e leva a venv formada no builder ao runtime. Os metadados dos pacotes e o grafo transitivo de `uv.lock` nos dois checkouts incluem `google-genai` (namespace `google`) e `openinference-instrumentation-google-adk` no worker, sem `google-adk`. O ADK é dependência de desenvolvimento de observabilidade e dependência de runtime da geração, instalada na imagem da API. No OpenInference 1.1.6, o ADK é dependência do extra `instruments` e os imports de `google.adk` no código do instrumentador ocorrem durante a instrumentação.
- `training-worker` chama `production_tracer_provider` antes de criar o app e repassa o provider ao job que abre `worker_ingestion`. Com Langfuse configurado e ADK ausente, `configure_observability` passa `None`, a função retorna `False` com log informativo e o handle segue disponível para os spans manuais. A chamada direta com `require_adk=True` gera `RuntimeError` explícito se o pacote estiver ausente. Sem chaves Langfuse, a CLI segue pelo provider local.
- Com ADK disponível, a função usa o instrumentador recebido ou o instancia após a checagem de disponibilidade. A guarda de instrumentação já ativa e o encaminhamento do `TraceConfig` como `config` ao instrumentador ficam preservados. O helper de produção continua solicitando `hide_inputs=True`, `hide_outputs=True` e `hide_llm_invocation_parameters=True`.
- `configure_observability` continua retendo no handle a instância usada e o indicador de instrumentação. `ObservabilityHandle.shutdown()` desinstrumenta condicionalmente, é idempotente e encerra Langfuse e o provider. O contexto de produção invoca esse encerramento em `finally` e encerra o provider local no ramo sem exportação.

## Evidência e integração

| Verificação | Status | Base |
| --- | --- | --- |
| Escopo, integridade e comportamento do patch | **Passou** | Inspeção estática independente. |
| Focal `test_instrument_google_adk_ativa_instrumentor_real_e_trata_ausencia_do_pacote` | **Passou** | Log da única execução Google, `1 passed in 0.81s`. Usa ADK real com exportador em memória e simula ausência apenas no teste via `find_spec`, cobrindo a ausência opcional e a exigida. |
| Nova execução de testes, suíte, validador, lint, build ou pilha | **Não executado** | Revisão limitada à leitura de código, metadados e evidências. |
| Prova real integral E1–E12 | **Falhou** na R5 | A prova histórica leu `chat_turn` e `worker_ingestion` pela API v2 e confirmou o mascaramento nos spans observados. Gemini HTTP 503 em E3 deixou E4–E11 ausentes. O caso focal é evidência do patch e a prova integral segue pendente. |

Integração mínima recomendada ao orquestrador. Em presença do SHA-256 da baseline acima, aplicar apenas o hunk e conferir o SHA-256 pós-patch. Se o arquivo já corresponder ao pós-patch, integrar apenas este parecer aos artefatos existentes. Se houver divergência nova, revisar o diff com o dono antes de aplicar. A checagem se restringe ao hunk e preserva as alterações locais de outras frentes.
