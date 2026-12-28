# Tarefa T-050 — Casos G3 para reutilizar defaults de LLM e chat

Você é o `rag-backend` (worker Orca `codex`). Leia antes de agir `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/rag-backend.md`, `governanca/instrucoes/{teste-primeiro,avaliacao-guiada}.md` e os requisitos ING-IDX-002 em `governanca/specs/ingestao/spec.md` e RAG-ENT-002, RAG-JUI-002, RAG-GEN-002 em `governanca/specs/chat/spec.md`. Leia a tarefa, proposta e delta da mudança `governanca/mudancas/2026-12-11-reutilizacao-parametros/` se presentes no worktree; como são novos e ainda sem commit, o recorte autorizado está reproduzido a seguir para o worktree isolado.

## Escopo autorizado

G1: `2026-12-11`, “aprovo a proposta, pode continuar”. G2 T-050: `2026-12-11`, “autorizo as três tarefas, pode continuar”. Isso NÃO autoriza G3, produto, nem chamadas pagas. Trilha LLM; delta vazio (a tarefa protege requisitos vivos, nenhum comportamento novo). T-050 não tem dependências e precede T-051/T-052. Prepare exclusivamente casos de paridade T-050 antes da implementação.

A proposta elimina defaults paralelos de `ModelSettings`, `RetryPolicy` e `GenerationSettings`, faz leitores delegarem defaults ao dono quando não há override, compartilha o timeout por chamada de `LLM_TIMEOUT_SECONDS` entre clientes e reaproveita defaults de prazo do turno e intervalo de admissão quando API/CLI compartilham a mesma política. O perfil de embedding esperado precisa ser independente da configuração validada. Preservar chaves, valores, precedência e tipos, erros, elegibilidade do fallback, valores efetivamente enviados aos clientes, e políticas distintas que só coincidam no valor. Superfícies: `packages/llm/src/training_llm/{__init__,retry}.py`, `packages/generation/src/training_generation/{settings,chat,cli}.py` e `apps/api/src/training_api/{config,chat_runtime}.py`. Não toca configuração documental, nem corrige T-039/T-045/T-049. Não introduz um contrato público novo, dependências ou mudanças de modelo, prompt, limites de segurança, implantação ou resposta.

## O que fazer

1. Leia os consumidores e casos existentes, inclusive casos protegidos de T-039/T-045/T-049. Proponha pytest focais novos para construtor e leitores/composição reais, cobrindo valor ausente, válido, vazio e inválido com o contrato de cada chave, precedência/independência entre chaves e etapas, defaults e limites repassados. Use expectativas independentes para valores e perfil; teste rejeição de chave de embedding divergente com um perfil esperado que não derive da configuração fornecida e um controle positivo. Mapeie também a evidência dos quatro requisitos aos casos novos ou aos casos existentes imutáveis (incluindo E2 falha fechada, rejeição do Gemini em E10 e citação obrigatória). Não altere testes aprovados nem replique os existentes sem motivo.
2. Não escreva testes presos ao nome de um helper futuro. Para refatoração sem alteração de comportamento, casos de caracterização devem passar no estado anterior; se um caso demonstrar desvio real, registre o resultado sem mudar produto ou a expectativa. Se há comportamento não definido pela proposta/spec viva que impeça o caso, sinalize `[ESCLARECER]`.
3. Registre o plano RAGAS/regressão, preservando datasets existentes. Examine offline as evidências históricas se necessário: só aceite baseline comparável com ID, snapshot anterior à T-050, dataset/versão/hash, juiz/configuração/limiares aprovados e cobertura do recorte. Evidência parcial ou sem equivalência não fecha o diff. Sem baseline ou autorização financeira, registre avaliação `Bloqueado` com a condição de desbloqueio. Não execute RAGAS ou qualquer chamada a modelo/serviço remoto, não leia `.env` com credenciais.
4. Devolva caminhos, justificativa e hashes SHA-256 dos casos novos, vínculo caso → requisito e os comandos focais offline a executar pelo coordenador. Não execute a suíte, builds, linters ou formatters nesta preparação. Relate como `Não executado` onde aplicável; resultados esperados não são resultados observados.

## Pode editar

Apenas arquivos novos de teste para a T-050 nos diretórios `packages/llm/tests/`, `packages/generation/tests/`, `apps/api/tests/`, ou nessa mudança em `evidencias/T-050/casos-propostos/` quando o caso ainda não pertencer ao testpath; e documentação de matriz/provas apenas sob `evidencias/T-050/casos-propostos/`. Dublês exclusivamente dentro de arquivos de teste para fronteiras externas. Asserções devem verificar efeitos públicos, não somente chamadas a dublês.

## Não pode

Produto, testes existentes, casos aprovados, dados reais, código ou datasets de avaliação existentes, configuração documental, outros arquivos de tarefa, dependências, credenciais, chamadas pagas ou não locais, commit, push, deploy, aprovação do G3. Não altere o frontmatter da tarefa: o coordenador registra dispatch e evidências, e apenas o humano aprova o G3. A spec original está no checkout coordenador; não copie esta spec para seu worktree.

## Pronto quando

Casos e matriz T-050 escritos, executáveis offline onde aplicável, sem alterar produto; comandos e hashes entregues, status exato por requisito e pendência de baseline ou identificação verificável, sem alegar que a tarefa, G3 ou RAGAS passaram. Reporte o caminho absoluto do worktree para integração dos arquivos autorizados pelo coordenador, sem commit.
