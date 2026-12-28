# T-044 — focal dos contratos R2-15 após retomada

Autor efetivo OpenAI/GPT-6.1 Sol, fallback autorizado do papel arquiteto, Orca `ctx_0d4d9aa8daaa` (`task_bd0b61df9c64`), handoff `msg_7f3acd998ae9`. Worktree seletivo `T-044-contratos-release` sem `.env`. Retomada única por «Continue» após 21:50 UTC−03:00, sob a mesma dispensa temporária. Não é aprovação G3/G4.

## DEP-LGPD-001 — R2-15 (modelos, prova parcial)

**Passou**, execução única, exit 0. `ErasureRequest` exige `current_password` string estrita; `ErasureAccepted` exige UUID e literal `cleanup_pending`, sem default. Ambos usam o contrato base fechado; `__init__.py` acrescenta exports sem remover os existentes. Prova não cobre HTTP 202/no-store, sessão/CSRF, reautenticação, SQL, fila, Qdrant nem OpenAPI real.

```console
$ env PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONPATH="$PWD/packages/contracts/src" '/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python' -m pytest packages/contracts/tests/test_erasure_contracts_t044.py
============================= test session starts ==============================
platform linux -- Python 3.13.18, pytest-9.2.0, pluggy-1.7.0
rootdir: /home/caique-brito/orca/workspaces/Training System/T-044-contratos-release
configfile: pyproject.toml
collected 56 items

packages/contracts/tests/test_erasure_contracts_t044.py ................ [ 28%]
........................................                                 [100%]

============================== 56 passed in 0.19s ==============================
```

`sha256sum -c contratos-g3.sha256`: **Passou**, 2/2, exit 0. SHA-256 verificados: teste `93055d6c7d133729fb4d3fbfa70012b17d26873afa3a0c0859082c50fef6b95c`; manifesto `b2ab767382ca1cd4aeee13e722ab25722dddcafa5424de0438df668896a3f3c9`; candidato `erasure.py` `698c2d529acfbb058c2c322e84d5c55a102f0fc6b8976822906793a81a27e607`; `__init__.py` no candidato `e6f351dd5819dd6119613b17e468b2db558e76d84173f162fbe968c4657c7778`.

## Validador do snapshot parcial

**Falhou** (exit 1). O executor observou os mesmos três erros antes e depois da implementação. A tentativa inicial de `uv run --no-sync validar-governanca` no worktree sem ambiente próprio ficou **Bloqueado** por entrypoint ausente (exit 2); a execução via ambiente existente concluiu com a saída abaixo. Isso não é falha do validador da árvore completa; o baseline na árvore completa havia passado.

```text
governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-044.md: evidência de DEP-LGPD-001: evidencias/T-044/reavaliacao-infra-g3-release.md não existe na pasta da mudança
governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-044.md: evidência de DEP-LGPD-001: evidencias/T-044/retomada-dispensa-release.md não existe na pasta da mudança
governanca/mudancas/2026-12-01-deploy-producao/tarefas/T-044.md: evidência de DEP-LGPD-001: evidencias/T-044/retomada-dispensa-release.md não existe na pasta da mudança
governança: 3 erro(s)
```

Handoff de interface, não implementação SQL: `0009 → 0008`; `public.erase_document(text, uuid, text, text) → uuid`, `public.erase_owner(text, text) → uuid`, recibo imutável e limites da ADR-0020 §6.1. Nenhuma configuração de tentativas aprovada ou incorporada.

## Revisão independente e integração seletiva

Google/Antigravity `ctx_35e70f4f7d98` (`task_8d48be7d495e`, mensagem `msg_6eaf1dac5d8e`): **Passou** por inspeção dos modelos e três linhas de export. Zero achados bloqueantes; um informativo em `erasure.py:14`: `StrictStr` valida tipo, mas não torna o valor secreto para serialização. A API T-044 não pode registrar `current_password`, instâncias/dumps de `ErasureRequest`, corpos brutos ou detalhes de validação que contenham a senha. A revisão não cobriu rotas, autenticação, fila, Qdrant, migração ou ambiente operacional e não repetiu a focal.

Integração no checkout principal restrita a `packages/contracts/src/training_contracts/erasure.py` e às três linhas revisadas em `__init__.py`. Diferenças alheias em contratos, casos/manifestos, CI/Dockerfiles e migrações preservadas. Nenhuma focal reexecutada nem G4 atribuído.

Validador após integração na árvore completa: **Passou**, `uv run --offline --no-sync validar-governanca`, exit 0, saída `governança OK: 16 mudança(s), 56 tarefa(s), 65 requisito(s) na spec viva`. O **Falhou** do snapshot parcial permanece registrado separadamente.
