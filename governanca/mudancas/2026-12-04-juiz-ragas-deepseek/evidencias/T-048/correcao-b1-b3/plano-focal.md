# Plano focal — correção B1/B2 e análise B3

Autorização: despacho `ctx_83b766ed9db9`, correção pedida após revisão Anthropic `ctx_03fab280dbeb`. Casos congelados e provas anteriores não serão alterados. Este complemento é parte da correção autorizada, não uma nova aprovação G3 ou G4.

Uma execução após corrigir, explicitamente com catálogo LiteLLM local e sem gravação de bytecode:

```sh
PYTHONDONTWRITEBYTECODE=1 LITELLM_LOCAL_MODEL_COST_MAP=True uv run --no-sync pytest -q governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos/test_t048_juiz_ragas.py governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/correcao-b1-b3/test_t048_b1_b3.py --tb=short
```

O alvo congelado prova regressão Sol/E10, schema/política/limites/identidade. O complemento usa os snapshots públicos reais para conferir o vínculo de modelo/slug/provider_name/ZDR e seus hashes, e substitui apenas HTTP para conferir correlação por ID normal/hostil/ausente, bloqueio de provedor divergente e custo retornado/zero/ausente nos dois runners. Também captura o POST real da cadeia RAGAS/Instructor/LiteLLM para verificar `usage.include=true`, já acrescentado pelo SDK instalado. Respostas de teste permanecem restritas ao arquivo de teste; não comprovam acesso/qualidade/custo remoto. Fixtures bloqueiam DNS, sockets e HTTP síncrono; sem chamadas externas durante pytest.

Os GETs de catálogo públicos anteriores são separados desta prova, sem credencial ou POST, e seus bytes/horários/hashes estão em `catalogo/`. Não demonstram disponibilidade, inclusive porque o status observado é -5 e o uptime recente é zero na entrada ZDR. Conferir hashes G3/protegidos antes/depois, registrar snapshot do código, stdout/stderr/exit code e validador. Nenhum novo retry, `.env`, dependência, commit, deploy ou promoção.
