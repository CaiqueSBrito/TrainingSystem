# T-053 — Revisão independente OpenAI da correção dos dois casos G3 e das evidências

Papel revisor da T-053: **openai** (Codex). Você **não** implementou esta tarefa e **não** pode alterar código, casos ou governança: esta é uma revisão de leitura, com veredito e achados.

Leia `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/avaliacao-observabilidade.md`, a tarefa `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/tarefas/T-053.md`, o `delta.md` (EVAL-FIN-001–009), o `relatorio-implementacao.md` e o `relatorio-correcao-casos.md` em `evidencias/T-053/implementacao-google/`.

## Contexto

O humano aprovou literalmente «Aprovo a correção dos dois casos da T-053», estritamente para os dois defeitos do harness G3 descritos na Seção 5 do relatório de implementação:
1. método vinculado instalado em `SyntheticHttpWire.install` (`evals/tests/t053_financeiro_fixtures.py`);
2. falso positivo dos controles negativos no `_e2e_async_handler` do caso integrado (`evals/tests/test_t053_teto_calibracao_deepseek.py`).

G4 não foi aprovado; a corrida paga da T-048, baseline, diff RAGAS, E10 e promoção permanecem bloqueados.

## O que revisar

1. **Aderência ao escopo autorizado:** a correção se limitou aos dois defeitos? Algum caso foi enfraquecido, removido, renomeado, marcado `skip`/`xfail`, ou teve seletor/critério alterado? A contagem de casos e os seletores do mapa de requisitos continuam os mesmos (40 casos)?
2. **Correção técnica:** o wrapper do `install` repassa corretamente `(client, request, *args, **kwargs)` sem mudar a semântica observada (observações sync/async, passthrough loopback, handlers, ledger)? O novo critério de `in_domain` do `_e2e_async_handler` decide pelo contexto efetivamente enviado, devolvendo `verdict = 1` nos controles positivos e `0` nos 6 negativos **sem** tornar o controle negativo incapaz de reprovar contexto deslocado?
3. **Integridade do lançador e dos congelados:** `evals/lancador_teto_calibracao_deepseek.py` continua com SHA-256 `ec0c787282ecde7af7c7789d1a576ecb05fce9009d5df75c42da48d4056347ec`? Os manifestos da T-048 (`SHA256SUMS`, `preservados.sha256`) continuam íntegros? Nenhum arquivo de `packages/`, `apps/`, `infra/`, runners legados, `uv.lock`, `.env`, dataset ou limiar foi tocado?
4. **Evidências:** cada requisito EVAL-FIN-001–009 tem método, status exato (`Passou`, `Falhou`, `Não executado`, `Bloqueado`, `Não se aplica` com motivo) e referência verificável? O resultado bruto da focal confere com os seletores declarados? Há alguma alegação sem evidência, ou status `Passou` onde a prova não foi executada?
5. **Regras duras:** nenhum mock/stub/placeholder em código de aplicação (dublês só dentro dos arquivos de teste), nenhuma dependência nova, nenhuma rede paga, nenhum commit/push.

Você pode reexecutar a focal offline em modo somente leitura do repositório (sem `.env` real, sem credencial, sem rede paga) para conferir o resultado declarado; se não conseguir, registre `Bloqueado` com o motivo em vez de assumir.

## Pode editar

Somente `governanca/mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-053/revisao-openai-correcao-casos.md`, com: veredito (**aprovado**, **aprovado com ressalvas** ou **reprovado**), achados numerados com arquivo e linha, status por requisito e o que você executou de fato.

## Não pode

Alterar código, casos, fixtures, manifestos, `T-053.md` ou qualquer outra tarefa; aprovar gate; habilitar corrida paga; commit, push, merge, deploy ou operação destrutiva.

## Pronto quando

O relatório de revisão existe com veredito explícito e achados rastreáveis a arquivo/linha, distinguindo o que você verificou do que não pôde verificar.

## Adendo desta rodada (obrigatório)

O relatório `relatorio-correcao-casos.md` declara, além dos wrappers do Achado #1 e da extração de `question`/`context` do prompt no Achado #2, dois ajustes adicionais na fixture:
(a) `_ORIG_SOCKET_*` guardado em nível de módulo, para que `install_offline_network_guard(monkeypatch, allow_loopback=True)` não herde o bloqueio `allow_loopback=False` da fixture `autouse` `_offline_guard`;
(b) dimensão de afinidade por documento (`0.05`) em `make_dataset_aligned_embedding_vector`, para eliminar empate `0.0` no `top_k=3` do Qdrant.

Julgue explicitamente, com arquivo e linha, se cada um desses dois ajustes:
1. está **dentro** da correção aprovada (isto é, é condição necessária para que os dois defeitos fiquem verdes) ou extrapola a autorização humana «Aprovo a correção dos dois casos da T-053»;
2. **enfraquece** a cobertura: o guard offline continua barrando tráfego externo real? A afinidade `0.05` apenas desempata, sem tornar o controle negativo incapaz de recuperar contexto deslocado (ou seja, o controle negativo ainda reprovaria se o lançador/pipeline regredisse)?

Conclua se os hashes G3 podem ser substituídos pelos novos
(`71a207285e97b1220bf118562afcceef226b4e3f8567c4c1e20686b090486e29` para `evals/tests/t053_financeiro_fixtures.py`,
`dfed63586f03e882e3ade8bc8699088e7aace42e174ad747e73de0d647d8c588` para `evals/tests/test_t053_teto_calibracao_deepseek.py`)
no frontmatter de `T-053.md`, ou se alguma alteração deve ser revertida antes disso. Você não edita `T-053.md` nem `casos-g3.sha256`.

### Achado #3 (decisão humana pendente — não altere o caso)

Após a correção, `test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports` alcançou a linha 323, `assert len(gemini_judge_obs) >= 11`, que falhou com `3 >= 11`: a triagem determinística real do `training_ingestion` só aciona o juiz semântico (`generateContent`) nos trechos suspeitos (3 dos 11 chunks do corpus `ressalvas`).

Avalie a proposta de oráculo derivado (sem número arbitrário, sem `>= 1` nem `== 3` fixos): o caso calcula, com a própria triagem determinística real aplicada aos chunks do corpus, quantos trechos são suspeitos, e exige
`len(gemini_judge_obs) == trechos_suspeitos_calculados` **e** `trechos_suspeitos_calculados >= 1`, preservando `len(gemini_embed_obs) >= 17`, `len(deepseek_obs) >= 24` e a conciliação por envio (reserva durável `admitted` antes de cada resposta, `authorization_id` correto). Diga se esse oráculo preserva a intenção original do caso (cobrir o juiz de ingestão no caminho real) sem enfraquecê-lo, ou proponha oráculo melhor. **Não implemente**: a mudança da asserção depende de nova autorização humana.
