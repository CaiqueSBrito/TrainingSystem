# T-049 — plano pareado após definição dos limiares

2026-12-06 · instrução `msg_29cf24533b0b` · plano materializado, **execução Bloqueado**. Sem inferência, implementação de runner ou alteração dos casos congelados.

`casos.json`, `snapshots.json` e `orcamento-pareado.json` fixam o conjunto, hashes, configurações e contas. `status-atualizado.json` substitui somente o bloqueio inicial de limiar ausente; preserva os registros anteriores. O limiar delegado é decisão válida para o novo par; `thresholds=null` nos resultados antigos permanece intacto.

## Conjunto completo

| Caso, na ordem fixa | Fonte | Tipo | Itens por braço | Faithfulness por braço |
| --- | --- | --- | ---: | ---: |
| CHAT-001 | ciclo_hidrologico.md | flashcard | 3 | 6 chamadas |
| CHAT-002 | fundamentos_criptografia.md | question | 2 | 4 chamadas |
| CHAT-003 | amostragem_vies.md | flashcard | 2 | 4 chamadas |
| Total | dataset geracao 1.0.0 | ambos | 7 | 14 chamadas |

Usar todos os `chat_cases` existentes de `evals/datasets/geracao/dataset.json`, educacionais e sintéticos, conforme a ordem de prova com dados de teste e o planejamento recebido. O JSON do inventário contém SHA-256 do dataset, de cada documento, da especificação canônica de cada caso e da mensagem. Não alterei seu status histórico de rotulagem técnica sem aprovação humana; os 15 `judge_cases` calibram E10 e não são respostas Gemini a reapresentar como geração real. Não são selecionados para este diff. A calibração com rótulos humanos não é alegada.

Cada braço deve entregar exatamente os sete itens previstos e todos os três casos; recusa, omissão, turno incompleto, ausência de fonte ou score impede o par completo. Não excluir caso, substituir item por referência, selecionar o melhor de várias corridas ou repetir para obter sucesso. Parear `case_id:posição_ordinal` de 0 até count−1, na ordem original da captura, sem ordenar respostas por score. As diferenças por posição medem duas gerações para o mesmo pedido; não pressupõem textos semanticamente idênticos.

## Baseline anterior à mudança

Não reutilizar `ragas-run-b647f4ac987c`: só cobre ingestão/consulta. Não reutilizar `faith-c465863f39eb`: é um caso externo isolado, não o conjunto completo, sem os novos limiares/protocolo. Não renomear a configuração atual com flag desligada como fonte pré-T049.

Reconstruir **somente num diretório isolado**, a partir do snapshot comum congelado, os três fontes modificados pela T-049 com bytes anteriores:

| Destino no sandbox baseline | Origem arquivada |
| --- | --- |
| packages/generation/src/training_generation/agents.py | evidencias/T-049/implementacao/agents.py.before |
| packages/generation/src/training_generation/settings.py | evidencias/T-045/correcao-seguranca-r6/antes/packages/generation/src/training_generation/settings.py |
| packages/llm/src/training_llm/retry.py | evidencias/T-049/implementacao/retry.py.before |

As origens existem e seus hashes correspondem ao manifesto G3 `casos-propostos/preservados.sha256`: agents `bbf4298a…`, settings `3c861a60…`, retry `62152145…`, completos em `snapshots.json`. Nenhuma divergência adicional nos fontes de pacote cobertos pelo manifesto. Os três arquivos adicionados pela mudança (`fallback.py`, `input_transport.py`, `routing.py`) ficam ausentes nesse sandbox. Não aplicar reversões na árvore compartilhada nem usar os snapshots mais antigos da T-045 R4: incluiriam outros comportamentos.

O candidato usa os seis fontes atuais, cujos hashes foram fixados no mesmo JSON. Ambos compartilham contratos, prompts, limitações T-045, lock, dependências, versão do Python, recuperação, embeddings, BGE e serviços. O checkout baseline ainda não foi construído/importado/testado: integridade das fontes foi provada, execução anterior à mudança ainda **Bloqueado**. Se a reconstrução exigir alterar os bytes arquivados para funcionar, parar e levar a incompatibilidade ao coordenador; não ajustar a baseline após scores.

## Tratamento e comparabilidade

