# T-050 · casos de paridade para G3

Worktree de entrega `/home/caique-brito/orca/workspaces/Training System/T-050`, HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. Delta vazio. O manifesto [casos.sha256](casos.sha256) identifica os três arquivos de teste propostos. G3, coleta e execução de pytest estão **Não executado** nesta preparação. A referência de valor nos casos novos é literal. A coleção usada na prova de startup fornece nome, metadados e dimensão próprios.

## Matriz de requisitos

| Requisito | Casos novos | Casos existentes preservados | Status T-050 |
| --- | --- | --- | --- |
| ING-IDX-002 | `test_ING_IDX_002_t050_api_startup_rejects_mismatched_embedding_profile` recusa 1536 dimensões, modelo divergente e versão de formato vazia. `test_t050_api_runtime_sends_embedding_timeout_and_keeps_chat_policies_independent` passa pelo startup com o perfil da coleção e devolve vetor válido com a requisição de 3072 dimensões. `test_ING_IDX_002_t050_cli_admits_only_matching_embedding_before_turn` diferencia a recusa de startup da chegada à persistência no controle positivo. | `packages/ingestion/tests/test_indexing.py::test_ING_IDX_002_rejects_divergent_key_and_metadata` compara nome/chave e metadados na coleção de teste. | Não executado |
| RAG-ENT-002 | `test_t050_chat_sends_independent_llm_timeout_to_e2_and_e10` verifica veredito E2 válido, modelo da etapa e timeout por tentativa derivado da configuração real. | `packages/generation/tests/test_chat_integration.py::test_e2_rejects_and_cancels_slow_e3` exige recusa maliciosa e em falha de E2, cancelamento de E3, ausência de E4 e de itens, e registro persistido. Os casos F07/E2 da T-049 cobrem `SAFETY` e `content_filter` mesmo com veredito válido, sem retry ou troca por esse motivo. | Não executado |
| RAG-JUI-002 | O mesmo caso de timeout tem controle positivo de E10 pelo OpenRouter com veredito fundamentado. | `packages/generation/tests/test_geracao_settings.py::test_RAG_JUI_002_juiz_de_saida_gemini_recusa_iniciar` cobre Gemini direto, roteado e variação de caixa. `test_RAG_JUI_002_juiz_de_saida_exige_openrouter` cobre provedor divergente. | Não executado |
| RAG-GEN-002 | `test_t050_generation_reader_and_constructor_defaults`, `test_t050_generation_env_precedence_and_blank_default` e `test_t050_generation_env_rejects_invalid_values` protegem os limites de geração e a independência entre as chaves usadas nas etapas. | `packages/contracts/tests/test_itens.py` recusa flashcard e questão sem a lista/campo de citação ou sem `chunk_ref` e evidência. `packages/generation/tests/test_geracao_validacao.py::test_RAG_GEN_002_sem_citacao` verifica a rejeição em E9. Os casos T-045 conferem os tetos efetivamente enviados e truncamento. | Não executado |

## Escolhas dos casos

| Arquivo | Justificativa |
| --- | --- |
| `packages/llm/tests/test_model_configuration_t050.py` | Fixa literais, tipos, precedência processo/arquivo, chave do juiz de ingestão com fallback por chave vazia, strings vazias preservadas, proteção do timeout e diferenças entre erros do construtor e do leitor. Prova defaults independentes e limites de retry, além do timeout enviado pelo juiz de ingestão. |
| `packages/generation/tests/test_chat_configuration_t050.py` | Fixa defaults comuns, whitespace/vazio, erros do leitor e overrides assimétricos entre etapas. E2 e E10 usam o serviço real com dublê na fronteira LiteLLM. Parser CLI e admissão exercitam default, override fracionário, zero, recusa de valor inválido e limite explícito de chamadas com relógio controlado. |
| `apps/api/tests/test_chat_runtime_configuration_t050.py` | Exercita ApiSettings, ChatRuntime, SDK Gemini e CLI. Dublês ficam na fronteira Qdrant, HTTPX e driver Postgres. O SDK é verificado pela chamada de embedding e pelo timeout no transporte. A API mantém o prazo inteiro da rota e a geração aceita prazo fracionário sob chave própria. O controle CLI usa o saldo do turno visto na fronteira do banco em uma tentativa intencionalmente interrompida. |

O valor vazio de `LLM_TIMEOUT_SECONDS` resulta em erro de conversão em ModelSettings e aplica 60.0 em GenerationSettings. O mapeamento de retry recusa vazio e normaliza o erro. `API_CHAT_TURN_TIMEOUT_SECONDS` recusa vazio e fração e a chave `CHAT_TURN_TIMEOUT_SECONDS` é independente. O timeout de Qdrant e o timeout por tentativa de LLM usam unidades e políticas próprias. O intervalo de admissão de seis segundos permanece independente de ambos e do teto de admissões.

Diferenças de snapshots verificadas por leitura. O commit isolado contém T-045 inicial com E10 bruto 4096, orçamento por item 2048 e teto de 12 chamadas. O checkout coordenador contém T-045 R4 e complementos locais, com E10 bruto 256, orçamento mínimo por item 9216 e admissão por modo de 13/26 chamadas. O caso imutável `test_r4_default_configuration_starts_with_twenty_public_items` fixa 56320 no E8 e 6144 no E10. O pacote novo caracteriza os valores compartilhados pelos dois estados e testa os overrides distintos de E8/E10. Os oráculos de tetos efetivos e admissão por modo ficam nos casos da T-045 correspondentes ao snapshot. As falhas registradas no relatório T-045 R4 seguem como evidência histórica. [Relatório T-045 R4 no checkout coordenador](</home/caique-brito/Documentos/Caique/Training System/governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/implementacao-r4/relatorio.md>)

