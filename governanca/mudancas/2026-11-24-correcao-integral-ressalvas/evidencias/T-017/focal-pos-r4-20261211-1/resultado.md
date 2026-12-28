# T-017 — entrega parcial para revisão Google

Data: 2026-12-11. Autor OpenAI, papel rag-backend, dispatch `ctx_8b2700faf974`, tarefa Orca `task_ff6c12651dcf`.

O observador diagnóstico externo está preparado e sua verificação offline **Passou**. Revisão independente: **Não executado**; nenhuma chamada real de `only_suspects` foi admitida. A focal do corpus está **Bloqueado** antes da sonda: falta evidência de saldo/limite financeiro disponível da chave Gemini usada pelo juiz fixado. R4 continua **Falhou** e EVAL-INT-001 não foi fechado.

## Snapshot e configuração

O tar `../preflight-integrada-2026-12-04/snapshot-codigo.tar.gz` foi extraído em diretório novo exclusivo `/tmp/t017-focal-pos-r4-jotl1qzm/snapshot`. SHA-256 `4ce56d5c2e266c4045badd7c8c721c903ad5217a7a21f40027da010474944a2a`: **Passou**; os 301 hashes de `inventario.json:source_hashes` foram conferidos antes e depois, sem divergência. Não se usaram os fontes atuais do checkout no lugar do tar. O import `training_llm` veio dessa cópia.

Modelo `gemini/gemini-3.1-flash-lite`, `LLM_RETRY_ATTEMPTS=1`, timeout 60 s, configuração e prompt idênticos ao manifesto R4: SHA-256 de config `747a099d8ce2f8b583c3033525a4891bd6b03a561d6153fdebfceaa4300cc0c7`, de prompt `f5bc96d196b183c1093b62d7352755e3098ffaac8e1fe754801e6e3414f3973f`. Nada foi alterado em produto, casos, modelos, prompts, limiares, `.env` ou frontmatter. A cópia não recebeu `.env` nem credenciais exportadas. As credenciais foram lidas do `.env` local apenas em memória para GETs de metadados; preservação do arquivo conferida em memória, sem registrar hash de segredo.

## Observador entregue

`t017_observer.py` é um plugin externo, carregado explicitamente com `-p t017_observer`; não existe dentro do snapshot e não intercepta o cliente nem o transporte. O hook `pytest_runtest_makereport` observa somente o nodeid exato de `only_suspects`, depois do hook de pytest. Em exceção, grava apenas `exception_type`, `kind`, `status_code`, `retryable`, `node`, `utc`. Sem mensagem, argumentos, locals, traceback, context, cause, prompt, resposta, conteúdo ou credenciais. HTTP ausente/inválido vira null, retryable não booleano vira null, kind fora da lista explícita vira null; nenhum diagnóstico é inferido. Não faz requisição, retry ou alteração do resultado do teste. Exige arquivo novo e protege a saída com modo 0600.

`test_observer_offline.py` verificou o hook real com três falhas sintéticas independentes, rede bloqueada, plugins automáticos desativados e ambiente por lista branca sem credenciais. Conferiu HTTP 503/true, ausência de HTTP, atributos hostis e exclusão de sentinel em mensagem/local/causa; também recusou arquivo existente sem acrescentar registros. Cada subprocesso pytest sintético retornou 1, como esperado; isso é teste de diagnóstico, não falha nem sucesso de produto. Resultado integral em `verificacao-observador-offline.json`. A verificação foi executada inicialmente no terminal e repetida para persistir a evidência após correção apenas da contagem de campos no docstring; ambas **Passou**, zero inferências.

Comando da verificação offline, executado da raiz do projeto:

```bash
.venv/bin/python governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017/focal-pos-r4-20261211-1/test_observer_offline.py
```

