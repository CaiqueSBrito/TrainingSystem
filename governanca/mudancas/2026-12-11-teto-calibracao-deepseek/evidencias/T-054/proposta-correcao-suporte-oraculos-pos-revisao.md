# T-054 — proposta mínima para corrigir suporte e oráculos, não aplicada

2026-12-12. Origem: revisão independente OpenAI `ctx_c009dfd930c6`, achados A1–A5, em `revisao-openai-pos-g3.md`. Estado: **aguardando decisão humana**, via principal. Não autoriza edição de casos G3 nem nova focal. Nenhum código desta proposta foi implementado.

## O que permanece entregue

Diff mínimo Google do lançador aprovado tecnicamente por OpenAI; isolador e guardas preservados. Prova única histórica **Falhou**: 31 passaram/14 falharam, 45 casos, exit 1. Não reduzir cobertura, apagar casos, alterar contagens para passar, transformar falha em skip/xfail, repetir seletivamente os vermelhos ou aceitar regressão pelo humano. T-053 e seus resultados permanecem intactos.

## Causa e posição vencida

A1: suporte cria arquivo sintético sem `APP_POSTGRES_*`; runner abre conexão administrativa com `create_lineage_engine()` sem passar `env_file`. Somente acrescentar valores ao arquivo passado à CLI não corrige esse contrato. `_build_clean_subprocess_env`, `_clean_operational_env` e `GuardSession` não removem `APP_POSTGRES_*`; atribuir a falha à limpeza do isolador fica vencido por inspeção. A exceção exata e o ambiente histórico completo não foram capturados: a atribuição específica a ValueError é inferência condicionada ao ambiente vazio relatado, não traceback observado. Não mudar o runner ou relaxar isolamento para contornar.

## Arquivos propostos, exclusivamente de teste/documentação

1. `evals/tests/t054_cli_support.py` — corrigir preparação administrativa e observabilidade; manter transportes sintéticos e bloqueadores de rede existentes.
2. `evals/tests/test_t054_cli_calibracao.py` — integrar fixture local e endurecer oráculos/cleanup mantendo CLI-01–08 e todos os 45 casos atuais; novos casos adicionais somente se necessários para provar o oráculo negativo.
3. Fixture nova exclusiva `evals/tests/t054_postgres_support.py`, somente se separar ciclo de vida real simplificar suporte; sem biblioteca nova e sem alterar fixture congelada T-053.
4. Novos documentos/manifestos sob `evidencias/T-054/`; pacote G3 versionado novo, sem sobrescrever `casos-g3.md` ou a prova vermelha. Tarefa deve manter histórico dos hashes anteriores e registrar novos hashes apenas após G3 humano correspondente.

Nenhuma edição em lançador, runner, SDK, modelos, prompts, datasets, tabela operacional, locks, dependências, caso T-053 ou protocolo congelado.

## Mudanças precisas propostas

### A1 — Postgres administrativo privado real

- Fixture cria PostgreSQL próprio de teste com a imagem `postgres:17.11-alpine` já local, `--pull=never`, porta dinâmica publicada somente em `127.0.0.1`, nome exclusivo e credenciais sintéticas limitadas a esse serviço descartável. Sem instalação/download; imagem ausente significa **Bloqueado**, não pull nem substituto fake.
- A fixture espera prontidão local com prazo finito e fornece host/porta/banco/usuário/senha próprios ao ambiente dos subprocessos CLI. `_build_clean_subprocess_env` descarta quaisquer `APP_POSTGRES_*` herdadas e injeta somente esse mapa validado como loopback. Não lê `.env` real nem usa credenciais compartilhadas. Isso atende `create_lineage_engine()` atual sem mudar produto.
- Manter os bancos/Qdrant descartáveis criados pelo runner real; fixture remove somente container/recursos de sua propriedade em `finally`, inclusive se bootstrap ou teste falhar. Não tocar no Postgres/Qdrant compartilhados.

### A2 — Identidade efetiva 22/6, sem sucesso fictício

- No observador, continuar gravando `wire_task_type` literal, com diagnóstico de prefixo separado. Não derivar identidade efetiva por prefixo, ordem, número esperado ou rótulo do ledger.
- Em CLI-05, exigir tipo efetivo conhecido e correspondência estrita documento/consulta: `None`, ausente ou tipo desconhecido não podem passar pelo bloco atual `if wire_tt is not None`. Conferência 22/6 só pode usar identidade efetiva comprovada. Manter as verificações independentes de total, triagem real, 3 juízos, 48 DeepSeek e vínculo envio→reserva durável→liquidação.
- Como o produto hoje não define `task_type`, esta correção do oráculo **não promete CLI-05 verde**: a comprovação 22/6 continua **Bloqueado** e o teste deve registrar falha explícita de comprovação, sem skip/xfail. Qualquer conclusão sobre default efetivo exigiria prova oficial suficiente e decisão humana específica; prefixo não basta.
- Configurar `task_type` no produto alteraria semântica de embedding: está fora desta proposta e requer outro escopo com gates aplicáveis. Não inserir silenciosamente isso nesta tarefa nem reduzir a exigência 22/6 para só total 28.

