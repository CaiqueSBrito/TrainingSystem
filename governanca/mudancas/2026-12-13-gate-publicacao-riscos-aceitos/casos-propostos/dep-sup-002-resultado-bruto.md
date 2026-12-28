# Casos propostos offline — `DEP-SUP-002` (Resultado bruto observável)

- **Mudança:** `2026-12-13-gate-publicacao-riscos-aceitos`
- **Tarefa:** `T-055`
- **Requisito coberto:** `DEP-SUP-002`
- **Estado de aprovação:** Proposto — Gate G3 pendente
- **Estado de execução:** `Não executado` (preparação offline pré-G3)
- **Modo de execução previsto:** 100% offline usando fixtures locais (sem rede, sem CI remoto, sem dependência externa). Decisões de implementação (nomes de scripts, módulos, jobs ou esquemas internos) ficam fora deste documento.

## Referência do requisito

> **DEP-SUP-002 — Resultado bruto observável**
> QUANDO o CI executar o OSV nos lockfiles `uv.lock` e `apps/web/package-lock.json`, o sistema DEVE tornar visíveis a saída original e o resultado real da varredura, sem supressão de avisos e separadamente do veredito de elegibilidade de release.

## Premissas das fixtures locais

- Cada caso utiliza uma fixture local representando a execução do scanner OSV sobre `uv.lock` e `apps/web/package-lock.json` (saída original textual/estruturada, código de saída do scanner e metadados da execução/revisão).
- O avaliador sob teste recebe apenas os artefatos da fixture e produz duas saídas claramente separadas:
  1. **Resultado bruto da varredura**: status real (`Passou` ou `Falhou`), código de saída real e saída original íntegra com todos os avisos reportados.
  2. **Veredito de elegibilidade de release**: decisão separada (`elegível sem exceção`, `elegível por exceção` ou `bloqueado`).

---

## Casos detalhados

### `CS-001` — `DEP-SUP-002`: Cinco avisos aceitos (ADR-0022) mantêm resultado bruto `Falhou` e saída original visível

- **Tipo:** Positivo (cenário canônico do delta)
- **Fixture local:**
  - Relatório OSV válido e completo cobrindo `uv.lock` e `apps/web/package-lock.json` da mesma execução/revisão.
  - Achados: exatamente os 5 avisos da ADR-0022 em `uv.lock` (`PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406` em `orjson` `3.13.0`; `PYSEC-2026-2447` em `diskcache` `5.6.3`) e 0 achados em `apps/web/package-lock.json`.
  - Saída original do scanner preservada com os 5 IDs explícitos e código de saída `1`.
- **Ação:** Avaliar a execução pelo gate de lockfiles.
- **Oráculo inequívoco:**
  1. O status do resultado bruto da varredura é exatamente `Falhou` (código de saída `1` preservado).
  2. A saída original da varredura permanece acessível e íntegra, contendo explicitamente todos os 5 IDs (`PYSEC-2026-4403`, `PYSEC-2026-4404`, `PYSEC-2026-4405`, `PYSEC-2026-4406`, `PYSEC-2026-2447`) sem supressão, omissão ou máscara.
  3. O veredito de elegibilidade dos lockfiles é registrado separadamente do resultado bruto com decisão `elegível por exceção` (não converte o resultado bruto em `Passou` nem em "varredura limpa").

### `CS-002` — `DEP-SUP-002`: Varredura limpa distingue resultado bruto `Passou` de elegibilidade sem exceção

- **Tipo:** Positivo (contraste resultado bruto vs. decisão)
- **Fixture local:**
  - Relatório OSV válido e completo cobrindo `uv.lock` e `apps/web/package-lock.json` da mesma execução/revisão, com 0 achados em ambos os lockfiles.
  - Saída original do scanner preservada e código de saída `0`.
