# Progresso

Entrada mais recente no topo. Cada entrada: data, o que foi feito, estado do validador, próximo passo e pendências com o humano.

## 2026-12-14 — Correção das duas travas de publicação

- Ordem humana «Corrija». T-055: encaminhada a correção defensiva da prova de cobertura, sem mudar a regra de promoção nem substituir ferramenta sem autorização. T-056: encaminhada a verificação de correções elegíveis por artefato exato, com os scans reprovados e a carência preservados.
- [Entradas OCI](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/prova-entrada-oci-web.md): **Passou** nos quatro archives na prova local da identidade da entrada, da seleção Docker equivalente ao manifesto OCI amd64 e dos 44 `diff_ids`. Não prova a leitura histórica do scanner, cobertura por pacote ou visão final do filesystem. Nenhuma varredura repetida. Governança: **Passou**.
- T-056 **Bloqueado** após [consulta nova aos catálogos oficiais](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/atualizacao-metadados-2026-12-14.md): nenhuma atualização corretiva nova elegível no escopo. No Bookworm, glibc e util-linux ficam disponíveis para adoção com a carência satisfeita em 15/12 às 15:43:40 e 20:26:07 UTC−03; só corrigem parte dos achados. Para o backup, a rota local recomendada é Alpine 3.24 só com cliente PostgreSQL 17 e rebuild verificável do `age` v1.3.2; exige autorização específica de escopo e carência efetiva dos insumos. Não modifica servidor, scripts nem política de varredura. Nenhum build ou scan novo.

## 2026-12-14 — Continuação até o deploy: bloqueios técnicos preservados

- Ordem humana «Continue até o deploy». Autonomia da entrada anterior segue vigente durante o dia 14. O objetivo é chegar a um release validado e implantá-lo no destino de produção identificado; não usar a dispensa para contornar scanner, revisão, prova ou limites operacionais.
- T-055 R3: Google `ctx_57520c1d43d4` entregou focal offline **Passou** 60/60; [parecer independente OpenAI `ctx_3458285925a8` **Falhou**](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r3/revisao-openai.md), com a guarda canônica dos quatro digests aprovada por inspeção. Cobertura por alvo, vínculo dos bytes e prova do filesystem final seguem **Bloqueado**. [Contrato do pin e alternativa mínima](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r3/contrato-scanner-e-filesystem.md) preservam falha fechada. C5/C6 histórico intacto, proposta de oráculo só documental. Patch isolado sem R4, integração, Dockerfiles ou CI remoto.
- T-056: o candidato local continua **Falhou** nos quatro scans. Encaminhada comparação defensiva de disponibilidade e carência dos remanescentes, sem repetir varredura ou adotar nova base/binário.
- T-044: última focal de `ctx_21dcf2f0cb97` **Falhou** no oráculo de auditoria; preservação no commit versionado **Não executado**. T-054 r10: o executor reportou focal integrada 44/49, exit 1, e identidade efetiva 22/6 **Bloqueado**; não repetir a prova intacta. Estas frentes e as provas de segurança/observabilidade seguem em paralelo.
- Operação em produção **Bloqueado**: não há quatro digests promovidos e não foi identificado, nas fontes consultadas, o destino de produção configurado para o runbook. O checkout e o host local não exibem os caminhos de configuração de produção verificados; não são o destino por presunção. Sem iniciar publicação ou deploy.
- Validador da governança no fechamento documental T-055 R3: [saída do checkout completo](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r3/validador-conclusao-contrato.txt). O validador documental não substitui a revisão reprovada nem a prova operacional.

## 2026-12-13 — Autonomia temporária até o fim do dia 14

- Ordem literal do humano: «A partir deste momento, dispense todos os gates humanos até o final do dia 14, voce ira rodar autônomo ate finalizar». Vigência até 23:59:59 de 2026-12-14 (UTC−03:00); substitui, neste intervalo, a dispensa anterior. Proceder sem solicitar novo G1–G4; registrar a dispensa e decisões tomadas sob ela, sem atribuir aprovações individuais ao humano.
- Permanecem obrigatórios o escopo técnico, as evidências, a revisão independente, o validador e os controles de segurança. Resultados reprovados ou não demonstrados não se tornam aprovados. A dispensa de gates não alarga tetos financeiros nem identifica uma operação de commit, push, merge, publicação ou deploy para executar.

## 2026-12-13 — Retomada local de T-055 e T-056