### A3 — Negativos precisam falhar pela razão pertinente

- CLI-04 `missing_operation_tariff`: exigir a recusa `missing_tariff_deepseek_ragas_judge` na fronteira correspondente e ausência de envio DeepSeek; comprovar chegada ao ponto pertinente por telemetria, permitindo somente o prefixo de chamadas previamente autorizado. Motivo genérico `calibration_execution_blocked` sem causa/estágio específico não satisfaz o oráculo.
- CLI-08 `divergent_pricing_route`: exigir `divergent_route_deepseek_ragas_judge` e chegada à classificação dessa requisição, com zero envio na rota proibida. Bloqueio administrativo anterior não vale como êxito.
- CLI-08 `divergent_endpoint_slug`: exigir recusa real de configuração/política do candidato, observada em estágio e classe/código sanitizados, não qualquer erro genérico. Fornecer sandbox local se a validação real acontecer após bootstrap. Não inventar código de produto novo para o teste passar.
- Para os demais negativos CLI-04, mapear cada vetor ao motivo financeiro já existente e rejeitar falhas de preparação não relacionadas; preservar assertivas de rede negada, ledger sem envio indevido, modelo/rota e sanitização. A regra é prova causal da recusa, não apenas exit != 0.

### A4 — Cleanup real em sucesso e falha

- Manter o teste focal atual com dublês explicitamente identificado como prova de sanitização/finally, não de infraestrutura real.
- Complementar CLI-01/05 com inventários sanitizados de recursos reais antes/durante/depois, observando a criação privada efetiva e sua remoção no sucesso. Não substituir start/stop Qdrant, engine, migração, runner ou guarda por dublês nessas provas.
- Acrescentar variante real de falha controlada na fronteira externa sintética, depois da criação efetiva do sandbox, observando teardown dos recursos próprios. A injeção pertence somente ao transporte de teste; não lançar a falha no primeiro GET local de Qdrant nem trocar engine/migração por fakes.
- Criar recursos-sentinela reais de propriedade da própria fixture, fora do namespace do sandbox-alvo, e demonstrar que sobrevivem ao teardown do runner; remover esses sentinelas somente no finally da fixture. Verificar recursos compartilhados existentes apenas por inventário de identidade, sem credenciais/alterações. Não chamar sentinela textual de recurso alheio real.
- Preservar no pacote os inventários literais sanitizados e IDs próprios; sem prova de teardown real completo, status **Bloqueado**, mesmo se a focal com dublês passar.

### A5 — Auditabilidade sem segredos

- Telemetria exclusiva de teste registra presença booleana das chaves administrativas esperadas e estágio/classe/código sanitizados de falha, nunca valor, DSN, senha, prompt, corpo ou traceback bruto. Observadores envolvem fronteiras reais, registram metadados fixos e relançam a exceção intacta; não a suprimem nem trocam o resultado.
- Copiar para evidência durável traces de processo/transporte/ledger, motivos e inventários sanitizados das execuções autorizadas. Não depender apenas de `/tmp`; ausência de arquivo não é auditoria completa do host.
- Limitar a alegação de ausência de segredos às chaves/artefatos realmente verificados; negar rede externa no transporte Python não equivale a firewall global do host ou daemon Docker.

## Gates pedidos ao humano, não concedidos

**Decisão recomendada:** autorizar exclusivamente a correção de suporte/oráculos acima e sua preparação, sem mudar produto e mantendo o bloqueio explícito de identidade efetiva 22/6. Registrar permissão específica do escopo na tarefa (G1/G2 se ampliado) e autorização literal para alterar os dois arquivos congelados pelo G3. Depois apresentar o pacote revisado com hashes novos ao **novo G3 humano**, preservando o pacote e falhas anteriores.

**Nova focal:** não está autorizada por esta proposta. Após G3 revisado, solicitar autorização expressa para uma única focal completa CLI-01–08 sobre o pacote revisado (45 casos atuais preservados, mais eventuais complementos aprovados), nunca rerodar a versão anterior ou somente vermelhos até passar. Anexar falhas novas como tais, com revisão Google construtor/OpenAI independente e validador final. Nenhuma API paga.

**Opção alternativa:** manter tudo congelado e T-054 bloqueada; não há prova integral nem G4. Não recomendar ampliar agora para runner ou semântica de embeddings: isso viola o escopo mínimo sem resolver os oráculos por si só.

G4 T-054, pacote operacional/79 envios/84 min, tarifas/tetos/cotas/elegibilidade, corrida paga T-048, baseline/diff, promoção, commit/push/merge/deploy seguem separados, não aprovados e não executados.
