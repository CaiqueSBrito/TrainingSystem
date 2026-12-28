# Matriz de casos propostos offline — T-055 (G3 pendente)

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055` — Separar a elegibilidade de release do resultado bruto do OSV
- **Requisitos cobertos:** `DEP-SUP-002`, `DEP-SUP-003`, `DEP-SUP-004`
- **Estado de aprovação:** Proposto — **Gate G3 pendente** (nenhum caso aprovado ainda)
- **Estado de execução:** `Não executado` nesta etapa
- **Escopo deste pacote:** Somente especificação de casos offline pré-G3. Nenhuma edição de CI, código de produto, tarefa ou casos existentes. Decisões de implementação ficam fora deste pacote.

## Regras para execução offline pós-G3

1. **Fixtures locais, sem rede:** Todos os 50 casos (`CS-001` a `CS-050`) devem ser executáveis localmente em ambiente isolado, usando apenas fixtures sintéticas/locais em disco, sem acesso à internet, sem GitHub Actions remoto, sem registry GHCR e sem operação de imagens reais.
2. **Sem mock da regra sob teste:** Dublês/fixtures representam apenas as entradas externas (saídas/relatórios do scanner, metadados de execução/revisão, resultados de varredura de imagem e provas de ausência); a lógica real de decisão, verificação de integridade, vinculação e fail-closed é exercitada diretamente.
3. **Congelamento pós-G3:** Após aprovação humana em G3 (com registro de caminhos e SHA-256 na tarefa `T-055`), nenhum caso aprovado pode ser relaxado ou alterado sem novo gate humano.
4. **Falha fechada obrigatória:** Qualquer condição negativa, ambígua, incompleta, adulterada ou fora do escopo exato da ADR-0022 deve resultar em `bloqueado`.

## Arquivos deste pacote

- `matriz-casos.md` — este índice e matriz de rastreabilidade completa (`CS-001`..`CS-050`).
- `dep-sup-002-resultado-bruto.md` — casos detalhados de `DEP-SUP-002` (`CS-001`..`CS-006`).
- `dep-sup-003-elegibilidade-lockfiles.md` — casos detalhados de `DEP-SUP-003` (`CS-007`..`CS-032`).
- `dep-sup-004-prova-ausencia-digest.md` — casos detalhados de `DEP-SUP-004` (`CS-033`..`CS-050`).

## Resumo de cobertura por requisito e dimensão

| Requisito | Dimensões cobertas | Casos | Qtd |
| --- | --- | --- | --- |
| `DEP-SUP-002` | Resultado bruto vs. veredito (5 aceitos, limpo, aviso extra, erro operacional), proibição de supressão/omissão de lockfile, relatório como dado inerte | `CS-001`–`CS-006` | 6 |
| `DEP-SUP-003` | Conjunto exato limpo/aceito, aliases (conhecidos e negativos), origem (lockfile/pacote), versão, cardinalidade (extra/subconjunto), duplicação/dados ambíguos, erros operacionais/inconsistência, completude/integridade, frescor/vínculo | `CS-007`–`CS-032` | 26 |
| `DEP-SUP-004` | Quatro imagens finais (`api`, `worker`, `web`, `backup`) por digest, preservação de demais gates, negativos de presença/cobertura, integridade/origem da prova, vínculo (digest/identidade/revisão/execução/tag), varredura de imagem e acoplamento com `DEP-SUP-003` | `CS-033`–`CS-050` | 18 |
| **Total** | | **`CS-001`–`CS-050`** | **50** |

---

## Matriz completa de casos (`CS-001` a `CS-050`)

### Bloco A — Resultado bruto versus decisão (`DEP-SUP-002`)

| Caso | Requisito | Categoria | Cenário / Fixture local | Oráculo: resultado bruto | Oráculo: decisão |
| --- | --- | --- | --- | --- | --- |
| `CS-001` | `DEP-SUP-002` | Bruto vs. decisão (aceito) | 5 avisos exatos da ADR-0022 em `uv.lock`, 0 em `package-lock.json`, exit `1` | `Falhou` (exit `1`), saída original com os 5 IDs visíveis | `elegível por exceção` (separado do bruto) |
| `CS-002` | `DEP-SUP-002` | Bruto vs. decisão (limpo) | 0 achados em ambos os lockfiles, exit `0` | `Passou` (exit `0`), saída original visível | `elegível sem exceção` (separado do bruto) |
| `CS-003` | `DEP-SUP-002` | Bruto vs. decisão (extra) | 5 avisos ADR-0022 + 1 aviso novo, exit `1` | `Falhou` (exit `1`), todos os 6 avisos visíveis | `bloqueado` |
| `CS-004` | `DEP-SUP-002` | Bruto vs. decisão (erro) | Erro operacional do scanner (exit `2` / falha I/O) | `Falhou` com erro operacional visível | `bloqueado` |
| `CS-005` | `DEP-SUP-002` | Não supressão / alvos | Tentativa de suprimir avisos ou omitir um dos 2 lockfiles | Falha na verificação; ambos os lockfiles obrigatórios | `bloqueado` |
| `CS-006` | `DEP-SUP-002` | Dados inertes (segurança) | Payload de shell / `${{ ... }}` / prompt injection no relatório | Preservado como texto inerte, sem execução nem vazamento | `bloqueado` (sem bypass nem efeito colateral) |

### Bloco B — Elegibilidade exata dos lockfiles (`DEP-SUP-003`)

| Caso | Requisito | Categoria | Cenário / Fixture local | Oráculo: elegibilidade lockfiles |
| --- | --- | --- | --- | --- |
| `CS-007` | `DEP-SUP-003` | Conjunto exato limpo | Relatório íntegro/completo dos 2 lockfiles, 0 achados, exit `0`, mesma execução/revisão | **Permitido (sem exceção)** |
| `CS-008` | `DEP-SUP-003` | Conjunto exato aceito | Relatório íntegro/completo com exatamente os 5 avisos ADR-0022 (`orjson` `3.13.0`, `diskcache` `5.6.3`) em `uv.lock` e 0 em `package-lock.json`, exit `1` | **Permitido (por exceção ADR-0022)** |
| `CS-009` | `DEP-SUP-003` | Aliases conhecidos (positivo) | Exatamente os 5 avisos aceitos trazendo aliases conhecidos da ADR-0022 no mesmo achado | **Permitido (por exceção ADR-0022)** — aliases não contam como avisos distintos |
| `CS-010` | `DEP-SUP-003` | Negativo de alias (camuflagem) | 6º aviso com ID novo declarando alias de um dos 5 aceitos | **Bloqueado** |
| `CS-011` | `DEP-SUP-003` | Negativo de alias (ambíguo/divergente) | Alias desconhecido substituindo aviso aceito, ou alias conhecido associado a pacote/versão/lockfile divergente | **Bloqueado** |
| `CS-012` | `DEP-SUP-003` | Negativo de origem (lockfile) | Aviso aceito reportado em `apps/web/package-lock.json` ou caminho diferente de `uv.lock` | **Bloqueado** |
| `CS-013` | `DEP-SUP-003` | Negativo de origem (pacote trocado) | Troca cruzada de avisos entre `orjson` e `diskcache` | **Bloqueado** |
| `CS-014` | `DEP-SUP-003` | Negativo de origem (pacote alheio) | Aviso da ADR-0022 associado a um terceiro pacote no `uv.lock` | **Bloqueado** |
| `CS-015` | `DEP-SUP-003` | Negativo de versão (`orjson`) | `orjson` em versão != `3.13.0` (`3.13.1`, `3.12.0`, `3.13.0.post1`, vazia/nula) | **Bloqueado** |
| `CS-016` | `DEP-SUP-003` | Negativo de versão (`diskcache`) | `diskcache` em versão != `5.6.3` (`5.6.4`, `5.6.2`, vazia/nula) | **Bloqueado** |
| `CS-017` | `DEP-SUP-003` | Negativo de cardinalidade (adicional) | Os 5 aceitos + 1 aviso novo (em `orjson`, outro pacote de `uv.lock`, ou `package-lock.json`) | **Bloqueado** |
| `CS-018` | `DEP-SUP-003` | Negativo de cardinalidade (subconjunto) | Subconjunto próprio não vazio dos 5 aceitos (4/5, 1/5, só `orjson`, só `diskcache`) | **Bloqueado** |
| `CS-019` | `DEP-SUP-003` | Negativo de duplicação ambígua | Mesmo PYSEC repetido com versão/pacote/lockfile divergente ou sem unicidade verificável | **Bloqueado** |
| `CS-020` | `DEP-SUP-003` | Negativo de dados ambíguos | Achado com ID, pacote, versão ou origem ausente/nulo/inválido | **Bloqueado** |
| `CS-021` | `DEP-SUP-003` | Negativo de erro operacional | Scanner termina com código > 1 ou erro operacional, mesmo com relatório de 0 ou 5 achados | **Bloqueado** |
| `CS-022` | `DEP-SUP-003` | Negativo de inconsistência (exit 0 + achados) | Conclusão exit `0`, mas relatório contém achados (inclusive os 5 aceitos) | **Bloqueado** |
| `CS-023` | `DEP-SUP-003` | Negativo de inconsistência (exit 1 + 0 achados) | Conclusão exit `1`, mas relatório declara 0 achados | **Bloqueado** |
| `CS-024` | `DEP-SUP-003` | Negativo de conclusão ausente | Relatório sem conclusão verificável do scanner | **Bloqueado** |
| `CS-025` | `DEP-SUP-003` | Negativo de completude (ausente/vazio) | Relatório inexistente ou com 0 bytes | **Bloqueado** |
| `CS-026` | `DEP-SUP-003` | Negativo de integridade (malformado) | JSON truncado, inválido ou schema incompatível | **Bloqueado** |
| `CS-027` | `DEP-SUP-003` | Negativo de completude (1 lockfile) | Relatório cobre só `uv.lock` ou só `apps/web/package-lock.json` | **Bloqueado** |
| `CS-028` | `DEP-SUP-003` | Negativo de integridade (adulterado) | Relatório alterado em 1 byte em relação ao hash/selo da varredura | **Bloqueado** |
| `CS-029` | `DEP-SUP-003` | Negativo de frescor (outra revisão) | Relatório vinculado a commit SHA diferente da revisão avaliada | **Bloqueado** |
| `CS-030` | `DEP-SUP-003` | Negativo de frescor (outra execução) | Relatório vinculado a `run_id`/`run_attempt` diferente da execução atual | **Bloqueado** |
| `CS-031` | `DEP-SUP-003` | Negativo de frescor (sem vínculo) | Relatório sem metadados verificáveis de execução ou revisão | **Bloqueado** |
| `CS-032` | `DEP-SUP-003` | Negativo de frescor (hash do lockfile) | Hash do lockfile no relatório diverge do arquivo real da revisão avaliada | **Bloqueado** |

### Bloco C — Prova de ausência por digest nas quatro imagens finais (`DEP-SUP-004`)

| Caso | Requisito | Categoria | Cenário / Fixture local | Oráculo: promoção de release |
| --- | --- | --- | --- | --- |
| `CS-033` | `DEP-SUP-004` | Positivo completo (4 imagens) | Lockfiles elegíveis + `api`, `worker`, `web`, `backup` com varredura aprovada e prova íntegra de ausência de `orjson` e `diskcache` no mesmo digest, execução e revisão + demais gates verdes | **Permitido** exclusivamente para os 4 digests validados |
| `CS-034` | `DEP-SUP-004` | Preservação dos demais gates | `DEP-SUP-003` e `DEP-SUP-004` válidos, mas gate existente do CI (`governanca`, `python-tests` ou `web`) reprovado | **Bloqueado** (`DEP-SUP-004` não substitui demais gates) |
| `CS-035` | `DEP-SUP-004` | Negativo de ausência (`orjson` presente) | `orjson` detectado na imagem final de `api`, `worker`, `web` ou `backup` (4 subcasos) | **Bloqueado** para todas as 4 imagens (atômico) |
| `CS-036` | `DEP-SUP-004` | Negativo de ausência (`diskcache` presente) | `diskcache` detectado na imagem final de `api`, `worker`, `web` ou `backup` (4 subcasos) | **Bloqueado** para todas as 4 imagens (atômico) |
| `CS-037` | `DEP-SUP-004` | Negativo de ausência (cobertura parcial) | Prova comprova ausência só de `orjson` ou só de `diskcache` | **Bloqueado** |
| `CS-038` | `DEP-SUP-004` | Negativo de ausência (imagem faltante) | Falta prova de 1 das 4 imagens obrigatórias (`api`, `worker`, `web` ou `backup`) | **Bloqueado** para todas as 4 imagens |
| `CS-039` | `DEP-SUP-004` | Negativo de integridade (adulterada) | Prova modificada em 1 byte após geração (hash/selo divergente) | **Bloqueado** |
| `CS-040` | `DEP-SUP-004` | Negativo de integridade (malformada/injeção) | Prova vazia/truncada/inconclusiva ou com payload de injeção | **Bloqueado** (e zero execução de payload) |
| `CS-041` | `DEP-SUP-004` | Negativo de integridade (origem inválida) | Prova de estágio intermediário/builder ou evidência local histórica (ex.: T-046) | **Bloqueado** |
| `CS-042` | `DEP-SUP-004` | Negativo de vínculo (digest da prova) | Digest da prova de ausência diverge do digest candidato a promover | **Bloqueado** |
| `CS-043` | `DEP-SUP-004` | Negativo de vínculo (digest da varredura) | Digest da varredura de imagem diverge do digest candidato/prova | **Bloqueado** |
| `CS-044` | `DEP-SUP-004` | Negativo de vínculo (identidade trocada) | Prova gerada para `api` apresentada como sendo de `worker` | **Bloqueado** |
| `CS-045` | `DEP-SUP-004` | Negativo de vínculo (outra revisão) | Prova ou varredura oriunda de commit SHA diferente | **Bloqueado** |
| `CS-046` | `DEP-SUP-004` | Negativo de vínculo (outra execução) | Prova ou varredura oriunda de `run_id`/`run_attempt` diferente | **Bloqueado** |
| `CS-047` | `DEP-SUP-004` | Negativo de vínculo (tag mutável / digest alheio) | Promoção tenta usar tag mutável (`:latest`) ou digest fora do conjunto validado | **Bloqueado** |
| `CS-048` | `DEP-SUP-004` | Negativo de varredura (reprovada) | Varredura de imagem reprovada pela política vigente em 1 das 4 imagens, mesmo com prova de ausência limpa | **Bloqueado** para todas as 4 imagens |
| `CS-049` | `DEP-SUP-004` | Negativo de varredura (ausente/erro) | Varredura de imagem ausente, incompleta ou com erro operacional em 1 das 4 imagens | **Bloqueado** para todas as 4 imagens |
| `CS-050` | `DEP-SUP-004` | Negativo de pré-condição (`DEP-SUP-003`) | Lockfiles não elegíveis (`DEP-SUP-003` bloqueado), mesmo com 4 imagens aprovadas e limpas | **Bloqueado** |
