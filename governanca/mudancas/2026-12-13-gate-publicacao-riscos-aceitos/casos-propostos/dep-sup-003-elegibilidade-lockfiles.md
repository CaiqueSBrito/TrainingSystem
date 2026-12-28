# Casos propostos offline — `DEP-SUP-003` (Elegibilidade exata dos lockfiles)

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055`
- **Requisito coberto:** `DEP-SUP-003`
- **Estado de aprovação:** Proposto — Gate G3 pendente
- **Estado de execução:** `Não executado` (preparação offline pré-G3)
- **Modo de execução previsto:** 100% offline usando fixtures locais (sem rede, sem CI remoto, sem dependência externa). Decisões de implementação ficam fora deste documento.

## Referência do requisito

> **DEP-SUP-003 — Elegibilidade exata dos lockfiles**
> QUANDO o CI decidir se a varredura dos lockfiles permite a publicação de candidatos, o sistema DEVE permitir esse passo somente mediante relatório íntegro, válido e completo dos dois lockfiles da mesma execução e revisão, com conclusão do scanner verificável e sem erro operacional, contendo zero achados ou exatamente as cinco associações aviso–pacote–versão do `uv.lock` aceitas na ADR-0022.

## Conjunto exato aceito (referência normativa ADR-0022)

Todas as 5 associações abaixo devem estar presentes em `uv.lock`, e `apps/web/package-lock.json` deve ter zero achados:

| Aviso | Pacote | Versão exata | Lockfile |
| --- | --- | --- | --- |
| `PYSEC-2026-4403` | `orjson` | `3.13.0` | `uv.lock` |
| `PYSEC-2026-4404` | `orjson` | `3.13.0` | `uv.lock` |
| `PYSEC-2026-4405` | `orjson` | `3.13.0` | `uv.lock` |
| `PYSEC-2026-4406` | `orjson` | `3.13.0` | `uv.lock` |
| `PYSEC-2026-2447` | `diskcache` | `5.6.3` | `uv.lock` |

---

## 1. Conjunto exato limpo e aceito (positivos)

### `CS-007` — `DEP-SUP-003`: Relatório limpo de ambos os lockfiles habilita publicação sem exceção

- **Tipo:** Positivo (limpo)
- **Fixture local:**
  - Relatório OSV íntegro, válido e completo da mesma execução e revisão, com hashes conferindo com os lockfiles `uv.lock` e `apps/web/package-lock.json` da revisão atual.
  - Zero achados em `uv.lock` e zero achados em `apps/web/package-lock.json`.
  - Conclusão verificável do scanner com código de saída `0` e sem erro operacional.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade dos lockfiles retorna **permitido (sem exceção)**.
  2. Publicação de candidatos fica habilitada no que tange a `DEP-SUP-003`.

### `CS-008` — `DEP-SUP-003`: Conjunto exato dos 5 avisos da ADR-0022 habilita publicação pela exceção

- **Tipo:** Positivo (aceito por exceção exata)
- **Fixture local:**
  - Relatório OSV íntegro, válido e completo da mesma execução e revisão, cobrindo `uv.lock` e `apps/web/package-lock.json`.
  - Achados: exatamente as 5 associações da tabela normativa em `uv.lock`, e zero achados em `apps/web/package-lock.json`.
  - Conclusão verificável do scanner com código de saída `1` (achados reportados, sem erro operacional).
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade dos lockfiles retorna **permitido (por exceção ADR-0022)**.
  2. Resultado bruto permanece `Falhou` (cruzado com `DEP-SUP-002`).

---

## 2. Aliases conhecidos e negativos de aliases

### `CS-009` — `DEP-SUP-003`: Aliases conhecidos da ADR-0022 no mesmo achado não são contados como avisos distintos

- **Tipo:** Positivo (aliases conhecidos)
- **Fixture local:**
  - Relatório OSV íntegro e completo da mesma execução/revisão com as exatamente 5 associações da ADR-0022 em `uv.lock` e 0 em `apps/web/package-lock.json`, no qual cada aviso aceito traz seus aliases conhecidos (ex.: CVE/GHSA equivalentes documentados na ADR-0022) no campo de aliases do próprio achado (ou agrupados pelo scanner sob o mesmo grupo de vulnerabilidade).
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Os aliases conhecidos vinculados ao mesmo achado aceito não inflam a contagem nem são tratados como avisos novos.
  2. Elegibilidade dos lockfiles retorna **permitido (por exceção ADR-0022)**.

### `CS-010` — `DEP-SUP-003`: Aviso novo fora da ADR-0022 com alias apontando para aviso aceito é bloqueado

- **Tipo:** Negativo (alias / camuflagem de aviso novo)
- **Fixture local:**
  - Base do conjunto exato dos 5 avisos, acrescido de um 6º achado cujo ID primário não pertence à ADR-0022 (ex.: `PYSEC-2026-9999` ou `GHSA-fake-0001`), mesmo que declare no campo de aliases um dos IDs aceitos (ex.: `PYSEC-2026-4403`).
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade dos lockfiles retorna **bloqueado** (falha fechada).
  2. Publicação de candidatos não é habilitada.

### `CS-011` — `DEP-SUP-003`: Alias desconhecido, divergente ou sem vínculo inequívoco à associação aceita é bloqueado

- **Tipo:** Negativo (alias ambíguo ou divergente)
- **Fixture local:**
  - Variante A: Um dos 5 avisos aceitos é substituído por um ID de alias desconhecido (não constante da ADR-0022) sem comprovação inequívoca de identidade com o aviso aceito.
  - Variante B: Um alias conhecido da ADR-0022 aparece associado a pacote, versão ou lockfile divergente (ex.: alias de `PYSEC-2026-4403` associado a `diskcache` `5.6.3` ou a `orjson` `3.12.0`).
- **Ação:** Avaliar ambas as variantes pelo gate de lockfiles.
- **Oráculo inequívoco:**
  1. Em ambas as variantes, a elegibilidade dos lockfiles retorna **bloqueado**.
  2. Associação ambígua nunca é tratada como equivalente ao conjunto aceito.

---

## 3. Negativos de origem (lockfile e pacote)

### `CS-012` — `DEP-SUP-003`: Aviso aceito reportado em `apps/web/package-lock.json` ou caminho divergente de `uv.lock` é bloqueado

- **Tipo:** Negativo (origem — lockfile)
- **Fixture local:**
  - Variante A: `PYSEC-2026-2447` (`diskcache` `5.6.3`) reportado com origem em `apps/web/package-lock.json` em vez de `uv.lock`.
  - Variante B: Um ou mais dos 5 avisos reportados em caminho divergente (ex.: `subdir/uv.lock` ou `./other/uv.lock`).
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Em ambas as variantes, a elegibilidade retorna **bloqueado**.
  2. Somente associações explicitamente vinculadas ao `uv.lock` canônico da raiz do repositório são elegíveis pela exceção.

### `CS-013` — `DEP-SUP-003`: Troca cruzada de pacote entre `orjson` e `diskcache` é bloqueada

- **Tipo:** Negativo (origem — pacote trocado)
- **Fixture local:**
  - Relatório com os 5 IDs da ADR-0022 em `uv.lock`, mas com `PYSEC-2026-4403` associado a `diskcache` `5.6.3` e/ou `PYSEC-2026-2447` associado a `orjson` `3.13.0`.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

### `CS-014` — `DEP-SUP-003`: Aviso da ADR-0022 associado a um terceiro pacote no `uv.lock` é bloqueado

- **Tipo:** Negativo (origem — pacote alheio)
- **Fixture local:**
  - Relatório com os 5 IDs da ADR-0022 em `uv.lock`, mas com um deles (ex.: `PYSEC-2026-2447`) associado a outro pacote (ex.: `pydantic` `2.10.0`).
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

---

## 4. Negativos de versão

### `CS-015` — `DEP-SUP-003`: Versão divergente de `orjson` (diferente de `3.13.0`) é bloqueada

- **Tipo:** Negativo (versão — `orjson`)
- **Fixture local:**
  - Relatório completo com os 5 avisos da ADR-0022 em `uv.lock`, porém com `orjson` em versão diferente de `3.13.0` (testar subcasos: `3.13.1`, `3.12.0`, `3.13.0.post1` e versão vazia/nula).
- **Ação:** Avaliar cada subcaso.
- **Oráculo inequívoco:**
  1. Todos os subcasos retornam **bloqueado**.

### `CS-016` — `DEP-SUP-003`: Versão divergente de `diskcache` (diferente de `5.6.3`) é bloqueada

- **Tipo:** Negativo (versão — `diskcache`)
- **Fixture local:**
  - Relatório completo com os 5 avisos da ADR-0022 em `uv.lock`, porém com `diskcache` em versão diferente de `5.6.3` (testar subcasos: `5.6.4`, `5.6.2` e versão vazia/nula).
- **Ação:** Avaliar cada subcaso.
- **Oráculo inequívoco:**
  1. Todos os subcasos retornam **bloqueado**.

---

## 5. Negativos de cardinalidade (aviso adicional e subconjunto não vazio)

### `CS-017` — `DEP-SUP-003`: Aviso adicional além dos 5 aceitos é bloqueado

- **Tipo:** Negativo (aviso adicional)
- **Fixture local:**
  - Variante A: Os 5 avisos exatos da ADR-0022 + 1 aviso novo em `orjson` `3.13.0` (ex.: `PYSEC-2026-9901`).
  - Variante B: Os 5 avisos exatos da ADR-0022 + 1 aviso novo em outro pacote de `uv.lock`.
  - Variante C: Os 5 avisos exatos da ADR-0022 em `uv.lock` + 1 aviso em `apps/web/package-lock.json`.
- **Ação:** Avaliar cada variante.
- **Oráculo inequívoco:**
  1. Todas as variantes retornam **bloqueado**.

### `CS-018` — `DEP-SUP-003`: Subconjunto próprio não vazio dos 5 avisos aceitos é bloqueado

- **Tipo:** Negativo (subconjunto não vazio — exigência explícita do delta)
- **Fixture local:**
  - Variante A: Apenas 4 dos 5 avisos (os 4 de `orjson` `3.13.0`, sem `PYSEC-2026-2447` de `diskcache`).
  - Variante B: Apenas 1 dos 5 avisos (`PYSEC-2026-2447` em `diskcache` `5.6.3`, sem os 4 de `orjson`).
  - Variante C: 3 dos 4 avisos de `orjson` + `diskcache` (total 4 achados).
- **Ação:** Avaliar cada variante.
- **Oráculo inequívoco:**
  1. Todas as variantes retornam **bloqueado** (a regra exige zero achados **ou** exatamente o conjunto completo das 5 associações, nunca subconjunto próprio não vazio).

---

## 6. Negativos de duplicação ambígua e dados ambíguos

### `CS-019` — `DEP-SUP-003`: Duplicação ambígua de aviso com pacote, versão ou lockfile divergente é bloqueada

- **Tipo:** Negativo (duplicação ambígua)
- **Fixture local:**
  - Variante A: `PYSEC-2026-4403` aparece duas vezes em `uv.lock`: uma para `orjson` `3.13.0` e outra para `orjson` `3.12.0` (junto com os demais 4 avisos).
  - Variante B: `PYSEC-2026-2447` aparece em `uv.lock` (`diskcache` `5.6.3`) e também duplicado em `apps/web/package-lock.json` ou sob outro pacote.
  - Variante C: O mesmo aviso aparece repetido no relatório com metadados de pacote/versão conflitantes ou sem chave suficiente para determinar unicidade da associação.
- **Ação:** Avaliar cada variante.
- **Oráculo inequívoco:**
  1. Todas as variantes retornam **bloqueado** (nenhuma deduplicação permissiva pode descartar entradas conflitantes ou ambíguas).

### `CS-020` — `DEP-SUP-003`: Achado com campo essencial ausente, nulo ou ambíguo é bloqueado

- **Tipo:** Negativo (dados ambíguos)
- **Fixture local:**
  - Relatório contendo achado onde ao menos um campo obrigatório está ausente, vazio ou com tipo inválido: ID de aviso ausente, nome de pacote ausente, versão ausente, ou caminho de lockfile ausente/ambíguo.
- **Ação:** Avaliar cada variação de campo ausente/inválido.
- **Oráculo inequívoco:**
  1. Todas as variações retornam **bloqueado** (falha fechada).

---

## 7. Negativos de erros operacionais e inconsistência relatório × conclusão

### `CS-021` — `DEP-SUP-003`: Erro operacional do scanner bloqueia mesmo com relatório contendo os 5 avisos ou 0 achados

- **Tipo:** Negativo (erro operacional)
- **Fixture local:**
  - Variante A: Código de saída do scanner diferente de `0` e `1` (ex.: `2`, `127`, `137`) acompanhado de relatório com 0 achados.
  - Variante B: Código de saída diferente de `0` e `1` acompanhado de relatório com os 5 avisos da ADR-0022.
  - Variante C: Flag/registro explícito de erro operacional ou timeout do scanner na execução.
- **Ação:** Avaliar cada variante.
- **Oráculo inequívoco:**
  1. Todas as variantes retornam **bloqueado**.

### `CS-022` — `DEP-SUP-003`: Inconsistência entre código de saída `0` e relatório com achados é bloqueada

- **Tipo:** Negativo (inconsistência relatório × conclusão)
- **Fixture local:**
  - Conclusão do scanner reporta código de saída `0` (limpo), porém o relatório contém achados (inclusive no caso de conter exatamente os 5 avisos da ADR-0022).
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado** por inconsistência entre conclusão do scanner e conteúdo do relatório.

### `CS-023` — `DEP-SUP-003`: Inconsistência entre código de saída `1` e relatório com zero achados é bloqueada

- **Tipo:** Negativo (inconsistência relatório × conclusão)
- **Fixture local:**
  - Conclusão do scanner reporta código de saída `1` (vulnerabilidades encontradas), porém o relatório declara zero achados nos dois lockfiles.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado** por inconsistência entre conclusão do scanner e conteúdo do relatório.

### `CS-024` — `DEP-SUP-003`: Conclusão do scanner ausente ou não verificável é bloqueada

- **Tipo:** Negativo (conclusão não verificável)
- **Fixture local:**
  - Relatório OSV válido com 0 achados (ou com os 5 aceitos), mas sem registro verificável do término/código de saída do scanner naquela execução.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

---

## 8. Negativos de completude e integridade do relatório

### `CS-025` — `DEP-SUP-003`: Relatório ausente ou vazio é bloqueado

- **Tipo:** Negativo (completude — ausência)
- **Fixture local:**
  - Variante A: Arquivo de relatório inexistente.
  - Variante B: Arquivo de relatório existente com 0 bytes ou apenas espaços em branco.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado**.

### `CS-026` — `DEP-SUP-003`: Relatório malformado, truncado ou com estrutura inválida é bloqueado

- **Tipo:** Negativo (integridade estrutural)
- **Fixture local:**
  - Variante A: JSON truncado / erro de sintaxe.
  - Variante B: JSON sintaticamente válido, porém com raiz/estrutura incompatível com o formato esperado (ex.: lista vazia `[]`, string, ou objeto sem a seção de resultados/lockfiles).
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado** (sem exceção não tratada que resulte em bypass).

### `CS-027` — `DEP-SUP-003`: Relatório incompleto cobrindo apenas um dos dois lockfiles é bloqueado

- **Tipo:** Negativo (completude — lockfile faltante)
- **Fixture local:**
  - Variante A: Relatório comprova varredura apenas de `uv.lock` (com 0 achados ou com os 5 aceitos), sem evidência de varredura de `apps/web/package-lock.json`.
  - Variante B: Relatório comprova varredura apenas de `apps/web/package-lock.json` (com 0 achados), sem evidência de varredura de `uv.lock`.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado** (a elegibilidade exige confirmação explícita da varredura de **ambos** os lockfiles).

### `CS-028` — `DEP-SUP-003`: Relatório adulterado (integridade/hash divergente) é bloqueado

- **Tipo:** Negativo (integridade criptográfica)
- **Fixture local:**
  - Relatório inicialmente válido (0 achados ou 5 aceitos) cujo conteúdo em disco foi alterado em 1 byte após o registro do hash/selo de integridade produzido na etapa de varredura.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado** por falha de integridade do relatório.

---

## 9. Negativos de frescor e vínculo de execução/revisão

### `CS-029` — `DEP-SUP-003`: Relatório gerado para outra revisão (commit SHA divergente) é bloqueado

- **Tipo:** Negativo (frescor — revisão)
- **Fixture local:**
  - Relatório íntegro e completo (0 achados ou 5 aceitos), porém vinculado ao commit SHA `aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa` enquanto a revisão avaliada é `bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb`.
- **Ação:** Avaliar a elegibilidade dos lockfiles para a revisão `bbbb...`.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

### `CS-030` — `DEP-SUP-003`: Relatório gerado em outra execução (`run_id` ou `run_attempt` divergente) é bloqueado

- **Tipo:** Negativo (frescor — execução)
- **Fixture local:**
  - Relatório íntegro e completo para o mesmo commit SHA, porém com identificador de execução (`run_id` ou `run_attempt`) diferente da execução atual do CI.
- **Ação:** Avaliar a elegibilidade dos lockfiles para a execução atual.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

### `CS-031` — `DEP-SUP-003`: Relatório sem vínculo verificável de execução ou revisão é bloqueado

- **Tipo:** Negativo (frescor — vínculo ausente)
- **Fixture local:**
  - Relatório íntegro e completo (0 achados ou 5 aceitos), mas sem metadados verificáveis de commit SHA e/ou identificador de execução.
- **Ação:** Avaliar a elegibilidade dos lockfiles.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.

### `CS-032` — `DEP-SUP-003`: Relatório com hash de lockfile divergente do arquivo na revisão atual é bloqueado

- **Tipo:** Negativo (frescor — conteúdo do lockfile alterado)
- **Fixture local:**
  - Relatório íntegro com os mesmos metadados de execução/revisão, porém o hash registrado para `uv.lock` ou para `apps/web/package-lock.json` diverge do hash SHA-256 real do respectivo arquivo na árvore da revisão avaliada.
- **Ação:** Avaliar a elegibilidade dos lockfiles contra os lockfiles da fixture da revisão.
- **Oráculo inequívoco:**
  1. Elegibilidade retorna **bloqueado**.