1. Revalidar a rota exata e o modelo nos catálogos atuais. Exigir `safety_retention=false`, política completa do design e evidência de acesso/compatibilidade da chave, sem inferir acordo BYOK. Atualmente `true`: parar antes de provisionar/ingerir ou realizar a prova. Não escolher outra variante, AI Studio via OpenRouter, modelo, provedor ou nova política.
2. Após desbloqueios, congelar manifesto comum e conferir fontes, corpus, `uv.lock`, prompts, `faithfulness_prompts_sha256`, juiz e versões contra `snapshots.json`. A configuração do juiz é **openrouter/openai/gpt-6.1-sol**, fingerprint `971ac792457900a8fbb8a8919004be7028e5600c53bf52bb88845194c282f099`; nenhuma seleção DeepSeek/T-048. Não modificar temperatura, top_p, seed, prompts ou limite do juiz silenciosamente.
3. Criar Postgres e Qdrant exclusivos desta prova, com dono/corrida e diretório de capturas próprios, sem tocar dados compartilhados. Fazer uma única ingestão genuína dos três documentos e fixar os mesmos IDs/versões, hashes canônicos, chunks, decisões e índice nos dois braços. Registrar BGE e hash da calibração existente. Nenhuma resposta/chunk/vetor fake. A ingestão ainda não existe: determinar localmente o número de chunks antes de qualquer POST; limite 32 chunks, reserva até 64 POSTs (um juiz condicional e um embedding por chunk). Se exceder ou faltar ambiente/calibração, **Bloqueado**, sem aumentar reserva.
4. Fazer a microprova remota uma vez, uma chamada sem retry, com schema InputVerdict e política `only=[google-vertex/global], allow_fallbacks=false, require_parameters=true, data_collection=deny, zdr=true`. Registrar somente modelo, política solicitada, provedor observado, slug somente se retornado, schema/hash, HTTP, latência, ID sanitizado e custo retornado. Não prosseguir se falhar. Não registrar payload, chave ou resposta textual.
5. Rodar baseline CHAT-001, CHAT-002 e CHAT-003, sequencialmente, em sessões novas e na mesma ingestão. Primária Google AI Studio real, snapshot pré-T049. Um POST remoto por tentativa de SDK; qualquer falha real fecha a admissão global antes de nova tentativa. O limite lógico do turno não substitui esse limite HTTP.
6. Rodar candidato na mesma ordem e sessões independentes. **O 503 controlado fica exclusivamente em novo arquivo de teste**, com endpoint primário local para E2/E3/E4/E8; a rota secundária é remota real e fixa. O teste não intercepta embeddings ou E10 nem fabrica respostas bem-sucedidas. Não reutilizar/modificar a fixture congelada que bloqueia toda rede e substitui as duas rotas. Primeiro envio local 503, segundo envio remoto no máximo, SDKs sem retry interno; qualquer erro real para toda a execução. Assim se mede o fallback sob falha controlada, sem alegar indisponibilidade do Google real.
7. Capturar resultados originais reais e contextos E8 em sandbox 0600. Manifestos fixados **fora** dos artefatos vinculam o pedido executado, dataset, count e caso. Sanitizar evidência exportada; os textos necessários ao RAGAS ficam nas capturas privadas autorizadas, sem payloads nos relatórios de rota. Rejeitar artefato sem linhagem/manifesto verificável.
8. Exigir em **cada caso candidato** prova no HTTP e em `provider_attempts`, correlacionada por chamada/etapa: local 503 → rota alternativa, modelo efetivo, provedor real retornado, política enviada, ausência de retry e terminal remoto. Cobrir E2/E3/E4 e cada E8 inicial/reparo executado. Se faltar qualquer prova, não atribuir scores ao fallback. Não inventar slug a partir do nome `Google` retornado. Não deduzir contagem do número de wrappers.
9. Avaliar os três artefatos baseline e depois os três candidatos com o mesmo runner/protocolo revisado, **14 chamadas máximas por braço**, duas por item, admissão HTTP atômica comum à corrida. Sem nova calibração de E10 nesta prova, sem reexecutar histórico. O reparo funcional único existente pode ocorrer somente conforme o fluxo aprovado; erro remoto/SDK/parse fecha imediatamente a admissão. Não repetir corrida ou score. Se não houver sete itens reais em qualquer braço, o conjunto fica incompleto e não se calcula gate de qualidade como se tivesse passado.
10. Comparar por item e por média, registrar IDs próprios dos dois braços, contagem prevista/real de POSTs, todo erro, custo observado se retornado, fingerprints, fontes e evidência efetiva de rota. Congelar artefatos e executar validador; sem commit/deploy/G4.

## Limites de chamadas e estimativa

Para cada caso de n itens: E2/E3/E4 = 3 chamadas; E8 ≤ n alocações + 1 reparo global; E10 ≤ 2; embeddings de consulta ≤ 3. Limite **n+9 POSTs remotos por braço/caso**, incluindo cada requisição real. Para 3/2/2 itens: 12/11/11, total 34 por braço. O ramo candidato admite adicionalmente até 19 POSTs locais de 503. Qualquer emissão extra, retry oculto ou estouro bloqueia no transporte **antes** de enviar, inclusive sob concorrência E2/E3.

