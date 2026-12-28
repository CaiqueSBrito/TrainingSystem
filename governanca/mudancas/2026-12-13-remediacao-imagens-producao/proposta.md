---
id: 2026-12-13-remediacao-imagens-producao
titulo: Remediar achados OSV nas quatro imagens de produção
trilha: padrao
estado: em-andamento
aprovacao: { por: humano, em: 2026-12-13, palavras: "Aprovo ambas" }
---

## Por quê

A [prova local T-046](../2026-12-01-deploy-producao/evidencias/T-046/prontidao-release/relatorio-prontidao-local.md) construiu `api`, `worker`, `web` e `backup`; as quatro varreduras de imagem retornaram exit 1. Os dois pacotes da ADR-0022 estão ausentes nesses artefatos, portanto a exceção de lockfiles da T-055 não resolve o gate de imagens. A [triagem defensiva](../2026-12-01-deploy-producao/evidencias/T-046/triagem-bases-release.md) atribui os achados a bibliotecas de sistema, bases e componentes empacotados, inclusive binários Go no backup.

## O que muda

- Atualizar apenas pins de bases e pacotes de sistema diretamente atribuídos aos achados, mantendo os majors vigentes, a distribuição de cada imagem, os hashes/digests e a carência da ADR-0007. Em API/worker, incluir o pin de `filelock` dos estágios de modelos no recorte, preservando instalação verificável por hash. A prova local anterior encontrou `filelock` corrigido apenas no runtime, não nos arquivos de requisitos dos estágios de modelos.
- Revalidar metadados e disponibilidade antes de selecionar cada versão. Começar pelos candidatos elegíveis no ecossistema atual; não declarar que uma atualização parcial limpa o artefato. Em `backup`, verificar a identidade, a versão do compilador e dos módulos Go de `gosu` e `age` no artefato resultante, sem inferir correção a partir da tag ou de atualização de APKs do SO.
- Provar compatibilidade no snapshot candidato: builds e identidade dos quatro artefatos, inicialização não-root, OpenAPI/web, inicialização de recuperação/reranker, backup e restauração isolados, Compose sem build e ausência das dependências sujeitas à ADR-0022. Executar uma matriz OSV local com o scanner fixado sobre os quatro **novos** artefatos. Conservar resultados brutos e vínculo ao digest; qualquer scan não aprovado bloqueia o gate de imagem. A execução remota e seus digests precisam de evidência própria.

## Fora do escopo

Suprimir achados, aceitar novos riscos, alterar o scanner ou o CI, mudar distribuição, major, introduzir substituto, recompilar binário de terceiro, fazer commit, push, publicação, promoção ou deploy. Não reexecutar scans para confirmar a falha dos mesmos artefatos.

## Riscos

Atualizações de base podem afetar ABI, OpenAPI, runtimes de ML e restauração. A triagem ainda não comprova uma solução integral elegível no recorte (em particular para os binários Go do backup). Se não houver artefato elegível que cubra um achado, documentar o bloqueio e submeter eventual mudança de distribuição ou substituição/recompilação de binário em decisão separada. A remediação permanece independente do gate de lockfiles T-055.
