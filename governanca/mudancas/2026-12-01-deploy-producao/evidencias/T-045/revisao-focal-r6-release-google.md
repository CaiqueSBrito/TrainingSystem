# T-045 R6 — Revisão independente Google (preparação e falha, somente leitura)

- **Escopo revisado:** `DEP-LLM-001` (T-045), evidências das rodadas OpenAI (`rag-backend`) em `ctx_5cc40b9c83db` (`focal-r6-snapshot-release/`) e `ctx_23dd35dd4d1f` (`focal-r6-snapshot-release-libpq/`), inspecionadas somente leitura a partir de `/home/caique-brito/orca/workspaces/Training System/T-043-T-045-focais-release/governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/`.
- **Revisor:** Google (`avaliacao-observabilidade`, revisão independente entre provedores conforme `governanca/pipeline.md`).
- **Restrições observadas:** somente leitura sobre a worktree de origem e sobre o produto/fixtures; nenhuma repetição de focal, teste, validador, build, rede, gasto ou commit.

## 1. Veredito técnico

| Dimensão | Status | Fundamentação objetiva |
| --- | --- | --- |
| Processo `pytest` (`ctx_5cc40b9c83db` e `ctx_23dd35dd4d1f`) | **Falhou** | Em ambas as rodadas: `exit_code: 1`, 34 erros na fase `setup` da fixture `sandbox`, 34 `teardown` com `passed` e `calls: 0` (zero corpos de teste executados). |
| Prova defensiva R6 de integração E8–E10 com PG/Qdrant (`DEP-LLM-001`) | **Bloqueado** | Na 1ª rodada (`ctx_5cc40b9c83db`), bloqueio por ausência de `libpq.so.5` na imagem `ubuntu:24.04` antes de abrir conexão ao banco. Na 2ª rodada (`ctx_23dd35dd4d1f`), bloqueio por `IngestionStageError` na ingestão preparatória da fixture `sandbox` (`test_chat_integration.py:113`), antes de exercitar transporte pós-correção, dublê de juiz ou asserções R6. |
| Identidade do snapshot, produto pós-transporte e integridade de evidências | **Passou** (com ressalva estrutural de completude do snapshot) | Manifestos SHA-256 das duas rodadas conferem 100% (`sha256sum -c` verde). Os 4 hashes de produto, as 4 entradas de `casos-seguranca-r6-g3.sha256`, os 74 arquivos do snapshot e os 40 registros preservados (20 no checkout principal + 20 na worktree) conferem antes e depois. **Ressalva:** a seleção de 74 arquivos excluiu `packages/ingestion/src/training_ingestion/reconciliation.py` (`focal-r6-snapshot-release/executar.py:44`), módulo importado em `protocol.py:192`. |
| Isolamento do sandbox (sem egress, sem segredos, sem exposição de host) | **Passou** | Contêiner executor em `--network none`, `--read-only`, `--cap-drop ALL`, `--ipc private`, `no-new-privileges`, UID/GID `1000`, montagens `/`, `/snapshot`, `/control`, `/harness`, `/opt/python`, `/venv` em `ro`; namespace de rede distinto do host (`net:[4026531833]`), apenas `lo`, `0` rotas IPv4, `0` `host_port_bindings`; sem `.env` nem socket Docker no executor; zero recusas de `.env`, conexão fora de loopback ou DNS. |
| Preflight, `import libpq` e sondas de serviços (`ctx_23dd35dd4d1f`) | **Passou** | Em `pgvector/pgvector:pg16` (`sha256:484e8380...`), `psycopg 3.3.9` carregou com backend `python` e `pq.version() == 180007`; sonda SQLAlchemy real consultou `["r6_admin", "r6_owner", "127.0.0.1"]` no PostgreSQL 17.11; Qdrant 1.20.2 respondeu HTTP 200 em `/readyz`; preflight e pytest rodaram no mesmo executor/namespaces (`mnt:[4026532788]`, `net:[4026532795]`). |
| Coleta focal e limpeza pós-execução | **Passou** | Invocação única por rodada coletando exatamente 34 instâncias (4 em `test_e10_isolation_t045_r6.py` + 30 em `test_ref_isolation_t045_r6.py`). Limpeza verificada em ambas: `docker_remaining: []`, `stage_removed: true` e, na 2ª rodada, `fixture_databases_remaining: 0` e `qdrant_remaining: 0`. |