| Fase | Limite remoto planejado |
| --- | ---: |
| Setup único | 64 |
| Microprova única | 1 |
| Baseline completa | 34 |
| Candidato completo | 34 |
| RAGAS baseline | 14 |
| RAGAS candidato | 14 |
| Total remoto | **161** |

Total com 503 locais: 180 envios. **Limite efetivo atual: zero**, por preflight bloqueado. Os limites são reservas máximas, não metas de consumo nem permissão para novas tentativas após falha. Reutilizar uma ingestão isolada já verificável reduz setup; não a fabricar para reduzir custo.

Estimativa de cenário: **US$11,50716525**, incluindo reservas, calculada em `orcamento-pareado.json` com 8192 tokens de entrada/2048 de saída por chamada e maiores preços atuais catalogados, incluindo variantes/faixas. Não são contagens medidas ou limites novos impostos ao juiz. A microprova usa estimativa específica US$0,00354925 e saída ≤1536. O modelo Gemini padrão custa US$0,25/1M entrada e US$1,50/1M saída; embedding textual, US$0,20/1M, conforme [preços oficiais do Google](https://aistudio.google.com/docs/pricing). Os GETs de preços Sol, Haiku e embedding de 14:58:01 UTC têm hashes/URLs em `../prova-remota-2026-12-06/catalogo/`.

O runner legado não impõe `max_tokens` explícito ao Sol. O catálogo publica contexto 1.050.000/saída 128.000: o teto natural conservador para as 28 chamadas, ao maior preço catalogado, é **US$1.028,16 apenas de juiz**. A estimativa de cenário não limita cobrança. Impor teto menor de saída requer decisão de parâmetro/protocolo, fingerprint compatível nos dois braços e, se aplicável, calibração; não foi feito. Custo efetivamente observado: **Não se aplica**, sem inferência, nunca estimado como custo retornado.

## Gate definido e lacunas fora do escopo

`limiares-faithfulness.md` foi lido e seu hash fixado. Verificação dos valores: **Passou**. Sem arredondar, para os sete scores de cada braço:

- média aritmética, peso igual por item, baseline ≥0,95 e candidato ≥0,95;
- cada um dos 14 scores ≥0,85;
- média candidato − média baseline ≥−0,02;
- reportar sete diferenças por `case_id:posição`, incluindo negativas.

Relatórios completos que violem qualquer limite são **Falhou**. Artefato/score incompleto, protocolo incompatível, rota sem elegibilidade ou sem prova de uso é **Bloqueado**. Não imputar score. Testes offline não medem qualidade. Sem significância estatística ou prontidão de produção alegadas.

**É necessária extensão fora do escopo atual de T-049** em `evals/runner_geracao.py` e seu harness de prova, pelo papel dono, com autorização e revisão adequadas. Não implementada neste turno:

| Lacuna confirmada no código atual | Trabalho necessário |
| --- | --- |
| `_faithfulness_report` grava `thresholds=None`; comparador agrega por caso, sem o gate novo ou slots pareados | Registrar fonte/hash/versão do protocolo e aplicar os três limites aos sete itens por braço, sem selecionar casos. |
| `_artifact_summary` omite `diagnostics.provider_attempts`, embora diagnóstico permita extras | Vincular hashes e registros sanitizados de transporte/provedor aos artefatos/relatórios; comparar identidade comum e declarar explicitamente a intervenção de rota. |
| Comparador atual só autoriza diferença de reranker e não valida cenário fallback | Extensão aditiva específica do protocolo T-049; não alargar comparabilidade histórica ou reescrever baselines. |
| `_score_entries` do juiz Sol continua após certos erros não transitórios/score inválido | Parar em qualquer falha, impedir novas chamadas, preservar o primeiro erro e marcar restantes Não executado. |
| `RequestAdmission` conta chamadas lógicas; orçamentos RAGAS são por corrida | Ledger HTTP atômico por fase e global, incluindo setup/SDKs; não confundir tentativas locais com POSTs remotos. |
| Não existe harness real pareado pronto com primária local exclusiva e secundária real restrita | Novo arquivo de teste autorizado, sem editar os casos congelados; falha controlada somente no teste e prova separada da rota real. |

Comando já executado uma vez, somente metadados locais, exit 0:

```sh
LITELLM_LOCAL_MODEL_COST_MAP=True UV_OFFLINE=1 uv run --no-sync python governanca/mudancas/2026-12-04-fallback-gemini-openrouter/evidencias/T-049/plano-pareado-2026-12-06/planejar_par.py
```

Não há comando remoto liberado: a sequência depende da rota elegível, do sandbox real e da extensão revisada do runner/harness. O script de planejamento não implementa essas extensões nem emite POSTs. G4 continua **Não executado**.
