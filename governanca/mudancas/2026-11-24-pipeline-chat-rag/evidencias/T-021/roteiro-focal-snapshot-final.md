# T-021 — roteiro focal do snapshot final

Planejamento somente por inspeção. **Não executado.** Nenhum resultado abaixo equivale a evidência nova nem a aceite. Rodar uma vez após estabilizarem a T-045 e os testes dependentes da API, em snapshot imutável identificado por SHA. Isolar Postgres/Qdrant por rodada; não chamar modelos pagos neste grupo. Usar os casos existentes antes de propor casos novos.

| Requisitos | Casos existentes a selecionar | Limite da prova |
| --- | --- | --- |
| RAG-ENT-001 | `packages/generation/tests/test_geracao_validacao.py` (`test_RAG_ENT_001_*`), `test_chat_integration.py::test_e1_zero_llm_and_normalized_empty` e `apps/api/tests/test_api_chat_hardening.py::test_A8_rate_rejected_before_stream_including_e1_refusals` | Higiene, motivo da recusa, ausência de chamadas e cota antes do SSE. Conferir texto efetivamente passado a E2/E3; teste puro de normalização não prova a passagem. |
| RAG-ENT-002 e RAG-CLS-002 | `test_chat_integration.py::test_e2_rejects_and_cancels_slow_e3` e `::test_outside_scope_no_rag` | Cobrem recusa por falha, cancelamento e ausência de chamadas posteriores. Verificar separadamente ausência de spans das etapas que o requisito proíbe, não inferir pelos dublês de modelo. |
| RAG-CLS-001 e RAG-PLN-001 | `packages/generation/tests/test_geracao_agentes.py` (`test_RAG_CLS_001_*` e `test_RAG_PLN_001_*`) | ADK e validação reais, transporte do modelo dublado. |
| RAG-REC-001 | `packages/retrieval/tests/test_retrieval.py::test_hybrid_real_rrf_two_prefetch_owner_scope_and_union` e `::test_scope_foreign_missing_and_section_prefix_fail` | Focal prova isolamento, RRF e união, mas o diff de qualidade T-036/T-038 continua pendente de OpenRouter. |
| RAG-REC-002 | `test_retrieval.py::test_coverage_proportional_full_canonical_subsections_not_top_n` e `::test_coverage_reading_hierarchy_allocation_and_continuation` | Alocação canônica 6:2, ordem e continuação sem repetir. |
| RAG-REC-003 | `test_retrieval.py::test_real_cpu_crossencoder_calibration_separate_dataset` | BGE CPU e corte reais. O caso não comprova explicitamente 40→8 em ordem de score. Verificar separação entre os N selecionados em E6 e os vizinhos anexados em E7 pela T-038; não contar vizinhos como resultado do reranker. |
| RAG-REC-004 | `test_retrieval.py::test_insufficiency_no_fabricated_context` e `test_chat_integration.py::test_insufficient_zero_generation` | Corte sem contexto e resposta sem geração; observar ausência do span E8 quando exigida. |
| RAG-GEN-001/002 | `test_geracao_agentes.py::test_RAG_GEN_001_contexto_numerado_dentro_do_delimitador_de_dados`, `::test_RAG_GEN_002_schema_por_tipo_pedido` e `test_geracao_validacao.py::test_RAG_GEN_002_sem_citacao` | Contexto e limites estruturais; não evidencia qualidade em modelo real. |
| RAG-VAL-001/002 | `packages/generation/tests/test_geracao_validacao.py` (`test_RAG_VAL_001_*`, `test_RAG_VAL_002_*`) | Citação, evidência, estrutura e duplicidade no consumidor. |
| RAG-JUI-001/002 | `test_geracao_agentes.py::test_RAG_JUI_001_uma_chamada_e_um_veredito_por_item` e `packages/generation/tests/test_geracao_settings.py::test_RAG_JUI_002_juiz_de_saida_gemini_recusa_iniciar` | Contagem e configuração, não calibração real do juiz. |
| RAG-SAI-001 | `apps/api/tests/test_api_plaintext.py` (casos A4), `apps/web/tests/texto-puro.test.tsx` | Igualdade SSE/linhagem, remoção de controles e renderização textual. |

Registrar comando, SHA, artefatos e resultado por requisito. Se não houver caso existente para uma lacuna, propor um caso mínimo e submeter à aprovação, sem alterar caso congelado. Manter a prova de Langfuse e a comparação RAGAS separadas desta focal.
