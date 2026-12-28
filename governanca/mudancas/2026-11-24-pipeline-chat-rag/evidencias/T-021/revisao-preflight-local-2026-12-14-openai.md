# T-040 / T-021 — revisão independente do preflight Langfuse local

**Status da revisão do preflight local — `Passou`.** O heartbeat do worker sob o overlay e a exportação dos três spans diagnósticos pelo helper de produção foram verificados nos artefatos. A verificação de `release` ficou `Falhou` porque o valor retornado nas três observações foi vazio. O bruto final preserva `Falhou` tanto na releitura quanto no agregado.

Em 2026-12-14, OpenAI revisou a coleta de autoria efetiva Google (`ctx_8b7594e894e9`), no diretório `preflight-local-2026-12-14/` da worktree irmã `T-040-adk-opcional-release`, HEAD `6c1df76f956b0b61526a0de7ac0ea0c29ce247ff`. A revisão foi documental, com inspeção e hashes locais. Validador, runtime Docker, rede, acesso a segredos e repetição das sondas pelo revisor ficaram `Não executado`, conforme o escopo da revisão.

## Integridade e identidade

`sha256sum -c sha256sums.txt` confirmou os quatro arquivos listados. Os caminhos dos artefatos abaixo são relativos ao diretório da coleta na worktree de origem.

| Arquivo | SHA-256 recalculado |
| --- | --- |
| `evidencia-heartbeat-d58cd418.json` | `078f02ba989c553a8b4bafae6ef2edaf60679325b8464d9d6b218e4b6d361b10` |
| `evidencia-helper-econnrefused-5a093bd6.json` | `3c7d99da1fffacdc5147dc7059c66ec5536e96420f7a197d17f6e1b56c9ae940` |
| `evidencia-helper-v2.json` | `970b4c689a96993951162a041e943ee72e5a4ba67e6699b3bb25a5f2d97f528b` |
| `relatorio.md` | `db971ca095d35a786f3f5ce9064c1214ba23c43236463d17bb9fca71bb33a959` |
| `sha256sums.txt` | `f6665684a11732d164b20202393b762f4ebc423c58e9f63d40e08fa586399f5e` |

- **Imagem e manifesto OCI — `Passou`.** Os inventários antes e depois do cleanup coincidem em cada um dos três JSONs. Para `training-local-t056-remed/worker:20261213-remed`, o image ID registrado é `sha256:8ec95e4add5f0f243c2affc98ecf0930723e7be17e1f9e3c7c732c92a1879569` e o digest do manifesto `linux/amd64` é `sha256:3bbe1e56f73f6fddf18275bb6cfd57c38e7c777d16e3b53c004a9419d8721993`. O ID da imagem usada pelo contêiner worker confere no inventário anterior à partida do heartbeat. Na rodada final, a identidade da sonda efêmera é sustentada pela imagem local registrada, pelo `compose run ... --pull never` do serviço `worker` e pelos hashes medidos dentro dele. A lista de contêineres inspecionados antes da partida nessa rodada cobre os seis serviços Langfuse.
- **Bytes instalados e ausência efetiva de ADK — `Passou`.** A sonda leu em binário os módulos importados de `/app/.venv/lib/python3.13/site-packages/training_observability/`. Comparei os SHA-256 registrados com os bytes do checkout nas duas worktrees. `setup.py` coincide em `b119fc82c15441f915f22dbe4af0eee0162549b5cb87ba90d812991855fae057` e `production.py` em `ec2e9b168828b306570c086a43f3ce45e1330155ccb337d7a8c6812966651b3b`. No mesmo processo da sonda, `find_spec("google.adk")` retornou `None` e o import produziu `ModuleNotFoundError: No module named 'google.adk'`.

## Evidência operacional e achados

