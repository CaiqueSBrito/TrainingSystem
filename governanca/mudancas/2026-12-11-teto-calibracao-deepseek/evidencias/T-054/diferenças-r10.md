# T-054 — Diferenças r9 → r10 (Somente Item 5 B10-3 do Parecer r9, Sem Redesign)

- **Base preservada intacta:** `evals/tests/{t054_postgres_support_r9.py,t054_cli_support_r9.py,test_t054_cli_calibracao_r9.py,test_t054_suporte_repros_r9.py}` e todos os artefatos r9 (13/13 hashes conferidos), r8 (16/16), r7 (13/13), r6 (19/19), r5 (7/7), r4 (6/6), r3 (5/5), r2 (5/5), v1 (4/4), `repro-pos-r7` (5/5) e `snapshot-suporte-r2.sha256` (268/268).
- **Referência normativa:** `revisao-openai-suporte-r9.md` (`ctx_9b1ea9d9a4cb`, linhas 35–37 — único remanescente substantivo; itens 1–4 e os 8 braços de sabotagem aprovados na r9).
- **Preservados sem regressão:** itens 1–4 da r9 (B08 manifesto canônico, B02 cursor/info nas 4 fronteiras, B07 derivação JSONL/fallback, B10-2 comparação pública), 8 braços de sabotagem B10-3, 49/49 seletores CLI-01–08 na mesma ordem, produto, lançador, runners, SDK, modelos, `task_type`/semântica de embedding, tarifas, locks, dependências, T-053, T-048, tarefa `T-054.md`, `casos_aprovados` e bloqueio de identidade efetiva 22/6 (A2).

## 1. Versionamento puro sem alteração funcional (`t054_postgres_support_r10.py` e `t054_cli_support_r10.py`)

- `evals/tests/t054_postgres_support_r10.py` e `evals/tests/t054_cli_support_r10.py` são variantes versionadas r10 das equivalentes r9 (somente rótulos/imports `r9` → `r10`, `R9` → `R10`), sem qualquer alteração funcional.

## 2. Oráculo compartilhado por chamada/origem física e sonda nominal candidata (`test_t054_cli_calibracao_r10.py`, linhas 286–444 e 4267–4605)

- Adiciona o oráculo puro compartilhado `_assert_exact_observer_error_channels` (e o parser auxiliar `_parse_probe_call_windows`) imediatamente após `_assert_single_created_identity` (`:286–444`):
  - Elimina a verificação por conjunto agregado (`{(stage, channel)}`) que aceitava canal indevido simultâneo e permitia que uma única chamada válida satisfizesse o estágio compartilhado `judge_config.from_mapping`.
  - Exige reconciliação exata entre as janelas por chamada e as fontes físicas (`physical_file_records` de `obs_err.jsonl` com `bad_file_lines == 0`, e `physical_stderr_records` de `stderr`).
  - Em `clean`: exige 0 registros em JSONL e 0 em `stderr` (por janela e fisicamente).
  - Em `prep_file` (`RuntimeError`) e `write_file` (`OSError`): exige exatamente 1 registro JSONL por chamada com `stage`, `channel == "file"` e `error_class` exatos, e AUSÊNCIA total no `stderr` (por janela e fisicamente).
  - Em `write_stderr` (`OSError`): exige exatamente 1 registro `stderr_fallback` por chamada com `stage`, `channel == "stderr_fallback"` e `error_class == "OSError"`, e AUSÊNCIA total no JSONL (por janela e fisicamente).
- Atualiza a sonda nominal B10-3 (seção `5f`, `:4267–4605`) para refletir o mesmo oráculo:
  - Config inválida (`bad_env`) exige levantamento obrigatório de `EvalConfigError` original (`else: raise AssertionError(...)` + `_assert_single_created_identity`), impedindo sair do `try` sem capturar a exceção.
  - `gemini_timeout` exige levantamento obrigatório de `httpx.ReadTimeout` original (`else: raise AssertionError(...)` + `_assert_single_created_identity`).
  - Captura janelas individuais por chamada (`invalid_config`, `valid_config`, `http_gemini`, `http_openrouter`; e `http_gemini_timeout`) via tee pass-through não invasivo em `sys.stderr` (preservando os bytes físicos originais do `stderr`) + snapshots de `obs_err.jsonl` antes/depois de cada chamada, sem alterar o produto.
  - Valida todas as janelas e fontes físicas via `_assert_exact_observer_error_channels`.
- Preserva 49/49 seletores pytest em ordem exata a r6–r9.

## 3. Repro offline isolado exclusivo B10-3 (`test_t054_suporte_repros_r10.py`, linhas 1–860)

- Não repete os itens 1–4 já aprovados na r9; concentra-se exclusivamente no item 5 (B10-3) em 3 testes isolados:
  1. `test_repro_r10_01_b10_3_nominal_exact_channels_per_call_and_mandatory_exceptions` (`:282–377`): executa a sonda nominal principal (`invalid_config`, `valid_config`, `http_openrouter`) e `gemini_timeout` (`http_gemini_timeout`) nos 4 modos (`clean`, `prep_file`, `write_file`, `write_stderr`), exigindo exceções originais obrigatórias (`EvalConfigError`, `httpx.ReadTimeout`) e verificação por chamada + origem física via `cal_r10._assert_exact_observer_error_channels`.
  2. `test_repro_r10_02_b10_3_negative_controls_oracle_and_mandatory_exception` (`:380–640`): sobre capturas reais de subprocesso, comprova que o oráculo rejeita evento removido em `invalid_config` (com `valid_config` presente), evento removido em `valid_config`, evento HTTP removido, evento duplicado, canal extra/indevido (`stderr` em `prep_file`/`write_file`, JSONL em `write_stderr`, qualquer canal em `clean`), evento físico fora de janela, `error_class` divergente, e o mesmo conjunto no único evento `wire_trace` do `ReadTimeout`; além disso, comprova em subprocesso real que a sonda falha obrigatoriamente quando `EvalConfigError` ou `httpx.ReadTimeout` não é levantada.
  3. `test_repro_r10_03_b10_3_subprocess_sitecustomize_eight_sabotage_arms` (`:643–860`): preserva integralmente os 8 braços reais de sabotagem no subprocesso com `sitecustomize` r10 (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout` × `pre_clone`, `post_clone`), núcleo observado 1 vez (`core_calls == 1` + 1 evento em `boundary.jsonl`/`wire.jsonl`) e rejeição pelo oráculo compartilhado `cal_r10._assert_single_created_identity`.
