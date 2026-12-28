# T-017 — diagnóstico e correção externa, somente offline

Despacho `ctx_3704107e2176`, tarefa Orca `task_caf62b354645`, executor OpenAI, 2026-12-11. **Entregue para revisão independente; inferência não retomada.** Nenhuma aprovação independente ou G4 é atribuída a este trabalho.

## Diagnóstico demonstrado

**Passou** — reprodução de falhas locais com o snapshot original e entrada sintética, sem rede:

1. O harness da pasta `focal-pos-r4-20261211-2` é instalado antes do import tardio do LiteLLM por `GeminiModels.judge_injection`. LiteLLM 1.109.1 tenta GET de seu mapa público de modelos, e a guarda recusa essa rota com `AdmissionError`, antes de qualquer contagem/admissão/inferência. A exceção ocorre fora do `try` de chamada do juiz no snapshot. `run-5/results/historical_import.json` registra frames sanitizados e zero admissões. O diagnóstico sobrevivente `../focal-pos-r4-20261211-2/diagnostico-import-offline.json` já registra essa mesma sequência. Isto demonstra uma falha do harness reproduzível e suficiente para interromper o fluxo local; não inventa tracebacks ausentes dos vinte casos históricos.
2. Superado apenas esse primeiro bloqueio com o mapa REAL empacotado no LiteLLM, o fluxo Gemini/LiteLLM do snapshot constrói POST para `/v1alpha/models/gemini-3.1-flash-lite:generateContent`. O harness antigo aceita somente `/v1beta/...` e o recusa antes da admissão. `run-5/results/historical_route.json` demonstra a rota; o código instalado em `litellm/llms/vertex_ai/common_utils.py`, função de construção da URL, seleciona `v1alpha` para Gemini 3. A pasta histórica `-3`, também preservada, contém GET de metadados seguido de recusas de POST sem admissão. Não há inferência admitida para esse corpus nesse ledger.

O JSON histórico da pasta `-2` continua contendo vinte `internal`, sem status HTTP, e seu pytest continua exit 1. O único envio de inferência admitido ali foi a sonda HTTP 200. Nenhuma destas observações é atribuída ao provedor ou às respostas do juiz. R4 e a focal histórica continuam **Falhou**.

## Fontes corrigidas nesta pasta

- `financial_harness.py`: bootstrap externo seleciona `LITELLM_LOCAL_MODEL_COST_MAP=True` **antes** do import, usando o mapa incluído na instalação existente, sem download, liberação de GET remoto ou retry. A guarda aceita as duas rotas exatas de Gemini já usadas pela sonda histórica e pelo snapshot; não reescreve a URL nem o request. O tokenizador usa a versão do request construído pelo SDK. Rotas externas diferentes, query, streaming, transporte assíncrono e requests repetidos são recusados. A normalização de porta HTTPS padrão do HTTPX (`None`) é aceita juntamente com 443.
- `execution_guard.py`: lock `flock` não bloqueante, estável por raiz absoluta de evidências, mantido durante toda a sessão, sem remover o inode. Reconcilia **todos** os `ledger.jsonl` sob T-017; cada usage é debitado uma vez, sem somar novamente o carry cumulativo entre arquivos. Reserva sem liquidação permanece integralmente debitada; história truncada/inválida bloqueia. Reconciliado antes da contagem e novamente imediatamente antes da admissão.
- Toda recusa/erro anterior à admissão produz fase, código fixo e tipo da exceção; não grava URL arbitrária, query, header, corpo, mensagem de erro, resposta, prompt ou credencial. Falha de gravação impede a continuidade. Reserva é persistida com `fsync` antes da fronteira; transporte/uso incerto conserva a reserva. Arquivo de ledger é criado exclusivamente, nunca retomado ou zerado.
- Prazo total máximo de 1.200 s com `ITIMER_REAL` em processo novo e thread principal, além das validações de timeout finito por request. A interrupção herda diretamente de `BaseException`, atravessa a captura ordinária do snapshot e conserva a reserva se o envio já tiver sido admitido. Sem fallback, overflow, retry adicional ou substituição do transporte de inferência em execução real.

Os dublês de transporte e respostas sintéticas existem **somente** nos arquivos `test_*.py`. A correção da aplicação é **Não se aplica**: nenhum arquivo de produto, snapshot, caso aprovado, parâmetro, prompt, modelo ou dependência foi alterado. `observador-v2` permaneceu intacto e nenhuma prova de `only_suspects` foi executada.

## Orçamento e exclusividade

**Passou** — `budget-history.json` concilia os dois ledgers sobreviventes: US$ 0,00000025 da sonda de `-2` mais US$ 0,00000025 da sonda de `-3`, total **US$ 0,00000050**; reserva histórica não liquidada: US$ 0. Nenhum gasto novo ou POST HTTP real neste despacho. `charged` é atual + reserva incerta, limitado a US$ 5 cumulativos, sem recomeçar o teto em outra pasta.

