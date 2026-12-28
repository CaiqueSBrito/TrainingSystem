# T-049 — proposta de revisão sem Vertex

2026-12-11 · Papel: requisitos · Natureza: planejamento, não aprovação nem prova de inferência.

## Ordem humana e alcance

Ordem literal do humano, registrada em `tarefas/T-049.md:51`:

> Não iremos usar a Vertex AI de fallback, usaremos a chave do Openrouter

A exclusão abrange Vertex como provedor subjacente do OpenRouter, não apenas acesso direto ao Vertex. `OPENROUTER_API_KEY` autentica no intermediário; não determina o provedor que recebe os dados. A chave OpenRouter não torna `google-vertex/global` admissível. A ordem decide a exclusão de Vertex; não decide relaxar ZDR, trocar Gemini, ampliar orçamento ou substituir casos aprovados.

Este documento propõe a revisão de RAG-RES-002 da mudança aberta; não incorpora requisito na spec viva, não sobrescreve proposta/delta/design/tarefa e não altera casos, manifestos ou evidências históricas. Não cria biblioteca, serviço, modelo ou política de retenção nova. Os gates originais continuam fatos históricos, sem extensão automática para o novo escopo.

## Conflito rastreável

| Requisito | Fonte canônica/histórica | Conflito com a ordem atual |
| --- | --- | --- |
| RAG-RES-002 | `delta.md:13-17` | Exige uma rota Google Vertex com retenção zero; a exclusão torna essa escolha incompatível. |
| RAG-RES-002 | `design.md:6` | Fixa `google-vertex/global`; manter apenas a chave OpenRouter não resolve o conflito. |
| RAG-RES-002 | `proposta.md:31` | Aponta Vertex como candidata do catálogo ZDR; precisa ser substituída na revisão futura, não reinterpretada como elegível. |
| RAG-RES-001/002 | `tarefas/T-049.md:27-34,48-51` | Escopo proíbe alteração dos casos congelados e do runner RAGAS; a autorização anterior de prova não libera nova política nem extensão do runner. |

Caminhos relativos nesta proposta partem de `governanca/mudancas/2026-12-04-fallback-gemini-openrouter/`, salvo caminhos iniciados por `evals/` ou `packages/`.

O contexto de investigação somente leitura recebido informa que `google-ai-studio`, `google-ai-studio/priority` e `google-ai-studio/flex` oferecem o mesmo Gemini, mas não satisfazem ZDR estrito; Vertex apresenta `safety_retention=true` e, independentemente disso, foi excluído pelo humano. Este documento não efetuou nova consulta ao catálogo nem inferência. O plano histórico já exige `safety_retention=false` em `evidencias/T-049/plano-pareado-2026-12-06/plano.md:38`.

Consequência para RAG-RES-002: não há rota não-Vertex comprovadamente elegível no material recebido; a prova remota permanece **Bloqueado** e o fallback deve permanecer desabilitado. Presença no catálogo, nome comercial, chave válida, `zdr=true` e `data_collection=deny` isolados não comprovam ausência de retenção de segurança, acesso da chave, autorização de transferência ou compatibilidade de schema.

## Redação proposta — somente para aprovação futura

### RAG-RES-002 — Rota não-Vertex elegível e auditoria por tentativa

QUANDO uma chamada Gemini do chat preparar o uso da rota secundária, o sistema DEVE permitir envio pelo OpenRouter com `OPENROUTER_API_KEY` somente a uma rota não-Vertex explicitamente identificada e comprovadamente elegível para o mesmo `google/gemini-3.1-flash-lite`, com retenção zero estrita inclusive sem retenção de segurança, parâmetros e schema exigidos, `zdr=true`, `data_collection=deny`, `require_parameters=true` e `allow_fallbacks=false`, bloqueando o envio e mantendo o fallback desabilitado se tal rota não existir ou sua elegibilidade não puder ser comprovada, e registrando por tentativa a rota efetiva e o resultado sanitizado sem chaves, documentos ou prompts em logs e traces.

Cenários propostos de RAG-RES-002, ainda sem novo G3:

- **S01 — rota elegível:** Dado o mesmo Gemini, uma rota não-Vertex explicitamente permitida e evidências de ZDR estrito, acesso da chave e parâmetros/schema compatíveis, Quando ocorrer 503 primário antes de parcial e houver saldo de tentativas e prazo, Então o envio secundário usa somente essa rota e os controles exigidos, sem roteamento alternativo interno, com auditoria por tentativa.
- **S02 — Vertex excluído:** Dado Vertex direto ou qualquer endpoint Vertex oferecido pelo OpenRouter, mesmo autenticado com a chave OpenRouter e anunciado como ZDR, Quando a política de fallback for preparada, Então a rota é recusada antes de qualquer envio secundário.
- **S03 — nenhuma rota comprovada:** Dado que as únicas rotas não-Vertex conhecidas têm retenção incompatível ou não comprovada, Quando se tentar habilitar o fallback ou tratar um 503, Então o fallback não é habilitado e nenhum dado é enviado à secundária; a primária segue sua política vigente e o bloqueio é registrado sanitizado.
- **S04 — sinal insuficiente:** Dada uma rota com `zdr=true` e coleta negada, mas `safety_retention=true`, desconhecido ou sem evidência suficiente, Quando se conferir elegibilidade, Então não há envio nem relaxamento da política para obter disponibilidade.
- **S05 — falha da secundária:** Dada uma rota previamente elegível que devolva erro de credencial, crédito, política ou schema, Quando a chamada falhar, Então não se remove restrição, não se troca provedor/modelo nem se retorna à primária para contornar o erro.
- **S06 — auditoria não agregada:** Dados lotes E8 e chamadas concorrentes com rotas distintas, Quando as tentativas forem registradas, Então cada chamada conserva identidade, rota efetiva, status e contagem próprios, sem expor payloads ou segredos nem atribuir a todos os lotes uma única rota.

“Explicitamente identificada” não significa escolher agora um slug hipotético. O endpoint real e sua evidência precisam existir antes de habilitar; nenhum endpoint fictício integra configuração de aplicação nesta proposta. Os cenários positivos podem ser especificados offline com dublês apenas nos testes, mas isso nunca prova elegibilidade remota.

## Controles preservados

RAG-RES-001 não recebe ampliação: somente HTTP 503 primário permite troca, no máximo uma por chamada lógica E2/E3/E4/E8; Gemini 3.1 Flash-Lite permanece o mesmo. Orçamento de tentativas e deadline lógico são únicos, espera incluída; timeout por tentativa limitado ao saldo; sem retry oculto dos SDKs ou retorno à primária após troca. 429 não permite contornar quota. Sem aproveitamento/concatenação de parcial, schema enfraquecido, ferramenta nova ou modelo alternativo.

Permanecem streaming e ADK nas etapas existentes, validação local, cancelamento, limites T-045, lotes e reparo global único, saída truncada/inválida terminal e privacidade. Preservar a correção aprovada de E2: `SAFETY`/`content_filter` falha fechado mesmo com veredito válido, sem retry ou troca pelo motivo de segurança. Preservar também a semântica histórica ADK explicitamente congelada; o pacote F07/E2 exclui E2 do cenário ADK antigo e não autoriza generalizar silenciosamente a mudança para E3/E4/E8. Recusa de segurança nunca é gatilho de fallback.

Embeddings, juiz de ingestão, E10, juiz Sol, rubrica, limiares já definidos, contratos/linhagem históricos e ADR-0019 não são alterados. Prova T-049 não encerra automaticamente T-017.

## Expectativas congeladas a substituir em pacote versionado pré-G3

Fontes aprovadas em `tarefas/T-049.md:12-15` (hashes transcritos do registro, não recalculados nesta entrega):

- **A:** `evidencias/T-049/casos-propostos/README.md`, SHA-256 `f0341e93b4df8ff36a27f4e090de432b00b14a86ab741db61aa6fa9ccbecf878`.
- **B:** `evidencias/T-049/casos-propostos/test_fallback_t049.py.proposed`, SHA-256 `342b9ae6cb8ad22861f20b7fa652847a24c16fa4ed289c4cd39be7b7cadce68a`.
- **C:** `evidencias/T-049/proposta-f07-e2-fail-closed/test_fallback_t049_f07_e2.py.proposed`, SHA-256 `682a3b18b4ef0f75a555d06d94b162672f5ac41a840a10e5a918b81e7b219ed4`.

As linhas abaixo foram lidas nos arquivos históricos; os cabeçalhos antigos “não aprovado” não apagam os G3 posteriores registrados na tarefa. Nenhum byte desses arquivos é substituído por esta proposta.