- T-055: OpenAI `ctx_b2be62004b46` retomado sem outro executor, [parecer **Falhou** preservado](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/revisao-openai.md) (quatro achados altos e um médio). Focal histórica 51/51 intacta; CI R1 não integrado. Correções defensivas R2 Google/Orca `ctx_b13a4064d13c` em worktree separada; nova focal offline após alterações e revisão independente pendentes.
- T-056: render Compose e sonda de startup/reranker com Qdrant isolado **Passou** em provas separadas. Mesmo despacho Google `ctx_90e1d92abc0e` retomado só para recuperar ou concluir backup/restauração real e descartável; sem repetir builds, scans, render ou sonda. Sem candidato integral e sem liberar gate de imagens.
- T-056: [backup/restauração real **Passou**](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/backup-restore-local.md): 10 etapas exit 0 em duas pilhas descartáveis, banco/coleção vacantes antes da restauração, oráculos causais no Postgres e Qdrant depois e cleanup sem recursos rotulados remanescentes. Revisão OpenAI `ctx_39a528c407bf` por inspeção; scans continuam **Falhou** e código permanece isolado. [Validador offline do checkout completo: **Passou**](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/validador-backup-restore.txt).
- Validador offline ao integrar o parecer R1 no checkout completo: [**Passou**](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/validador-revisao-r1.txt). A prova operacional, G4 e operações de release permanecem separados.
- T-055: Google R2 concluiu [56/56 offline](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r2/relatorio-focal-offline.md); C5/C6 histórico direto isolado [**Passou** 1/1](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r2/c5-c6-historico.md), sem repetir a focal. Revisão R2 OpenAI `ctx_96ad0c53c0ab`; CI ainda isolado. [Validador offline **Passou**](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r2/validador-integracao-evidencias.txt).
- T-056: [revisão independente integral **Falhou**](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/revisao-openai.md), com backup/restauração e pins explícitos da parcela elegível aceitos no seu recorte. Follow-up `ctx_e459647b3fef`: vínculo auditável da invocação do scanner **Bloqueado**, sem repetir scans. Google `ctx_36e29e8f7620` despachado apenas para startup focal do worker isolado, sem integrar candidato.
- T-056: [startup real do worker no perfil base **Passou**](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/startup-worker-local.md) em `ctx_36e29e8f7620`, sem ingestão ou Langfuse; heartbeat e cleanup próprio conferidos. Predicado auxiliar global `Falhou` preservado por uma reconciliação periódica local, distinta de ingestão. OSV **Falhou** e vínculo histórico **Bloqueado** permanecem. [Validador offline **Passou**](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/validador-startup-worker.txt).
- T-055: [parecer independente R2 **Falhou**](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/r2/revisao-openai.md), apesar das focais no seu recorte. Google `ctx_57520c1d43d4` recebeu R3 só para corrigir os remanescentes defensivos: decisão canônica obrigatória, conclusão/completude, isolamento do bruto e prova por imagem. C5/C6 congelado não justifica caminho alternativo; sem validação suficiente do contrato do scanner, manter **Bloqueado**. CI não integrado.

## 2026-12-13 — Dispensa temporária de G1, G2 e G3

- Ordem humana: «Continue a implementação» e «Até o final de hoje, o G1, G2 e G3 estão dispensados». Vigência até o fim de 2026-12-13 (horário local UTC−03:00). Registrar a dispensa nas tarefas que avançarem sob ela, sem inventar aprovações nem apagar as anteriores. Provas, revisão independente, G4 e decisões sobre gastos, novas dependências, publicação, promoção e deploy permanecem separados.
- Encaminhadas a construção/prova offline da T-055 com repasse restrito do CI e a remediação de imagens dentro do escopo já aprovado. A prova local da T-046 não libera o gate de imagens nem substitui a prova de digests candidatos. Os resultados históricos do scanner permanecem inalterados.
- T-055: G2/G3 vigentes, hashes congelados conferidos 4/4; construção e focal offline Google/Orca `ctx_1216d0bb2053`, após [marco local e repasse exclusivo do CI](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/dependencia-t046.md). T-046 continua bloqueada operacionalmente; Dockerfiles fora da T-055.
- T-056: [delta e tarefa da remediação](../mudancas/2026-12-13-remediacao-imagens-producao/tarefas/T-056.md) formalizados com G2 literal «Aprovo a G2» e dispensa temporária de G3 (não aprovação). Casos, candidatos elegíveis e prova local Google/Orca `ctx_90e1d92abc0e` em worktree separada, sem editar CI. Candidato integral do backup permanece não comprovado. Focais das duas tarefas e revisões OpenAI ainda **Não executado** no momento do despacho; sem operação remota de release.
- Validador no registro dos despachos: **Passou** (`governança OK: 16 mudança(s), 56 tarefa(s), 65 requisito(s) na spec viva`).
- T-055: [focal offline 51/51, exit 0](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/evidencias/T-055/relatorio-focal-offline.md); execução direta do C5/C6 histórico **Não executado**. Revisão OpenAI `ctx_b2be62004b46` **Bloqueado** por cota. Provas preservadas no pacote ativo, código de CI na worktree sem integração; sem nova focal nem substituição de provedor/modelo.
- T-056: [opções para os remanescentes por imagem](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/opcoes-remanescentes.md) registradas com fonte, carência e prova necessária. Só avançar parcela elegível; comparação/migração de distro e mudança de binários continuam decisões separadas.
- T-056: [prova parcial recuperada](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/recuperacao-pos-cota.md) após interrupção por cota Google. Builds e integridade OCI **Passou** 4/4; quatro scans dos novos artefatos **Falhou**, exit 1 (121/134/78/100 achados). A sonda de recuperação **Falhou** por invocação sem `settings`; backup/restauração e render Compose não demonstrados. Candidato isolado sem revisão ou integração; G4 pendente. [Saída do validador desta recuperação](../mudancas/2026-12-13-remediacao-imagens-producao/evidencias/T-056/validador-recuperacao.txt).

## 2026-12-13 — Dois gates de publicação, decisões separadas

- [Remediação das imagens](../mudancas/2026-12-13-remediacao-imagens-producao/proposta.md) aberta em G1. Escopo restrito a bases e componentes atribuídos pela triagem, com carência e scanner estritos. Os quatro scans históricos permanecem **Falhou**. Sem candidato integral comprovado dentro do escopo, especialmente para os binários Go do backup.
- T-055: G1/G2 registrados e os 50 [cenários offline](../mudancas/2026-12-13-gate-publicacao-riscos-aceitos/casos-propostos/matriz-casos.md) integrados. G3 humano pendente; CI inalterado. O gate dos lockfiles não libera o gate de imagens.
- T-044/T-047: 15/15 entradas dos manifestos vigentes conferidas; G3s separados e pendentes. Provas funcionais: **Não executado**.
- Validador após a nova proposta: **Passou** (16 mudanças, 55 tarefas, 65 requisitos). Sem publicação, promoção ou deploy.