**Conclusão da revisão:** os registros das duas rodadas são íntegros, honestos quanto ao status (`Falhou` para o processo `pytest` e `Bloqueado` para a prova R6) e validam o isolamento do sandbox e a correção de `libpq`. **Não há prova de integração R6 para `DEP-LLM-001`**; a rodada permanece **Bloqueado**.

---

## 2. Auditoria de hashes, snapshot e preservação

Verificação independente em modo somente leitura sobre a worktree de origem (`/home/caique-brito/orca/workspaces/Training System/T-043-T-045-focais-release`):

- **Manifesto da 1ª rodada (`focal-r6-snapshot-release/manifesto.sha256`):** 10/10 arquivos válidos; SHA-256 do próprio manifesto = `542316827e90cef3371edeb6d5266c4d2c3ec574c95b0fe5ce657abdfc0ffec7` (idêntico ao verificado `before`/`after` em `focal-r6-snapshot-release-libpq/execucao.jsonl:1,22`, totalizando 11 arquivos).
- **Manifesto da 2ª rodada (`focal-r6-snapshot-release-libpq/manifesto.sha256`):** 8/8 arquivos válidos; SHA-256 do próprio manifesto = `0cdc1be3452febcd4eec3a4a9d1adf8f8e2b220055bdffa5726a4d19f873030a`.
- **Snapshot de 74 arquivos (`snapshot.sha256`):** idêntico nas duas rodadas, SHA-256 `85783de2d13f7e1db1523aeb6964083975bc764c0a286b8bec488652a094d239`, extraído do checkout principal (`/home/caique-brito/Documentos/Caique/Training System`) no HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff` (mesmo HEAD da worktree de origem e desta worktree de revisão).
- **Quatro arquivos de produto pós-transporte conferidos no snapshot (`execucao.jsonl:4` / `:5`):**
  - `packages/generation/src/training_generation/chat.py`: `7a29da38860f87a9827677df10a74195bbc4e60369bd599c3aca52d758f23355`
  - `packages/generation/src/training_generation/agents.py`: `32a0a9f517e758eb5ef15b91f1a37a2097d9cafac90cccadffc1c278a6d33b30`
  - `packages/generation/src/training_generation/settings.py`: `10ed8ee89ccf72c46977f41d5e69a85a0e6aecc28249885660d091c3cba0f6d7`
  - `packages/llm/src/training_llm/retry.py`: `a8c00e9f6f3115509afc7775e91428b05dc07792ed7c4add9a51ec96b31fd0b0`
- **Pacote R6 (`casos-seguranca-r6-g3.sha256`, SHA-256 `47ca09e70ed39684d8c40ee38188dbf75ccbf10a5aa3cd971e2a2133145fddf6`):** todas as 4 entradas conferem na worktree de origem e em `snapshot.sha256:4,6,36,37`:
  - `packages/generation/tests/test_e10_isolation_t045_r6.py`: `fd7f30a7a7aceb9d6d4e7dfe6708d0b565b938e4f8dbbfa2a324e2f85ad07d8d`
  - `packages/generation/tests/test_ref_isolation_t045_r6.py`: `2b58e0dad4d5a58ed548fd0f59d888fa5308065e1c0c95ab00da69c4e22eb1b8`
  - `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/casos-seguranca-r6-g3.md`: `21964c68a0b56470201aa89acd681e1bfc59657a03fb8ef28d44d8ececa8ae18`
  - `governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045/preservados-seguranca-r6.sha256`: `20d36ecfc409c347411118a69c5bffd25c1fc0021f11ef13aef1bcd0f4e377b2`
- **Fontes relevantes da trilha de erro conferidas byte a byte com `snapshot.sha256`:**
  - `packages/generation/tests/test_chat_integration.py`: `d8d749e4d8bbb2f5f3602328ce6543baf630cd47c9d1f02aae08a2742b0ed839`
  - `packages/ingestion/src/training_ingestion/core.py`: `92905d19c584a1daf456904dcc7f61b0ef2e1b6eaa7c53f0a2a52f849ecae1ed`
  - `packages/ingestion/src/training_ingestion/protocol.py`: `23232a6b02bf7ceab25afe4375d5f9433802a2780fafb20f359736ee86bf5fa2`
  - `packages/lineage/src/training_lineage/config.py`: `c200b1b34c14098fc3e658584abce19348a9601a10918849d61af52f5b04e518`

---

## 3. Sandbox, preflight/libpq e limpeza nas duas rodadas

1. **Isolamento e ausência de egress/segredos:**
   - Ambas as rodadas fixaram imagens locais por ID com `--pull=never` (`postgres:17.11-alpine` `sha256:e5d2edd2...`, `qdrant/qdrant:v1.20.2` `sha256:d2775927...`, `ubuntu:24.04` `sha256:2198e4c6...` na 1ª e `pgvector/pgvector:pg16` `sha256:484e8380...` na 2ª).
   - O executor subiu com `--network none`, `--read-only`, `--cap-drop ALL`, `--ipc private`, `--security-opt=no-new-privileges`, `--user 1000:1000`, `env -i`, Python 3.13.18 com `-ISB` (ignorando `.pth` da `.venv`), `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`, `LITELLM_LOCAL_MODEL_COST_MAP=True` e `OTEL_SDK_DISABLED=true`.
   - PostgreSQL e os contêineres Qdrant efêmeros da fixture ingressaram em `--network container:<anchor>` (mesmo namespace `net:[4026533399]` na 1ª e `net:[4026532795]` na 2ª, distintos de `net:[4026531833]` do host), com `host_port_bindings: 0`.
   - O cliente restrito `docker` (`e59d8959...`) encaminhou via `/control/fixture.sock` exclusivamente `run`/`port`/`rm` para nomes `test-t021-[a-f0-9]{32}` na imagem fixada do Qdrant, sem montar `/var/run/docker.sock` no executor.
   - O audit hook (`runner.py:56-73` na 1ª; `runner.py:69-91` na 2ª) registrou zero violações de `.env`, `socket.connect` fora de loopback e `socket.getaddrinfo` externo.
2. **Preflight inicial e diagnóstico de `libpq`:**
   - Na 1ª rodada, `preflight-inicial.jsonl:9` falhou com `PermissionError` em `runner.py:42` (antes do ajuste para `os.access("/root", os.X_OK)`), sem invocar pytest e com limpeza completa (`preflight-inicial.jsonl:10-12`).
   - O preflight bem-sucedido da 1ª rodada (`focal-r6-snapshot-release/execucao.jsonl:11`) não importou `psycopg.pq` nem abriu conexão SQLAlchemy a partir do executor; por isso, os 34 casos falharam em `setup` com `ImportError` em `test_chat_integration.py:102` → `training_lineage/config.py:48` → `venv/psycopg/pq/__init__.py:114` → `:108` (`execucao.jsonl:17`).
   - `diagnosticar-libpq.sh` / `diagnostico-libpq.txt` comprovaram em `--network=none` que `.venv` não tem `psycopg_c` nem `psycopg_binary`, que `ubuntu:24.04` não possui `libpq.so.5`, e que `pgvector/pgvector:pg16` carrega `libpq.so.5` (`psycopg.pq python 180007`).
   - Na 2ª rodada (`focal-r6-snapshot-release-libpq/execucao.jsonl:12`), o preflight validou `libpq == 180007`, `psycopg_backend == "python"`, `ldconfig_readonly: 2`, `postgres_probe: ["r6_admin", "r6_owner", "127.0.0.1"]` e `qdrant_readyz: 200` no mesmo executor (`1cd474b1e45a`, `mnt:[4026532788]`, `net:[4026532795]`) usado pelo `pytest` (`invocacao-pytest.json`).
3. **Limpeza:**
   - 1ª rodada: Qdrants de preflight (`b2980add...`) e pytest (`cb21ff3d...`, `cfc58c4c...`) removidos; PG (`06246f5abfde`) e anchor (`12f8c0eaab09`) removidos; `docker_remaining: []`, `stage_removed: true` (`execucao.jsonl:10,14,16,18,20`).
   - 2ª rodada: Qdrants (`dd0c114d...`, `003c1c45...`, `5d94cc39...`) removidos; `fixture_databases_remaining: 0`, `qdrant_remaining: 0` checados antes de remover PG (`404a9ff5fb5e`) e anchor (`1cd474b1e45a`); `docker_remaining: []`, `stage_removed: true` (`execucao.jsonl:11,15,17,19,20,23`).

---

## 4. Trilha de `IngestionStageError` na 2ª rodada (`ctx_23dd35dd4d1f`)

### 4.1 O que o artefato e o código vigente comprovam

Em todas as 34 instâncias (`focal-r6-snapshot-release-libpq/execucao.jsonl:18`), a fase `setup` falhou com exatamente os mesmos 12 frames finais:

```text
packages/generation/tests/test_chat_integration.py:113
  -> packages/ingestion/src/training_ingestion/core.py:335
  -> packages/ingestion/src/training_ingestion/protocol.py:110
