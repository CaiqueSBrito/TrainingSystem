# Implementação T-048 — entrega R1 para revisão

2026-12-05, despacho `ctx_1ca1c33c131a`, autoria OpenAI; revisão Anthropic pendente. G2/G3 consultados na T-048; nenhum gate foi criado por este worker. Alterações limitadas a `evals/` e evidências desta tarefa.

Implementados os quatro controles exclusivos DeepSeek em `EvalJudgeConfig`, rota fixa e ZDR no transporte, JSON Schema estrito recursivo, validação de resposta, limites compartilhados por corrida e retries zero nos dois SDKs. `evals/deepseek_judge.py` integra RAGAS/Instructor/LiteLLM reais; `evals/judge_transport.py` compartilha os contratos de erro, orçamento e redação anteriormente existentes no runner de geração, evitando import circular. O Sol conserva seu payload/fingerprint, a serialização dos manifestos históricos e seus caminhos de transporte legados. Nenhum código foi alterado em `packages/generation` ou `packages/llm`.

A calibração e a recuperação passam o mesmo orçamento a todas as métricas/controles e registram observações sanitizadas. Erro do candidato interrompe a corrida, sem agregar sucesso de casos ausentes. Avaliação DeepSeek exige calibração compatível e completa; comparadores exigem metadados novos presentes e iguais, incluindo consistência da identidade Faithfulness. O CLI de recuperação impede sobrescrever saída real DeepSeek. Parâmetros e limites estão em `evals/README.md`.

| Verificação | Status | Evidência/limite |
| --- | --- | --- |
| Pacote G3 antes/depois | Passou | `hashes-g3-antes.txt`, `hashes-g3-depois.txt` |
| 23 arquivos protegidos antes/depois | Passou | `hashes-preservados-antes.txt`, `hashes-preservados-depois.txt` |
| Snapshot de módulos inalterado após prova | Passou | `snapshot-prova.sha256`, `snapshot-prova-depois.txt` |
| Compilação dos quatro módulos | Passou | `uv run --no-sync python -m compileall -q` nos quatro módulos, exit 0; não é prova funcional |
| Única prova focal original | Falhou | `pytest-focal.txt`, `pytest-exit-code.txt`: **106 passed, 54 failed, 1 warning**, exit 1 |
| Transporte/schema/retry/budget e N1 HTTP Sol | Bloqueado | Os 54 casos não chegaram ao transporte das métricas: o import LiteLLM tentou HTTP síncrono para atualizar catálogo de custos e a fixture bloqueou antes do envio |
| Configuração, comparação e integridade automatizadas | Passou | Os 106 casos aprovados da mesma execução, sem extrapolar aos caminhos bloqueados |
| Validador de governança | Passou | `validador.txt` |
| Calibração, baseline e comparação remotas | Bloqueado | Chamadas externas/pagas proibidas nesta rodada; implementação não demonstra qualidade ou economia |
| Roteiros C14–C21 e parte operacional C22 | Não executado | O pacote os identifica como roteiros/complementos; não são cobertos integralmente pelos 20 testes parametrizados |
| Revisão independente / G4 / promoção | Não executado | Requerem próxima etapa; não houve mudança do juiz vigente |

O comando original exato e o plano antecedente estão em `plano-focal.md`. Os 54 tracebacks terminam em `get_model_cost_map` → `httpx.Client.send` → fixture `forbidden`. Não houve POST do juiz nem rede externa nessa execução; a fixture impediu o HTTP no import. Nenhum oráculo foi enfraquecido, nenhum caso aprovado foi editado e nenhum resultado foi convertido em `Passou` por inspeção.

A documentação do SDK instalado (`litellm/litellm_core_utils/get_model_cost_map.py`, linhas 732–751) descreve `LITELLM_LOCAL_MODEL_COST_MAP=True` como uso do catálogo empacotado antes do import. Não foi executada outra prova para esta evidência. O coordenador foi avisado (`msg_d338f814cde4`) e respondeu (`msg_e355f6b7d298`) autorizando, **após este relatório**, uma única nova prova focal com esse ajuste no ambiente do comando, sem mudar código/casos/dependências ou `.env`; seus resultados serão registrados separadamente.

Nenhuma leitura/edição do `.env` real, dependência/lock, chamada paga, commit, push, deploy, promoção ou edição da tarefa/progresso por este worker. Alterações concorrentes do checkout foram preservadas. O arquivo congelado continua no caminho aprovado, fora da coleta padrão, com SHA-256 `0195417691952edccddb3e6aa5e91ed9e1326d16b7cb497608ae01330e029b27`.
