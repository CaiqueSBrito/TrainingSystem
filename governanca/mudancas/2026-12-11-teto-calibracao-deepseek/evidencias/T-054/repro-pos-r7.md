# T-054 — Repros curtos reais pós-r7 (pré-requisito antes de nova variante)

2026-12-13 · Papel `avaliacao-observabilidade` (Google) · Base: [revisao-openai-suporte-r7.md](revisao-openai-suporte-r7.md) · [spec-google-repro-pos-r7.md](spec-google-repro-pos-r7.md).

## Resumo de status (separado)

| Objeto avaliado | Status | Detalhe objetivo |
| --- | --- | --- |
| Repro isolado offline `evals/tests/test_t054_repro_contratos_pos_r7.py` | **Passou** (detector de defeitos) | 2/2 passaram em 1,87 s, exit `0`, offline, sem `.env` real, sem rede externa e sem criar containers/bancos. [CMD](repro-pos-r7.cmd) · [TXT](repro-pos-r7.txt) · [Exit](repro-pos-r7.exit) |
| Candidato r7 — Defeito alto 1 (B08: `opening` real emitido pelo lançador) | **Falhou** (defeito comprovado) | O lançador público (`evals/lancador_teto_calibracao_deepseek.py:1292-1301`) grava `opening` sem chave `run_id`. Ao passar os bytes reais do disco + `stdout`/manifesto reais ao exportador r7 com `_SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION`, o exportador reprova com `bundle_complete=False`, `incomplete_reasons=["missing_required_ledger_opening"]`, `effective_evidence_status="Bloqueado"`, e `evidence_export_scope` levanta `AssertionError` com `missing_required_ledger_opening`. |
| Candidato r7 — Defeito alto 2 (B02: inventário integrado `during_daemon`) | **Falhou** (defeito comprovado) | A invocação direta de `test_t054_cli_calibracao_r7._assert_real_sandbox_lifecycle_and_sentinels` atravessa todas as asserções (linhas 666–792) e levanta `NameError: name 'during_daemon' is not defined` na montagem de `inventory_payload` (linha 797), sem gravar `inventory_out_path`. |
| Focal completa/congelada, validador, build, lint, formatter, commit, infra/API paga | **Não executado** | Fora do escopo desta etapa. |
| Guardas B01, B03–B05, históricos, 49 seletores, produto, r7 | **Preservados** | Nenhum arquivo de produto, r7 ou histórico alterado; nenhuma variante r8 criada. |
| Identidade efetiva 22 documento / 6 consulta, teardown integrado real, corrida paga T-048 | **Bloqueado** | Inalterados e não reclassificados por este repro offline. |

---

## Comando versionado, saída sanitizada e exit

- **Comando** ([repro-pos-r7.cmd](repro-pos-r7.cmd)):
  ```sh
  UV_PROJECT_ENVIRONMENT="/home/caique-brito/Documentos/Caique/Training System/.venv" PYTHONPATH="$PWD" uv run --no-sync --offline pytest -vv --tb=short evals/tests/test_t054_repro_contratos_pos_r7.py
  ```
- **Exit** ([repro-pos-r7.exit](repro-pos-r7.exit)): `0`
- **Saída sanitizada** ([repro-pos-r7.txt](repro-pos-r7.txt)):
  - `evals/tests/test_t054_repro_contratos_pos_r7.py::test_repro_pos_r7_01_real_launcher_opening_rejected_by_r7_exporter_missing_run_id PASSED [ 50%]`
  - `evals/tests/test_t054_repro_contratos_pos_r7.py::test_repro_pos_r7_02_direct_inventory_oracle_raises_nameerror_during_daemon PASSED [100%]`
  - `2 passed in 1.87s` (zero warnings, zero vazamento de segredos).

---

## Demonstração técnica dos dois defeitos altos

### 1. B08 — `opening` real emitido pelo lançador público vs exportador r7

- **Execução real**: `test_repro_pos_r7_01_real_launcher_opening_rejected_by_r7_exporter_missing_run_id` aciona `cli_mod.run_public_cli` (`python -m evals.lancador_teto_calibracao_deepseek`) com `endpoint_slug="other-provider/fp8/eu"`, `allow_loopback=False`, `install_synthetic_wire=False`, `cwd`/`HOME` privados sem `.env` e rede externa fisicamente bloqueada pelo `sitecustomize.py` existente.
- **Evidência emitida pelo lançador real**:
  - `returncode != 0`, `status == "Bloqueado"`, `reason_code == "calibration_execution_blocked"`, `network_violations == []`, `wire_trace == []`, nenhum evento `sandbox.*` em `boundary_trace`, e fronteira `judge_config.from_mapping` com `EvalConfigError` / `eval_judge_endpoint_slug_invalid`.
  - Manifesto `output_dir/t053-manifest.json` e `history_root/run-<run_id>/manifest.json` confirmam o mesmo `run_id` (`^t053-[0-9a-f]{12}$`) e `authorization_id == AUTHORIZATION_ID`.
  - O arquivo literal `history_root/run-<run_id>/ledger.jsonl` contém exatamente 1 linha (`event == "opening"`), cujo conjunto exato de chaves é:
    `{"authorization_id", "cumulative_actual_usd", "cumulative_charged_usd", "cumulative_retained_usd", "event", "prior_charged_usd", "utc"}` — **`"run_id"` está ausente** (conforme `evals/lancador_teto_calibracao_deepseek.py:1292-1301`).