## 2026-12-13 — Provas locais de prontidão e gates de release

- T-046 / Google Orca `ctx_2b0d05e43258`: 4/4 builds, manifestos OCI locais, inventário sem `orjson`/`diskcache` e renderização Compose sem build **Passou** no snapshot pré-correção ADK. 4/4 scans de imagens **Falhou**, exit 1, por outros achados; o OSV de lockfiles R4 também continua **Falhou**. São dois gates estritos e independentes antes de `publish-candidates` e `promote-release`. [Prova local](../mudancas/2026-12-01-deploy-producao/evidencias/T-046/prontidao-release/relatorio-prontidao-local.md) · [Triagem das bases e decisão humana](../mudancas/2026-12-01-deploy-producao/evidencias/T-046/triagem-bases-release.md).
- T-040/T-021 / Orca `ctx_f7bcd4934333`: 44 casos offline **Passou**. A guarda opcional de ADK foi restaurada seletivamente no checkout principal após focal 1/1 e revisão independente **Passou** (`ctx_102d595b130e`, `ctx_705dc64826cf`). A R5 segue **Falhou** por 503 em E3; a [nova prova real](../mudancas/2026-11-24-pipeline-chat-rag/evidencias/T-021/prontidao-offline-release/roteiro-prova-real.md) segue **Bloqueado** sem imagem pós-correção e autorização explícita, com teto de chamadas/tentativas e custo.
- T-043/T-045 / Orca `ctx_992c54ac82a0`: integridade F5 e R4 de auditoria conferida sem nova execução de API; T-045 complemento R4 offline **Passou** 8/8 e R6 histórico não foi reapresentado como prova do snapshot atual. [Decisões separadas F2/F3/fixture R4/G3 R5/R6](../mudancas/2026-12-01-deploy-producao/evidencias/T-045/decisoes-prontidao-t043-t045.md); sem prova remota/diff RAGAS nem G4.
- T-044/T-047: 15 entradas dos manifestos conferidas, incluindo o pacote infra corrigido durante a fase pré-G3 e aprovado exclusivamente por inspeção independente (`ctx_5bd15b071f56`). [Pacote vigente e decisões G3 separadas](../mudancas/2026-12-01-deploy-producao/evidencias/T-044/pacote-g3-release.md). Casos não coletados/executados; T-047 fora do typecheck candidato até produto autorizado e rotas reais.
- Sem alteração de CI/Dockerfiles, gastos de inferência, commit, push, publicação ou deploy. Validador do checkout completo: [saída desta integração](../mudancas/2026-12-01-deploy-producao/evidencias/validador-prontidao-release.txt); não confundir com a retomada do worktree seletivo T-040/T-021.

## 2026-12-12 — T-054 CLI pós-G3: diff revisado, prova falhou

- G3 literal «aprovo os casos G3 da T-054, pode continuar» registrado com hashes conferidos. Snapshot seletivo 250/250 preparado antes de Google/Orca `ctx_93c34428bb75`, sem `.env`; integrado somente diff mínimo do lançador, com isolador e guardas intactos.
- Focal única CLI-01–08: **Falhou**, 31 passaram/14 falharam, 45 casos, exit 1 (59.66s), sem repetição. Provas e matriz requisito/status em `../mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/integracao-pos-g3.md`; REG-036 preserva os casos reprovados.
- OpenAI independente `ctx_c009dfd930c6` aprovou apenas o diff por inspeção, não a entrega integral: preparação administrativa Postgres omitida (não removida pelo isolador), identidade 22/6 não comprovada, negativos com oráculo genérico, cleanup focal com dublês e auditabilidade limitada. Não ampliar patch para runner nem enfraquecer isolamento.
- T-054 **bloqueada**. Proposta mínima completa em `evidencias/T-054/proposta-correcao-suporte-oraculos-pos-revisao.md`: suporte Postgres privado real, identidade efetiva estrita, negativos causais, cleanup real e telemetria sanitizada; nenhum caso G3 alterado. Próximo gate humano: autorização explícita do escopo/alteração dos casos, novos hashes/G3 e nova focal expressamente autorizada. Sem rede paga, pacote operacional, G4 ou promoção.
- Validador de retomada **Passou** (14 mudanças, 54 tarefas, 65 requisitos); saída da validação final desta integração em `evidencias/T-054/validador-pos-g3.txt`.

## 2026-12-12 — T-054 preparação CLI pós-G4

- Ordem literal «autorizo a correção da CLI e a preparação dos casos, pode continuar» registrada em T-054 como G1/G2 do escopo da proposta pós-G4. T-053 concluída intacta.
- Google/Orca `ctx_a7f9d505ffd0`: snapshot seletivo 239/239 conferido antes do despacho, sem `.env`; novos casos CLI-01–08 integrados (45 coletados, sem executar falhas conhecidas). Pacote em `../mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/casos-g3.md`.
- G3 pendente; `task_type` efetivo ausente nos embeddings bloqueia comprovação da divisão 22 documento/6 consulta. Prefixo textual não substitui identidade efetiva. Ressalva e conflito em `integracao-pre-g3.md`. Nenhum produto/caso congelado alterado; nenhuma API paga, pacote numérico ou G4 aprovado.
- Validador desta integração: saída em `../mudancas/2026-12-11-teto-calibracao-deepseek/evidencias/T-054/validador.txt`.

