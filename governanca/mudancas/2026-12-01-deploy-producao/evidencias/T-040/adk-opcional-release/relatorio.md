# Evidência — T-040: correção mínima de `instrument_google_adk` (ADK opcional)

- **Data:** 2026-12-13
- **Papel / Provedor:** `avaliacao-observabilidade` (`google`)
- **Autorização:** `O3 msg_1257225bf7d5` (`evidencias/T-040/escopo-observability.txt`), dentro de `DEP-OBS-001`
- **Worktree de trabalho:** `/home/caique-brito/orca/workspaces/Training System/T-040-adk-opcional-release` (`HEAD` `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`)
- **Checkout principal (somente leitura):** `/home/caique-brito/Documentos/Caique/Training System` (inferido via `git worktree list`, não modificado)

## Diagnóstico e verificação de baseline

No checkout principal, `packages/observability/src/training_observability/setup.py` continha apenas a alteração já conhecida nas linhas 40–58 (`instrument_google_adk`): remoção do bloco `if instrumentor is None:` com guarda `importlib.util.find_spec("google.adk")` e substituição do default por `instrumentor = GoogleADKInstrumentor()`. Não havia nenhuma nova alteração adicional pelo dono nessa função.

Com essa remoção, quando `google.adk` não está instalado, `configure_observability` (linhas 275–282 do checkout principal) envia `instrumentor=None`, fazendo `None.instrument()` falhar.

A cópia exata do arquivo modificado do checkout principal foi trazida como baseline local nesta worktree, confirmada por SHA-256, e editada de forma cirúrgica exclusivamente em `instrument_google_adk` para restaurar a assinatura `instrumentor: Any = None` e a guarda `if instrumentor is None:` com `importlib.util.find_spec("google.adk")`.

## SHAs (SHA-256)

| Artefato | SHA-256 |
| --- | --- |
| Baseline (cópia exata do `setup.py` modificado do checkout principal) | `30bb41ad7ed6e12a2c24b8f6866b316e44117deb3e40b18d14d0d0827724e304` |
| Pós-patch (`packages/observability/src/training_observability/setup.py` nesta worktree; idêntico ao `HEAD` `6c1df76`) | `b119fc82c15441f915f22dbe4af0eee0162549b5cb87ba90d812991855fae057` |
| Patch unificado (`instrument_google_adk.patch`) | `cb007701806c488c584b91b006b8b5a78b533d29dc5f56589b6a9b800b42e06c` |

## Prova de escopo mínimo do patch

Arquivo de patch: `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-040/adk-opcional-release/instrument_google_adk.patch`

- Contém um único hunk (`@@ -40,12 +40,23 @@`) estritamente dentro de `instrument_google_adk`.
- Preserva integralmente:
  - comportamento com ADK presente;
  - parâmetro opcional `trace_config: TraceConfig | None = None` (inclusive mascaramento de produção);
  - comportamento sem ADK opcional (`return False` sem falhar, com log informativo);
  - erro explícito `RuntimeError` apenas quando `require_adk=True`.
- Não altera `configure_observability`, exporter, defaults, autenticação, logs de privacidade, dependências ou casos de teste.
- `git diff -- packages/observability/src/training_observability/setup.py` nesta worktree contra `HEAD` é vazio.

## Execução de teste pós-patch

- **Caso:** `packages/observability/tests/test_spans_e_adk.py::test_instrument_google_adk_ativa_instrumentor_real_e_trata_ausencia_do_pacote`
- **Execuções:** 1 (apenas após o patch)
- **Ambiente:** `env -i PATH="/usr/bin:/bin" PYTHONPATH="$PWD/packages/observability/src"` (sem `.env`, sem rede externa, `InMemorySpanExporter`, fontes resolvidas em `/home/caique-brito/orca/workspaces/Training System/T-040-adk-opcional-release/packages/observability/src/training_observability/setup.py`)
- **Status:** `Passou` (`1 passed in 0.81s`)
- **Log completo:** `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-040/adk-opcional-release/pytest.txt`

### Casos não executados nesta frente

- `packages/generation/tests/test_observability_t040_llm_privacy.py`: **Não executado** — frente offline paralela ativa em `T-040-T-021-prontidao-offline`; omitido para não duplicar execução.
- Validador da governança (`uv run validar-governanca`): **Não executado** — conforme instrução, Main fará integração, revisão independente (provedor `openai`) e validação completa.

## Notas de integridade

- O checkout principal não foi alterado e nenhum artefato foi copiado para lá.
- A prova T-046 da imagem anterior (`worker:t046-r3-comp`) foi realizada em outro snapshot e **não** alega incorporar esta correção.