A implementação e as evidências da T-049 estão no checkout coordenador. A suíte F07/E2 aprovada substitui a expectativa anterior apenas para o bloqueio semântico de E2. F01/F03/F05/F06/F07/F08/F09 já verificam troca elegível após 503, exclusão com tentativa única, retentativas só na primária para outros transitórios, recusa em falha permanente/de conteúdo, saldo do mesmo prazo e opt-in/modelo/política de rota. Executar a suíte protegida com a implementação T-049 presente e usar o resultado do snapshot. A T-050 não toma decisão sobre a rota de fallback.

## Comandos focais offline para o coordenador

Executar a partir do checkout de destino com as dependências já disponíveis. Usar apenas configuração de teste e tráfego local. Em ambiente com serviços reais configurados, manter as provas em sandbox sem acesso remoto. Os casos novos passam caminhos de configuração temporários explícitos.

```bash
t050=governanca/mudancas/2026-12-11-reutilizacao-parametros/evidencias/T-050/casos-propostos
sha256sum -c "$t050/casos.sha256"
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/llm/tests/test_model_configuration_t050.py \
  packages/generation/tests/test_chat_configuration_t050.py \
  apps/api/tests/test_chat_runtime_configuration_t050.py \
  packages/generation/tests/test_geracao_settings.py::test_RAG_JUI_002_juiz_de_saida_gemini_recusa_iniciar \
  packages/generation/tests/test_geracao_settings.py::test_RAG_JUI_002_juiz_de_saida_exige_openrouter \
  packages/generation/tests/test_geracao_validacao.py::test_RAG_GEN_002_sem_citacao \
  packages/contracts/tests/test_itens.py
```

Regressão T-039 com Gemini e LiteLLM em HTTP local. A seleção cobre timeout por tentativa, prazo, retry, backoff e status transitórios/permanentes. O caso de quinze segundos faz parte da prova aprovada.

```bash
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/generation/tests/test_retry_timeout_a1.py \
  packages/generation/tests/test_retry_t039.py::test_T039_transport_attempts_and_span \
  packages/generation/tests/test_retry_t039.py::test_T039_turn_deadline_caps_attempts_and_wait \
  packages/generation/tests/test_retry_t039.py::test_T039_embedding_uses_native_retries_and_records_attempts
```

Regressão T-045. No commit isolado, selecionar `packages/generation/tests/test_output_limits_t045.py`. Com T-045 R4 e complementos locais no checkout alvo, selecionar os casos abaixo e conferir os hashes nas evidências da tarefa antes de rodar.

```bash
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/generation/tests/test_output_limits_t045_r2.py::test_a2_adk_transmits_thinking_separately_from_response \
  packages/generation/tests/test_output_limits_t045_r2.py::test_a2_litellm_transmits_explicit_thinking_and_combined_cap \
  packages/generation/tests/test_output_limits_t045_r4.py::test_r4_default_configuration_starts_with_twenty_public_items \
  packages/generation/tests/test_output_limits_t045_r4.py::test_r4_e8_real_runner_transmits_bounded_total \
  packages/generation/tests/test_output_limits_t045_r4.py::test_r4_deadline_and_retry_policy_remain_shared_across_batches
```

Regressão T-049 no checkout que contém a implementação e as evidências. Reusar o plugin de accounting e a seleção offline da correção F07/E2.

```bash
t049=governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049
sha256sum -c "$t049/casos-propostos/casos.sha256"
sha256sum -c "$t049/proposta-f07-e2-fail-closed/proposta.sha256"
PYTHONPATH="$t049/correcao-f07-e2-fail-closed" LITELLM_LOCAL_MODEL_COST_MAP=True \
  uv run --offline --no-sync pytest -q -p t049_accounting_r3 \
  "$t049/correcao-f07-e2-fail-closed/test_fallback_t049_f07_e2.py"
```

Integração local do fluxo E2 e do schema do Qdrant. Rodar em sandbox com Postgres descartável configurado por `APP_POSTGRES_*`, sem `.env` de produção, e imagem Qdrant 1.20.2 já presente localmente. A prova B6 da T-039 usa Qdrant de teste e checa a credencial opcional com chave fictícia.

```bash
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/generation/tests/test_chat_integration.py::test_e2_rejects_and_cancels_slow_e3 \
  packages/ingestion/tests/test_indexing.py::test_ING_IDX_002_rejects_divergent_key_and_metadata \
  packages/ingestion/tests/test_qdrant_key_b6.py
```

No checkout com T-045 R4, o mesmo sandbox permite executar os casos protegidos de admissão em consulta e cobertura.

```bash
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/generation/tests/test_chat_limits_t045_r4.py::test_r4_consulta_twenty_items_four_batches_one_judge_and_audit \
  packages/generation/tests/test_chat_limits_t045_r4.py::test_r4_coverage_twenty_allocations_can_use_all_twenty_six_admissions
```

O validador de retomada teve resultado **Passou** com o fonte do worktree e o Python já provisionado do checkout coordenador (10 mudanças, 47 tarefas, 65 requisitos). O comando inicial com `uv --offline --no-sync` não encontrou o executável no virtualenv novo. A reprodução do validador após integrar arquivos e metadados cabe ao coordenador. Esta execução é independente dos testes e do gate.

A avaliação da trilha LLM está **Bloqueado**. [Plano RAGAS e regressão](avaliacao.md)