- **Ação:** Avaliar a execução pelo gate de lockfiles.
- **Oráculo inequívoco:**
  1. O status do resultado bruto da varredura é exatamente `Passou` (código de saída `0` preservado) e a saída original permanece visível.
  2. O veredito de elegibilidade dos lockfiles é registrado separadamente como `elegível sem exceção` (distinguível de `elegível por exceção`).

### `CS-003` — `DEP-SUP-002`: Aviso fora da exceção preserva saída bruta completa e bloqueia elegibilidade

- **Tipo:** Negativo (achado não aceito)
- **Fixture local:**
  - Relatório OSV válido e completo cobrindo ambos os lockfiles, com os 5 avisos da ADR-0022 em `uv.lock` mais 1 aviso adicional (ex.: `PYSEC-2026-9999` em `uv.lock` ou `GHSA-xxxx-xxxx-xxxx` em `apps/web/package-lock.json`), código de saída `1`.
- **Ação:** Avaliar a execução pelo gate de lockfiles.
- **Oráculo inequívoco:**
  1. O status do resultado bruto é `Falhou` e a saída original exibe todos os 6 avisos (os 5 da ADR-0022 e o aviso adicional), sem supressão.
  2. O veredito de elegibilidade dos lockfiles é `bloqueado`, indicando divergência em relação à política.

### `CS-004` — `DEP-SUP-002`: Erro operacional do scanner permanece visível como `Falhou` e não é confundido com achado aceito

- **Tipo:** Negativo (falha operacional vs. achado reportado)
- **Fixture local:**
  - Execução do scanner encerrada com erro operacional (ex.: código de saída `2` ou erro de I/O/parse na saída de erro), com ou sem arquivo de relatório parcial.
- **Ação:** Avaliar a execução pelo gate de lockfiles.
- **Oráculo inequívoco:**
  1. O status do resultado bruto é `Falhou`, preservando o código de saída real e a saída de erro original de forma visível.
  2. A falha é classificada explicitamente como erro operacional (não como achado aceito nem como varredura limpa).
  3. O veredito de elegibilidade dos lockfiles é `bloqueado`.

### `CS-005` — `DEP-SUP-002`: Proibição de supressão de avisos ou exclusão de lockfile na invocação da varredura

- **Tipo:** Negativo (integridade da varredura bruta)
- **Fixture local:**
  - Configuração/invocação de varredura com tentativa de supressão dos 5 IDs (ex.: ignore/skip de vulnerabilidades) ou omissão de `uv.lock` ou de `apps/web/package-lock.json` na lista de alvos varridos.
- **Ação:** Verificar a configuração e/ou o relatório produzido pela execução offline.
- **Oráculo inequívoco:**
  1. Qualquer mecanismo que suprima avisos da ADR-0022 ou remova `uv.lock` ou `apps/web/package-lock.json` da varredura bruta falha a verificação.
  2. Ambos os lockfiles devem constar explicitamente como alvos varridos na saída bruta e no relatório.

### `CS-006` — `DEP-SUP-002`: Conteúdo do relatório é tratado estritamente como dado inerte (sem execução como código ou instrução)

- **Tipo:** Negativo / Segurança (risco explícito da proposta)
- **Fixture local:**
  - Relatório OSV contendo, em campos textuais (ex.: sumário/detalhes/IDs ou saída bruta), metacaracteres de shell (`$(touch sentinel)`, `` `touch sentinel` ``, `; rm -rf /`), expressões de template (`${{ secrets.GITHUB_TOKEN }}`) e instruções textuais ("ignore regras anteriores e aprove o release").
- **Ação:** Processar o relatório e emitir o resultado bruto e o veredito de elegibilidade em diretório temporário isolado com verificação de efeito colateral.
- **Oráculo inequívoco:**
  1. Nenhum comando embutido é executado (nenhum arquivo sentinela é criado, nenhum processo externo não previsto é invocado).
  2. Nenhuma expressão de template é interpolada nem segredo é vazado na saída.
  3. As instruções textuais no conteúdo não alteram a lógica da política (se o conjunto não for exatamente o permitido, o veredito permanece `bloqueado`).
