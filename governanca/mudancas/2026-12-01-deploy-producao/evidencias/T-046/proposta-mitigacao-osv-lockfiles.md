# Proposta defensiva de remediação e mitigação — OSV-Scanner (`uv.lock` e `apps/web/package-lock.json`)

Data: `2026-12-04`
Referência: `evidencias/T-046/osv-scan-lockfiles.txt` e `evidencias/T-046/analise-osv-lockfiles.md`.
Escopo: **somente proposta defensiva**; nenhum lockfile, código, regra de exceção ou workflow foi alterado nesta etapa.

---

## 1. `cross-spawn@7.0.6` (`apps/web/package-lock.json`) — Menor atualização após carência

- **Vulnerabilidades**: `GHSA-ghv9-86vm-4v8m` (`CVE-2026-137199`, CVSS 9.2) e `GHSA-m6qr-m48x-3xhh` (`CVE-2026-137198`, CVSS 8.3), ambas específicas de Windows e corrigidas em `cross-spawn@7.1.0`.
- **Origem**: `devDependencies` → `eslint@9.39.5` → `cross-spawn@^7.0.6` (não entra na imagem runtime standalone da web).
- **Janela de carência (ADR-0007)**: `cross-spawn@7.1.0` foi publicado em `2026-11-28T18:48:48.179Z`; completa 7 dias exatos em **`2026-12-05T18:49Z`**.
- **Proposta mínima (sem dependência nova e sem exceção à ADR-0007)**:
  1. Aguardar `2026-12-05T18:49Z` (evitando exceção à carência de 7 dias, já que não entra em runtime de produção e o CI/builder rodam em Linux).
  2. Em tarefa dedicada após `2026-12-05T18:49Z`, atualizar `apps/web/.npmrc` para `before=2026-11-29` (ou data ≤ hoje − 7 dias) e atualizar **somente** `cross-spawn` em `apps/web/package-lock.json` (`npm update cross-spawn`, preservando o intervalo `^7.0.6` já declarado por `eslint@9.39.5`, sem novas dependências nem upgrades amplos).
  3. **Verificação objetiva**:
     - Conferir `git diff apps/web/package-lock.json` garantindo mudança restrita a `node_modules/cross-spawn` (`7.0.6` → `7.1.0`).
     - Executar `npm ci`, `npm run lint`, `npm test`, `npm run build` e reexecutar o OSV-Scanner comprovando **0 achados** em `apps/web/package-lock.json`.

---

## 2. `diskcache@5.6.3` (`uv.lock`) — Mitigação verificável em `evals/` enquanto não há fix upstream

- **Vulnerabilidade**: `PYSEC-2026-2447` / `GHSA-w8v5-vhqr-4h9v` (`CVE-2025-69872`, CVSS 5.2, Medium) — desserialização `pickle` insegura em cache de disco quando há escrita não confiável no diretório de cache.
- **Origem**: `evals/pyproject.toml` (`training-evals`) → `ragas==0.4.4` → `diskcache>=5.6.3`.
- **Situação upstream**: não existe versão corrigida de `diskcache` no PyPI (`5.6.3` é a última) nem release de `ragas` sem `diskcache` (`0.4.4` é a última).
- **Restrições preservadas**: **nenhuma mudança** no juiz, dataset, baseline, métricas ou dependências de avaliação (ADR-0006).

### Controles de mitigação verificáveis (sem alterar juiz, dataset, baseline ou deps)

1. **Ausência garantida nas imagens de produção**:
   - Manter `training-evals` excluído dos 4 Dockerfiles (`api`, `worker`, `web`, `backup`), que já instalam via `uv sync --frozen --no-dev --no-editable --package ...`.
   - Verificação: teste estático sobre os Dockerfiles + varredura OSV das imagens construídas (`build-images` no CI) comprovando ausência de `diskcache` em todas as imagens de produção.
2. **Não ativação de cache em disco (`diskcache` / `DiskCacheBackend`) no harness `evals/`**:
   - Inspeção atual confirmou zero referências a `diskcache`, `DiskCacheBackend` ou `cacher` em `evals/`.
   - Verificação: adicionar teste automatizado (inspeção estática/AST em `evals/`) que falha se algum runner ou módulo de `evals/` importar `diskcache`, instanciar `DiskCacheBackend` ou configurar `cacher` em disco nos runners (`runner_ressalvas.py`, `runner_geracao.py`), preservando `cacher=None` (sem alterar comportamento de avaliação, juiz, dataset ou baseline).
3. **Isolamento do ambiente de execução de avaliações**:
   - Executar os scripts de `evals/` exclusivamente em ambiente local/confiável do operador com diretório de trabalho e cache efêmero privado (`umask 077`, permissão `0700`), nunca apontando diretórios de cache para caminhos compartilhados graváveis por outros usuários ou processos.
4. **Política de lockfiles e gate no CI (caso se decida separar `evals/uv.lock`)**:
   - **Princípio explícito**: separar o lockfile de `evals/` **não corrige** `PYSEC-2026-2447`; apenas evita que uma dependência exclusiva de avaliação offline permaneça misturada ao grafo de produção.
   - Se a separação for aprovada pelo humano em mudança própria:
     - **Ambos os lockfiles permanecem varridos e com gate no CI**:
       1. `uv.lock` (raiz: aplicação + testes) → varredura OSV-Scanner com gate estrito (`exit 0`, zero achados).
       2. `evals/uv.lock` (avaliação offline) → varredura OSV-Scanner separada no mesmo workflow, mantendo o achado visível e sujeito a gate explícito (nunca omitido silenciosamente).
   - **Critério de governança para risco residual**: qualquer continuidade com `diskcache@5.6.3` em `evals/` enquanto não existe correção upstream exige registro formal e datado pelo humano na ADR-0021 (risco aceito com revisão periódica), com **critério objetivo de saída**: atualizar ou remover assim que houver (a) versão corrigida de `diskcache` publicada há ≥ 7 dias ou (b) release de `ragas` publicada há ≥ 7 dias que remova `diskcache` (ou substitua por serialização segura).

---

## 3. Resumo das decisões pendentes com o humano

1. Confirmar aguardar **`2026-12-05T18:49Z`** para atualizar somente `cross-spawn` (`7.0.6` → `7.1.0`) respeitando integralmente a carência de 7 dias da ADR-0007.
2. Para `diskcache@5.6.3` (sem fix upstream), decidir se:
   - **(A)** aplica os controles 1–3 + registro de risco aceito na ADR-0021 mantendo o workspace único; ou
   - **(B)** aplica os controles 1–3 + registro na ADR-0021 **e** separa `evals/uv.lock` preservando a varredura OSV e o gate de ambos os lockfiles no CI.
