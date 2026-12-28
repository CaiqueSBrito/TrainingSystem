# T-044 — pacote de casos executáveis de infraestrutura para G3

Estado: **Não executado**. Autorização humana de escopo: “Sim, autorizo o escopo da T-044, continue em loop”; despacho desta materialização `ctx_425c879827fa`.

Nesta entrega foram escritos somente os dois arquivos novos de teste de infraestrutura abaixo e este manifesto/hashes de evidência. Não houve alteração de produto, ADR, contrato, caso congelado, conftest, arquivo de infra/backend/web ou frontmatter. Não se executou importação de arquivo de teste, coleta pytest, pytest, build, lint, Docker, restore ou chamada externa. Nenhum caso é declarado `Passou` ou `Falhou` sem execução.

## Arquivos a aprovar e congelar

| Arquivo | Responsabilidade |
| --- | --- |
| `infra/tests/test_dep_lgpd_grants_migrate_t044.py` | Casos **BD-11**, **BD-12** e **R2-13** contra PostgreSQL descartável com papéis dinâmicos: assinaturas/dono/prosecdef/search_path/ACL exatos de `erase_document` e `erase_owner`, ausência de `SECURITY DEFINER` extra, `erasure_receipt` sem privilégios, ausência de `DELETE` direto em tabelas de domínio, falha fechada de `migrar.py::_apply_grants_and_verify` (preservando assinatura de 3 parâmetros) e imutabilidade/catálogo real da Procrastinate 3.12.0 vendorizada. |
| `infra/tests/test_dep_lgpd_restore_t044.py` | Casos **R2-14** sobre `infra/backup/restaurar-host.sh` (com dublê gravador de `docker` em `PATH` temporário) e `docs/operacao/deploy.md`: bloqueio de abertura de tráfego sem fonte recente de recibos preservada (`RESTORE_ERASURE_RECEIPTS_FILE`), bloqueio com obrigação `training.erasure.cleanup` em `todo`/`doing`/`failed` ou falha na drenagem Qdrant, não inferência de conclusão Qdrant por `erasure_receipt`, ausência de IDs brutos na saída e documentação no runbook. |

Hashes exatos dos dois arquivos de teste e deste documento: `infra-g3.sha256`, relativos à raiz do repositório. O manifesto `.sha256` não inclui seu próprio hash.

## Mapa por requisito e cenário R2

| Requisito / cenário | Arquivo e teste | Oráculo materializado |
| --- | --- | --- |
| `DEP-LGPD-001` / `DEP-BD-001`, **BD-11** | `infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_BD11_grants_e_assinaturas_erase_e_recibo_sem_privilegio` | `erase_document(text, uuid, text, text) -> uuid` e `erase_owner(text, text) -> uuid` com `prosecdef=true`, dono == papel de migração autenticado (dinâmico), `search_path=pg_catalog, public, pg_temp`, `EXECUTE` só para `app_role` (revogado de `PUBLIC`), zero `SECURITY DEFINER` extra em `public`, `erasure_receipt` com zero privilégios para `app_role`/`PUBLIC` e sem `DELETE` direto em tabelas de domínio/histórico. |
| `DEP-LGPD-001` / `DEP-BD-001`, **BD-12** | `infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_BD12_migrar_falha_fechado_em_definer_extra_search_path_recibo_e_tabela_desconhecida` | `_apply_grants_and_verify(conn, app_user, expected_head)` mantém 3 parâmetros e levanta `RuntimeError` em 4 desvios injetados no banco descartável: função `SECURITY DEFINER` extra, `RESET search_path` em `erase_owner`, `SECURITY INVOKER` em `erase_document` e tabela desconhecida em `public`. |
| `DEP-LGPD-001` / `DEP-BD-001`, **R2-13** | `infra/tests/test_dep_lgpd_grants_migrate_t044.py::test_DEP_LGPD_001_R2_13_procrastinate_vendorizado_intacto_e_catalogo_real` | SHA-256 exato do SQL vendorizado `procrastinate-3.12.0-schema.sql` (`224a8d0fcaf5ff862aa7d9149169a1733687cf90a3b2494c630ae6d7a500e98b`), `pg_get_functiondef('public.procrastinate_retry_job_v2'::regproc)` coerente com `doing`/`failed` e zero funções `procrastinate_*` com `SECURITY DEFINER`. |
| `DEP-LGPD-001` / `DEP-BKP-001`, **R2-14** | `infra/tests/test_dep_lgpd_restore_t044.py::test_DEP_LGPD_001_R2_14_restore_bloqueia_trafego_com_cleanup_pendente_failed_ou_sem_fonte_recibos` | `restaurar-host.sh` falha fechado mantendo tráfego fechado (`api`/`web`/`caddy` não sobem) sem `RESTORE_ERASURE_RECEIPTS_FILE`, com jobs `training.erasure.cleanup` em `todo`/`doing`/`failed`, ou com falha na drenagem Qdrant; só abre tráfego após drenagem confirmada e sem expor ID operacional bruto na saída. |
| `DEP-LGPD-001` / `DEP-BKP-001`, **R2-14** | `infra/tests/test_dep_lgpd_restore_t044.py::test_DEP_LGPD_001_R2_14_runbook_documenta_restore_com_obrigacoes_retomada_failed_e_retencao_cifrada` | `docs/operacao/deploy.md` documenta preservação da fonte recente de recibos, bloqueio de tráfego com obrigações pendentes/falhas, retomada administrativa restrita de `failed`, relatório só com `receipt_id`/contagens e retenção cifrada dos payloads em backups. |

## Próximo gate

Submeter os dois arquivos de teste e `infra-g3.sha256` ao **G3** junto aos pacotes de backend, contratos e frontend antes de iniciar implementação de produto.