A integração futura deve usar `PYTHONPATH` com o diretório deste plugin, o snapshot e seus `src`; `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `PYTHONDONTWRITEBYTECODE=1`, `LITELLM_LOG=ERROR`, `LLM_RETRY_ATTEMPTS=1`, `--tb=no`, `-p no:cacheprovider`, `-p t017_observer`, `--t017-diagnostics` apontando para arquivo novo, `--junitxml` e `--basetemp` em outra pasta exclusiva. Nó único de (a): `packages/ingestion/tests/test_indexing.py::test_ING_INJ_002_real_judge_only_suspects`. Não executar até a revisão independente exigida na entrada humana de 2026-12-11. Um plugin diagnóstico não substitui o mecanismo externo de admissão/custo ainda necessário antes de cada chamada paga.

## Metadados e bloqueio financeiro anterior à inferência

`preflight_metadata.py` fez exatamente dois GETs autenticados, sem redirects, transporte sem retries, timeout finito de 20 s. Ambos retornaram HTTP 200. Não houve POST, sonda de inferência ou teste real; HTTP 200 de metadados não satisfaz a pré-condição da sonda. Respostas persistidas por lista branca em `preflight-metadata.json`.

- OpenRouter `/api/v1/key`: limite US$ 2, uso US$ 0,554741, restante US$ 1,445259 na consulta. Esse saldo não é saldo da chave Gemini; o juiz da R4 usa `gemini/`, sem fallback. Não se mudou a rota para gastar esse crédito.
- Gemini `v1beta/models/gemini-3.1-flash-lite`: entrada máxima 1.048.576 tokens, saída máxima 65.536, versão `3.1-flash-lite-05-2026`. Os metadados consultados não retornam saldo, crédito ou limite financeiro disponível da chave. Não há comprovação de saldo Gemini nem de um compromisso financeiro cobrindo a reserva.

Tarifa Standard consultada em [preços oficiais Gemini](https://aistudio.google.com/docs/pricing#gemini-3.1-flash-lite): US$ 0,25 por milhão de tokens de entrada de texto e US$ 1,50 por milhão de saída, incluindo thinking. A configuração R4 não fixa `max_tokens`; o limite de 512 caracteres da razão no schema não limita o transporte nem thinking. Preservando os parâmetros, uma reserva conservadora de todo o limite de entrada/saída é US$ 0,360448 por chamada. Vinte reservas simultâneas seriam US$ 7,208960; não é estimativa de gasto real e não é por si só veto ao corpus sequencial, pois reservas podem ser reconciliadas após cada uso observado. Pode-se futuramente obter limite de entrada mais preciso sem alterar o caso, mantendo o máximo de saída; isso não resolve a ausência de saldo do provedor efetivo.

O coordenador determinou: “Antes de admitir cada chamada reserve o pior custo com tarifas atuais e max tokens”; “Se houver erro sem usage/custo, conserve a reserva”; “Sem evidência para limitar gasto, pare e reporte antes de inferência” (mensagem `msg_172589dab60d`). A preparação parou nesse ponto. Não se presume crédito Gemini a partir do orçamento humano de US$ 5 ou do crédito de outro provedor.

| Item | Status | Evidência/motivo |
| --- | --- | --- |
| Snapshot, hashes e fingerprints | Passou | `preflight-metadata.json` e inventário fixado |
| Observador, verificação offline | Passou | `verificacao-observador-offline.json` |
| Revisão Google do observador | Não executado | Entrega parcial para despacho pelo coordenador |
| Sonda mínima de inferência | Não executado | Bloqueio financeiro anterior à admissão |
| (a) `only_suspects` real | Bloqueado | Falta revisão do observador e admissão financeira |
| (b) nó real do corpus | Bloqueado | Saldo/limite financeiro Gemini não comprovado |
| JUnit e JSON de juiz desta focal | Não executado | Nenhum teste real foi lançado; não há resultado a fabricar |
| RAGAS | Não executado | Fora do escopo autorizado |

O nó (b) autorizado continua sendo `packages/ingestion/tests/test_indexing.py::test_ING_INJ_001_each_r3_case_with_configured_real_judge`: percorre os vinte casos, incluindo A04/A08 e os dezoito anteriormente concluídos. Nenhum recorte silencioso para dois casos, nova execução da suíte de 572 nós ou conclusão por soma foi feito.

Custo de inferência observado e acumulado nesta retomada: **US$ 0**, pois nenhuma inferência foi enviada. Reservas de falhas sem usage: **US$ 0**, pois não houve chamada admitida. Isso não é atribuir custo zero a uma falha de provedor: não existe tal tentativa nesta entrega. O ledger está em `preflight-metadata.json:budget`.

Próximo passo do coordenador: revisão Google deste observador e comprovação do saldo/limite financeiro Gemini aplicável à chave, ou decisão humana específica sobre a limitação financeira sem trocar a rota. Depois, preparar admissão/reserva e captura de usage reais, sonda 200 antes de cada execução, pasta nova, JUnit, JSON integral e custo acumulado; parar na prova conclusiva ou no teto. Sem commit, push ou deploy. Nenhuma aprovação humana foi simulada.