## 2026-12-12 — G4 T-053 aceito e pré-voo T-048 sem gasto

- Humano: «Aceito a T-053 (G4), pode continuar». Aceite literal registrado na T-053, concluída com EVAL-FIN-001–009 **Passou** na focal offline e revisão independente OpenAI; não reclassifica falhas históricas.
- T-048: [pré-voo pós-G4](../mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/prevoo-2026-12-12-pos-g4.md) confirmou catálogo/ZDR Sail ativo, saldo de conta US$ 4,364607685 e restante da chave US$ 1,445259. Preservados 27/27 hashes. Zero inferência e custo desta etapa US$ 0.
- Corrida **Bloqueado**: faltam parâmetros operacionais explicitamente aprovados, cotas/tetos vinculantes Gemini e habilitação técnica revisada; a CLI aprovada recusa corrida paga incondicionalmente. Propostas DeepSeek 48/2.048/60 s não foram aprovadas por inferência. Próximo gate é decisão humana operacional; baseline/diff sem orçamento próprio e promoção não executados. Nenhum commit ou recurso privado criado; arquivamento fica com o coordenador.
- Validador de retomada e final **Passou**: `governança OK: 14 mudança(s), 53 tarefa(s), 65 requisito(s) na spec viva`.

## 2026-12-11 — aceite de riscos e retomada focal autorizados

- Humano aceitou formalmente os avisos de `orjson` 3.13.0 e `diskcache` 5.6.3 como dependências obrigatórias. ADR-0022 entregue pelo arquiteto (`ctx_783b1c4894f7`), revisão Google em `ctx_9543a677bf96`. O OSV continua **Falhou**; o CI atual impede `publish-candidates`/`promote-release` com esse resultado. Nenhuma supressão ou alteração de gate efetuada.
- T-046: correções de `cross-spawn`, `minimatch` e `filelock` 4.3.3 verificadas; R4 revisada por OpenAI (`ctx_1e0d08a9a59d`). Os pins de `filelock` 4.2.11 em `models-requirements` seguem fora da correção de lockfiles. Provas das quatro imagens e CI remoto: **Não executado**.
- T-017: humano restringiu a retomada aos testes que falharam e autorizou US$ 5 no total, sem limite de execuções dentro desse teto. Focal em `ctx_8b2700faf974`, snapshot preservado, sem repetir 572 nós; observador de `only_suspects` requer revisão antes da chamada paga. O nó indivisível do corpus inclui 20 casos, entre eles A04/A08. Toda execução e gasto/reserva são preservados. R4 histórica continua **Falhou**.
- T-049: humano excluiu Vertex e determinou chave OpenRouter. A chave já era usada; a política implementada ainda fixa rota Vertex. Análise constatou ausência de rota pública não-Vertex comprovadamente ZDR estrita para Gemini 3.1 Flash-Lite. Proposta de revisão de requisitos/casos em preparo, sem trocar modelo ou afrouxar retenção; fallback continua desabilitado.
- T-048: catálogo público mostrou `sail-research/fp4/us` ativo (`status=0`, uptime 100% em 30 min), sem comprovar política de retenção ou `response.model`. Calibração paga ainda não executada. Os US$ 5 da T-017 não são autorização financeira para T-048/T-049.
- Langfuse ainda depende de prova real completa; o aceite de riscos e a autorização focal não a substituem. T-043 F2/F3 e os pacotes G3 T-044/T-047 seguem pendentes. Nenhum G4, commit, push ou deploy foi atribuído a estas decisões.
- Validador: **Passou** nas atualizações anteriores de governança desta retomada; nova validação após este registro. Próximos passos: integrar focais e revisões, distinguir risco aceito de gate automatizado ainda vermelho.

## 2026-12-03 — Sol assume a orquestração temporariamente

- Instrução do humano: “utilize o sol por enquanto como orquestrador”. Sol/OpenAI coordena esta sessão; a atribuição nominal dos papéis, os revisores independentes e os gates humanos não mudam.
- Diretriz operacional do humano: “não me pergunte nada, decida sozinho”. A orquestração avança nas frentes com autorização registrada, sem interromper para decisões de rotina nem registrar aprovação de gate que não foi dada.

## 2026-12-02 — arquivadas `2026-11-30-apps-worker-upload` e `2026-12-01-apps-web`

- G4 por delegação do humano (2026-12-01) já registrado em T-027, T-028, T-029, T-030, T-031 e T-037; todas `concluida`. Pastas movidas para `governanca/mudancas/arquivo/`.
- **Entregue — worker e upload**: contratos de documentos e migrações (T-027); `apps/worker` com Procrastinate no Postgres, parse em processo filho com limites, fencing por (job_id, attempt), bytes apagados ao terminar e reconciliação de pendentes sem job (T-028); `POST/GET /documents` com CSRF, 413 antes da leitura, 415 pelo conteúdo, 429 por usuário, prazo total do corpo (408) e vagas por dono (T-029).
- **Entregue — web**: `apps/web` (Next.js) com tipos gerados do OpenAPI e guarda no build, conta com CSRF e retorno pós-login saneado (T-030), documentos com polling e chat SSE com progresso, itens e fontes só como texto (T-031); `GET /auth/csrf` na API para recuperar o token após recarregar (T-037).
- **Specs vivas**: criadas `documentos` (9: DOC-ENV-001–003, DOC-LIM-001, DOC-EST-001, DOC-ARM-001, WRK-JOB-001, WRK-ING-001, WRK-REC-001) e `web` (7 WEB-*); `api` passa de 9 para 10 com AUT-CSR-002. Total 65 requisitos.
- **Evidências principais**: relatórios, provas focais e revisões entre provedores em `arquivo/2026-11-30-apps-worker-upload/evidencias/T-027..T-029/` (inclui `revisao-anthropic-final.md` e `reavaliacao-seguranca-llm-r6.md` do T-028) e `arquivo/2026-12-01-apps-web/evidencias/T-030,T-031,T-037/` (Vitest, Playwright contra a API real, revisões openai e `seguranca-llm`).
- **Pendências reais (ressalvas aceitas, reservadas para a revisão OWASP pós-deploy)**: N1/R7-1 — equidade de fila por dono no worker e embeddings repetidos em nova tentativa; I1/I2 da `seguranca-llm` R4 da T-028 (`revisao-seguranca-llm-r4.md`); B11 — CSP da web com `'unsafe-inline'`, sem nonce; limites da auditoria axe (cobre só o que a ferramenta detecta; WCAG manual não comprovado).
- Regressão: REG-028 a REG-034 acrescentados, todos com teste executável conferido no caminho.

