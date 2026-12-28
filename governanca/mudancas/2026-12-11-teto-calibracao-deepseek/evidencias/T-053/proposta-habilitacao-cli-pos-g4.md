# Proposta de habilitação operacional CLI — não aplicada

2026-12-12. Estado: **aguardando autorização humana**. Nenhum código ou caso aprovado alterado; nenhuma inferência executada. O G4 literal «Aceito a T-053 (G4), pode continuar» permanece histórico e válido para a proteção offline provada. Não significa proteção operacional pronta para calibração paga.

## Diagnóstico

Lacuna funcional da CLI entregue, não barreira financeira a remover: `evals/lancador_teto_calibracao_deepseek.py:1818–1834` contém recusa temporária incondicional `paid_run_not_authorized_under_t053`. O único despacho da CLI para `run_guarded_calibration` força `reconcile_only=True` (1836–1846). Não existe flag operacional que alcance a calibração real.

O núcleo público existe em `run_guarded_calibration` (1477–1489). O caminho real (1632–1675) instala `GuardSession` antes de importar runner/SDK, proíbe histórico anterior, valida candidato e fixa `safe_retriever`. Importar essa função manualmente não é o caminho operacional CLI aprovado: não será usado como contorno.

## Diff mínimo proposto, NÃO aplicado

```diff
--- a/evals/lancador_teto_calibracao_deepseek.py
+++ b/evals/lancador_teto_calibracao_deepseek.py
@@
-    if not args.reconcile_only:
-        # Sob a tarefa T-053 (pré-G4 e sem autorização específica de corrida paga), o caminho
-        # operacional recusa habilitar despesas reais.
-        pricing = _load_and_validate_pricing_table(args.pricing_table)
-        result = _blocked_result(
-            output_dir=args.output_dir,
-            reason_code="paid_run_not_authorized_under_t053",
-            budget_cap_usd=CAP_USD,
-            charged_usd=Decimal("0"),
-            actual_usd=Decimal("0"),
-            retained_usd=Decimal("0"),
-            pricing_table=pricing,
-            mode="calibrate",
-            run_id=f"t053-{uuid4().hex[:12]}",
-        )
-        print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
-        return 2
-
     result = run_guarded_calibration(
@@
-        reconcile_only=True,
+        reconcile_only=args.reconcile_only,
```

Preservar integralmente isolamento em subprocesso (1788–1816), limpeza de ambiente, guarda, ledger, exclusividade, anti-reset, tabela vinculante, limites operacionais, teto US$ 5, reservas antes de envio, retenção, conciliação, ausência de retries DeepSeek e teardown. Nenhuma alteração em runner, dataset, prompt, modelo ou casos G3 existentes. Implementação pelo papel dono e revisão independente; autorização humana não é inferida do diff.

## Pacote numérico recomendado, NÃO aprovado

| Operação | Envios máximos | Entrada máxima por item/envio | Saída máxima | Timeout por chamada |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek RAGAS | 48 | 1.048.576 tokens | 2.048 tokens | 60 s |
| Gemini juiz ingestão | 3 | 1.048.576 tokens | 65.536 tokens incluindo thinking | 60 s |
| Gemini embedding documento | 22 | 8.192 tokens | sem geração | 60 s |
| Gemini embedding consulta | 6 | 8.192 tokens | sem geração | 60 s |

Total máximo: **79 envios**. Prazo global proposto: **5.040 s (84 min)**, calculado como 79 × 60 s + 300 s para preparação local; proposta de engenharia, não prazo oficial. Toda tentativa física consome envio e reserva. Não há margem autorizada automaticamente para retomadas; se o runner tentar exceder contagem, bloquear, sem alterar casos ou ampliar teto. DeepSeek zero retries; SDK Gemini já tem uma tentativa no sandbox (`runner_ressalvas.py:1835–1839`); retries de ingestão não ganham orçamento extra.

Contagens se apoiam no traçado offline aceito: 3 suspeitos, 28 embeddings, 48 DeepSeek. Separação proposta 22 documentos + 6 consultas corresponde a duas passagens pelos 11 chunks e seis consultas. É envelope estrito para falhar fechado; não garantia de conclusão. Conferir a separação no traçado do worker durante a prova CLI offline antes de submetê-la como fato operacional.

