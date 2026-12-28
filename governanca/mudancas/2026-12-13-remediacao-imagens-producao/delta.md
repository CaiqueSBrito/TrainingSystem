# Delta — Remediar achados OSV nas quatro imagens de produção

Spec afetada: `governanca/specs/operacao/spec.md` (prevista na mudança `2026-12-01-deploy-producao`; incorporar este delta depois dela).

## ADICIONA

### DEP-IMG-002 — Pins corretivos elegíveis e verificáveis
QUANDO selecionar uma correção para uma imagem candidata, o sistema DEVE usar somente pins de bases e pacotes diretamente atribuídos pela triagem, incluindo `filelock` nos estágios de modelos de `api` e `worker`, com disponibilidade e carência de sete dias verificadas conforme a ADR-0007, preservando os majors, a distribuição e a verificação por digest ou hash aplicável.

- Cenário: Dados candidatos corretivos disponíveis há pelo menos sete dias, Quando os pins forem conferidos, Então as bases estão fixadas por tag e digest, as mudanças se limitam aos componentes atribuídos e ambos os estágios de modelos usam `filelock` corrigido, com instalação verificada por hash.
- Cenário: Dada uma versão indisponível, sem carência comprovada ou que exija trocar major, distribuição, introduzir substituto ou recompilar binário de terceiro, Quando for avaliada, Então ela não é adotada; sem alternativa elegível no recorte, registra-se o motivo do bloqueio antes de solicitar eventual ampliação.

### DEP-IMG-003 — Compatibilidade do snapshot candidato
QUANDO validar um snapshot local remediado, o sistema DEVE demonstrar a compatibilidade de `api`, `worker`, `web` e `backup`, vinculando os digests OCI dos quatro builds às provas focais de operação e ao inventário dos artefatos finais do mesmo snapshot.

- Cenário: Dados os quatro builds de um snapshot identificado, Quando forem exercitados os processos dos serviços e renderizado o Compose de produção, Então o usuário efetivo permanece não-root, o contrato OpenAPI da web confere, a recuperação inicializa, o reranker carrega os pesos da revisão fixada sem rede externa e o Compose referencia as imagens por digest, sem `build:`.
- Cenário: Dada uma pilha descartável com conta, documento pronto e turno com linhagem, Quando seu backup for restaurado numa pilha vazia, Então a conta, o documento e a linhagem voltam a estar consultáveis, sem intervenção numa pilha compartilhada.
- Cenário: Dados os quatro artefatos finais, Quando seu inventário for inspecionado, Então `orjson` e `diskcache` estão ausentes, as duas ocorrências de `pip` (instalado e empacotado em `ensurepip`) em `api` e `worker` são verificadas e a identidade, a versão do compilador e dos módulos Go de `gosu` e `age` são lidas dos binários do backup, sem inferi-las da tag ou da atualização de APKs do SO.

### DEP-SUP-005 — Varredura estrita por digest
QUANDO avaliar o gate local de imagens de um snapshot remediado, o sistema DEVE aprová-lo somente se o OSV fixado pela política vigente concluir sem achados em cada um dos quatro novos artefatos finais, preservando a saída bruta e o código de saída vinculados ao digest OCI exato de cada imagem varrida.

- Cenário: Dados quatro resultados completos, limpos e vinculados aos digests do snapshot candidato, Quando o gate local for avaliado, Então somente aquele conjunto passa na varredura local.
- Cenário: Dado qualquer achado, inclusive abaixo de crítico, Quando a matriz for avaliada, Então a varredura afetada fica `Falhou` e o gate de imagens não passa, mesmo com compatibilidade local aprovada ou lockfiles elegíveis pela T-055.
- Cenário: Dado um resultado ausente, incompleto, com erro operacional ou referente a outro digest, Quando o gate for avaliado, Então o conjunto não é aprovado; a prova local não substitui CI remoto nem identidade de digest no GHCR.

## MODIFICA

## REMOVE