A contagem duplicada do corpo, isoladamente, não é tratada como prova de todos os tokens de schema/steering. A nova reserva usa **toda a janela máxima de entrada** de 1.048.576 tokens mais o limite de saída nativo de 65.536 (inclui thinking), aos preços históricos preservados: `1048576 × 0.25/1e6 + 65536 × 1.50/1e6 = US$ 0,360448` por chamada sem cap explícito. A reserva é debitada antes da fronteira e somente o uso válido libera a diferença. Contagem acima da janela, falta de margem ou história alterada antes do envio impede a admissão. Não há promessa de completar vinte chamadas se reservas não forem liberadas.

`metadata-local.json` fixa fonte, hash e limites/preços do mapa empacotado. **Não executado** — confirmação online do limite de entrada; não foi buscada neste despacho offline. O harness inicia com `inference_enabled=False` e `limits_verified=False`; a confirmação dos limites e a revisão independente são condições para um futuro runner habilitar a admissão, não aprovações produzidas pelo booleano. O teste usa confirmação **sintética**, nunca uma consulta real.

A guarda de exclusividade é cooperativa: todo futuro runner autorizado precisa usar `ExclusiveSession` com a mesma raiz T-017, adquirir o lock antes de abrir ledger/instalar guarda e mantê-lo até a coleta final. Não encerra processos de terceiros e não pode impedir software que ignore o lock. Portanto, o coordenador também precisa garantir que o runner antigo/qualquer outra execução de inferência não esteja ativo antes de autorizar retomada. Nenhum runner pago novo foi acionado ou o antigo modificado aqui.

## Evidência focal offline

**Passou** — `run-5/pytest.txt`: **23 passed em 42,58 s**, exit 0; JUnit em `run-5/junit.xml`, resultados sanitizados por cenário em `run-5/results/`.

Os testes extraem o arquivo original, conferem 301 hashes antes e depois e executam subprocessos novos, HOME temporário, ambiente sem credenciais reais e sem `.env`. Socket/DNS/connect/sendto são bloqueados antes do import do produto. Cada subprocesso tem timeout externo de 40 s. O caso `corrected_boundary` percorre o **GeminiModels real do snapshot → import real do LiteLLM → completion real → transformação Gemini real → HTTPX → admissão → fronteira interrompida**; nenhum resultado de juiz é fornecido. Demonstra fingerprints originais de configuração e prompt, temperatura/schema/corpo nativos, hash idêntico do request admitido e da fronteira e zero tentativas de socket. Isto não é a chamada direta da sonda e não é avaliação de respostas do juiz.

Cobertura adicional: orçamento antes da medição; janela de entrada excedida; falha da medição; reconciliação de nova reserva antes do envio; metadados ainda não confirmados; ativação paga desabilitada; timeout inválido; rota arbitrária; deadline antes da admissão e interrupção dura durante a fronteira; exclusividade entre sessões e entre threads; limitação de chamadas; request repetido; transporte assíncrono; histórico truncado; crash com reserva aberta; uso ausente; erro de transporte; contabilização de candidatos + thinking. Respostas HTTP sintéticas nestes testes verificam apenas a contabilidade e o fail closed, sem fornecer conteúdo de juiz.

As tentativas offline de desenvolvimento também estão preservadas: `run-1` **Falhou** (13 passaram/6 falharam), `run-2` **Falhou** (recusa local por representação da porta padrão do HTTPX), `run-3` **Passou** (1 focal/18 desmarcados após a correção de porta), `run-4` **Passou** (20 cenários), e `run-5` é a focal final ampliada para reserva da janela completa e prazo duro. Não são execuções do corpus, sondas ou repetições da suíte integrada. `diagnostico-import.json`, `diagnostico-rota-local-map.json` e `reproduce_historical.py` preservam a exploração inicial; o comando canônico reproduzível é o teste focal abaixo, não esse script exploratório.

Comando da focal final (usar **novo diretório de saída**, preservando `run-5`):

```sh
T017_OFFLINE_RESULTS=/caminho/novo/results PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -B -m pytest -q --noconftest -p no:cacheprovider --tb=short --junitxml=/caminho/novo/junit.xml governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-017/focal-harness-offline-20261211-4/test_snapshot_boundary.py
```

**Passou** — `integridade-final.json` compara toda a história inventariada no início, incluindo `-1`, `-2`, `-3`, snapshot e R4, sem alteração. **Passou** — validador em `validador.txt` (13 mudanças, 52 tarefas, 65 requisitos). `artefatos.sha256` fixa as fontes e saídas entregues.

## O que permanece

**Não executado** — revisão independente deste pacote, confirmação online dos limites/endpoint de contagem, nova sonda, corpus real, `only_suspects`, suíte integrada, commit/deploy. **Bloqueado** — retomada de inferência até revisão independente, integração da guarda exclusiva e conciliação final dos ledgers/reservas. Nenhum resultado offline fecha EVAL-INT-001 ou muda o status das falhas históricas.