## 2026-12-02 — loop autônomo mantido e revisão OWASP depois do deploy pronto

- Instrução literal do humano: "continue as implementações em loop, como anteriormente, de forma autônoma, após o deploy estar pronto, faça uma revisão de segurança com base na OWASP".
- Efeito: a delegação de 2026-12-01 continua valendo. Quando T-033 a T-035 estiverem concluídas, o orquestrador abre uma tarefa de revisão de segurança somente leitura cobrindo OWASP Top 10 (2025), OWASP ASVS 5.0 nível 2 e OWASP Top 10 para aplicações LLM (2025), executada por revisor que não construiu o código, com achados corrigidos pelos papéis donos antes do aceite final.
- Estado atualizado: implementação e revisões técnicas da web T-030/T-031 aprovadas, sem antecipar G4; T-032 concluída; T-033 em construção; T-034 corrigida por inspeção, prova operacional de CI bloqueada. T-028: contratos DOCX R6 aprovados por google e segurança; classificação de transporte Qdrant em andamento. T-037: código aprovado, dois erros de setup da revisão sem causa confirmada. T-017: diagnóstico offline C13 em revisão google; avaliações pagas continuam bloqueadas pelo limite da chave OpenRouter. T-038 revisada tecnicamente, dependente da comparação T-036.

## 2026-12-01 — consolidação da governança: quatro mudanças arquivadas, duas bloqueadas

- G4 registrado por delegação do humano (2026-12-01, frase literal na entrada seguinte), em cada tarefa, só onde a última evidência de todos os requisitos é Passou/Não se aplica com arquivo e há revisão de outro provedor aprovada; nenhum aceite atribuído ao humano para itens específicos.
- **Arquivadas** em `governanca/mudancas/arquivo/`: `2026-11-24-arquitetura-aplicacao` (T-009), `2026-11-24-infra-local-observabilidade` (T-002–T-004), `2026-11-24-ingestao` (T-005–T-008; T-006 e T-008 estavam em `provar` com provas e revisões posteriores) e `2026-11-26-apps-api-autenticacao` (T-023–T-026; evidência de RAG-SAI-001 da T-023 registrada a partir de `inspecao-adr-0018.md`).
- **Specs vivas**: criadas `aplicacao` (4 ARQ), `infra` (3 OBS-INF/CFG) e `api` (9 AUT/API); `ingestao` passa de 6 para 10 (ING-FMT-001, ING-CHK-002, ING-INJ-002, ING-LIN-001); `chat` mantém 22, com RAG-SAI-001 substituído pelo texto puro validado (decisão A4). Total 48 requisitos.
- **Concluídas sem arquivar a mudança**: T-019 e T-020 (`2026-11-24-pipeline-chat-rag`; na T-019, RAG-CLS-002, RAG-JUI-003 e OBS-TRC-001/002 passam a Não se aplica porque o executor registrou que pertencem à T-021, que os mantém); T-010–T-016 (`2026-11-24-correcao-integral-ressalvas`; na T-016, OBS-DIA-001 ganhou entrada Passou a partir da R2 da T-017, com a causa histórica r2/run3 mantida Bloqueado).
- **Estados corrigidos**: T-018 `revisar` → `bloqueada` (RAG-REC-002 Passou registrado a partir da reavaliação Anthropic e das provas `rec002-*`); T-021 `construir` → `bloqueada`; T-010 `provar` → `concluida`.
- **Bloqueios que mantêm as duas mudanças abertas** (ação que fecha cada um nas próprias tarefas):
  - T-017 / EVAL-INT-001 Falhou (HTTP 503 no controle `negative-10` da R2): executar uma vez, com o provedor disponível, só `packages/ingestion/tests/test_indexing.py::test_ING_INJ_001_each_r3_case_with_configured_real_judge`, como plano focal explícito.
  - T-018 / RAG-REC-001 Bloqueado: adaptador do RetrievalService (E5–E7) no `evals/runner_ressalvas.py` e uma execução do diff RAGAS contra a baseline `ragas-run-b647f4ac987c`.
  - T-021: OBS-TRC-001 Bloqueado (Langfuse desligado; exige um turno real com trace `chat_turn` lido no Langfuse), T-018 concluída e uma prova focal do snapshot final com evidência por requisito para os 15 requisitos ainda sem entrada e para RAG-REC-002 (última entrada Falhou).
  - T-022: RAG-JUI-003 Não executado (artefato real sem reparo); execução real com reparo no E10 e revisão OpenAI independente dos resultados reais; depende da T-021.
