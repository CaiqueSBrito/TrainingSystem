# T-050 — Snapshot pré-refatoração

- **Passou**: preservação local do fonte visível ao Git em `apps/api`, `apps/worker`, `packages`, `evals` e `infra`, mais `pyproject.toml` e `uv.lock`, inclusive alterações não commitadas e arquivos novos não ignorados; 300 arquivos regulares. `.env` e arquivos de chaves foram excluídos. Nenhum arquivo de produto foi modificado.
- HEAD de referência: `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`.
- Arquivo privado no host: `~/.local/state/training-system/t050-pre.MO5jUaXJ/fontes.tar.gz`.
- SHA-256 conferido: `b5eb42e9fc6001e32839923811c528c83ee0119dafdee6b3ed4d23518f9b1fd4`.
- RAGAS: **Bloqueado**. O snapshot preserva o lado de código da futura execução de referência, mas não é uma baseline de métricas. Faltam uma corrida antes da mudança em protocolo comparável e autorização financeira própria. Consultar [plano de avaliação](casos-propostos/avaliacao.md).