| Critério | Status | Evidência |
| --- | --- | --- |
| Heartbeat real com overlay | Passou | Em `t021-preflight-d58cd418`, `compose up --wait` saiu 0 e `migrate` terminou com exit 0. O PID 1 era `/sbin/docker-init -- training-worker`, UID/GID 10001, com host Langfuse do overlay e presença de chaves registrada apenas como booleanos. No Postgres exclusivo, `ts_app` sem superusuário leu migração `0008` e heartbeat de 4,431 s. A consulta do healthcheck de 60 s saiu 0. O único job observado foi `training.documentos.reconciliar`, concluído em uma tentativa. O worker encerrou com exit 0, sem OOM e com zero reinícios. |
| Emissão diagnóstica pelo helper de produção | Passou | Em `t021-helper-01f3978d`, o comando registrado chama `training_observability.production.production_tracer_provider()` e cria os spans com o `TracerProvider` retornado. O processo saiu 0 e registrou encerramento limpo do contexto. |
| Releitura autenticada, paginação e correlação | Passou | O comando registrado monta Basic Auth a partir das variáveis do projeto descartável e consulta `GET /api/public/v2/observations` pelo hostname interno, com filtro pelo trace e pela janela, `fields=core,basic,io,trace_context,metadata` e `limit=2`. Vieram HTTP 200 com dois itens e cursor, depois HTTP 200 com um item e sem cursor. Os IDs retornados coincidem com os da sonda. |
| Campo de release na API v2 | Falhou | As três observações retornaram `environment="production"` e `release=""`, embora o ambiente da sonda registrasse `LANGFUSE_RELEASE=20261213-remed`. `environment_and_release_match` foi o único predicado falso entre os 12. Em `setup.py`, o release é passado ao cliente Langfuse e o recurso OTel só recebe explicitamente serviço e ambiente. Isso é compatível com o resultado dos spans manuais e delimita a evidência sobre a propagação de release. |
| Canários e isolamento da coleta final | Passou | O registro de auditoria lista 21 canários e zero ocorrências nos seis logs Langfuse e nas saídas de subida, sonda e releitura. A checagem do payload v2 também foi verdadeira. A rodada final registrou rede interna, zero portas publicadas e zero bind mounts antes da partida dos seis serviços. O heartbeat registrou redes internas sem egress no worker, zero portas publicadas e o único bind de initdb em modo somente leitura. O resultado da auditoria se limita aos canários e às fontes registradas. |

O trace `5e5754d0f2c50b921e01be4df8ca4deb` tem a raiz `diagnostic_preflight_helper_root` (`72fe51343b238433`, pai nulo, IDs sintéticos de usuário e sessão) e os filhos `diagnostic_preflight_helper_child_1` (`a7a8c5c3ed0657d3`) e `diagnostic_preflight_helper_child_2` (`20f60c67e71e2c62`), ambos com `parentObservationId=72fe51343b238433`. As três observações têm o mesmo `traceId` e metadados com `attributes.diagnostic.only=true`, `attributes.preflight.run_id=t021-helper-01f3978d`, `attributes.training.provider.attempts=0` e escopo `training_observability.preflight_diagnostic`. As duas tentativas registradas no leitor são de consulta local da primeira página.

| Rodada | Resultado observado | Cleanup |
| --- | --- | --- |
| `t021-preflight-78e102a4` | `Falhou` na CLI auxiliar, segundo `relatorio.md`. O comando `compose run` rejeitou `--no-build` antes de executar a sonda. | `Passou` segundo o relato do autor. A inspeção independente do cleanup desta rodada ficou `Não executado` por ausência de JSON próprio no conjunto. |
| `t021-preflight-d58cd418` | Heartbeat `Passou`. Sonda `Falhou` com exit 1 por chamar `get_active_handle` em vez de `get_observability()`. Releitura `Não executado`. | `Passou` — 17,827 s. |
| `t021-helper-5a093bd6` | Sonda `Passou` em outro trace. Releitura `Falhou` com exit 1 e `ECONNREFUSED 127.0.0.1:3000`. Auditoria de canários `Passou`. | `Passou` — 18,307 s. |
| `t021-helper-01f3978d` | Sonda, HTTP v2, paginação e metadados `Passou` nos respectivos critérios. Verificação de release e status agregado do bruto `Falhou`. | `Passou` — 17,635 s. |

Nos três JSONs, o `down --volumes` saiu 0, com zero contêineres, redes e volumes tanto por projeto quanto por etiqueta. Os temporários constam como removidos, sem `prune`, e os inventários de imagens permanecem idênticos dentro de cada rodada.

## Alcance por requisito

- **OBS-TRC-001 — `Bloqueado` no registro da [T-021](../../tarefas/T-021.md).** A [spec viva](../../../../specs/chat/spec.md#obs-trc-001--trace-por-mensagem) exige o trace `chat_turn` de uma mensagem real com usuário, sessão, `chat_turn_id` e spans E1–E12 para um turno concluído. Os IDs desta coleta pertencem à sonda diagnóstica.
- **DEP-OBS-001 integral — `Não executado` nesta coleta.** O [delta](../../../2026-12-01-deploy-producao/delta.md#dep-obs-001--traces-da-produção-no-langfuse) e a [T-040](../../../2026-12-01-deploy-producao/tarefas/T-040.md) exigem os fluxos reais da API e do worker. A coleta registra zero chamadas a provedores de modelo, sem turno de chat, sem job de ingestão e sem trace real `worker_ingestion` ou `chat_turn` E1–E12. O heartbeat e a sonda cobrem o ambiente local descrito, com aprovação de produção e G4 fora do parecer.
- **R5 com HTTP 503 — `Não executado` neste preflight.** O registro histórico de [`real-r5` da T-028](../../../arquivo/2026-11-30-apps-worker-upload/tarefas/T-028.md#decisões-e-conflitos) preserva o 503 `UNAVAILABLE` do Gemini na E4. As falhas da CLI auxiliar e a conexão recusada da releitura local são eventos distintos, de outras rodadas.
