# T-050 — Focal pré-refatoração

- Integridade do manifesto `casos.sha256`: **Passou** nos três arquivos, na origem e após integração.
- Pytest offline: **Passou** — 79 casos em 3,04 s no checkout de destino, antes de alterações de produto. São casos de caracterização: a paridade deve passar antes e depois.

```bash
LITELLM_LOCAL_MODEL_COST_MAP=True uv run --offline --no-sync pytest -q \
  packages/llm/tests/test_model_configuration_t050.py \
  packages/generation/tests/test_chat_configuration_t050.py \
  apps/api/tests/test_chat_runtime_configuration_t050.py
```

- RAGAS: **Bloqueado** — não foi identificada baseline comparável e não há autorização financeira própria para esta avaliação. Ver [plano](avaliacao.md).
- Aprovação humana G3: pendente.
