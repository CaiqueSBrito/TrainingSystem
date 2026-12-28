# T-054 — integração pós-G3, prova vermelha preservada

2026-12-12. G1/G2/G3 registrados literalmente na tarefa. Construção Google/Orca `ctx_93c34428bb75`; revisão independente OpenAI `ctx_c009dfd930c6`. Nenhum G4, pacote operacional ou gasto autorizado nesta unidade.

## Entrega e evidências

- Entrada seletiva não commitada pronta antes do despacho: 250/250 hashes em `snapshot-pos-g3-verificacao.txt`, sem `.env`/credenciais/venv copiados. Três hashes G3 conferidos antes da cópia; histórico T-053 preservado.
- Integrado exclusivamente o patch Google da proposta no lançador: retirada da recusa temporária e encaminhamento `reconcile_only=args.reconcile_only`. Resultado da edição na integração: snapshot `[evals/lancador_teto_calibracao_deepseek.py#C151]`, mesmo do arquivo entregue pelo worker; nenhum runner, caso G3 ou guarda alterado. LSP para referências tentou executar, mas não há servidor Python instalado; sem instalar dependência.
- Única focal pós-patch: `14 failed, 31 passed, 1 warning in 59.66s`, exit `1`, 45 casos, zero skips. Saída integral `pytest-cli-pos-g3.txt`, JUnit `pytest-cli-pos-g3.xml`, exit `pytest-cli-pos-g3.exit`; comando e ambiente em `relatorio-implementacao.md`. Não repetida.
- CLI-02, CLI-03, CLI-07 e CLI-08: **Passou** literalmente nos casos executados, sem estender CLI-08 a prova causal de rotas ou cleanup real completo (A3/A4). CLI-01/04/05/06 têm falhas preservadas. Matriz requisito→status→referência na tarefa, seção 4 do relatório Google e seção de status da revisão: EVAL-FIN-007 **Passou**, demais oito **Falhou** nesta prova.
- Traçado representativo existente de CLI-01 preservado em `trace-cli01-pos-g3/`: processo filho isolado iniciou e importou runner; manifesto `mode=calibrate`, `status=Bloqueado`, `reason_code=calibration_execution_blocked`, custos zero e `calls_by_operation={}`; ledger só abertura. Esses artefatos não registram a exceção original. Não há afirmação de fluxo positivo completo ou de embeddings observados nesta focal.
- REG-036 vincula permanentemente os 14 casos reprovados existentes, sem modificá-los.

## Diagnóstico e limites de inferência

O relatório Google atribui as 14 falhas ao bootstrap administrativo Postgres: `_disposable_evaluation_sandbox(env_file=...)` chama `create_lineage_engine()` sem encaminhar o arquivo; `database_url` consulta então `.env` padrão ou `APP_POSTGRES_*` do ambiente, não o `--env-file`. O arquivo sintético G3 nem contém essas chaves. A worktree não recebeu `.env` real. Como as exceções são sanitizadas pelo lançador, o ValueError específico citado no relatório é diagnóstico por código/configuração, não traceback capturado nos artefatos.

Por inspeção, `_clean_operational_env` e `_build_clean_subprocess_env` removem chaves de modelo/API/proxy e DATABASE_URL, mas não `APP_POSTGRES_*`. Portanto não sustenta culpar o isolador por remover essas chaves; não enfraquecê-lo nem exportar segredos reais como contorno.

A hipótese 22 documento/6 consulta permanece **Bloqueado**: `task_type` ausente no código de embedding e nenhuma emissão de embeddings nesta prova. Prefixo textual, contagem histórica e rótulo da guarda não substituem identidade efetiva.

## Revisão e decisão

Revisão independente integrada: `revisao-openai-pos-g3.md`. Diff mínimo **Passou** por inspeção; entrega integral não aprovada e prova **Falhou**. OpenAI confirmou preservação 249/250 arquivos do snapshot (único diferente é o lançador) e 27/27 hashes congelados T-048. A1/A2 altas: preparação administrativa Postgres ausente e oráculo que aceita `task_type=None`; A3/A4 médias: negativos verdes por bloqueio alheio e cleanup focal com dublês; A5 baixa: limites de auditabilidade. O parecer distingue constatações de inferência condicionada e não atribui perda de APP_POSTGRES ao isolador.

Proposta mínima completa, não aplicada: `proposta-correcao-suporte-oraculos-pos-revisao.md`. Recomenda fixture Postgres real própria com APP_POSTGRES do serviço privado (sem herança do pai), observabilidade sanitizada no suporte, identidade efetiva estrita com 22/6 ainda Bloqueado, negativos causais e prova de cleanup real em sucesso/falha. Preserva todos os 45 casos e não altera runner, produto, contagens, modelo ou casos T-053.

**Gate ao principal/humano:** decisão explícita de escopo e alteração de suporte/casos congelados; depois novos hashes/G3 e autorização expressa de única focal completa revisada. Nenhuma nova focal até essa decisão. T-054 permanece **bloqueada**, sem G4/pacote operacional/rede paga. A posição de que liberar APP_POSTGRES no isolador corrigiria a falha fica vencida: as listas atuais não removem essas chaves. A alegação de identidade por prefixo e de cleanup real integral a partir dos dublês também não prevalece. Nenhuma falha ou histórico foi reclassificado.

Validação final do coordenador: saída em `validador-pos-g3.txt`; não substitui aprovação humana ou teste comportamental.
