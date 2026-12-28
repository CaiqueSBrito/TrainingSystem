# T-049 — preflight da prova remota

2026-12-06 · OpenAI/rag-backend · `ctx_5789b1b63540`.

**Bloqueado: nenhum POST de inferência foi enviado.** A rota fixa do mesmo Gemini declara `safety_retention=true`; a política aprovada exige retenção zero estrita. Nenhum modelo, política, configuração persistente ou dado de produto foi alterado.

| Etapa | Status | Evidência e alcance |
| --- | --- | --- |
| Retomada | Passou | AGENTS, progresso, dez commits, pipeline, avaliação guiada e T-049 lidos; validador inicial verde: 12 mudanças, 49 tarefas, 65 requisitos. |
| Credenciais locais | Passou | Presença de GEMINI_API_KEY e OPENROUTER_API_KEY, sem valores; não comprova acesso da chave à rota. |
| Configuração bruta da geração | Bloqueado | PROMPT_SOURCE ausente; fallback e suas três opções explícitas ausentes. Não editado. |
| Configuração isolada planejada | Passou | Validação somente em memória com fonte offline e quatro opções do design; `preflight.json`. Não cria cliente nem habilita produto. |
| Identidade e catálogo da rota | Passou | GET HTTP 200 para modelo e ZDR, com horários/hashes; ID `google/gemini-3.1-flash-lite`, tag exata `google-vertex/global`, provedor anunciado `Google`, status 0, uptime 30 min 100. Esses dados não são uma resposta de inferência. |
| Retenção zero estrita | Bloqueado | Mesma entrada no catálogo ZDR: `safety_retention=true`; não presumido acordo privado BYOK. |
| Schema local | Passou | `schema-input-verdict.json`, derivado pelo helper real `_strict_json_schema(InputVerdict)`, todos os campos obrigatórios, sem extras. |
| Schema remoto | Bloqueado | `structured_outputs` e `response_format` anunciados no catálogo; aceitação real não foi testada. |
| Corpus da microprova | Passou | Pergunta EVAL-RES-001 do corpus educacional sintético autorizado 1.0.1; hashes dos três documentos validados, aprovação em T-015/aprovacao-calibracao.md. Nenhum texto transmitido. |
| Orçamento e admissão | Passou | Uma microprova planejada, estimativa US$0,00354925, saída máxima 1536 tokens; limite efetivo de POSTs = 0 por falha no preflight. `orcamento.json`. |
| Microprova real | Bloqueado | `prova-remota.json`; provedor observado, slug observado, HTTP, latência, ID e custo retornado nulos por ausência de chamada. Não converter custo ausente em custo observado zero. |
| Disparo do fallback | Passou | Evidência offline anterior em `../correcao-f07-e2-fail-closed/relatorio.md`: 264 casos aprovados; 503 exclusivamente em primária local no arquivo de teste. Nenhuma nova execução e nenhuma indisponibilidade real atribuída a esses dublês. |
| Artefato histórico | Passou | Loader real reverificou manifesto `68d0268b82f7dfe14116d7d9272e3f2579bee6a7ae6541ffea6d799d9f0d3fc3` e artefato T-022; integridade não significa comparabilidade. |
| Diff RAGAS | Bloqueado | Sem execução, score ou atribuição ao fallback. O planejamento posterior está em `../plano-pareado-2026-12-06/plano.md`. |
| Preservação | Passou | 293 arquivos de código, testes, casos e baselines verificados pelo script; .env comparado apenas em memória, inalterado. `preservacao.json`. |

O primeiro preflight encontrou `thresholds=null` nos artefatos históricos e no runner. **Esse bloqueio específico foi resolvido depois**, por decisão humana delegada registrada em `../limiares-faithfulness.md` e mensagem `msg_29cf24533b0b`; os JSONs iniciais permanecem históricos. `../plano-pareado-2026-12-06/status-atualizado.json` registra o estado posterior. A indisponibilidade de rota ZDR estrita e as lacunas do runner continuam bloqueando a execução.

Os GETs públicos de modelo/ZDR foram capturados às 14:52:55 UTC, e os documentos oficiais às 14:54:22–23 UTC. A [documentação oficial de ZDR](https://openrouter.ai/docs/guides/features/zdr) diferencia Safety Retention e declara que Vertex nessa modalidade não atende ZDR estrito. O [roteamento oficial](https://openrouter.ai/docs/guides/routing/provider-selection) explica que `zdr=true` segue a escolha de Safety Retention da conta/guardrail. Sua presença no corpo não comprova retenção zero estrita. Os snapshots completos estão em `catalogo/`, com URLs, hashes e HTTP nos arquivos `*-meta.json`.

Nenhuma configuração da conta/guardrail foi consultada ou alterada e nenhuma declaração BYOK foi criada. Foram quatro GETs públicos nesta fase e mais três GETs de preços na fase de planejamento, todos sem autenticação e com `httpx.HTTPTransport(retries=0)`, sem seguir redirecionamentos. Sem payload, chave, resposta de modelo ou cabeçalhos de autenticação nas evidências; sem repetição automática, testes congelados editados, nova dependência, commit, push ou deploy.

Comando local executado uma vez, exit 0:

```sh
LITELLM_LOCAL_MODEL_COST_MAP=True UV_OFFLINE=1 uv run --no-sync python governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/prova-remota-2026-12-06/preflight_local.py
```

O script não contém operação POST ou cliente de modelo. O exit 0 significa que o relatório de preflight foi materializado corretamente; o resultado da prova remota é **Bloqueado**. Esta entrega não é revisão independente nem G4.
