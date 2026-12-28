# T-054 — Diferenças r10 → r11 (Somente 4 Defeitos Pontuais Pós-Focal r10, Sem Redesign)

- **Base preservada intacta:** `evals/tests/{t054_postgres_support_r10.py,t054_cli_support_r10.py,test_t054_cli_calibracao_r10.py,test_t054_suporte_repros_r10.py}`, todos os artefatos históricos `v1`–`r10`, `snapshot-suporte-r2.sha256` (268/268), `repro-pos-r7.sha256` (5/5) e `focal-r10/` (44 passaram / 5 falharam, 49 casos, exit `1`, 166,531 s).
- **Preservados sem regressão:** 49/49 seletores CLI-01–08 na mesma ordem, CLI-05 com bloqueio explícito A2 (22/6), produto, lançador, runners, SDK, modelos, `task_type`/semântica de embedding, tarifas, locks, dependências, T-053, T-048 e `T-054.md`.

## 1. `evals/tests/t054_postgres_support_r11.py` (Defeito 1 — CLI-01)

- Variante versionada r11 de `t054_postgres_support_r10.py` com **uma única alteração funcional** em `resolve_verified_local_docker_env` (`:451`):
  - Antes: `if info.returncode != 0 or not info.stdout.strip():`
  - Depois: `if info.returncode != 0:`
- Motivo: saída `"\t\n"` com `returncode == 0` indica que o daemon respondeu, mas sem identidade válida (`_parse_strict_docker_info_output` já retorna `None` para saída vazia/whitespace e levanta `BlockedInfrastructureError` contendo `"identidade"`). `returncode != 0` continua levantando `"indisponível"`. O oráculo `match="identidade"` em CLI-01 não foi enfraquecido.

## 2. `evals/tests/t054_cli_support_r11.py` (Versionamento puro)

- Variante versionada r11 de `t054_cli_support_r10.py` sem qualquer alteração funcional (apenas rótulos/imports `r10` → `r11`, `R10` → `R11` para preservação histórica).

## 3. `evals/tests/test_t054_cli_calibracao_r11.py` (Defeitos 2, 3 e 4 — CLI-06 e CLI-08)

- **Defeito 4 (CLI-08):** adiciona `DEEPSEEK_ENDPOINT` e `DEEPSEEK_MODEL` aos imports vindos de `evals.tests.t054_cli_support_r11` (reexportados diretamente da fixture canônica `evals/tests/t053_financeiro_fixtures.py:43,45`), corrigindo `NameError` em `_build_b10_probe_code` (`:4273-4274`) e asserções (`:4541, :4543`) sem inventar modelo.
- **Defeitos 2 e 3 (CLI-06):**
  - Adiciona `_CLI06_OPERATION_LIMIT_STAGE_CONTRACT`, `_select_cli06_operation_limit_scenario_requirements` e `_assert_cli06_operation_limit_stage_contract` imediatamente antes de `test_cli_06_operation_call_limit_blocks_next_send`.
  - Corrige a inversão de perfil entre os estágios reais do pipeline:
    - `gemini_embedding_document` (1º estágio externo, antes de qualquer envio) → `_SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE` (exige ausência de `wire_trace` e proíbe `admitted`).
    - `gemini_ingestion_judge`, `gemini_embedding_query`, `deepseek_ragas_judge` (estágios posteriores com prefixo real autorizado) → `_SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE`.
  - Endurece o oráculo de `test_cli_06_operation_call_limit_blocks_next_send` exigindo motivo exato `operation_call_limit_exceeded_<op>`, prova causal em `boundary_trace` (`sandbox.migrate` ok + `guard.classify_external_request` para `<op>`), prefixo estrito por estágio dentro das cotas configuradas, paridade 1:1 `admitted`/`settled`/`wire_trace`/`calls_by_operation` e consistência financeira em `Decimal`.
- Preserva 49/49 seletores pytest em ordem exata a r6–r10 e mantém CLI-05 intocado.

## 4. `evals/tests/test_t054_suporte_repros_r11.py` (Repro defensivo offline isolado)

- 4 funções de teste (7 itens coletados/executados) cobrindo exclusivamente os 4 defeitos r11 offline (sem focal, sem 49 casos congelados, sem infra real, sem rede paga):
  1. `test_repro_r11_01_cli01_docker_info_whitespace_raises_identidade_and_nonzero_raises_indisponivel`
  2. `test_repro_r11_02_cli06_stage_contract_and_bundle_profile_against_focal_r10_artifacts` (4 operações sobre bundles históricos somente-leitura + reexportação em `tmp_path`)
  3. `test_repro_r11_03_cli06_stage_contract_negative_controls` (7 controles negativos de oráculo)
  4. `test_repro_r11_04_cli08_deepseek_canonical_constants_imported_and_ast_clean`

## 5. Documento separado `alternativa-tecnica-28-embeddings.md` (NÃO aplicado)

- Análise técnica independente sobre limite único de 28 embeddings vs. garantia 22/6, concluindo **Bloqueado / Inviável no estado atual** por ausência de evidência tarifária/cota oficial vinculante (fixture sintética não prova tarifa operacional) e mapeando perdas, preservações e opções de decisão humana em escopo próprio.