| Requisito | Expectativa congelada / linhas | Substituição proposta e cenário |
| --- | --- | --- |
| RAG-RES-002 | A:11: rota Vertex ZDR e proibição nominal de AI Studio via OpenRouter; A:89: limite de prova Vertex/ZDR | Novo README distingue proibição absoluta de Vertex de elegibilidade condicional de não-Vertex; Dado endpoint não-Vertex sem ZDR estrito, Quando avaliado, Então segue recusado (S02–S04), sem afirmar que AI Studio está liberado. |
| RAG-RES-001/002 | B:264-278 e C:264-280: `make_service` fixa allowlist Vertex em :275 | Nova configuração de teste usa rota não-Vertex explicitamente elegível no cenário positivo e configurações recusadas separadas; Dado 503 e elegibilidade provada no cenário, Quando executar, Então mesmos F01–F10 continuam observáveis, sem mudar o modelo (S01). Sem rota real, não instalar valor inventado no produto. |
| RAG-RES-002 | B:552-558 e C:554-560: oráculo no wire exige `only=[google-vertex/global]` | Novo oráculo exige a rota não-Vertex exata autorizada, exclusão de Vertex e controles idênticos; Dado payload secundário real capturado, Quando inspecionado, Então nenhuma rota excluída ou seleção automática é permitida (S01/S02). F01, F09 runtime e reparo E8 usam esse helper: B:628-637,707-715,929-938; C:630-639,709-717,931-940. |
| RAG-RES-002 | B:738-758 e C:740-760: F09 rejeita `google-ai-studio`, lista mista Vertex/AI Studio e lista vazia | Não inverter AI Studio para sucesso nominal: separar ausência de allowlist, Vertex puro/incluindo `google-vertex/global`, lista mista, não-Vertex sem ZDR e não-Vertex comprovado; Dado somente `google-ai-studio` sem ZDR estrito, Quando habilitado, Então recusa antes do envio; Dado Vertex mesmo com flags estritas, Então recusa absoluta (S02–S04). Preservar controle diferencial com fallback desligado e erro específico da opção. |
| RAG-RES-001/002 | C:1108-1176: casos E2 primário/secundário `SAFETY`, dependentes de `make_service` | Migrar apenas a configuração de provedor na nova versão; Dado 503 e depois `SAFETY`/`content_filter` na secundária elegível, Quando E2 concluir, Então falha fechado em duas tentativas, sem terceira, preservando STOP de controle e contagem HTTP; não restaurar a expectativa antiga B:1077-1096/A:39. |

A:53 contém o contrato de configuração que deverá ser explicado na nova versão, sem inventar segunda convenção. A:34-47 continua matriz de preservação de comportamento, não autorização para simplificar os demais controles. B/C:83 e :192 apenas neutralizam credenciais/defaults Vertex no isolamento do harness; devem permanecer como defesa, não ser removidos por busca textual de “Vertex”.

O pacote futuro será aditivo e versionado, com novos arquivos/manifesto, tabela antigo → novo por caso/expectativa e SHA-256 próprios apresentados ao humano. Conservar originais, decisões e hashes históricos; marcar claramente quais expectativas a nova aprovação substitui e quais permanecem vigentes. Não regenerar manifestos antigos como se a aprovação original cobrisse bytes novos. Nenhum código de teste, coleta ou instalação ativa é criado nesta entrega.

## Impacto mínimo em design e plano pareado