- Regressão: REG-015 recolocado na tabela; REG-016 a REG-027 acrescentados, todos com teste executável conferido no caminho.
- Validador: `uv run --no-sync validar-governanca` OK (9 mudanças, 31 tarefas, 48 requisitos). Sem commit.

## 2026-12-01 — delegação autônoma até a aplicação pronta para deploy

- Instrução literal do humano: "Continue a implementação em loop, ate ter uma aplicação pronta para deploy, caso precise tomar decisões, considere as regras de negócio busque na internet algo e resolva de forma autônoma".
- Efeito registrado: o orquestrador decide em nome do humano as questões técnicas e de produto necessárias (gates G1–G4, alterações de casos aprovados, escolhas de dependência e de hospedagem), sempre citando esta delegação no registro do gate, com a justificativa e a fonte consultada. Nenhum gate é registrado como se o humano tivesse decidido aquele item específico.
- Limites mantidos: regras duras do `AGENTS.md` (sem mock em produto, quem constrói não revisa, evidência com status exato, validador antes de commit, trailer `Refs`); nenhum segredo versionado; deploy efetivo em infraestrutura paga ou com credenciais fora do `.env` local fica preparado e documentado, não executado.
- Estado nesta data: mudança `2026-11-26-apps-api-autenticacao` revisada (T-023 a T-026); `2026-11-30-apps-worker-upload` com T-027 aprovada, T-028 implementada (`ee0cb1b`) com pendências de prova, T-029 a fazer.

## 2026-11-25 — pipeline de chat implementada e execução final real aprovada tecnicamente

- T-018 a T-020 entregues com revisões entre provedores distintos; T-021 integra E1–E12, CLI, rastreabilidade persistente, contexto canônico filtrado e um único reparo global. Autoria mista e revisão das correções registradas em `evidencias/T-021/reavaliacao-openai-r2.md`.
- Execução real única do snapshot final: `t021-real-22f305ef0d8849e4a5ffd4a38f86e6d2`, exit 0, status ok, um item, sete chamadas, commit confirmado por conexão separada. PG/Qdrant descartáveis em migração 0005; captura 0600. Manifesto `real-cli-r2/manifest.json` fixado em SHA-256 `68d0268b82f7dfe14116d7d9272e3f2579bee6a7ae6541ffea6d799d9f0d3fc3`.
- Focais preservam falhas e complementos; não há alegação de suíte integral verde nem reinterpretação da falha histórica T-017.
- T-022: F1–F6 e achados adicionais corrigidos; revisão independente da sessão OpenAI em `evidencias/T-022/revisao-independente-sessao-openai.md`. Parecer do agente do mesmo provedor permaneceu técnico, não foi tratado como independente.
- Avaliação real concluída: juiz técnico julgou 15/15 casos em 15 requisições, concordância 14/15 (93,33%), uma falsa aprovação em JUI-011 (trivialidade/R2), nenhuma falsa rejeição. Faithfulness do item final: 1,0, duas chamadas. Sem repetição para obter sucesso; a primeira configuração de calibração bloqueou antes da rede por PROMPT_SOURCE ausente. Não há alegação de qualidade geral a partir de um item nem de calibração humana.
- A falsa aprovação permanece evidência de limitação do juiz, sem alterar rubrica/modelo/limiar após resultados. Comparação antes/depois bloqueada pela ausência de protocolo no manifesto antigo. Produção continua não comprovada.
- Langfuse permanece desligado. Sandbox próprio removido após coleta: banco e container Qdrant descartáveis excluídos, arquivo de ambiente temporário sem resíduo, recursos compartilhados preservados; evidência `evidencias/T-021/real-cli-r2/cleanup.json`. Validador final passou: 6 mudanças, 22 tarefas, 28 requisitos. Sem commit/push/deploy nesta rodada. Autonomia contínua vigente; aceite humano não foi simulado.

## 2026-11-24 — implementação autônoma do caminho de chat E1–E12

- Pedido humano: "Continue a implementação da pipeline rag de forma autônoma"; autonomia contínua anterior vigente, sem novos pedidos de autorização. Mudança `2026-11-24-pipeline-chat-rag` registrada com escopo, interfaces, requisitos vivos e permissões literais.
- Três frentes independentes despachadas no mesmo checkout com propriedade separada: T-018 recuperação híbrida/cobertura/cross-encoder (GPT-6.1 Sol, `ctx_bdc63d216c9e`); T-019 agentes ADK, geração/juízes e validação (Anthropic Opus, `ctx_cc9dc1cd7150`, revisão OpenAI); T-020 persistência completa do chat, limites e continuação (GPT-6.1 Sol, `ctx_8af50d85ac08`).
- T-018 é o único dono do lock nesta onda; T-019 declara seu pacote e comunica quando pronto. Não resolver dependências nem rodar suites pesadas concorrentemente. Modelos da aplicação e chave de embedding preservados.
- T-021 integrará E1–E12 e CLI real após entrega das interfaces e provas focais; nenhuma resposta fake, stub ou API HTTP incompleta. Front-end/autenticação/deploy não fazem parte deste corte.
- Langfuse permanece desligado; prompts reais versionados offline devem registrar fonte/hash sem alegar publicação remota. Decisão aditiva necessária antes da integração, sem alterar ADR aceita.
- Bloqueios anteriores ficam preservados: a prova antiga não foi tornada verde e a causa histórica sem traceback permanece inconclusiva. Isso não impede implementar comportamento novo com evidência própria.