Fontes oficiais consultadas:
- [DeepSeek/Sail catálogo](https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints): entrada US$ 0,026/milhão, saída US$ 0,26/milhão, cache read US$ 0,0013/milhão; contexto 1.048.576, saída máxima anunciada 384.000, entrada separada nula. Usar contexto total como majorante conservador, não anunciar como máximo separado do provedor.
- [Gemini 3.1 Flash-Lite limites e tarifas](https://aistudio.google.com/docs/models/gemini-3.1-flash-lite): entrada 1.048.576, saída 65.536; texto US$ 0,25/milhão entrada e US$ 1,50/milhão saída incluindo thinking. Modelo efetivo local confirmado por `ModelSettings.from_env`: `gemini/gemini-3.1-flash-lite`, timeout 60 s. Cliente não fixa max_tokens no payload (`training_llm/__init__.py:240–251`); não introduzir silenciosamente limite novo para obter reserva menor.
- [Gemini Embedding 2](https://aistudio.google.com/docs/models/gemini-embedding-2): entrada 8.192, texto Standard pago US$ 0,20/milhão; dimensão atual 3.072 preservada.

Cálculo conservador de catálogo sem cache/desconto: DeepSeek **US$ 1,334181888**; juiz Gemini **US$ 1,081344**; embeddings **US$ 0,0458752**; total **US$ 2,461401088**. Não é custo observado nem prova final de tabela vinculante. Thinking Gemini já está incluído na tarifa de saída: não duplicar essa parcela; demonstrar limites de reasoning/adicionais na tabela antes de execução. Não presumir adicionais gratuitos, tier gratuito ou tarifas efetivas sem prova.

Teto agregado aprovado permanece **US$ 5**, incluindo todos os envios Gemini/DeepSeek e tentativas. Snapshot de saldo: conta OpenRouter **US$ 4,364607685**, chave **US$ 1,445259**; parcela DeepSeek calculada cabe com margem de **US$ 0,111077112**. Valores exigem revalidação imediatamente antes; não elevar limite da chave. Cotas, tier e saldo Gemini efetivos ainda **Bloqueado**.

## Casos novos de aceitação CLI para autorização/G3

Propostos somente; escrever em arquivo novo de teste, sem tocar os casos congelados. Dublês exclusivamente em teste, inclusive transportes externos.

1. **CLI-01 — despacho real:** chamar `main` na entrada pública operacional, com argumentos completos, em subprocesso; observar fase `calibrate` no runner real e não `reconcile`, preservando isolamento e ausência de rede paga por transporte sintético restrito ao teste.
2. **CLI-02 — reconciliação:** `--reconcile-only` alcança somente conciliação, zero chamadas externas e nenhum runner/calibração, mantendo idempotência.
3. **CLI-03 — guarda pré-bootstrap:** tentativa externa feita durante import/inicialização é bloqueada; env/proxy sensíveis não vazam do processo pai e não há saída secreta.
4. **CLI-04 — parâmetros financeiros:** tabela/limites ausentes, inválidos, fixtures operacionais, vencidos ou cap > US$ 5 bloqueiam antes de qualquer envio. Testar via CLI, não somente função.
5. **CLI-05 — fluxo positivo completo:** subprocesso CLI com sandbox real descartável e transportes sintéticos nos testes executa a única calibração, obtém controles aprovados e prova relação um-a-um entre envio, reserva durável pré-I/O e liquidação. Conferir 3 juízos, 22 embeddings documento, 6 consulta e 48 DeepSeek; divergência bloqueia consolidação do pacote numérico, não ajustar casos antigos automaticamente.
6. **CLI-06 — teto/exaustão:** envelope insuficiente, máximo de cada operação e prazo excedido impedem próximo envio; incluem Gemini, não apenas DeepSeek. Retenção sob timeout/429/503 sem nova chamada/fallback.
7. **CLI-07 — corrida única:** segunda execução e execução concorrente bloqueiam sob a mesma raiz histórica; não resetar ledger. Reconciliação posterior não habilita outra calibração.
8. **CLI-08 — restrições/cleanup:** modos baseline/diff/evaluate, modelo Sol e troca de rota recusados; sandbox privado removido em sucesso/falha, recursos compartilhados preservados. Relatórios sanitizados, sem promoção ou sobrescrita histórica.

Critério de entrega: prova offline CLI única depois da autorização dos novos casos, revisão de outro provedor e validador. Nenhuma execução paga como parte desta correção. Autorização operacional final exige pacote numérico aprovado, tarifas/tetos vinculantes e cotas/elegibilidade reais revalidadas. O aceite histórico offline T-053 não é reescrito ou apagado.