1. **Design:** propor substituição futura somente da escolha Vertex de `design.md:6` por rota não-Vertex exata comprovada ou fallback desabilitado. Manter as restrições, transporte ADK/LiteLLM, controlador único, schema e auditoria das demais linhas. Atualizar `proposta.md:31` e `delta.md:14` apenas após decisão registrada do escopo revisado; esta entrega não os edita.
2. **Preflight:** não emitir POST para descobrir se uma política incerta funciona. Antes da prova, reunir evidência atual do modelo/endpoint, retenção incluindo segurança, acesso da chave e autorização de dados/transferência. Não tratar BYOK, flag ZDR ou nome “Google” como prova de slug/contrato. Sem evidência, parar desabilitado.
3. **Plano versionado:** preservar `evidencias/T-049/plano-pareado-2026-12-06/` integralmente. A revisão substitui no novo plano as expectativas de rota em `plano.md:38-41,43-45`, snapshots/fingerprints e estimativa do candidato, registrando a intervenção exata. Manter baseline pré-T049 reconstruída isoladamente, três CHAT cases, sete itens por braço, mesmas fontes/prompts/juiz/versões e pareamento ordinal, sem seleção ou rebaseline após resultados.
4. **Prova:** microprova real isolada uma vez, sem retry, após gates e orçamento. Falha interrompe a admissão; não induzir 503 no Google real. Candidato usa 503 controlado exclusivamente em novo arquivo de teste com secundária real restrita; não modificar a fixture histórica que bloqueia toda rede. Nenhuma simulação local é evidência de disponibilidade externa.
5. **Runner/harness:** `tarefas/T-049.md:28` exclui runner RAGAS. O trabalho de `plano.md:80-89` exige permissão própria: metadados/hash do protocolo e gate por item, prova de rota por chamada vinculada ao artefato, comparador específico sem alargar história, parada global em qualquer erro e ledger HTTP atômico por fase/corrida, incluindo SDKs/setup. Extensão não implementada nem autorizada por esta proposta; manter mesmo juiz/protocolo nos dois braços e revisão independente.
6. **Orçamento:** `plano.md:51-67` registra reserva histórica de até 161 POSTs remotos e 19 locais, estimativa de cenário US$11,50716525, não um teto monetário efetivo; o juiz legado admite exposição conservadora de US$1.028,16 apenas para suas 28 chamadas. Recalcular para a rota elegível antes de executar, sem mudar parâmetro do juiz para caber silenciosamente. US$5 de T-017 não é verba T-049. Limite efetivo permanece zero enquanto bloqueado.

## Gates e decisões humanas ainda necessários

| Gate / decisão | O que precisa ser registrado | Estado nesta proposta |
| --- | --- | --- |
| G1 da revisão | Aceitar a redação revisada de RAG-RES-002 e o pacote de escopo sem Vertex; a exclusão em si já é ordem humana | Não executado |
| G2 por tarefa/escopo | Permissão específica para revisão do transporte/configuração e para elaborar/instalar substituições aprovadas; runner/harness em escopo permitido pelo dono | Não executado |
| G3 novo | Aprovar pacote versionado e hashes, com substituições explícitas de expectativas congeladas e preservação de SAFETY E2 | Não executado |
| Verba T-049 | Definir teto monetário específico e condições de interrupção compatíveis com as chamadas/limites reais; qualquer mudança de parâmetro/protocolo exige decisão separada | Não executado |
| Prova e revisão | Após desbloqueio técnico, provas offline e remota/pareada; revisão de outro provedor efetivo e segurança-llm para payload/logs, sem autoaprovação | Não executado |
| G4 | Aceite humano baseado em evidências por RAG-RES-001/002, sem transformar bloqueio, falha ou roteiro em aprovação | Não executado |

[ESCLARECER: o humano aprova esta redação/escopo revisado e permite as tarefas específicas para o transporte e a extensão runner/harness?]

[ESCLARECER: qual o teto monetário específico da prova T-049, distinguindo estimativa de cenário de limite efetivamente imposto e sem usar a verba T-017?]

O novo G3 depende da apresentação futura dos bytes/hash dos casos versionados; não pode ser presumido agora. G4 depende das provas e revisão, não é decisão antecipada solicitada neste planejamento. Não se pede ao humano para inventar endpoint ou responder consulta técnica que pode ser feita em leitura: comprovar rota elegível é pré-requisito técnico. Sem rota, manter **Bloqueado**, sem solicitar flexibilização de ZDR/modelo como solução implícita.

## Evidências desta entrega

- Leitura de proposta, delta, design, tarefa, três arquivos de casos aprovados e plano pareado: **Passou** (inspeção documental, sem alegação de execução de casos).
- Código, testes, builds, lint, formatters, coleta, inferência remota e diff RAGAS: **Não executado** nesta entrega.
- Elegibilidade não-Vertex e prova remota RAG-RES-002: **Bloqueado**, por ausência de rota comprovadamente compatível no material recebido.
- `uv run --no-sync validar-governanca`: **Não executado** por indisponibilidade de ferramenta de execução no inventário deste subagente; a execução única final foi encaminhada ao Main para integração.
- SHA-256 deste novo arquivo: **Não executado** pela mesma limitação; cálculo encaminhado ao Main. Os hashes acima são referências históricas transcritas, não verificação nova.
- G1/G2 revisados, novo G3, orçamento específico e G4: **Não executado**; nenhum registrado como aprovado.

Sem commit, push, merge ou deploy. Este artefato não é revisão independente da implementação e não atribui veredito de aderência ao produto sem prova.