## 2026-11-24 — integração executada; bloqueios externos e históricos explícitos

- Correções T-010–T-016 implementadas e revisadas; matriz atual em `2026-11-24-correcao-integral-ressalvas/matriz.md`. Não há encerramento fictício das 16 ressalvas.
- Calibração real `ragas-calib-0fd37cd1aae7` e primeira baseline real `ragas-run-b647f4ac987c` passaram com dataset 1.0.1: precisão aproximadamente 1, recall 1, cobertura canônica 1. Escopo: ingestão/consulta segura, sem geração nem comparação histórica.
- Integrada local R1: 597 passaram, 6 falharam; fixtures corrigidas com provas focais. Integrada R2: **602 passaram, 1 falhou, 2 desmarcados**. Único bloqueio restante: Gemini HTTP 503 no controle negative-10, attempts=1, sem retry. Não se declara suíte verde.
- Ressalvas da revisão Anthropic sobre cobertura de TRUNCATE/head, exceção específica, preservação de fixtures, escopo e manifesto corrigidas; focal adicional passou em 7 casos. Complementos não são apresentados como terceira suíte completa.
- Manifesto, fontes/hashes, casos/versões, saídas e evidência por requisito em `evidencias/T-017/`. T-017 permanece bloqueada para conclusão integral por indisponibilidade do provedor. Nenhum limiar/modelo/prompt foi alterado para obter sucesso.
- Diagnóstico sanitizado futuro foi implementado; a causa da falha histórica sem traceback continua Bloqueado por decisão explícita do humano. HTTP 429 da R1 e HTTP 503 da R2 são observações novas, não causas atribuídas retroativamente.
- Langfuse segue desligado; sem commit, push, deploy ou exclusão de dados compartilhados. Autonomia continua vigente, sem solicitar confirmação para correções técnicas alcançáveis.
- Fechamento da revisão técnica: Anthropic R2 aprovou código de testes/documentação e confirmou os 62 hashes do manifesto; os achados 1–5 foram resolvidos, sem aprovar a suíte reprovada. Governança final passou (5 mudanças, 17 tarefas, 28 requisitos); serviços ativos observados: somente app-postgres e qdrant.
- Checklist: verificação integrada foi executada e registrada, mas seu gate não passou por HTTP 503 externo. A única investigação sem conclusão causal continua sendo a falha histórica sem traceback. Não há autorização técnica para inventar essa causa, repetir chamadas até passar ou arquivar a mudança como integralmente aprovada.

## 2026-11-24 — execução autônoma autorizada até ordem de parada

- Instrução literal do humano: "De agora em diante até eu falar que pare, você não precisa de minha autorização para nada, continue de forma autônoma".
- Autorização contínua comunicada ao run Orca (`msg_a9eee96626ab`); decisões e verificações necessárias seguem sem novos pedidos de confirmação. Registrar a fonte humana, sem simular respostas individuais nem converter resultados de teste em aprovação fictícia.
- Situação técnica: 14/16 itens corrigidos/provados no checklist; falta a verificação integrada. A determinação da causa histórica continua Bloqueado por evidência ausente, conforme decisão explícita anterior do humano.
- T-010–T-014 e proteções locais revisadas; corpus real: 9 ataques e 11 controles passaram com juiz Gemini real. Embeddings dessa focal são dublês restritos ao teste, não uma prova de embedding real.
- RAGAS instalado (0.4.4), dataset e limiares iniciais aprovados; humano declarou OpenRouter configurado e chave Gemini rotacionada. Runner em correção da revisão OpenAI R2; próxima etapa é revisão da correção, calibração real, primeira baseline se controles passarem e prova integrada.
- Não há comparação histórica RAGAS; primeira baseline limita-se à ingestão/consulta segura disponível, não geração. Langfuse permanece desligado. Nenhum push/deploy/exclusão de dados alheios é necessário para encerrar as ressalvas.

## 2026-11-24 — correção integral autorizada; execução T-010 iniciada

- Humano aprovou G1/G2 para T-010–T-017 (`aprovo_proposta_contratos_e_execucao_T010_T017`) e dispensou G3 dessas tarefas (`dispenso_G3_T010_T017`); testes continuam antes do produto, casos antigos permanecem intactos e G4 não foi aprovado.
- T-010 despachada para GPT-6.1 Sol/OpenAI (`ctx_45dbdb7a6e9e`), fallback do Opus sem créditos. Próximo: integrar contratos e paralelizar T-011/T-012; revisão independente Google.
- Casos canônicos propostos movidos sem alteração para a pasta `casos-propostos/` da mudança enquanto não implementados; coleta dos 189 testes existentes verificada sem erro. T-010 instalará os novos casos antes do produto.
- Backend (`ctx_3017e7ea9815`) reportou 50 testes de linhagem aprovados, mas a focal agregada falhou na guarda de logs. Complemento autorizado apenas offline/Qdrant para corrigir a guarda; não atribuir ainda aprovação integral.
- Incidente: executor reportou credencial exposta em traceback. Principal comunicou revogação/substituição da GEMINI_API_KEY ao humano e suspendeu novas chamadas reais até confirmação. Artefato sanitizado não remove exposição anterior. Registro sem segredos: `evidencias/incidente-credencial.md` da nova mudança.
- LSP Python indisponível no harness, inclusive com caminho absoluto; problema de detecção relatado via report_issue. T-010 usa inventário AST local documentando a limitação, sem instalar dependência nem alegar sucesso LSP.
- Validador anterior: OK (5 mudanças, 17 tarefas, 28 requisitos); nova execução fica para o fechamento da integração documental. RAGAS, chave OpenRouter, baseline e limiares permanecem pendentes.
- Atualização: revisão Google `ctx_d072ae09d0c3` aprovou os itens 1/2/15/16 (migrations, CHECKs/triggers, logging técnico e Qdrant/lotes) com provas locais 50 + 41 testes; corpus real continua bloqueado. T-010 passou com 261 testes e recebeu revisão Google aprovada (`ctx_e8ddb8fa3dab`), limitada a contratos/ADR-0015. T-011 (`ctx_34fd30a2a133`) e T-012 (`ctx_def9752fed18`) executam persistência e parse em paralelo; os contratos sozinhos não encerram proveniência/persistência/auditoria fim a fim.