```

Cruzando com o código vigente (hashes conferidos com `snapshot.sha256`):

1. Em `packages/generation/tests/test_chat_integration.py:100-113`, a fixture `sandbox` passou por `create_lineage_engine()` (L102), `CREATE DATABASE` (L104), `QdrantIndex.ensure_collection()` (L107) e `migrate(db)` (L109), chegando a `Ingestor(...).ingest(path, 'owner')` (L113).
2. `Ingestor.ingest()` (`packages/ingestion/src/training_ingestion/core.py:335`) delega a `DurableIngestionProtocol.ingest()` (`packages/ingestion/src/training_ingestion/protocol.py:74-111`).
3. O frame terminal em `protocol.py:110` corresponde a:
   ```python
   except Exception as exc:                      # protocol.py:100
       ...
       if isinstance(exc, IngestionStageError):  # protocol.py:106
           raise
       if isinstance(exc, IngestionError):       # protocol.py:108
           raise
       raise IngestionStageError(                # protocol.py:110
           category, status_code=status_code, retryable=retryable
       ) from None                               # protocol.py:111
   ```
   Isso descarta `IngestionLeaseLost` (L98), `IngestionStageError` direto (L106–107, como L126/L160/L190/L305) e `IngestionError` (L108–109, o que também descarta exceções capturadas dentro do bloco `try` de `DoclingParser.parse()` em `core.py:98-111`).

### 4.2 Por que a causa raiz observada permanece **indeterminada**

- **Supressão na origem:** `protocol.py:110-111` traduz qualquer `Exception` não prevista em `IngestionStageError` com `from None`, eliminando o tipo original e o traceback interno de `_run()`.
- **Sanitização no runner:** `focal-r6-snapshot-release-libpq/runner.py:126-139` (`safe_trace`) descarta a mensagem (`category`) e os atributos (`status_code`, `retryable`), registrando só o nome da classe (`IngestionStageError`) e os 12 frames externos.
- **Ausência de vínculo causal com `subprocess_denied: 1`:** o campo `subprocess_denied: 1` em `execucao.jsonl:18` é um contador agregado por toda a fase `pytest` (`runner.py:81`), sem executável, argumentos, nó de teste ou stack trace. Ele não prova que a recusa de subprocesso tenha ocorrido dentro de `_run()`, nem que tenha sido propagada sem tratamento (por exemplo, sondas de biblioteca via `ctypes.util.find_library` ou `platform` frequentemente capturam `OSError`/`PermissionError` e seguem adiante). Explicar `IngestionStageError` por `subprocess_denied: 1` seria especulação sem base causal.

### 4.3 Defeito estrutural comprovado no snapshot (bloqueio certo em `protocol.py:192`)

Independentemente de a execução real em `ctx_23dd35dd4d1f` ter parado antes ou na linha 192, a inspeção estática do snapshot revela um **bloqueio determinístico** em `DurableIngestionProtocol._run()`:

- `packages/ingestion/src/training_ingestion/protocol.py:192` executa incondicionalmente:
  ```python
  from .reconciliation import Reconciler
  ```
- Entretanto, `focal-r6-snapshot-release/executar.py:44` excluiu explicitamente `packages/ingestion/src/training_ingestion/reconciliation.py` da seleção (`EXCLUDE`), e a 2ª rodada (`focal-r6-snapshot-release-libpq/executar.py:90-101`) reutilizou o mesmo `snapshot.sha256` de 74 arquivos (`85783de2...`), no qual `reconciliation.py` não existe (confirmado em `execucao.jsonl:5` e na lista de 41 módulos carregados em `execucao.jsonl:18`).
- Como o executor roda com `python3.13 -ISB` e `sys.path` apontando apenas para `/snapshot` e `/venv` (com `.pth` desativados), qualquer execução que alcance `protocol.py:192` levantará `ModuleNotFoundError`, que será capturado em `protocol.py:100` e traduzido em `protocol.py:110` para `IngestionStageError('internal', status_code=None, retryable=False) from None`.
- Ainda assim, como exceções anteriores a L192 dentro de `_run()` (por exemplo, importação de `docling` em `core.py:97` antes do `try:` de L98, ou falha de banco/repositório em `protocol.py:117-187`) também cairiam no mesmo `protocol.py:110`, **a causa efetiva observada em `ctx_23dd35dd4d1f` permanece marcada como indeterminada** até confirmação por diagnóstico mínimo.

---

## 5. Próximo diagnóstico offline mínimo (sem repetir os 34 casos)

Executar **um único script de diagnóstico offline** no mesmo sandbox isolado (`--network none`, `--read-only`, `pgvector/pgvector:pg16` `sha256:484e8380...`, `postgres:17.11-alpine`, `qdrant/qdrant:v1.20.2`, sem `pytest` e sem rodar nenhum dos 34 casos R6):

1. Subir um banco descartável + coleção Qdrant descartável, aplicar `migrate(db)` e chamar `Ingestor(db, processor=processor, config=ChunkConfig(target_tokens=18, max_tokens=38, overlap_tokens=0)).ingest(source_md, "owner")` **uma única vez** com o Markdown sintético mínimo de `test_chat_integration.py:112`, mantendo intactos o produto e as fixtures.
2. No script de diagnóstico (sem editar produto), registrar de forma sanitizada:
   - `category`, `status_code` e `retryable` do `IngestionStageError` (sem texto de documento ou segredo);
   - o tipo da última exceção levantada dentro de `training_ingestion/protocol.py` (via `sys.settrace`/`sys.monitoring` restrito a frames relativos e `type(exc).__name__`, sem valores locais) antes da tradução em `protocol.py:110`;
   - para qualquer `subprocess.Popen` recusado pelo audit hook, apenas o `basename` do executável e o frame relativo (`arquivo:linha`) do chamador.
3. Interpretação direta em uma única passagem:
   - Se a exceção original for `ModuleNotFoundError` em `protocol.py:192`, o bloqueio é a ausência de `packages/ingestion/src/training_ingestion/reconciliation.py` no snapshot (correção apenas no harness de snapshot, sem tocar produto ou casos).
   - Se a exceção original ocorrer antes de `protocol.py:192` (ex.: `core.py:97` ou operação anterior), o frame e a classe da exceção apontam exatamente a dependência/etapa faltante sem especulação.
