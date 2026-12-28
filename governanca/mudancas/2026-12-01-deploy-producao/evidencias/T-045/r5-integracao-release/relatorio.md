# T-045 R5 · Pré-validação de capacidade e prazo

Despacho Orca `ctx_8a775950d4e5`, executor rag-backend OpenAI. Implementação de DEP-LLM-001 sob a decisão de 2026-12-14 de reservar capacidade para o reparo único antes de E8. Os casos foram usados como prova técnica durante a dispensa temporária de gates.

| Verificação | Status | Resultado |
| --- | --- | --- |
| Reserva de capacidade e ausência de mutação no preflight | Passou | A unidade aceitou `A+G+3=13` e recusou o mesmo turno com teto 12, mesmo quando o caminho sem reparo caberia. O estado de admissão permaneceu idêntico. |
| Prazo absoluto e fila | Passou | A unidade verificou expiração, igualdade com o último início mínimo, margem positiva e espera já acumulada na fila. |
| Admissão e retorno da espera | Passou | A unidade verificou recusa antes de dormir ou contabilizar slot fora do prazo e rechecagem quando a espera ultrapassou o deadline. [Oito instâncias e resultados](selecao.tsv) |
| PG e Qdrant descartáveis no namespace isolado | Passou | Conexão autenticada via engine real com libpq 180007 e HTTP 200 em `/readyz`, com bindings zero no host. A sonda de Markdown também produziu spans. |
| Integração R5 com PG/Qdrant e complemento de E10 R6 | Bloqueado | A sonda independente de ingestão chegou à preparação da fixture e observou `IngestionStageError` envolvendo `ModuleNotFoundError`. O pytest integrado ficou fora da seleção. |
| Persistência da recusa, continuação herdada e metadados de seção | Bloqueado | A implementação tem evidência por inspeção do patch. A verificação funcional depende da focal de integração acima. |
| Prova remota e RAGAS | Bloqueado | A rodada foi offline. Aceitação pelo provedor e comparação de qualidade exigem a prova remota autorizada e a linha de base aplicável. |
| Revisão independente Google, revisão defensiva de montagem e G4 | Não executado | O despacho termina na entrega do executor. |

## Patch e identidade

O [patch](r5.patch) foi aplicado somente a `packages/generation/src/training_generation/chat.py` e `packages/llm/src/training_llm/retry.py` na worktree. A base corresponde byte a byte aos dois arquivos efetivos do principal, inclusive as alterações fora do Git. Apliquei o patch também a uma cópia temporária desses originais e obtive os mesmos bytes do candidato. Os manifests listam os 76 arquivos seletivos identificados nos dois estados. Apenas os hashes dos dois arquivos autorizados diferem. [Antes](antes.sha256) · [Depois](depois.sha256) · [Snapshot base](snapshot-base.sha256) · [Snapshot candidato](snapshot-candidato.sha256)

Depois de E7, a pipeline materializa a lista que irá percorrer em E8 e pré-valida `G+3` slots sob o lock de admissão, contando as admissões de E2–E7. A checagem considera `max(agora, next) + (G+2)×intervalo` e exige início estritamente anterior ao deadline da ContextVar do turno. A rejeição usa a persistência existente de `erro` sem itens, fontes, omissões ou avanço de cursor. Os limites de 20 itens, lote/reparo de até seis, admissão de 13/26, prazo padrão de 180 s e reparo único permanecem. A verificação é sobre início de admissões locais. Latência de conclusão, requisições HTTP e thinking ficam fora daquilo que ela mede.

No uso efetivo, `acquire` recusa o slot inviável antes de dormir e devolve a contagem se a espera atravessar o prazo. O chat também revalida o prazo quando retorna da thread antes de marcar o início da etapa. O recorte de cada chunk agora recebe o prefixo comum das seções dos fragmentos incluídos. A união de reparo continua com uma entrada por chunk. O caminho de E10 continua consultando a visão original do grupo de cada item, inclusive depois do reparo.

Não havia LSP Python disponível antes da edição. Os usos de `RequestAdmission`, `AdmittedQueries` e `turn_budget` foram localizados por busca textual no principal. Os três manifestos de preservação solicitados, o manifesto R4 e todos os arquivos neles listados foram conferidos nos dois checkouts. As duas pastas de evidência R6 foram verificadas antes e depois. [Referências](referencias.txt) · [Execução e hashes](execucao.jsonl)

## Prova única e bloqueio de integração

O [controlador](executar.py) usou a imagem de executor `pgvector/pgvector:pg16` por ID, as imagens de serviço já locais e um namespace Docker `--network none`, só com `lo`. O processo do teste rodou sem capacidades efetivas e com o snapshot e a venv em somente leitura. O preflight e o pytest registraram o mesmo UID e os mesmos namespaces de montagem e rede. A sonda usou credenciais efêmeras e os dublês existentes apenas ao abrir a fixture, sem chamar nenhum corpo de teste ou etapa de modelo.

Reaproveitei o manifesto seletivo de R6 ao preparar a sonda R5. Esse manifesto omite `training_ingestion/reconciliation.py`, embora o principal tenha o arquivo e `protocol.py:192` o importe no caminho de ingestão. Essa lacuna torna o snapshot inadequado para provar a integração. A cadeia tipada da sonda é compatível com a lacuna, mas o nome do módulo ausente não foi retido no resultado sanitizado. Os 34 erros observados na rodada R6 anterior continuam sem diagnóstico causal dinâmico. A recusa adicional de subprocesso na sonda não foi associada ao erro. [Inspeção de completude](completude-snapshot.txt) · [Registro sanitizado](execucao.jsonl)

O controlador selecionou somente `test_preflight_t045_r5.py`. Seu único `pytest.main` encerrou com exit 0, oito instâncias coletadas e oito corpos aprovados. Os 13 cenários de integração R5 e as quatro instâncias de E10 R6 não foram coletados. A limpeza confirmou zero bancos de fixture, zero contêineres Qdrant, zero contêineres com o rótulo da execução e remoção do temporário. As duas focais R6 anteriores, o caso cruzado R4, a suíte e o validador não foram reexecutados.

Comando registrado a partir da raiz da worktree:

```bash
set -o noclobber
evidencia=governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/r5-integracao-release
"$evidencia/executar.py" > "$evidencia/execucao.jsonl"
```

A futura prova integrada requer uma cópia que inclua o módulo de reconciliação e sua cadeia efetiva de imports, seguida da sonda positiva no mesmo sandbox. Permanecem pendentes as revisões Google e defensiva. Produto e casos do principal, casos congelados, tarefas e frontmatter ficaram intactos.
