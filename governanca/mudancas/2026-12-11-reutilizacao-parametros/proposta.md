---
id: 2026-12-11-reutilizacao-parametros
titulo: Reutilizar parâmetros e defaults por domínio
trilha: llm
estado: em-andamento
aprovacao: { por: humano, em: 2026-12-11, palavras: "aprovo a proposta, pode continuar" }
---

## Por quê

A construção direta das classes e o carregamento por ambiente declaram novamente o mesmo parâmetro. Também há componentes que repetem o default da política que consomem. Isso permite que uma alteração afete somente alguns caminhos, mesmo quando o valor representa a mesma regra.

## O que muda

- **LLM, geração e chat.** Eliminar valores padrão paralelos em `ModelSettings`, `RetryPolicy` e `GenerationSettings`: o leitor fornece apenas os ajustes explícitos e o tipo dono aplica seus defaults. Reusar a política de timeout por chamada de `LLM_TIMEOUT_SECONDS` entre os clientes. Manter o perfil de embedding aprovado em uma definição com a qual a validação compara, sem construir a expectativa a partir da configuração que está sendo validada. Reusar os defaults do prazo do turno e do intervalo de admissão nos caminhos API/CLI quando representam a mesma política; preservar a independência das chaves de ambiente, dos tipos e das etapas que só coincidem no valor. Pontos de partida: `packages/llm/src/training_llm/{__init__,retry}.py`, `packages/generation/src/training_generation/{settings,chat,cli}.py` e `apps/api/src/training_api/{config,chat_runtime}.py`.
- **Documentos.** Reusar os defaults de `LimitesDocx` no contrato, na API e no worker e os defaults do `DoclingParser` no worker. Eliminar também a cópia dos defaults próprios de `WorkerSettings` dentro de `from_env`. Manter as substituições `API_*` e `WORKER_*` e seus erros atuais. O teto de upload de 20 MiB terá um default comum à API e às validações e mensagens do web, consumido pelo web via artefato gerado e verificado no fluxo existente, sem alterar o OpenAPI público. O servidor continua autoritativo e o web continua aplicando seu valor fixo atual, sem passar a ler o override da API. O limite do corpo do proxy e o limite de escrita do processo filho não são o limite lógico de upload.
- **Aceitação.** Comparar o construtor e os carregadores com valor ausente, válido, vazio e inválido conforme o contrato de cada chave; provar que não mudam precedência, tipos e validações. Verificar a fronteira de upload no web/API, os limites do DOCX executados no worker e os limites reais enviados a clientes LLM nos testes existentes. Por tocar parâmetros do LLM, exigir diff guiado contra baseline conforme o pipeline, sem usar orçamento de outras tarefas.

## Fora do escopo

- Alterar valores efetivos, modelos, prompts, política de fallback, limites de segurança, chaves de ambiente, configurações de implantação, formato de respostas ou comportamento do usuário.
- Introduzir serviço, dependência, camada global de configurações ou uma constante para números iguais com significados diferentes.
- Deduplicar literais que sejam expectativas independentes de testes ou reescrever evidências históricas.

## Riscos

- Um leitor pode tratar ausência e string vazia de forma diferente. Reusar o default não autoriza normalizar entradas de forma nova.
- Compartilhar o default do upload não torna os overrides da API e do worker intercambiáveis. O artefato do web precisa ser conferido sem depender de segredos ou da configuração de produção.
- T-039, T-045 e T-049 têm histórico ou trabalho sobre superfícies afetadas. Conferir responsabilidade e conflitos antes de despachar; não usar esta refatoração para corrigir ou encerrar essas tarefas.
