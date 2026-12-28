# T-053 — Corrigir os dois defeitos do harness G3 e reprovar a focal offline

Papel `avaliacao-observabilidade`, Google/Antigravity. Leia `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/avaliacao-observabilidade.md`, a tarefa `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/tarefas/T-053.md`, o `delta.md` (EVAL-FIN-001–009) e o relatório `evidencias/T-053/implementacao-google/relatorio-implementacao.md` (Seção 5).

## Autorização humana desta rodada

O humano aprovou literalmente: «Aprovo a correção dos dois casos da T-053». A autorização é **estrita** aos dois defeitos do harness G3 descritos na Seção 5 do relatório de implementação. Nenhum outro arquivo congelado, caso, seletor, limiar, contrato observável ou requisito pode mudar. G4 continua **não aprovado**.

## O que fazer

1. **Achado #1 — método vinculado em `SyntheticHttpWire.install`** (`evals/tests/t053_financeiro_fixtures.py`, ~linhas 415-417): `monkeypatch.setattr(httpx.Client, "send", self._sync_send)` instala um *bound method* na classe, de modo que `httpx.Client.send(req, ...)` chama `self._sync_send(req, ...)` sem o argumento `client`. Correção mínima: embrulhar `self._sync_send` e `self._async_send` em funções simples que recebam `(client, request, *args, **kwargs)` e repassem para o método da instância. Não altere a semântica observada pelos casos (observações, passthrough loopback, handlers, ledger).
2. **Achado #2 — falso positivo nos controles negativos do handler sintético** (`evals/tests/test_t053_teto_calibracao_deepseek.py`, ~linhas 231-241, `_e2e_async_handler`): a decisão `in_domain` inspeciona `json.dumps(body["messages"])` inteiro, e os prompts RAGAS `context_precision_with_reference` / `context_recall` incluem o campo `reference` com os termos esperados do caso, fazendo o controle negativo casar. Correção mínima: decidir `in_domain` apenas pelo trecho de **contexto** efetivamente enviado (ou equivalente que comprove que o documento deslocado não está no contexto), de modo que controles positivos devolvam `verdict = 1` e os 6 controles negativos devolvam `verdict = 0`. Não relaxe o caso nem o critério de aprovação da calibração: o controle negativo continua tendo de reprovar quando o contexto for realmente deslocado.
3. Não enfraqueça, não remova, não marque `skip`/`xfail` nem renomeie nenhum caso. O número de casos coletados (40) e os seletores do mapa de requisitos do relatório devem permanecer os mesmos.
4. **Não edite** `evals/lancador_teto_calibracao_deepseek.py` salvo se a correção revelar defeito real do lançador; nesse caso, pare e reporte o achado antes de mudar o produto, com evidência.

## Prova

Reexecute a focal **completa** offline, nas mesmas condições do relatório anterior (sem `.env` real, sem credencial, sem rede paga; `PYTHONDONTWRITEBYTECODE=1`, `LITELLM_LOCAL_MODEL_COST_MAP=True`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, PostgreSQL/Qdrant descartáveis em loopback, traceback suprimido se houver risco de dado sensível):

```sh
python -m pytest -v --tb=no evals/tests/test_t053_teto_calibracao_deepseek.py
```

Registre o comando efetivo, o resultado bruto (`N passed, M failed`) e o mapa por requisito EVAL-FIN-001–009 (seletor → status → referência), com os status exatos `Passou`, `Falhou`, `Não executado`, `Bloqueado`, `Não se aplica` (com motivo). Confira também, a partir da raiz do repositório, `SHA256SUMS` e `preservados.sha256` da T-048 antes e depois (devem continuar intactos) e informe os **novos** SHA-256 dos dois arquivos de caso corrigidos e do `lancador` (que deve permanecer `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec`).

A corrida paga da T-048, baseline, diff RAGAS, E10 e promoção continuam `Bloqueado` / `Não executado`; a prova offline não os substitui.

## Pode editar

Somente os dois arquivos de caso citados (`evals/tests/t053_financeiro_fixtures.py`, `evals/tests/test_t053_teto_calibracao_deepseek.py`) e um novo relatório `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/implementacao-google/relatorio-correcao-casos.md`.

## Não pode

Alterar `T-053.md`, o manifesto `casos-g3.sha256`, artefatos congelados da T-048, runners legados, `packages/`, `apps/`, `infra/`, `uv.lock`, `.env`, credenciais, modelos, prompts, limiares ou dataset. Sem mock/stub/placeholder em implementação. Sem rede paga, sonda paga ou chamada externa de inferência. Sem suíte ampla, commit, push, merge, deploy ou operação destrutiva. Não revise o próprio trabalho (a revisão é OpenAI).

## Pronto quando

Os dois defeitos estão corrigidos com a mudança mínima, a focal completa foi reexecutada offline e seu resultado está registrado por requisito no novo relatório, com caminhos exatos, SHA-256 e bloqueios. Reporte ao coordenador o resultado e qualquer caso que continue vermelho, sem ajustar o caso para esconder falha.