- **Falha comprovada no exportador r7**:
  - Sem adicionar nenhum campo sintético, a invocação de `cli_mod.export_sanitized_evidence_bundle` com o perfil real usado em `divergent_endpoint_slug` (`cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION`) produz:
    - `ledger_events_count == 1`, `invalid_ledger_lines_count == 0`, `manifest_count == 1`, `boundary_trace_count >= 1`
    - `bundle_complete is False`
    - `incomplete_reasons == ["missing_required_ledger_opening"]`
    - `effective_evidence_status == "Bloqueado"` (rebaixando `oracle_outcome="Passou"`).
  - A invocação subsequente de `cli_mod.evidence_export_scope(..., fail_closed_on_incomplete=True, scenario_requirements=profile)` levanta `AssertionError` contendo `missing_required_ledger_opening` (causado por `l_ev.get("run_id") == attempt_run_id` em `evals/tests/t054_cli_support_r7.py:2637`).

### 2. B02 — `NameError: name 'during_daemon' is not defined` em `_assert_real_sandbox_lifecycle_and_sentinels`

- **Execução direta**: `test_repro_pos_r7_02_direct_inventory_oracle_raises_nameerror_during_daemon` invoca diretamente `cal_mod._assert_real_sandbox_lifecycle_and_sentinels(...)` em escopo de função real, passando instâncias dos dataclasses reais `cli_mod.CliRunResult`, `pg_mod.PrivatePostgresAdmin` e `pg_mod.RealSentinelBundle` preenchidas com dados de teste válidos restritos ao arquivo de repro (sem containers nem bancos reais).
- **Falha comprovada no oráculo r7**:
  - Todas as validações de isolamento de processo, allowlist de `boundary_trace`, presença booleana de `APP_POSTGRES_*`, criação/remoção de Qdrant/banco descartável, `_assert_during_daemon_identity_verified`, sentinelas `before`/`during`/`after` e `fixture_cleanup` passam (linhas 666–792 de `evals/tests/test_t054_cli_calibracao_r7.py`).
  - Ao montar `inventory_payload` na linha 797 (`"during_daemon": during_daemon`), a função levanta `NameError: name 'during_daemon' is not defined` (confirmado no frame terminal `_assert_real_sandbox_lifecycle_and_sentinels` em `test_t054_cli_calibracao_r7.py`), impedindo a gravação de `inventory_out_path`.
  - Impacto direto: os três casos integrados que chamam esse helper (CLI-01, CLI-05 e CLI-08 real) falhariam com `NameError` assim que as verificações anteriores passassem.

---

## Confronto de todos os remanescentes de `revisao-openai-suporte-r7.md`

