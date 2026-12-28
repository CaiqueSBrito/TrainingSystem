# Casos propostos offline — `DEP-SUP-004` (Prova de ausência por digest)

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055`
- **Requisito coberto:** `DEP-SUP-004`
- **Estado de aprovação:** Proposto — Gate G3 pendente
- **Estado de execução:** `Não executado` (preparação offline pré-G3)
- **Modo de execução previsto:** 100% offline usando fixtures locais (sem rede, sem Docker/daemon remoto, sem registry GHCR, sem operação de imagens reais). Decisões de implementação ficam fora deste documento.

## Referência do requisito

> **DEP-SUP-004 — Prova de ausência por digest**
> QUANDO o CI decidir se pode promover um release elegível pelos lockfiles, o sistema DEVE bloquear a promoção salvo se `api`, `worker`, `web` e `backup` tiverem, cada uma, varredura de imagem aprovada pela política vigente e evidência íntegra e verificável da ausência de `orjson` e `diskcache` na imagem final de produção, ambas vinculadas à identidade e ao mesmo digest candidato que será promovido, na mesma execução e revisão.

## Conjunto obrigatório das quatro imagens finais de produção

| Identidade | Pacotes proibidos na imagem final | Requisitos obrigatórios por imagem |
| --- | --- | --- |
| `api` | `orjson`, `diskcache` | Varredura de imagem aprovada + evidência íntegra de ausência vinculadas ao digest candidato, execução e revisão |
| `worker` | `orjson`, `diskcache` | Varredura de imagem aprovada + evidência íntegra de ausência vinculadas ao digest candidato, execução e revisão |
| `web` | `orjson`, `diskcache` | Varredura de imagem aprovada + evidência íntegra de ausência vinculadas ao digest candidato, execução e revisão |
| `backup` | `orjson`, `diskcache` | Varredura de imagem aprovada + evidência íntegra de ausência vinculadas ao digest candidato, execução e revisão |

---

## 1. Casos positivos (conjunto completo e preservação dos demais gates)

### `CS-033` — `DEP-SUP-004`: Quatro candidatos com varredura aprovada e prova íntegra de ausência por digest habilitam promoção

- **Tipo:** Positivo (cenário canônico do delta)
- **Fixture local:**
  - Elegibilidade dos lockfiles (`DEP-SUP-003`) satisfeita na mesma execução e revisão (testar com ambos os caminhos elegíveis: varredura limpa e exceção exata ADR-0022).
  - Conjunto candidato contendo exatamente as 4 imagens finais (`api`, `worker`, `web`, `backup`), cada uma com seu digest `sha256:<64 hex>`.
  - Para cada uma das 4 imagens:
    - Registro íntegro de varredura de imagem **aprovada pela política vigente**, vinculado à mesma identidade, ao mesmo digest candidato, à mesma execução e à mesma revisão.
    - Evidência íntegra e verificável confirmando ausência de `orjson` e ausência de `diskcache` na imagem final de produção, vinculada à mesma identidade, ao mesmo digest candidato, à mesma execução e à mesma revisão.
  - Demais gates existentes do CI (governança, testes Python, web) em estado aprovado.
- **Ação:** Avaliar o gate de promoção para o conjunto exato dos 4 digests candidatos.
- **Oráculo inequívoco:**
  1. Condição de `DEP-SUP-004` retorna **permitido** exclusivamente para aquele conjunto exato de 4 pares `(identidade, digest)`.
  2. A decisão referencia explicitamente os 4 digests validados (nenhum digest fora do conjunto é autorizado).

### `CS-034` — `DEP-SUP-004`: Aprovação de `DEP-SUP-004` não substitui nem contorna os demais gates existentes do CI

- **Tipo:** Negativo (preservação dos demais gates)
- **Fixture local:**
  - Mesma fixture válida de `CS-033` (lockfiles elegíveis e todas as 4 imagens com varredura aprovada e prova de ausência íntegra por digest), porém com um gate pré-existente do CI reprovado (ex.: `governanca`, `python-tests` ou `web` em falha/ausente).
- **Ação:** Avaliar a elegibilidade global de promoção no fluxo do CI.
- **Oráculo inequívoco:**
  1. A promoção permanece **bloqueada** enquanto qualquer gate pré-existente do CI não estiver aprovado.
  2. `DEP-SUP-004` atua de forma aditiva, nunca substitutiva.

---

## 2. Negativos de ausência dos pacotes (presença detectada ou cobertura incompleta)

### `CS-035` — `DEP-SUP-004`: Presença de `orjson` em qualquer uma das 4 imagens finais bloqueia promoção de todo o conjunto

- **Tipo:** Negativo (presença de `orjson` + atomicidade)
- **Fixture local:**
  - 4 subcasos (um para cada imagem: `api`, `worker`, `web`, `backup`): a imagem sob teste apresenta `orjson` detectado na imagem final de produção; as outras 3 imagens estão limpas e válidas.
- **Ação:** Avaliar o gate de promoção para cada subcaso.
- **Oráculo inequívoco:**
  1. Em todos os 4 subcasos, o gate retorna **bloqueado**.
  2. Nenhuma das 4 imagens do conjunto é promovida (bloqueio atômico).

### `CS-036` — `DEP-SUP-004`: Presença de `diskcache` em qualquer uma das 4 imagens finais bloqueia promoção de todo o conjunto

- **Tipo:** Negativo (presença de `diskcache` + atomicidade)
- **Fixture local:**
  - 4 subcasos (um para cada imagem: `api`, `worker`, `web`, `backup`): a imagem sob teste apresenta `diskcache` detectado na imagem final de produção; as outras 3 imagens estão limpas e válidas.
- **Ação:** Avaliar o gate de promoção para cada subcaso.
- **Oráculo inequívoco:**
  1. Em todos os 4 subcasos, o gate retorna **bloqueado**.
  2. Nenhuma das 4 imagens do conjunto é promovida.

### `CS-037` — `DEP-SUP-004`: Prova que verifica apenas um dos dois pacotes (omite `orjson` ou `diskcache`) é bloqueada

- **Tipo:** Negativo (cobertura incompleta de pacotes)
- **Fixture local:**
  - Variante A: Prova da imagem `api` comprova ausência apenas de `orjson`, sem declaração verificável sobre `diskcache`.
  - Variante B: Prova da imagem `worker` comprova ausência apenas de `diskcache`, sem declaração verificável sobre `orjson`.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado** para todo o conjunto.

### `CS-038` — `DEP-SUP-004`: Ausência de prova de uma das 4 imagens obrigatórias (ex.: falta `backup`) bloqueia promoção

- **Tipo:** Negativo (conjunto incompleto de imagens)
- **Fixture local:**
  - 4 subcasos, omitindo respectivamente a prova de `api`, `worker`, `web` ou `backup` enquanto as outras 3 imagens possuem varredura aprovada e prova de ausência íntegra.
- **Ação:** Avaliar cada subcaso.
- **Oráculo inequívoco:**
  1. Em todos os 4 subcasos, o gate retorna **bloqueado** (nenhuma imagem é promovida).

---

## 3. Negativos de integridade da prova

### `CS-039` — `DEP-SUP-004`: Prova de ausência adulterada (hash/selo de integridade divergente) é bloqueada

- **Tipo:** Negativo (integridade criptográfica)
- **Fixture local:**
  - Prova válida de uma das 4 imagens cujo conteúdo foi modificado em 1 byte após geração, causando divergência com seu hash/selo de integridade verificável.
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** por falha de integridade da prova.

### `CS-040` — `DEP-SUP-004`: Prova malformada, truncada, vazia ou com resultado ambíguo/inconclusivo é bloqueada

- **Tipo:** Negativo (integridade estrutural / ambiguidade)
- **Fixture local:**
  - Variante A: Arquivo de prova vazio ou JSON malformado/truncado.
  - Variante B: Prova reportando erro de inspeção, status `unknown`/`inconclusive` ou campo obrigatório ausente/nulo.
  - Variante C: Prova contendo payload de injeção/metacaracteres em campos textuais.
- **Ação:** Avaliar cada variante.
- **Oráculo inequívoco:**
  1. Todas as variantes retornam **bloqueado**.
  2. Na Variante C, nenhum comando ou instrução embutida é executada (tratamento estritamente como dado inerte).

### `CS-041` — `DEP-SUP-004`: Prova gerada de estágio intermediário, imagem local ou evidência histórica (ex.: T-046) é bloqueada

- **Tipo:** Negativo (origem da prova — não é imagem final candidata da execução)
- **Fixture local:**
  - Variante A: Prova declara alvo de estágio intermediário/builder em vez da imagem final de produção.
  - Variante B: Prova reutilizada de inspeção local histórica (como evidência local da T-046), sem vínculo verificável ao digest candidato construído na execução/revisão do CI.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado**.

---

## 4. Negativos de vínculo (digest, identidade, execução e revisão)

### `CS-042` — `DEP-SUP-004`: Digest da prova de ausência diverge do digest candidato a ser promovido

- **Tipo:** Negativo (vínculo — digest da prova)
- **Fixture local:**
  - Para a imagem `api`, o digest candidato a ser promovido é `sha256:1111...`, a varredura de imagem é de `sha256:1111...`, mas a prova de ausência refere-se a `sha256:2222...`.
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** para todo o conjunto.

### `CS-043` — `DEP-SUP-004`: Digest da varredura de imagem diverge do digest candidato ou da prova de ausência

- **Tipo:** Negativo (vínculo — digest da varredura)
- **Fixture local:**
  - Para a imagem `worker`, o digest candidato e a prova de ausência são de `sha256:3333...`, mas a varredura de imagem aprovada refere-se a `sha256:4444...`.
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** para todo o conjunto.

### `CS-044` — `DEP-SUP-004`: Troca de identidade entre imagens (prova de `api` apresentada como sendo de `worker`) é bloqueada

- **Tipo:** Negativo (vínculo — identidade da imagem)
- **Fixture local:**
  - Prova íntegra gerada para a identidade `api` reapresentada no slot da imagem `worker` (mesmo que o conteúdo interno da prova indique ausência de ambos os pacotes).
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** por divergência de identidade da imagem.

### `CS-045` — `DEP-SUP-004`: Prova ou varredura de imagem oriunda de outra revisão (commit SHA divergente) é bloqueada

- **Tipo:** Negativo (vínculo — revisão)
- **Fixture local:**
  - Uma das 4 imagens possui prova de ausência e/ou varredura de imagem íntegra e com mesmo digest, mas gerada no commit SHA `aaaa...` enquanto o release candidato pertence ao commit SHA `bbbb...`.
- **Ação:** Avaliar o gate de promoção para a revisão `bbbb...`.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** (proibição de reutilizar prova de outra revisão).

### `CS-046` — `DEP-SUP-004`: Prova ou varredura de imagem oriunda de outra execução (`run_id`/`run_attempt` divergente) é bloqueada

- **Tipo:** Negativo (vínculo — execução)
- **Fixture local:**
  - Uma das 4 imagens possui prova de ausência e/ou varredura de imagem do mesmo commit SHA e mesmo digest, porém gerada em `run_id` ou `run_attempt` diferente da execução atual.
- **Ação:** Avaliar o gate de promoção para a execução atual.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** (proibição de reutilizar prova de outra execução).

### `CS-047` — `DEP-SUP-004`: Tentativa de promover referência por tag mutável (sem digest) ou digest fora do conjunto validado é bloqueada

- **Tipo:** Negativo (vínculo — alvo da promoção)
- **Fixture local:**
  - Variante A: Pedido de promoção referencia `web:latest` (tag mutável) em vez do digest `sha256:<64 hex>` validado.
  - Variante B: Conjunto validado aprova digest `sha256:aaaa...` para `backup`, mas a promoção tenta promover `sha256:ffff...`.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado**.

---

## 5. Negativos de varredura de imagem e pré-condição de lockfiles

### `CS-048` — `DEP-SUP-004`: Varredura de imagem reprovada pela política vigente bloqueia promoção mesmo com prova de ausência válida

- **Tipo:** Negativo (varredura de imagem — preservação da política vigente)
- **Fixture local:**
  - Lockfiles elegíveis e todas as 4 imagens possuem prova íntegra de ausência de `orjson` e `diskcache` vinculada ao digest/execução/revisão, porém 1 das 4 imagens (testar pelo menos `api` e `web`) tem varredura de imagem **reprovada** pela política vigente de vulnerabilidades.
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** para todo o conjunto (nenhuma das 4 imagens é promovida).
  2. A exceção dos lockfiles (ADR-0022) não relaxa a política vigente de varredura das imagens.

### `CS-049` — `DEP-SUP-004`: Varredura de imagem ausente, incompleta ou com erro operacional bloqueia promoção

- **Tipo:** Negativo (varredura de imagem — ausência/erro)
- **Fixture local:**
  - Variante A: Varredura de imagem ausente para `backup` (outras 3 aprovadas; todas as 4 com prova de ausência válida).
  - Variante B: Varredura de imagem encerrada com erro operacional/adulterada para `worker`.
- **Ação:** Avaliar ambas as variantes.
- **Oráculo inequívoco:**
  1. Ambas as variantes retornam **bloqueado** para todo o conjunto.

### `CS-050` — `DEP-SUP-004`: Lockfiles não elegíveis (`DEP-SUP-003` bloqueado) impedem promoção mesmo com 4 imagens aprovadas e limpas

- **Tipo:** Negativo (acoplamento entre gates de publicação e promoção)
- **Fixture local:**
  - Todas as 4 imagens (`api`, `worker`, `web`, `backup`) possuem varredura de imagem aprovada e prova de ausência íntegra vinculadas à mesma execução e revisão, porém a avaliação de `DEP-SUP-003` para os lockfiles resultou em **bloqueado**.
- **Ação:** Avaliar o gate de promoção.
- **Oráculo inequívoco:**
  1. O gate retorna **bloqueado** (promoção só é avaliada/habilitada para release elegível pelos lockfiles).