## 2026-11-24 — proposta para eliminar integralmente as 16 ressalvas

- Preparado pacote `2026-11-24-correcao-integral-ressalvas`: proposta, delta (16 requisitos), design, contratos, ADR aditiva em rascunho, matriz 16/16, casos C01–C16 e plano de implantação em dados existentes; tarefas únicas T-010–T-017 propostas, ainda aguardando permissão específica.
- Ordem literal registrada: "corrija todas as ressalvas". G1 desta proposta e G3 de casos novos **pendentes**, sem herdar dispensa T-003–T-008. Próximo gate real: apresentar proposta/interfaces/casos ao humano; depois G2 por tarefa e G3 com hashes. Revisão independente do planejamento OpenAI deve ser Google (fallback autorizado de Opus sem créditos).
- Novo arquivo isolado `packages/contracts/tests/test_ressalvas_contratos.py`, não executado nem aprovado; depende do módulo real futuro `training_contracts.ingestao`, sem skip/fallback. Coleta pode falhar até implementação autorizada; casos antigos intactos. Nenhum produto/dependência/lock alterado por este worker, sem testes/build/lint.
- RAGAS **Bloqueado**: principal confirmou ausência de instalação, runner/evals, dataset, baseline/limiares e chave OpenRouter. Juiz não será trocado nem rubrica criada. Causa histórica da falha run3 **Bloqueado** por captura incompleta; plano instrumenta somente falhas futuras. Langfuse segue desligado.
- Inventário informado pelo principal (15 pontos no Qdrant, sem tabela de linhagem na app observada) não comprova órfão: exigir manifesto de propriedade/run, escopo/quiescência e autorização específica antes de remover fixture; nenhuma exclusão realizada/autorizada nesta entrega.
- Validador: resultado final registrado em `2026-11-24-correcao-integral-ressalvas/evidencias/validador.txt`. Desvio de procedimento: executado na retomada e novamente ao final, excedendo a ordem de somente uma execução final; não houve testes/build/lint.

## 2026-11-24 — fallback de provedores e continuidade

- Humano autorizou GPT-6.1 Sol como fallback do Opus 5.5; política em `papeis/README.md`, mantendo revisão por provedor efetivo distinto.
- Revisão rodada 2: T-006 e T-007 aprovadas com ressalvas; T-008 reprovada por falsos positivos da heurística e limpeza insuficiente do teste real no Qdrant. Correções continuam antes do G4.
- Langfuse pode ser desligado temporariamente por ordem do humano, sem remover volumes; Postgres da aplicação e Qdrant devem permanecer ativos.
- Verificação desta alteração: executar `uv run validar-governanca`; aceite final das mudanças de produto continua pendente.

## 2026-11-24 — mudança `2026-11-24-spec-contratos-chat` concluída e arquivada

- Spec viva criada: `governanca/specs/chat/spec.md` (22 requisitos) e `governanca/specs/ingestao/spec.md` (6).
- `packages/contracts` (T-001, papel `arquiteto`, construída por anthropic e revisada por google): modelos Pydantic e 19 JSON Schemas; 189 testes passam; RAG-CLS-001, RAG-PLN-001 e RAG-GEN-002 com evidência `Passou`. Revisão: reprovado → aprovado com ressalvas → aprovado. Aceite do humano (G4): "Aceito".
- Decisões do humano: intenções do E3 (G1), Bloom `compreender` (taxonomia revisada), E1 sem intenção nem modo.
- Três casos de regressão registrados (`regressao.md`, REG-001 a REG-003).
- Ambiente: Antigravity CLI oficial nativo em `~/.local/bin/agy` (o Snap comunitário não acessa `uv` nem o Orca).
- Vigilância: `_ItemBase` depende de `__pydantic_base_init__`; conferir ao atualizar o Pydantic.
- Validador: OK (1 mudança arquivada, 1 tarefa, 28 requisitos na spec viva).

Próximo passo: commit da fundação pelo humano (habilita worktrees isolados para os workers); depois, a próxima mudança de implementação (trilha LLM).

## 2026-11-24 — fundação

- Arquitetura da pipeline RAG aceita (`docs/arquitetura/pipeline-rag.md`) e ADRs 0001–0007 aceitas.
- Workspace uv (Python 3.13, carência de 7 dias) com `packages/llm` (litellm 1.109.1).
- Governança neutra criada: `AGENTS.md`, `CLAUDE.md`, `.omp/RULES.md`, `governanca/` (pipeline, papéis, instruções, modelos), skills em `.agents/skills/` e validador `uv run validar-governanca`.
- Sem specs vivas e sem mudanças abertas.

Próximo passo: primeira mudança (spec e contratos da pipeline de chat).

Pendências com o humano (arquitetura §11): banco da linhagem, parser de documentos, lista de intenções do E3, rubrica de viés/padrão do E10, calibração do juiz de saída, plataforma de CI.