| Bloco | Achado remanescente na r7 | Corrigível e provável por repro curto isolado offline? | Evidência/limite que continua fora do repro offline |
| --- | --- | --- | --- |
| **B02 (alto)** | `NameError: during_daemon` em `_assert_real_sandbox_lifecycle_and_sentinels` (CLI-01/05/08). | **Sim** (defeito já reproduzido aqui). Corrigir retornando `during_daemon` de `_assert_during_daemon_identity_verified` (ou lendo `res.during_inventory["daemon"]` no chamador) e provar montagem integral + gravação do JSON no repro direto. | Lifecycle real com Docker/PG continua `Não executado` / `Bloqueado` até focal autorizada. |
| **B02** | `docker info` aceita 3ª coluna ou 2ª linha quando as 2 primeiras colunas da 1ª linha conferem; repro confere presença agregada entre braços. | **Sim**. Exigir exatamente 1 linha útil com exatamente 2 colunas no pai (`t054_postgres_support`) e no filho (`t054_cli_support`); provar offline com `docker info` interceptado (3ª coluna, 2ª linha) e contagens individuais por braço (verificação, tentativa, delegação=0 após recusa, identidade de retorno/erro). | Daemon/PG reais: `Não executado`. |
| **B06** | Repro usa `_good_fake` próprio (não detecta regressão do dublê no candidato) e `_failing_start` fabrica relatório parcial sem portar o braço r6 de falha em `docker port`. | **Sim**. Extrair o autocheck de assinatura já existente em CLI-01 para helper reutilizado por CLI-01 e pelo repro; portar o braço r6 com Docker interceptado até falha em `docker port`, conferindo remoção e releitura do rollback. | Teardown real: `Bloqueado`. |
| **B07 / B10-1** | `"phase": []` ou objeto pode levantar `TypeError` antes do fallback; bundle avalia fase já sanitizada (promovendo `" startup "`); repro falta motivos exatos nos 3 consumidores, troca só de papel, estado vazio separado de imagem vazia, e entrada CLI real em modo proibido + tentativa segura pai+filho. | **Sim**. Checar `isinstance(phase, str)` antes da pertinência ao conjunto; avaliar a entrada bruta nos 3 consumidores e projetar separadamente; provar offline motivos exatos + fallback seguro + vetores faltantes + `run_public_cli` offline em modo proibido e pai+filho seguro. | Timeout com Docker/PG reais: `Não executado`; propriedade Qdrant sem ID: `Bloqueado`. |
| **B08 (alto)** | Exigência de `run_id` inexistente dentro do `opening` real do lançador + validação só por `parent.name` (aceita subdiretório aninhado). | **Sim** (defeito já reproduzido aqui). Vincular `opening` ao caminho exato `history_root / f"run-{attempt_run_id}" / "ledger.jsonl"`, ao `attempt_run_id` coerente do stdout/manifesto canônico e à `authorization_id` do `opening` real, sem exigir `run_id` sintético no evento; provar com `run_public_cli` real (`divergent_endpoint_slug`) + negativos (diretório aninhado, divergência de ID/autorização). | Exportação focal completa: `Não executado`. |
| **B08** | Perfil da segunda corrida permite manifesto novo e não exige fronteira causal / igualdade da árvore histórica; `path=""`/espaços vira placeholder antes da checagem estrutural de wire; wire truncado fora de `invalid_wire_trace_records`; perfis faltantes no repro (CLI-03, sandbox sem wire, fases ausente vs totalmente filtrada, persistência Docker/daemon em erro PG, mix wire truncado+válido). | **Sim**. Todos os ajustes vivem no exportador/candidato e são prováveis offline com bundles/perfis reais (incluindo `run_public_cli` offline onde aplicável), mantendo o marcador de método B05. | Exportação focal completa: `Não executado`. |
| **B09** | Elemento de lista OpenRouter com sentinela sensível diverge entre filho (`[DIVERGENT_OR_INVALID_PROVIDER]`) e pai (`[REDACTED_SENSITIVE]`); manter asserção explícita de distinção de digests de dois nomes e tags fechadas no repro. | **Sim**. Padronizar todo elemento não permitido para o mesmo marcador fechado dos dois lados (sem vazamento) e provar paridade entre linha temporária, durável e projetada diretamente com lista adversarial + `order` válido offline. | Política financeira em runtime: `Não executado`. |
| **B10-2** | Repro só compara manifestos fabricados de recusa; faltam `run_public_cli` offline para slug e `reconciled` (afirmando motivos e returncode antes da equivalência) e negativos separados (status divergente, autorização errada coerente nos dois documentos). | **Sim**. Tanto `divergent_endpoint_slug` quanto `reconcile_only=True` executam 100% offline via `run_public_cli`, sem infra nem rede. | Comparação focal em runtime: `Não executado`. |
| **B10-3** | Controle de mutação passa listas montadas no pai a `_assert_single_created_identity`; sondas usam expressões próprias e clones fora do caminho de retorno/exceção do wrapper. | **Sim**. Reutilizar `_assert_single_created_identity` na sonda nominal e no candidato, e exercitar wrappers sabotados na fronteira para os 4 tipos (chamando núcleo uma vez e devolvendo/levantando clone pré ou pós-criado com mesmos campos), exigindo rejeição pelo oráculo. | Runtime fora das sondas/fronteira offline: `Não executado`. |

---

## Recomendação concreta

1. **Não há bloqueio de alcance para corrigir a r7**: todos os 9 itens acima (os 2 defeitos altos comprovados aqui + os 7 remanescentes de `revisao-openai-suporte-r7.md`) residem exclusivamente no suporte/candidato/repros da opção 2 e são **100% corrigíveis e prováveis por repro curto isolado offline**, sem alterar produto (`evals/lancador_teto_calibracao_deepseek.py`, runners, `packages/`), sem rodar a focal congelada CLI-01–08 e sem infra/rede paga.
2. **Próximo passo recomendado (somente mediante autorização do coordenador)**: abrir a revisão cirúrgica **r8** incorporando:
   - Fix B08 (`opening` real vinculado ao caminho exato sob `history_root`, `run_id` do stdout/manifesto canônico e `authorization_id`, sem campo sintético) + perfil estrito da segunda corrida + validação bruta de `wire_trace` e contagem de linhas malformadas;
   - Fix B02 (`during_daemon` retornado/reusado em `_assert_real_sandbox_lifecycle_and_sentinels` + `docker info` estrito de 1 linha / 2 colunas);
   - Fixes B06, B07/B10-1, B09 e B10-2/B10-3 listados na tabela acima;
   - Repro isolado offline r8 incorporando os dois repros reais desta entrega (invertidos para comprovar verde pós-correção, sem campo sintético no `opening` e com gravação real de `inventory_payload` incluindo `during_daemon`) + todos os vetores remanescentes, seguido de revisão independente OpenAI antes de submeter novo pacote ao G3 humano.
3. **Preservar inalterados**: B01, B03–B05, os 49 seletores, o histórico da focal pós-G3 (`Falhou` 31/14), `Bloqueado` para identidade efetiva 22/6, teardown integrado real e corrida paga T-048.
