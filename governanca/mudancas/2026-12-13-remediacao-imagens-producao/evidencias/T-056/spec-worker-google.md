# T-056 — Remediar localmente os pins elegíveis

Papel `avaliacao-observabilidade`, Google/Antigravity via Orca. Leia `AGENTS.md`, `governanca/pipeline.md`, `governanca/papeis/avaliacao-observabilidade.md`, a proposta, delta e tarefa da mudança `2026-12-13-remediacao-imagens-producao`. Leia a triagem e o relatório da prova local da T-046 referenciados pela tarefa. A worktree isolada tem snapshot seletivo dos insumos do coordenador; não escrever no checkout principal nem copiar ou ler `.env` real. A tarefa tem G2 literal «Aprovo a G2» e G3 **dispensado somente até o fim de 2026-12-13**, não aprovado. G4 pendente.

## O que fazer

1. Escreva casos focais e oráculos por DEP-IMG-002, DEP-IMG-003 e DEP-SUP-005 antes de alterar pins. Reuse testes/operadores locais existentes sem editar casos históricos; registre seletores e insumos. Faça pré-voo com metadados oficiais e hora UTC: candidato publicado há pelo menos sete dias, disponível para a distribuição, major e plataforma atuais; confirme o digest/hash e versões efetivas, incluindo os dois locais de `pip`, `filelock` com hashes e os binários `gosu` e `age` e seus compilador/módulos Go. A carência não está dispensada. Não reproduzir vulnerabilidades.
2. Aplique apenas mudanças corretivas elegíveis, demonstradas e atribuídas pela triagem, com compatibilidade reproduzível. Se um componente não tiver candidato elegível, registre-o e a razão concreta; conclua a parte alcançável, mas não declare aprovação do gate. Em especial, não alegue correção de binário Go por atualização de libs do SO ou pela tag do APK. Se um pin de base exigir alterar Compose por um contrato vigente, preserve o contrato e reporte o conflito em vez de editar Compose ou burlar casos.
3. Prove uma vez, focalmente, apenas o snapshot resultante. Construa cada imagem alterada uma vez; use nomes/recursos descartáveis, ambiente sintético sem segredos, sem tocar em serviços/volumes compartilhados. Valide identidade OCI, não-root, OpenAPI/web, recuperação/reranker sem chamadas externas pagas, backup/restauração isolados, ausência de `orjson`/`diskcache`, Compose sem build. Matriz OSV fixada estrita somente sobre os quatro novos artefatos se houver quatro candidatos elegíveis; nunca repetir scanner sobre digest histórico. Mantenha saída bruta, exits, hashes de insumos, identidade/digest e limites. Não omita `Falhou` ou use `Passou` se faltar ambiente; use `Bloqueado` com motivo. Nenhuma suíte ampla, build ou scan redundante.

## Pode editar

`apps/api/Dockerfile`, `apps/worker/Dockerfile`, `apps/web/Dockerfile`, `infra/backup/Dockerfile`, os dois `apps/{api,worker}/models-requirements.txt` (só `filelock` com hashes), novos casos exclusivos de T-056 e artefatos novos em `governanca/mudancas/2026-12-13-remediacao-imagens-producao/{casos-propostos,evidencias/T-056}/`. Não alterar esta spec.

## Não pode

Alterar CI, scanner, Compose, scripts de runtime, lockfiles, casos congelados ou históricos, adicionar dependência, trocar major ou distribuição, introduzir substituto, compilar/recompilar binário de terceiro, ler segredos, chamar inferência real, explorar/reproduzir vulnerabilidade, operar CI remoto, publicar ou fazer deploy, commit, merge ou push. Consulta de metadados públicos e downloads de artefatos elegíveis para build local são o único uso externo previsto além do scanner normal fixado.

## Ao terminar

Entregue somente diff da worktree e relatório com arquivos novos, casos/hashes, matriz requisito → status exato → prova, comandos/exits observados, lacunas, recursos descartáveis usados e cleanup. Não altere frontmatter. Reporte ao coordenador pelo Orca; revisão independente OpenAI posterior. Sem G4 nem liberação operacional.
