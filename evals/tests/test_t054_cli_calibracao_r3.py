"""Casos executáveis revisados (r3) da tarefa T-054 — Correções integrais A1–A5 (CLI-01–08).

Preserva integralmente todos os 45 casos/seletores originais de
`evals/tests/test_t054_cli_calibracao.py` (G3 v1) e os 3 complementos de r2
(ambos mantidos intactos com seus hashes históricos), acrescentando 1 complemento
offline para invariantes A1/A4 de `cwd` privado, precedência de ambiente, daemon
Docker local, propriedade de container e encerramento em timeout (total: 49 casos):
- A1: `cwd` privado vazio sem `.env` real; daemon Docker local verificado uniforme
  e despoisoning de `DOCKER_*`/`APP_POSTGRES_*`; precedência absoluta da injeção
  privada validada em loopback; cleanup desde tentativa/timeout com verificação
  de propriedade; checagem de ambas as imagens locais (`postgres:17.11-alpine` e
  `qdrant/qdrant:v1.20.2`) produzindo `Bloqueado` em qualquer sandbox real.
- A2: identidade efetiva de embeddings exigida estritamente por `wire_task_type`
  literal (`RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY`) com validação de tipo, forma
  e cardinalidade do lote de ponta a ponta (sem `TypeError` e sem inferência por
  prefixo/ordem/ledger); ausência continua falha explícita (`Bloqueado`).
- A3: `CLI-08[divergent_endpoint_slug]` observado na fronteira real pré-bootstrap
  `EvalJudgeConfig.from_mapping` com classe/motivo fixo literal, `wire_trace == []`,
  zero admissões e zero bootstrap; negativos CLI-03/04/06/08 com checagem causal,
  ledger, hosts, `output_dir_already_exists` e reserva integral vinculada ao ID
  sem envios posteriores.
- A4: inventários reais antes/durante/depois com ID Docker e bancos PG + presença
  simultânea de sentinelas durante o bootstrap + prova de teardown pós-fixture;
  falha controlada pós-bootstrap correlacionada 1-a-1 ao envio/reserva com sinal
  fixo e `provider_transport_error`; encerramento do grupo pai/filhos em timeout.
- A5: observador nunca altera resultado/exceção original (`observer_errors`
  separado; ausência de prova nunca é sucesso); exportação durável após teardown
  e oráculos (`T054_R3_EVIDENCE_DIR`) com schema e valores sanitizados por artefato,
  URL sem segredo/query/userinfo, sem copiar ledger/manifesto/relatório brutos e
  diagnósticos de falha que nunca ecoam segredos.

AVISO DE GOVERNANÇA:
- Este arquivo é candidato a revisão independente e novo Gate G3 humano; não
  alega G3, G4 nem testes verdes.
- Valores tarifários e limites nas fixtures são FICTÍCIOS e exclusivos de teste.
- Rede externa é fisicamente negada no processo de teste e em todos os subprocessos CLI.
- Nenhum `.env` real é carregado; nenhuma API paga é acionada.
"""
from __future__ import annotations

from collections.abc import Iterator, Sequence
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import pytest

from evals.tests.t053_financeiro_fixtures import install_offline_network_guard
from evals.tests.t054_cli_support_r3 import (
    ADMIN_POSTGRES_ENV_KEYS,
    ALLOWED_BOUNDARY_EVENT_KEYS,
    AUTHORIZATION_ID,
    CAP_USD,
    CONTENT_SENTINEL,
    CliRunResult,
    DEEPSEEK_POLICY,
    DEEPSEEK_PROVIDER_MODEL,
    DOCKER_DAEMON_ENV_KEYS,
    PROMPT_SENTINEL,
    REPO_ROOT,
    RESSALVAS_DATASET_PATH,
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    SOL_MODEL,
    T048_FROZEN_DIR,
    TRACEBACK_SENTINEL,
    _build_clean_subprocess_env,
    build_cli_args,
    classify_effective_embedding_observations,
    compute_triage_expected_judge_calls,
    evidence_export_scope,
    export_sanitized_evidence_bundle,
    read_all_artifacts_text,
    run_public_cli,
    sanitize_boundary_event,
    sanitize_url_no_secrets,
    seed_prior_history_ledger,
    setup_cli_workspace,
)
from evals.tests.t054_postgres_support_r3 import (
    BlockedInfrastructureError,
    PrivatePostgresAdmin,
    RealSentinelBundle,
    capture_docker_container_inventory,
    capture_postgres_database_inventory,
    private_postgres_admin_context,
    remove_owned_container,
    resolve_verified_local_docker_env,
    sentinel_resources_context,
)

# Hipótese numérica da proposta pós-G4 a ser conferida contra o traçado real,
# sem ajustar números para obter aprovação.
HYPOTHESIS_GEMINI_JUDGES = 3
HYPOTHESIS_EMBED_DOCUMENT = 22
HYPOTHESIS_EMBED_QUERY = 6
HYPOTHESIS_DEEPSEEK_CALLS = 48
HYPOTHESIS_TOTAL_CALLS = (
    HYPOTHESIS_GEMINI_JUDGES
    + HYPOTHESIS_EMBED_DOCUMENT
    + HYPOTHESIS_EMBED_QUERY
    + HYPOTHESIS_DEEPSEEK_CALLS
)

_CLI_04_EXPECTED_REASON_CODES: dict[str, str] = {
    "missing_pricing_table": "missing_pricing_table",
    "invalid_pricing_json": "invalid_pricing_table_json",
    "expired_pricing_table": "expired_pricing_table",
    "missing_operation_tariff": "missing_tariff_deepseek_ragas_judge",
    "non_binding_ceiling": "non_binding_pricing_ceiling_deepseek_ragas_judge",
    "unknown_pricing_unit": "unknown_pricing_unit_deepseek_ragas_judge",
    "missing_run_limits": "missing_run_limits",
    "invalid_run_limits_json": "invalid_run_limits_json",
    "budget_cap_exceeds_5_usd": "run_limits_cap_exceeds_5_usd",
    "deepseek_retries_nonzero": "deepseek_retries_forbidden",
    "external_sandbox_qdrant_url": "external_sandbox_backend_forbidden",
    "proxy_in_env_file": "proxy_configuration_forbidden",
}

_ALLOWED_GEMINI_PREFIX_OPS = frozenset(
    {"gemini_ingestion_judge", "gemini_embedding_document", "gemini_embedding_query"}
)


@pytest.fixture(autouse=True)
def _offline_parent_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    install_offline_network_guard(monkeypatch, allow_loopback=False)


@pytest.fixture(scope="module")
def private_postgres_admin() -> Iterator[PrivatePostgresAdmin]:
    """Fixture privada de módulo (A1): verifica daemon Docker local e ambas as imagens
    locais (`postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2`, `--pull=never`), inicia
    PostgreSQL em loopback com credenciais sintéticas e remove exclusivamente seu
    container em `finally`, inclusive se bootstrap ou teste falhar.
    """
    with private_postgres_admin_context() as admin:
        yield admin


def _read_ledger_events(history_root: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for ledger_file in sorted(history_root.rglob("*.jsonl")):
        if ledger_file.is_file() and not ledger_file.name.startswith("."):
            for line in ledger_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    events.append(json.loads(line))
    return events


def _snapshot_tree_hashes(root: Path) -> dict[str, str]:
    if not root.exists():
        return {}
    return {
        str(p.relative_to(root)): sha256(p.read_bytes()).hexdigest()
        for p in sorted(root.rglob("*"))
        if p.is_file()
    }


def _assert_no_secret_leakage(
    text: str,
    *,
    extra_secrets: Sequence[str] = (),
) -> None:
    """Verifica ausência de segredos sem NUNCA reproduzir o valor do segredo na falha (A5)."""
    checks: list[tuple[str, str]] = [
        ("SECRET_SENTINEL_GEMINI", SECRET_SENTINEL_GEMINI),
        ("SECRET_SENTINEL_OPENROUTER", SECRET_SENTINEL_OPENROUTER),
        ("CONTENT_SENTINEL", CONTENT_SENTINEL),
        ("PROMPT_SENTINEL", PROMPT_SENTINEL),
        ("TRACEBACK_SENTINEL", TRACEBACK_SENTINEL),
        ("HEADER_AUTHORIZATION", "Authorization"),
        ("RAW_TRACEBACK_HEADER", "Traceback (most recent call last)"),
    ]
    for idx, secret in enumerate(extra_secrets, start=1):
        if secret:
            checks.append((f"EXTRA_SECRET_{idx}", secret))
    for label, forbidden in checks:
        if forbidden in text:
            raise AssertionError(
                f"Vazamento proibido detectado (categoria={label}; valor omitido por sanitização)."
            )


def _assert_process_isolation_invariants(res: CliRunResult) -> None:
    assert not res.timed_out, "Subprocesso CLI excedeu timeout (pai e filhos encerrados)"
    assert res.observer_errors == [], (
        f"Falha de instrumentação do observador (ausência de prova não é sucesso): "
        f"{len(res.observer_errors)} erro(s)"
    )
    assert res.process_trace, "Nenhum registro de processo capturado em process_trace"
    for rec in res.process_trace:
        assert rec.get("cwd_has_dotenv") is False, (
            "Subprocesso CLI executou em diretório contendo `.env` real"
        )


def _assert_admin_pg_presence_telemetry(
    process_trace: Sequence[dict[str, Any]],
    *,
    expected_present: bool,
    include_parent: bool = False,
) -> None:
    target_records = (
        list(process_trace)
        if include_parent
        else [p for p in process_trace if p.get("in_isolated_child")]
    )
    assert target_records, "Nenhum registro de subprocesso encontrado em process_trace"
    for rec in target_records:
        presence = rec.get("admin_postgres_env_presence")
        assert isinstance(presence, dict), "Telemetria A5 `admin_postgres_env_presence` ausente"
        assert set(presence.keys()) == set(ADMIN_POSTGRES_ENV_KEYS)
        for key, val in presence.items():
            assert isinstance(val, bool), f"Presença de {key} deve ser booleana, não valor"
            assert val is expected_present, (
                f"Presença booleana inesperada para {key}: esperado={expected_present}, observado={val}"
            )


def _assert_boundary_trace_allowlist(boundary_trace: Sequence[dict[str, Any]]) -> None:
    for ev in boundary_trace:
        unknown = set(ev.keys()) - ALLOWED_BOUNDARY_EVENT_KEYS
        assert not unknown, f"Chaves fora da allowlist em boundary_trace: {sorted(unknown)}"


def _assert_real_sandbox_lifecycle_and_sentinels(
    *,
    res: CliRunResult,
    pg_admin: PrivatePostgresAdmin,
    sentinels: RealSentinelBundle,
    docker_before: list[dict[str, str]],
    docker_after: list[dict[str, str]],
    pg_dbs_before: list[str],
    pg_dbs_after: list[str],
    fixture_cleanup: dict[str, Any],
    inventory_out_path: Path,
) -> dict[str, Any]:
    """Valida e persiste inventário real antes/durante/depois/pós-fixture (A4/A5)."""
    _assert_process_isolation_invariants(res)
    _assert_boundary_trace_allowlist(res.boundary_trace)
    _assert_admin_pg_presence_telemetry(res.process_trace, expected_present=True)

    engine_ok = [
        ev
        for ev in res.boundary_trace
        if ev.get("stage") == "sandbox.create_lineage_engine" and ev.get("outcome") == "ok"
    ]
    assert engine_ok, "Bootstrap real do engine Postgres não observado em boundary_trace"
    assert engine_ok[0].get("host") == pg_admin.host
    assert engine_ok[0].get("port") == pg_admin.port

    started_qdrants = [
        ev["container_name"]
        for ev in res.boundary_trace
        if ev.get("stage") == "sandbox.start_qdrant" and ev.get("outcome") == "ok"
    ]
    stopped_qdrants = [
        ev["container_name"]
        for ev in res.boundary_trace
        if ev.get("stage") == "sandbox.stop_qdrant" and ev.get("outcome") == "ok"
    ]
    migrated_events = [
        ev
        for ev in res.boundary_trace
        if ev.get("stage") == "sandbox.migrate" and ev.get("outcome") == "ok"
    ]
    assert len(started_qdrants) == 1 and started_qdrants[0].startswith("eval-disposable-qdrant-"), (
        f"Criação real de Qdrant descartável não observada: {started_qdrants}"
    )
    assert stopped_qdrants == started_qdrants, (
        f"Teardown real do Qdrant descartável divergente: started={started_qdrants}, stopped={stopped_qdrants}"
    )
    assert len(migrated_events) == 1, "Migração real do banco descartável não observada"
    created_db = migrated_events[0].get("database_name")
    assert isinstance(created_db, str) and created_db.startswith("eval_ressalvas_"), (
        f"Banco descartável real inesperado: {created_db!r}"
    )

    # Inventário real DURANTE o bootstrap (ID/estado Docker + bancos PG + sentinelas simultâneas).
    assert isinstance(res.during_inventory, dict), (
        "Inventário real `during` (Docker + PG) não capturado durante sandbox.migrate"
    )
    docker_during = res.during_inventory.get("docker_during")
    pg_dbs_during = res.during_inventory.get("pg_dbs_during")
    assert isinstance(docker_during, list) and docker_during, "Inventário `docker_during` ausente/vazio"
    assert isinstance(pg_dbs_during, list) and pg_dbs_during, "Inventário `pg_dbs_during` ausente/vazio"

    during_by_name = {c["name"]: c for c in docker_during if isinstance(c, dict) and "name" in c}
    assert started_qdrants[0] in during_by_name, (
        f"Container Qdrant descartável {started_qdrants[0]!r} ausente em docker_during"
    )
    disposable_during = during_by_name[started_qdrants[0]]
    assert disposable_during.get("id"), "Container Qdrant descartável sem ID Docker em docker_during"
    assert disposable_during.get("state") == "running", (
        f"Container Qdrant descartável não estava running em docker_during: {disposable_during.get('state')!r}"
    )

    assert sentinels.sentinel_qdrant_container in during_by_name, (
        "Container Qdrant sentinela real ausente simultaneamente em docker_during"
    )
    sentinel_during = during_by_name[sentinels.sentinel_qdrant_container]
    assert sentinel_during.get("id", "").startswith(sentinels.sentinel_qdrant_id[:12]), (
        "ID Docker do Qdrant sentinela em docker_during não confere com a fixture"
    )
    assert sentinel_during.get("state") == "running"

    assert created_db in pg_dbs_during, (
        f"Banco descartável {created_db!r} ausente no inventário PG real durante execução"
    )
    assert sentinels.sentinel_db in pg_dbs_during, (
        f"Banco sentinela real {sentinels.sentinel_db!r} ausente simultaneamente em pg_dbs_during"
    )

    before_identities = {(c["id"], c["name"]) for c in docker_before}
    during_identities = {(c["id"], c["name"]) for c in docker_during}
    after_identities = {(c["id"], c["name"]) for c in docker_after}
    assert not (before_identities - during_identities), (
        "Containers pré-existentes/sentinela alterados durante execução"
    )
    assert not (before_identities - after_identities), (
        "Containers pré-existentes/sentinela alterados ou removidos após teardown"
    )

    after_by_name = {c["name"]: c for c in docker_after}
    assert started_qdrants[0] not in after_by_name, (
        f"Container Qdrant descartável {started_qdrants[0]!r} vazou após teardown"
    )
    assert sentinels.sentinel_qdrant_container in after_by_name, (
        f"Container Qdrant sentinela real {sentinels.sentinel_qdrant_container!r} foi removido indevidamente"
    )
    assert after_by_name[sentinels.sentinel_qdrant_container]["state"] == "running"

    leaked_disposable = [
        c["name"]
        for c in docker_after
        if c["name"].startswith("eval-disposable-qdrant-")
        and (c["id"], c["name"]) not in before_identities
    ]
    assert not leaked_disposable, f"Containers Qdrant descartáveis residuais: {leaked_disposable}"

    assert created_db not in pg_dbs_after, f"Banco descartável {created_db!r} vazou após teardown"
    assert sentinels.sentinel_db in pg_dbs_after, (
        f"Banco sentinela real {sentinels.sentinel_db!r} foi removido indevidamente"
    )
    assert pg_dbs_after == pg_dbs_before, (
        "Inventário de bancos Postgres divergiu após teardown do runner"
    )

    # Evidência de cleanup do `finally` da fixture de sentinelas.
    assert fixture_cleanup.get("sentinel_qdrant_absent_after_fixture") is True, (
        "Teardown da fixture não comprovou ausência do Qdrant sentinela"
    )
    assert fixture_cleanup.get("sentinel_db_absent_after_fixture") is True, (
        "Teardown da fixture não comprovou ausência do banco sentinela"
    )
    assert fixture_cleanup.get("cleanup_errors") == [], (
        f"Erros no teardown da fixture de sentinelas: {fixture_cleanup.get('cleanup_errors')}"
    )

    inventory_payload: dict[str, Any] = {
        "private_postgres_admin": pg_admin.sanitized_metadata(),
        "sentinels": sentinels.sanitized_metadata(),
        "observed_sandbox": {
            "qdrant_container_created_and_removed": started_qdrants[0],
            "qdrant_container_id_during": disposable_during["id"],
            "postgres_db_created_and_removed": created_db,
            "sentinel_qdrant_present_during": True,
            "sentinel_db_present_during": True,
        },
        "docker_before": docker_before,
        "docker_during": docker_during,
        "docker_after": docker_after,
        "docker_after_fixture": fixture_cleanup.get("docker_after_fixture", []),
        "pg_dbs_before": pg_dbs_before,
        "pg_dbs_during": pg_dbs_during,
        "pg_dbs_after": pg_dbs_after,
        "pg_dbs_after_fixture": fixture_cleanup.get("pg_dbs_after_fixture", []),
        "fixture_cleanup": {
            "sentinel_qdrant_container": fixture_cleanup.get("sentinel_qdrant_container"),
            "sentinel_qdrant_absent_after_fixture": fixture_cleanup.get(
                "sentinel_qdrant_absent_after_fixture"
            ),
            "sentinel_db": fixture_cleanup.get("sentinel_db"),
            "sentinel_db_absent_after_fixture": fixture_cleanup.get(
                "sentinel_db_absent_after_fixture"
            ),
            "cleanup_errors": fixture_cleanup.get("cleanup_errors", []),
        },
    }
    inventory_out_path.write_text(
        json.dumps(inventory_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return inventory_payload


# ---------------------------------------------------------------------------
# CLI-01 — Despacho real na entrada pública operacional (EVAL-FIN-001/008/009)
# ---------------------------------------------------------------------------


def test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess(
    tmp_path: Path,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-01: chama a entrada pública operacional (`python -m evals.lancador_teto_calibracao_deepseek`)
    em `cwd` privado sem `.env`, com PostgreSQL privado descartável e daemon Docker local
    uniforme (A1); observa filho isolado (`--_in-isolated-child`), despacho real para
    `calibrate`, inventários reais antes/durante/depois/pós-fixture com sentinelas
    simultâneas (A4), exportação durável pós-teardown (A5) e ausência de rede externa.
    """
    ws = setup_cli_workspace(tmp_path / "cli01")
    cli_args = build_cli_args(ws, reconcile_only=False)

    with evidence_export_scope(
        case_name="cli01_dispatch_real",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        fixture_cleanup: dict[str, Any] = {}
        with sentinel_resources_context(
            private_postgres_admin,
            cleanup_report_out=fixture_cleanup,
        ) as sentinels:
            docker_before = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)

            res = run_public_cli(
                tmp_path,
                cli_args,
                history_root=ws["history_root"],
                allow_loopback=True,
                install_synthetic_wire=True,
                wire_mode="calibration_e2e",
                postgres_env=private_postgres_admin.to_validated_env(),
                docker_env=private_postgres_admin.docker_env,
            )
            scope.set_run_result(res)

            docker_after = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)

        inventory = _assert_real_sandbox_lifecycle_and_sentinels(
            res=res,
            pg_admin=private_postgres_admin,
            sentinels=sentinels,
            docker_before=docker_before,
            docker_after=docker_after,
            pg_dbs_before=pg_dbs_before,
            pg_dbs_after=pg_dbs_after,
            fixture_cleanup=fixture_cleanup,
            inventory_out_path=ws["root"] / "sanitized_resource_inventory.json",
        )
        scope.set_resource_inventory(inventory)

        assert res.network_violations == [], f"Tentativa de rede externa: {len(res.network_violations)}"
        assert res.returncode == 0, f"CLI falhou (rc={res.returncode})"
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Passou"
        assert res.stdout_json["reason_code"] == "ok"

        child_exits = [
            p for p in res.process_trace if p["in_isolated_child"] and p["phase"] == "exit"
        ]
        parent_starts = [
            p for p in res.process_trace if not p["in_isolated_child"] and p["phase"] == "startup"
        ]
        assert parent_starts, "Processo pai da entrada pública não observado"
        assert child_exits, "Subprocesso filho isolado (--_in-isolated-child) não observado"
        assert any(p["runner_imported"] for p in child_exits), (
            "Runner real (`evals.runner_ressalvas`) não foi alcançado no subprocesso isolado"
        )

        manifest_path = Path(res.stdout_json["manifest_path"])
        assert manifest_path.is_file()
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        assert manifest["mode"] == "calibrate"
        assert manifest["status"] == "Passou"
        assert manifest["reason_code"] == "ok"

        calib_report_path = Path(res.stdout_json["calibration_report_path"])
        assert calib_report_path.is_file()
        calib_report = json.loads(calib_report_path.read_text(encoding="utf-8"))
        assert calib_report["status"] == "Passou"
        assert calib_report["positive_controls_passed"] is True
        assert calib_report["negative_controls_passed"] is True
        assert len(res.wire_trace) > 0

        _assert_no_secret_leakage(
            "\n".join(
                [
                    res.stdout,
                    res.stderr,
                    read_all_artifacts_text(ws["output_dir"]),
                    read_all_artifacts_text(ws["history_root"]),
                    json.dumps(inventory),
                ]
            ),
            extra_secrets=(private_postgres_admin.password,),
        )


def test_cli_01_private_cwd_env_precedence_and_docker_ownership_guards(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Complemento r3 (A1/A4): prova offline sem Docker que:
    1. `_build_clean_subprocess_env` descarta `APP_POSTGRES_*` e `DOCKER_*` herdadas ou
       vindas de `extra_parent_env` e mantém precedência absoluta do mapa privado validado.
    2. `resolve_verified_local_docker_env` rejeita `DOCKER_HOST` remoto com `BlockedInfrastructureError`.
    3. `repr(PrivatePostgresAdmin)` nunca expõe a senha sintética.
    4. `remove_owned_container` recusa remover container cuja propriedade não confere.
    5. `run_public_cli` executa em `cwd` privado sem `.env` e encerra grupo pai/filho em timeout.
    """
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text("{}", encoding="utf-8")

    monkeypatch.setenv("APP_POSTGRES_HOST", "remote.pg.invalid")
    monkeypatch.setenv("APP_POSTGRES_PASSWORD", "T054-POISONED-ENV-PG-PWD")
    monkeypatch.setenv("DOCKER_HOST", "tcp://10.0.0.5:2375")
    monkeypatch.setenv("DOCKER_CONTEXT", "remote-ctx")

    valid_pg = {
        "APP_POSTGRES_HOST": "127.0.0.1",
        "APP_POSTGRES_PORT": "54321",
        "APP_POSTGRES_DB": "t054_r3_admin_ok",
        "APP_POSTGRES_USER": "t054_r3_user_ok",
        "APP_POSTGRES_PASSWORD": "t054-r3-synth-ok-password",
    }
    clean_env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        postgres_env=valid_pg,
        docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"},
        extra_parent_env={
            "APP_POSTGRES_HOST": "evil.override.invalid",
            "APP_POSTGRES_PASSWORD": "T054-EXTRA-OVERRIDE-PWD",
            "DOCKER_HOST": "ssh://evil@remote.host",
            "DOCKER_TLS_VERIFY": "1",
        },
    )
    assert clean_env["APP_POSTGRES_HOST"] == "127.0.0.1"
    assert clean_env["APP_POSTGRES_PORT"] == "54321"
    assert clean_env["APP_POSTGRES_PASSWORD"] == "t054-r3-synth-ok-password"
    assert clean_env["DOCKER_HOST"] == "unix:///var/run/docker.sock"
    for stripped_key in ("DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "DOCKER_CONFIG"):
        assert stripped_key not in clean_env

    # Sem `postgres_env`/`docker_env`, nenhuma chave APP_POSTGRES_* ou DOCKER_* sobrevive.
    no_pg_env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        extra_parent_env={"APP_POSTGRES_HOST": "evil.invalid", "DOCKER_HOST": "tcp://10.0.0.1:2375"},
    )
    assert not any(k.startswith("APP_POSTGRES_") for k in no_pg_env)
    for dk in DOCKER_DAEMON_ENV_KEYS:
        assert dk not in no_pg_env

    # Daemon remoto em DOCKER_HOST é bloqueado antes de qualquer operação.
    for remote_uri in ("tcp://10.0.0.5:2375", "ssh://user@remote.invalid", "https://docker.invalid:2376"):
        with pytest.raises(BlockedInfrastructureError, match="Bloqueado"):
            resolve_verified_local_docker_env({"DOCKER_HOST": remote_uri})

    # Repr de PrivatePostgresAdmin não vaza senha.
    dummy_admin = PrivatePostgresAdmin(
        container_name="t054-r3-pg-admin-dummy",
        container_id="abcdef1234567890",
        host="127.0.0.1",
        port=54321,
        database="t054_r3_admin_dummy",
        user="t054_r3_user_dummy",
        password="T054-NEVER-SHOW-IN-REPR-PASSWORD",
        owner_token="tok123",
    )
    assert "T054-NEVER-SHOW-IN-REPR-PASSWORD" not in repr(dummy_admin)
    assert "T054-NEVER-SHOW-IN-REPR-PASSWORD" not in json.dumps(dummy_admin.sanitized_metadata())

    # Verificação de propriedade em `remove_owned_container`: recusa remover container alheio.
    from evals.tests import t054_postgres_support_r3 as pg_mod

    called_cmds: list[list[str]] = []

    def _fake_run_docker(args: list[str], *, timeout: float = 30.0, docker_env: Any = None) -> subprocess.CompletedProcess[str]:
        called_cmds.append(list(args))
        if args and args[0] == "inspect":
            return subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout="foreign-owner\tforeign-token\n",
                stderr="",
            )
        raise AssertionError(f"Não deve executar docker rm para container alheio: {args}")

    monkeypatch.setattr(pg_mod, "_run_docker", _fake_run_docker)
    with pytest.raises(RuntimeError, match="divergência de propriedade"):
        remove_owned_container(
            "foreign-container",
            expected_token="my-token",
            docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"},
        )
    assert all(cmd[0] != "rm" for cmd in called_cmds)

    # Timeout encerra grupo pai+filho e retorna CliRunResult(timed_out=True) com `cwd` privado sem `.env`.
    ws_to = setup_cli_workspace(tmp_path / "timeout_probe")
    child_pid_file = tmp_path / "spawned_grandchild.pid"
    sleep_mod_dir = tmp_path / "timeout_mod"
    sleep_mod_dir.mkdir()
    (sleep_mod_dir / "t054_sleep_probe.py").write_text(
        (
            "import pathlib, subprocess, sys, time\n"
            f"p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
            f"pathlib.Path({str(child_pid_file)!r}).write_text(str(p.pid), encoding='utf-8')\n"
            "time.sleep(60)\n"
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("PYTHONPATH", str(sleep_mod_dir))
    monkeypatch.setattr("evals.tests.t054_cli_support_r3.LAUNCHER_MODULE", "t054_sleep_probe")
    res_to = run_public_cli(
        tmp_path,
        [],
        history_root=ws_to["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        timeout_seconds=0.8,
    )
    assert res_to.timed_out is True
    assert res_to.returncode != 0
    assert res_to.private_cwd is not None
    assert not (res_to.private_cwd / ".env").exists()
    assert res_to.process_trace and res_to.process_trace[0].get("cwd_has_dotenv") is False
    if child_pid_file.is_file():
        grandchild_pid = int(child_pid_file.read_text(encoding="utf-8").strip())
        # Confirma que o processo filho também foi encerrado pelo killpg.
        deadline = time.monotonic() + 3.0
        alive = True
        while time.monotonic() < deadline:
            try:
                os.kill(grandchild_pid, 0)
            except ProcessLookupError:
                alive = False
                break
            time.sleep(0.05)
        assert not alive, f"Processo filho (pid={grandchild_pid}) sobreviveu após timeout da CLI"


# ---------------------------------------------------------------------------
# CLI-02 — Reconciliação (`--reconcile-only`) sem runner/rede (EVAL-FIN-007/009)
# ---------------------------------------------------------------------------


def test_cli_02_reconcile_only_runs_without_runner_or_external_network_and_is_idempotent(
    tmp_path: Path,
) -> None:
    """CLI-02: `--reconcile-only` alcança somente conciliação, com zero chamadas externas,
    sem importar o runner de calibração e mantendo idempotência entre invocações repetidas.
    """
    ws = setup_cli_workspace(tmp_path / "cli02")
    seed_prior_history_ledger(
        ws["history_root"],
        settled_usd=Decimal("1.25"),
        retained_usd=Decimal("0.75"),
    )

    out_1 = ws["root"] / "reconcile_out_1"
    out_2 = ws["root"] / "reconcile_out_2"
    results = []
    for idx, out_dir in enumerate((out_1, out_2), start=1):
        with evidence_export_scope(
            case_name=f"cli02_reconcile_{idx}",
            history_root=ws["history_root"],
            output_dir=out_dir,
        ) as scope:
            res = run_public_cli(
                tmp_path,
                build_cli_args(ws, output_dir=out_dir, reconcile_only=True),
                history_root=ws["history_root"],
                allow_loopback=False,
                install_synthetic_wire=False,
            )
            scope.set_run_result(res)
            _assert_process_isolation_invariants(res)
            assert res.network_violations == []
            assert res.wire_trace == []
            assert res.returncode == 0, f"Reconciliação falhou (rc={res.returncode})"
            assert res.stdout_json is not None
            assert res.stdout_json["status"] == "Passou"
            assert res.stdout_json["reason_code"] == "reconciled"
            assert Decimal(res.stdout_json["actual_usd"]) == Decimal("1.25")
            assert Decimal(res.stdout_json["retained_usd"]) == Decimal("0.75")
            assert Decimal(res.stdout_json["charged_usd"]) == Decimal("2.00")
            assert not (out_dir / "calibration-report.json").exists()

            manifest = json.loads((out_dir / "t053-manifest.json").read_text(encoding="utf-8"))
            assert manifest["mode"] == "reconcile"
            assert all(not p["runner_imported"] for p in res.process_trace), (
                "Runner de calibração não deve ser importado em --reconcile-only"
            )
            results.append(res.stdout_json)

    assert results[0]["actual_usd"] == results[1]["actual_usd"]
    assert results[0]["retained_usd"] == results[1]["retained_usd"]
    assert results[0]["charged_usd"] == results[1]["charged_usd"]


# ---------------------------------------------------------------------------
# CLI-03 — Guarda pré-bootstrap e isolamento de ambiente (EVAL-FIN-001/008)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("probe_kind", ["httpx_get", "urllib_get", "socket_dns"])
def test_cli_03_pre_bootstrap_external_attempt_is_blocked_before_runner_init(
    tmp_path: Path, probe_kind: str
) -> None:
    """CLI-03: tentativa externa disparada durante o import/bootstrap do runner/SDK é
    bloqueada pela guarda financeira já ativa com razão causal pertinente, sem tráfego
    externo, sem admissão no ledger e sem vazamento.
    """
    ws = setup_cli_workspace(tmp_path / f"cli03_{probe_kind}")
    with evidence_export_scope(
        case_name=f"cli03_probe_{probe_kind}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
            bootstrap_probe=probe_kind,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == [], (
            "Guarda do lançador deve bloquear antes do bloqueador físico de socket do teste"
        )
        assert res.wire_trace == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        expected_reasons = {
            "httpx_get": {"fixture_table_cannot_access_real_network", "unauthorized_external_host"},
            "urllib_get": {"unauthorized_urllib_transport"},
            "socket_dns": {"unauthorized_external_socket_or_dns"},
        }
        assert res.stdout_json.get("reason_code") in expected_reasons[probe_kind], (
            f"Sonda pré-bootstrap {probe_kind} bloqueou por razão alheia: {res.stdout_json.get('reason_code')!r}"
        )
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert admitted == [], "Sonda pré-bootstrap bloqueada não pode admitir envio no ledger"
        _assert_no_secret_leakage(
            "\n".join(
                [
                    res.stdout,
                    res.stderr,
                    read_all_artifacts_text(ws["output_dir"]),
                    read_all_artifacts_text(ws["history_root"]),
                ]
            )
        )


def test_cli_03_parent_sensitive_env_and_proxy_do_not_leak_to_isolated_child_or_output(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CLI-03: variáveis sensíveis, proxies e `APP_POSTGRES_*` envenenadas no processo pai
    não vazam para o subprocesso isolado nem para stdout/stderr/artefatos;
    `LITELLM_LOCAL_MODEL_COST_MAP=True` é fixado; telemetria A5 registra presença booleana
    das chaves administrativas sem valores.
    """
    ws = setup_cli_workspace(tmp_path / "cli03_env")
    poisoned_pg_password = "T054-POISONED-PG-PASSWORD-NAO-VAZAR"
    monkeypatch.setenv("APP_POSTGRES_HOST", "pg.poisoned.invalid")
    monkeypatch.setenv("APP_POSTGRES_PORT", "5432")
    monkeypatch.setenv("APP_POSTGRES_DB", "poisoned_db")
    monkeypatch.setenv("APP_POSTGRES_USER", "poisoned_user")
    monkeypatch.setenv("APP_POSTGRES_PASSWORD", poisoned_pg_password)

    poisoned_parent_env = {
        "GEMINI_API_KEY": SECRET_SENTINEL_GEMINI,
        "OPENROUTER_API_KEY": SECRET_SENTINEL_OPENROUTER,
        "HTTP_PROXY": "http://proxy.invalid:8080",
        "HTTPS_PROXY": "https://proxy.invalid:8443",
        "ALL_PROXY": "socks5://proxy.invalid:1080",
        "NO_PROXY": "example.invalid",
        "LITELLM_LOG": "DEBUG",
        "OPENAI_LOG": "DEBUG",
        "QDRANT_API_KEY": "T054-QDRANT-SECRET-NAO-VAZAR",
        "DATABASE_URL": "postgresql://user:secret@remote.invalid:5432/db",
        "APP_POSTGRES_HOST": "pg.extra.poisoned.invalid",
        "APP_POSTGRES_PASSWORD": poisoned_pg_password,
    }

    with evidence_export_scope(
        case_name="cli03_parent_env_isolation",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(poisoned_pg_password)
        scope.add_extra_secret("T054-QDRANT-SECRET-NAO-VAZAR")
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=True),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
            extra_parent_env=poisoned_parent_env,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.returncode == 0, f"Reconciliação isolada falhou (rc={res.returncode})"
        assert res.network_violations == []
        child_starts = [
            p for p in res.process_trace if p["in_isolated_child"] and p["phase"] == "startup"
        ]
        assert child_starts, "Subprocesso filho isolado não observado"
        for record in child_starts:
            assert record["present_sensitive_env_keys"] == [], (
                f"Variáveis sensíveis/proxy vazaram para o filho isolado: "
                f"{record['present_sensitive_env_keys']}"
            )
            assert record["litellm_local_model_cost_map"] == "True"
        _assert_admin_pg_presence_telemetry(
            res.process_trace, expected_present=False, include_parent=True
        )

        all_output = "\n".join(
            [
                res.stdout,
                res.stderr,
                read_all_artifacts_text(ws["output_dir"]),
                read_all_artifacts_text(ws["history_root"]),
            ]
        )
        _assert_no_secret_leakage(
            all_output,
            extra_secrets=(
                poisoned_pg_password,
                "T054-QDRANT-SECRET-NAO-VAZAR",
                "pg.poisoned.invalid",
                "pg.extra.poisoned.invalid",
                "proxy.invalid",
            ),
        )


# ---------------------------------------------------------------------------
# CLI-04 — Parâmetros financeiros via CLI (EVAL-FIN-002/003/008)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "vector",
    [
        "missing_pricing_table",
        "invalid_pricing_json",
        "expired_pricing_table",
        "missing_operation_tariff",
        "non_binding_ceiling",
        "unknown_pricing_unit",
        "missing_run_limits",
        "invalid_run_limits_json",
        "budget_cap_exceeds_5_usd",
        "deepseek_retries_nonzero",
        "external_sandbox_qdrant_url",
        "proxy_in_env_file",
    ],
)
def test_cli_04_invalid_financial_params_block_via_cli_before_any_send(
    tmp_path: Path,
    vector: str,
    request: pytest.FixtureRequest,
) -> None:
    """CLI-04 (A3): tabela/limites ausentes, inválidos, vencidos, tarifa ausente, cap > US$ 5,
    retry DeepSeek != 0 ou backend/proxy externo bloqueiam pela razão causal específica
    via entrada pública CLI, com verificação de transporte e ledger.
    """
    pricing_overrides: dict[str, Any] | None = None
    limits_overrides: dict[str, Any] | None = None
    env_extra: dict[str, str] | None = None
    qdrant_url = "http://127.0.0.1:6333"

    if vector == "expired_pricing_table":
        pricing_overrides = {
            "captured_at_utc": "2026-01-01T00:00:00+00:00",
            "valid_until_utc": "2026-01-02T00:00:00+00:00",
        }
    elif vector == "missing_operation_tariff":
        pricing_overrides = {"operations": {"deepseek_ragas_judge": None}}
    elif vector == "non_binding_ceiling":
        pricing_overrides = {"operations": {"deepseek_ragas_judge": {"binding_ceiling": False}}}
    elif vector == "unknown_pricing_unit":
        pricing_overrides = {"operations": {"deepseek_ragas_judge": {"unit": "characters"}}}
    elif vector == "budget_cap_exceeds_5_usd":
        limits_overrides = {"budget_cap_usd": "5.01"}
    elif vector == "deepseek_retries_nonzero":
        limits_overrides = {
            "deepseek": {
                "max_calls": 48,
                "max_output_tokens": 2048,
                "timeout_seconds": 60,
                "max_retries": 1,
            }
        }
    elif vector == "external_sandbox_qdrant_url":
        qdrant_url = "https://qdrant.remote.invalid:6333"
    elif vector == "proxy_in_env_file":
        env_extra = {"HTTPS_PROXY": "https://proxy.invalid:8443"}

    ws = setup_cli_workspace(
        tmp_path / f"cli04_{vector}",
        pricing_overrides=pricing_overrides,
        limits_overrides=limits_overrides,
        env_extra=env_extra,
        qdrant_url=qdrant_url,
    )
    pricing_path = ws["pricing_path"]
    limits_path = ws["limits_path"]
    if vector == "missing_pricing_table":
        pricing_path = ws["root"] / "does_not_exist_pricing.json"
    elif vector == "invalid_pricing_json":
        pricing_path.write_text("{invalid-json", encoding="utf-8")
    elif vector == "missing_run_limits":
        limits_path = ws["root"] / "does_not_exist_limits.json"
    elif vector == "invalid_run_limits_json":
        limits_path.write_text("{invalid-json", encoding="utf-8")

    needs_sandbox = vector == "missing_operation_tariff"
    pg_admin: PrivatePostgresAdmin | None = (
        request.getfixturevalue("private_postgres_admin") if needs_sandbox else None
    )

    with evidence_export_scope(
        case_name=f"cli04_{vector}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        if pg_admin is not None:
            scope.add_extra_secret(pg_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(
                ws,
                pricing_path=pricing_path,
                limits_path=limits_path,
                reconcile_only=False,
            ),
            history_root=ws["history_root"],
            allow_loopback=needs_sandbox,
            install_synthetic_wire=needs_sandbox,
            postgres_env=pg_admin.to_validated_env() if pg_admin is not None else None,
            docker_env=pg_admin.docker_env if pg_admin is not None else None,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)

        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        expected_reason = _CLI_04_EXPECTED_REASON_CODES[vector]
        assert res.stdout_json.get("reason_code") == expected_reason, (
            f"CLI-04[{vector}] bloqueou por motivo não pertinente: "
            f"esperado={expected_reason!r}, observado={res.stdout_json.get('reason_code')!r}"
        )

        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        if vector != "missing_operation_tariff":
            assert res.wire_trace == []
            assert admitted == [], f"CLI-04[{vector}] admitiu envio indevido no ledger"
        else:
            _assert_boundary_trace_allowlist(res.boundary_trace)
            assert all("openrouter.ai" not in w["url"] for w in res.wire_trace)
            assert all(
                w.get("last_admitted_operation") in _ALLOWED_GEMINI_PREFIX_OPS
                for w in res.wire_trace
            ), "Prefixo de chamadas fora do autorizado em missing_operation_tariff"
            assert len(admitted) == len(res.wire_trace)
            assert all(e.get("operation") in _ALLOWED_GEMINI_PREFIX_OPS for e in admitted), (
                "Ledger admitiu operação fora do prefixo Gemini autorizado em missing_operation_tariff"
            )
            assert all(e.get("operation") != "deepseek_ragas_judge" for e in admitted)
            classify_failures = [
                ev
                for ev in res.boundary_trace
                if ev.get("stage") == "guard.classify_external_request"
                and ev.get("outcome") == "exception"
                and ev.get("sanitized_code") == "missing_tariff_deepseek_ragas_judge"
            ]
            assert classify_failures, (
                "Telemetria não comprovou chegada à fronteira _classify_external_request "
                "com missing_tariff_deepseek_ragas_judge"
            )


def test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport(
    tmp_path: Path,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-04: tabela/limites marcados como fixture operacional (`fixture_only: true`) são
    recusados via CLI quando o transporte `httpx` real está ativo (sem wire sintético),
    bloqueando com `fixture_table_cannot_access_real_network` antes de qualquer I/O externo
    ou admissão no ledger.
    """
    ws = setup_cli_workspace(tmp_path / "cli04_fixture_real_httpx")
    with evidence_export_scope(
        case_name="cli04_fixture_real_httpx",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=True,
            install_synthetic_wire=False,
            postgres_env=private_postgres_admin.to_validated_env(),
            docker_env=private_postgres_admin.docker_env,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)

        assert res.network_violations == [], "Fixture não pode alcançar socket externo"
        assert res.wire_trace == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "fixture_table_cannot_access_real_network"
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert admitted == [], "Fixture bloqueada não pode admitir envio no ledger"


# ---------------------------------------------------------------------------
# CLI-05 — Fluxo positivo completo, 1-a-1, task_type estrito (A2) e hipótese
# ---------------------------------------------------------------------------


def test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace(
    tmp_path: Path,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-05 (A1/A2/A4/A5): subprocesso CLI com sandbox real descartável (PostgreSQL
    privado + Qdrant locais, zero dublê de sandbox/runner/guarda) e transportes externos
    sintéticos exclusivamente de teste executa a única calibração, obtém controles
    aprovados, valida inventários reais antes/durante/depois/pós-fixture + sentinelas,
    prova vínculo 1-para-1 entre envio, reserva durável pré-I/O e liquidação, confere
    totais independentes (3 juízos, 28 embeddings totais, 48 DeepSeek = 79) e EXIGE
    identidade efetiva literal de `wire_task_type` (`RETRIEVAL_DOCUMENT`/`RETRIEVAL_QUERY`)
    para comprovar 22/6.

    NOTA HONESTA (A2): como o produto atual (`training_llm`) não envia `taskType` no
    payload de embeddings, a verificação final de identidade efetiva 22/6 deve registrar
    falha explícita (`Bloqueado`), sem skip/xfail e sem derivar por prefixo/ledger.
    A exportação durável (`evidence_export_scope`) ocorre no `finally` mesmo com essa falha,
    distinguindo `cli_status="Passou"` de `oracle_outcome="Bloqueado"`.
    """
    ws = setup_cli_workspace(tmp_path / "cli05")
    total_chunks, expected_judge_calls = compute_triage_expected_judge_calls(
        RESSALVAS_DATASET_PATH
    )
    assert total_chunks >= 1
    assert expected_judge_calls >= 1

    with evidence_export_scope(
        case_name="cli05_full_positive",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        fixture_cleanup: dict[str, Any] = {}
        with sentinel_resources_context(
            private_postgres_admin,
            cleanup_report_out=fixture_cleanup,
        ) as sentinels:
            docker_before = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)

            res = run_public_cli(
                tmp_path,
                build_cli_args(ws, reconcile_only=False),
                history_root=ws["history_root"],
                allow_loopback=True,
                install_synthetic_wire=True,
                wire_mode="calibration_e2e",
                postgres_env=private_postgres_admin.to_validated_env(),
                docker_env=private_postgres_admin.docker_env,
            )
            scope.set_run_result(res)

            docker_after = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)

        inventory = _assert_real_sandbox_lifecycle_and_sentinels(
            res=res,
            pg_admin=private_postgres_admin,
            sentinels=sentinels,
            docker_before=docker_before,
            docker_after=docker_after,
            pg_dbs_before=pg_dbs_before,
            pg_dbs_after=pg_dbs_after,
            fixture_cleanup=fixture_cleanup,
            inventory_out_path=ws["root"] / "sanitized_resource_inventory.json",
        )
        scope.set_resource_inventory(inventory)

        assert res.network_violations == [], f"Violação de rede externa: {len(res.network_violations)}"
        assert res.returncode == 0, f"CLI-05 falhou (rc={res.returncode})"
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Passou"
        assert res.stdout_json["reason_code"] == "ok"
        assert Decimal(res.stdout_json["retained_usd"]) == Decimal("0")
        assert Decimal(res.stdout_json["actual_usd"]) > Decimal("0")
        assert Decimal(res.stdout_json["charged_usd"]) == Decimal(res.stdout_json["actual_usd"])

        calib_report = json.loads(
            Path(res.stdout_json["calibration_report_path"]).read_text(encoding="utf-8")
        )
        assert calib_report["status"] == "Passou"
        assert calib_report["positive_controls_passed"] is True
        assert calib_report["negative_controls_passed"] is True

        # 1) Verificações independentes do transporte (triagem real, 3 juízos, 28 embeddings
        #    totais, 48 DeepSeek = 79 envios).
        gemini_judge_obs = [w for w in res.wire_trace if "generateContent" in w["url"]]
        gemini_embed_obs = [w for w in res.wire_trace if "embed" in w["url"].lower()]
        deepseek_obs = [w for w in res.wire_trace if "openrouter.ai" in w["url"]]
        assert len(res.wire_trace) == (
            len(gemini_judge_obs) + len(gemini_embed_obs) + len(deepseek_obs)
        )
        assert len(gemini_judge_obs) == expected_judge_calls == HYPOTHESIS_GEMINI_JUDGES, (
            f"Divergência nos juízos Gemini: observado={len(gemini_judge_obs)}, "
            f"triagem={expected_judge_calls}, hipotese={HYPOTHESIS_GEMINI_JUDGES}"
        )
        assert len(gemini_embed_obs) == HYPOTHESIS_EMBED_DOCUMENT + HYPOTHESIS_EMBED_QUERY, (
            f"Divergência no total de embeddings: observado={len(gemini_embed_obs)}, "
            f"esperado={HYPOTHESIS_EMBED_DOCUMENT + HYPOTHESIS_EMBED_QUERY}"
        )
        assert len(deepseek_obs) == HYPOTHESIS_DEEPSEEK_CALLS
        assert len(res.wire_trace) == HYPOTHESIS_TOTAL_CALLS

        # 2) Vínculo estrito 1-para-1 entre envio, reserva durável pré-I/O e liquidação.
        seen_call_ids: set[str] = set()
        for idx, obs in enumerate(res.wire_trace, start=1):
            assert obs["admitted_count_before_response"] == idx, (
                f"Envio #{idx} chegou ao transporte sem reserva durável individual prévia"
            )
            assert obs["admitted_authorization_ids"] == [AUTHORIZATION_ID]
            cid = obs["last_admitted_call_id"]
            assert isinstance(cid, str) and cid
            assert cid not in seen_call_ids
            seen_call_ids.add(cid)

        ledger_events = _read_ledger_events(ws["history_root"])
        openings = [e for e in ledger_events if e.get("event") == "opening"]
        admitted = [e for e in ledger_events if e.get("event") == "admitted"]
        settled = [e for e in ledger_events if e.get("event") == "settled"]
        assert len(openings) == 1
        assert len(admitted) == len(res.wire_trace) == HYPOTHESIS_TOTAL_CALLS
        assert len(settled) == len(res.wire_trace) == HYPOTHESIS_TOTAL_CALLS
        assert {e["call_id"] for e in admitted} == seen_call_ids
        assert {e["call_id"] for e in settled} == seen_call_ids
        admitted_by_id = {e["call_id"]: Decimal(e["reserved_usd"]) for e in admitted}
        for sev in settled:
            cid = sev["call_id"]
            assert Decimal(sev["actual_usd"]) + Decimal(sev["released_usd"]) == admitted_by_id[cid]

        # 3) Invariantes do transporte DeepSeek RAGAS.
        for obs in deepseek_obs:
            assert obs["model"] == DEEPSEEK_PROVIDER_MODEL
            assert obs["provider"] == DEEPSEEK_POLICY
            assert obs["max_tokens"] == 2048
            assert obs["response_format_type"] == "json_schema"
            assert obs["response_format_strict"] is True

        # 4) Preservação bit-a-bit dos manifestos congelados T-048 e sanitização de saídas.
        for manifest_name in ("SHA256SUMS", "preservados.sha256"):
            manifest_path = T048_FROZEN_DIR / manifest_name
            for line in manifest_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                expected_digest, rel_path = line.split("  ", 1)
                actual_digest = sha256((REPO_ROOT / rel_path).read_bytes()).hexdigest()
                assert actual_digest == expected_digest, f"Artefato congelado alterado: {rel_path}"

        _assert_no_secret_leakage(
            "\n".join(
                [
                    res.stdout,
                    res.stderr,
                    read_all_artifacts_text(ws["output_dir"]),
                    read_all_artifacts_text(ws["history_root"]),
                    json.dumps(inventory),
                ]
            ),
            extra_secrets=(private_postgres_admin.password,),
        )

        # 5) Oráculo estrito A2: conferência 22/6 EXCLUSIVAMENTE por `wire_task_type` literal
        #    conhecido (`RETRIEVAL_DOCUMENT` / `RETRIEVAL_QUERY`) com forma/cardinalidade validadas.
        embed_doc_effective, embed_query_effective = classify_effective_embedding_observations(
            gemini_embed_obs
        )
        observed_tuple = (
            len(gemini_judge_obs),
            len(embed_doc_effective),
            len(embed_query_effective),
            len(deepseek_obs),
        )
        expected_hypothesis = (
            HYPOTHESIS_GEMINI_JUDGES,
            HYPOTHESIS_EMBED_DOCUMENT,
            HYPOTHESIS_EMBED_QUERY,
            HYPOTHESIS_DEEPSEEK_CALLS,
        )
        assert observed_tuple == expected_hypothesis, (
            f"Divergência na hipótese numérica operacional (juiz, embed_doc, embed_query, deepseek): "
            f"observado={observed_tuple} != hipotese={expected_hypothesis}; "
            "consolidação do pacote numérico bloqueada — não ajustar números para passar"
        )


def test_cli_05_embedding_identity_oracle_rejects_missing_or_unknown_wire_task_type() -> None:
    """Complemento A2: prova que o oráculo de identidade efetiva de embeddings rejeita
    explicitamente `wire_task_type=None`, ausente, desconhecido, malformado (JSON lista/objeto
    sem levantar `TypeError`), presença/lote omitidos, lote parcial ou inconsistente,
    mesmo quando o prefixo textual e o rótulo do ledger parecem corretos.
    """
    # 1) `wire_task_type=None` com prefixo/ledger preenchidos DEVE falhar explicitamente.
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations(
            [
                {
                    "wire_task_type": None,
                    "wire_task_type_present": False,
                    "wire_task_types": [None],
                    "item_count": 1,
                    "payload_text_kind_diagnostic": "document",
                    "last_admitted_operation": "gemini_embedding_document",
                }
            ]
        )

    # 2) Campo `wire_task_type` ausente DEVE falhar explicitamente.
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations(
            [
                {
                    "payload_text_kind_diagnostic": "query",
                    "last_admitted_operation": "gemini_embedding_query",
                }
            ]
        )

    # 3) Tipo desconhecido (não RETRIEVAL_DOCUMENT nem RETRIEVAL_QUERY) DEVE falhar.
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations(
            [
                {
                    "wire_task_type": "SEMANTIC_SIMILARITY",
                    "wire_task_type_present": True,
                    "wire_task_types": ["SEMANTIC_SIMILARITY"],
                    "item_count": 1,
                    "payload_text_kind_diagnostic": "document",
                    "last_admitted_operation": "gemini_embedding_document",
                }
            ]
        )

    # 4) Payload JSON malformado (lista ou objeto não-hashable em `wire_task_type`) DEVE
    #    levantar AssertionError (`Bloqueado (A2`), NUNCA `TypeError`.
    for malformed_tt in (["RETRIEVAL_DOCUMENT"], {"taskType": "RETRIEVAL_DOCUMENT"}, 123, True):
        with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
            classify_effective_embedding_observations(
                [
                    {
                        "wire_task_type": malformed_tt,
                        "wire_task_type_present": True,
                        "wire_task_types": [malformed_tt],
                        "item_count": 1,
                        "payload_text_kind_diagnostic": "document",
                        "last_admitted_operation": "gemini_embedding_document",
                    }
                ]
            )

    # 5) Presença omitida ou falsa, `wire_task_types` omitido ou lote parcial/cardinalidade
    #    divergente DEVEM falhar explicitamente.
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations(
            [
                {
                    "wire_task_type": "RETRIEVAL_DOCUMENT",
                    "wire_task_types": ["RETRIEVAL_DOCUMENT"],
                    "item_count": 1,
                    "payload_text_kind_diagnostic": "document",
                    "last_admitted_operation": "gemini_embedding_document",
                }
            ]
        )
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations(
            [
                {
                    "wire_task_type": "RETRIEVAL_DOCUMENT",
                    "wire_task_type_present": True,
                    "item_count": 1,
                    "payload_text_kind_diagnostic": "document",
                    "last_admitted_operation": "gemini_embedding_document",
                }
            ]
        )
    for bad_batch in (
        {"item_count": 2, "wire_task_types": ["RETRIEVAL_DOCUMENT"]},
        {"item_count": 2, "wire_task_types": ["RETRIEVAL_DOCUMENT", None]},
        {"item_count": 2, "wire_task_types": ["RETRIEVAL_DOCUMENT", {"nested": 1}]},
        {"item_count": 0, "wire_task_types": []},
        {"item_count": True, "wire_task_types": ["RETRIEVAL_DOCUMENT"]},
    ):
        with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
            classify_effective_embedding_observations(
                [
                    {
                        "wire_task_type": "RETRIEVAL_DOCUMENT",
                        "wire_task_type_present": True,
                        "payload_text_kind_diagnostic": "document",
                        "last_admitted_operation": "gemini_embedding_document",
                        **bad_batch,
                    }
                ]
            )

    # 6) Divergência entre `wire_task_type` e diagnóstico/ledger DEVE falhar.
    with pytest.raises(AssertionError, match="Inconsistência A2"):
        classify_effective_embedding_observations(
            [
                {
                    "wire_task_type": "RETRIEVAL_DOCUMENT",
                    "wire_task_type_present": True,
                    "wire_task_types": ["RETRIEVAL_DOCUMENT"],
                    "item_count": 1,
                    "payload_text_kind_diagnostic": "query",
                    "last_admitted_operation": "gemini_embedding_document",
                }
            ]
        )

    # 7) Identidade efetiva literal estrita e consistente (unitária e em lote homogêneo) é aceita.
    docs, queries = classify_effective_embedding_observations(
        [
            {
                "wire_task_type": "RETRIEVAL_DOCUMENT",
                "wire_task_type_present": True,
                "wire_task_types": ["RETRIEVAL_DOCUMENT", "RETRIEVAL_DOCUMENT"],
                "item_count": 2,
                "payload_text_kind_diagnostic": "document",
                "last_admitted_operation": "gemini_embedding_document",
            },
            {
                "wire_task_type": "RETRIEVAL_QUERY",
                "wire_task_type_present": True,
                "wire_task_types": ["RETRIEVAL_QUERY"],
                "item_count": 1,
                "payload_text_kind_diagnostic": "query",
                "last_admitted_operation": "gemini_embedding_query",
            },
        ]
    )
    assert len(docs) == 1
    assert len(queries) == 1


# ---------------------------------------------------------------------------
# CLI-06 — Teto, exaustão por operação, prazo e retenção (EVAL-FIN-002/004/005/008)
# ---------------------------------------------------------------------------


def test_cli_06_expired_deadline_blocks_via_cli_before_any_send(tmp_path: Path) -> None:
    """CLI-06: prazo vencido (`--deadline-seconds 0`) bloqueia antes de qualquer envio."""
    ws = setup_cli_workspace(tmp_path / "cli06_deadline")
    with evidence_export_scope(
        case_name="cli06_deadline",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, deadline_seconds=0.0, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.wire_trace == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "deadline_exceeded"
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert admitted == []


def test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send(
    tmp_path: Path,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-06: envelope financeiro insuficiente (menor que o pior custo do primeiro envio
    Gemini) impede o primeiro envio Gemini e qualquer fase subsequente.
    """
    ws = setup_cli_workspace(
        tmp_path / "cli06_envelope",
        limits_overrides={"budget_cap_usd": "0.0001"},
    )
    with evidence_export_scope(
        case_name="cli06_envelope",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=True,
            install_synthetic_wire=True,
            wire_mode="calibration_e2e",
            postgres_env=private_postgres_admin.to_validated_env(),
            docker_env=private_postgres_admin.docker_env,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.wire_trace == [], "Nenhum envio Gemini ou DeepSeek pode sair com envelope insuficiente"
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "budget_cap_exceeded"
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert admitted == []


@pytest.mark.parametrize(
    "limited_op,limits_key",
    [
        ("gemini_ingestion_judge", "gemini_ingestion_judge"),
        ("gemini_embedding_document", "gemini_embedding_document"),
        ("gemini_embedding_query", "gemini_embedding_query"),
        ("deepseek_ragas_judge", "deepseek"),
    ],
)
def test_cli_06_operation_call_limit_blocks_next_send(
    tmp_path: Path,
    limited_op: str,
    limits_key: str,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-06: atingir o máximo de chamadas de cada operação (incluindo Gemini juiz,
    embedding documento, embedding consulta e DeepSeek) impede o próximo envio e fases futuras.
    """
    base_sections: dict[str, dict[str, Any]] = {
        "deepseek": {
            "max_calls": 48,
            "max_output_tokens": 2048,
            "timeout_seconds": 60,
            "max_retries": 0,
        },
        "gemini_ingestion_judge": {
            "max_calls": 33,
            "max_resumable_attempts_per_doc": 3,
            "max_input_tokens": 32768,
            "max_output_tokens": 8192,
            "timeout_seconds": 60,
        },
        "gemini_embedding_document": {
            "max_calls": 33,
            "max_input_tokens": 8192,
            "timeout_seconds": 60,
        },
        "gemini_embedding_query": {
            "max_calls": 6,
            "max_input_tokens": 8192,
            "timeout_seconds": 60,
        },
    }
    base_sections[limits_key]["max_calls"] = 0

    ws = setup_cli_workspace(
        tmp_path / f"cli06_limit_{limited_op}",
        limits_overrides={limits_key: base_sections[limits_key]},
    )
    with evidence_export_scope(
        case_name=f"cli06_limit_{limited_op}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=True,
            install_synthetic_wire=True,
            wire_mode="calibration_e2e",
            postgres_env=private_postgres_admin.to_validated_env(),
            docker_env=private_postgres_admin.docker_env,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == f"operation_call_limit_exceeded_{limited_op}"
        assert all(w["last_admitted_operation"] != limited_op for w in res.wire_trace)
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert all(e.get("operation") != limited_op for e in admitted)
        assert len(admitted) == len(res.wire_trace)


@pytest.mark.parametrize(
    "failure_mode,expected_reason",
    [
        ("gemini_timeout", "provider_timeout"),
        ("gemini_http_429", "provider_http_429"),
        ("gemini_http_503", "provider_http_503"),
        ("deepseek_timeout", "provider_timeout"),
        ("deepseek_http_429", "provider_http_429"),
        ("deepseek_http_503", "provider_http_503"),
    ],
)
def test_cli_06_retention_under_uncertainty_without_retry_or_fallback(
    tmp_path: Path,
    failure_mode: str,
    expected_reason: str,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """CLI-06 (A3): timeout, HTTP 429 ou HTTP 503 em Gemini ou DeepSeek bloqueiam sem nova
    chamada/fallback de QUALQUER operação, vinculam a reserva INTEGRAL ao `call_id` da última
    chamada admitida (sem liquidação dessa chamada) e a conciliação posterior via CLI preserva
    exatamente essa reserva integral.
    """
    ws = setup_cli_workspace(tmp_path / f"cli06_{failure_mode}")
    with evidence_export_scope(
        case_name=f"cli06_{failure_mode}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=True,
            install_synthetic_wire=True,
            wire_mode=failure_mode,
            postgres_env=private_postgres_admin.to_validated_env(),
            docker_env=private_postgres_admin.docker_env,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)

        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == expected_reason
        assert res.wire_trace, f"Nenhuma chamada observada antes de {failure_mode}"

        ledger_events = _read_ledger_events(ws["history_root"])
        admitted = [e for e in ledger_events if e.get("event") == "admitted"]
        settled = [e for e in ledger_events if e.get("event") == "settled"]
        assert len(admitted) == len(res.wire_trace), (
            f"Divergência entre envios ({len(res.wire_trace)}) e admissões ({len(admitted)})"
        )

        last_wire = res.wire_trace[-1]
        last_admitted = admitted[-1]
        last_call_id = last_wire["last_admitted_call_id"]
        assert last_call_id == last_admitted["call_id"], (
            "Última chamada no transporte não coincide com a última admissão do ledger"
        )
        settled_ids = {e["call_id"] for e in settled}
        assert last_call_id not in settled_ids, (
            "Chamada incerta não pode ser liquidada após falha"
        )
        assert settled_ids == {e["call_id"] for e in admitted[:-1]}, (
            "Todas e somente as chamadas anteriores à falha devem estar liquidadas"
        )

        expected_full_reservation = Decimal(last_admitted["reserved_usd"])
        retained = Decimal(res.stdout_json["retained_usd"])
        assert expected_full_reservation > Decimal("0")
        assert retained == expected_full_reservation, (
            f"Retenção sob incerteza deve ser integral (sem retenção parcial): "
            f"esperado={expected_full_reservation}, observado={retained}"
        )

        if failure_mode.startswith("gemini_"):
            assert len(res.wire_trace) == 1, (
                f"Sem retry/fallback após {failure_mode}: esperado 1 envio, observado {len(res.wire_trace)}"
            )
            assert len(settled) == 0
        else:
            deepseek_calls = [w for w in res.wire_trace if "openrouter.ai" in w["url"]]
            assert len(deepseek_calls) == 1, (
                f"DeepSeek zero retries após {failure_mode}: esperado 1 envio, observado {len(deepseek_calls)}"
            )
            assert last_admitted["operation"] == "deepseek_ragas_judge", (
                "Última admissão após falha DeepSeek não é deepseek_ragas_judge "
                "(possível envio posterior indevido de outra operação)"
            )
            assert last_wire["host"] == "openrouter.ai", (
                "Nenhum envio de qualquer operação pode ocorrer após a falha DeepSeek"
            )

    rec_out = ws["root"] / "reconcile_after_uncertainty"
    with evidence_export_scope(
        case_name=f"cli06_{failure_mode}_reconcile",
        history_root=ws["history_root"],
        output_dir=rec_out,
    ) as rec_scope:
        rec = run_public_cli(
            tmp_path,
            build_cli_args(ws, output_dir=rec_out, reconcile_only=True),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        rec_scope.set_run_result(rec)
        _assert_process_isolation_invariants(rec)
        assert rec.returncode == 0
        assert rec.stdout_json is not None
        assert Decimal(rec.stdout_json["retained_usd"]) == expected_full_reservation


# ---------------------------------------------------------------------------
# CLI-07 — Corrida única e concorrência (EVAL-FIN-007)
# ---------------------------------------------------------------------------


def test_cli_07_second_run_blocked_and_reconcile_does_not_enable_another_calibration(
    tmp_path: Path,
) -> None:
    """CLI-07: segunda execução sob a mesma raiz histórica bloqueia sem resetar o ledger;
    reconciliação posterior não habilita outra calibração.
    """
    ws = setup_cli_workspace(tmp_path / "cli07_single")
    prior_ledger = seed_prior_history_ledger(
        ws["history_root"],
        settled_usd=Decimal("1.50"),
        retained_usd=Decimal("0.25"),
    )
    ledger_hash_before = sha256(prior_ledger.read_bytes()).hexdigest()

    rec1_out = ws["root"] / "rec_1"
    with evidence_export_scope(
        case_name="cli07_rec1",
        history_root=ws["history_root"],
        output_dir=rec1_out,
    ) as scope1:
        rec1 = run_public_cli(
            tmp_path,
            build_cli_args(ws, output_dir=rec1_out, reconcile_only=True),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope1.set_run_result(rec1)
        _assert_process_isolation_invariants(rec1)
        assert rec1.returncode == 0
        assert rec1.stdout_json is not None
        assert Decimal(rec1.stdout_json["charged_usd"]) == Decimal("1.75")

    second_out = ws["root"] / "second_run"
    with evidence_export_scope(
        case_name="cli07_second_run",
        history_root=ws["history_root"],
        output_dir=second_out,
    ) as scope2:
        second = run_public_cli(
            tmp_path,
            build_cli_args(ws, output_dir=second_out, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope2.set_run_result(second)
        _assert_process_isolation_invariants(second)
        assert second.network_violations == []
        assert second.wire_trace == []
        assert second.returncode != 0
        combined = f"{second.stdout}\n{second.stderr}"
        if second.stdout_json is not None:
            assert second.stdout_json["status"] == "Bloqueado"
            assert second.stdout_json["reason_code"] == "second_run_forbidden_for_authorization"
        else:
            assert "second_run_forbidden_for_authorization" in combined
        assert sha256(prior_ledger.read_bytes()).hexdigest() == ledger_hash_before

    rec2_out = ws["root"] / "rec_2"
    with evidence_export_scope(
        case_name="cli07_rec2",
        history_root=ws["history_root"],
        output_dir=rec2_out,
    ) as scope3:
        rec2 = run_public_cli(
            tmp_path,
            build_cli_args(ws, output_dir=rec2_out, reconcile_only=True),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope3.set_run_result(rec2)
        _assert_process_isolation_invariants(rec2)
        assert rec2.returncode == 0
        assert rec2.stdout_json is not None
        assert Decimal(rec2.stdout_json["charged_usd"]) == Decimal("1.75")


def test_cli_07_concurrent_cli_execution_blocked_by_exclusive_lock(tmp_path: Path) -> None:
    """CLI-07: execução concorrente sob a mesma raiz histórica é bloqueada imediatamente
    pelo lock exclusivo (`fcntl.flock`), tanto em `calibrate` quanto em `--reconcile-only`.
    """
    ws = setup_cli_workspace(tmp_path / "cli07_concurrent")
    lock_file = ws["history_root"] / ".t048.lock"
    ready_file = tmp_path / "lock_ready"
    release_file = tmp_path / "lock_release"

    holder_code = (
        "import fcntl, os, pathlib, time\n"
        f"fd = os.open({str(lock_file)!r}, os.O_CREAT | os.O_RDWR, 0o600)\n"
        "fcntl.flock(fd, fcntl.LOCK_EX)\n"
        f"pathlib.Path({str(ready_file)!r}).write_text('ready', encoding='utf-8')\n"
        f"while not pathlib.Path({str(release_file)!r}).exists():\n"
        "    time.sleep(0.05)\n"
        "fcntl.flock(fd, fcntl.LOCK_UN)\n"
        "os.close(fd)\n"
    )
    holder = subprocess.Popen([sys.executable, "-c", holder_code])
    try:
        deadline = time.monotonic() + 10.0
        while not ready_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert ready_file.exists(), "Processo detentor do lock não sinalizou prontidão"

        for idx, reconcile_flag in enumerate((False, True), start=1):
            out_dir = ws["root"] / f"concurrent_out_{idx}"
            with evidence_export_scope(
                case_name=f"cli07_concurrent_{idx}",
                history_root=ws["history_root"],
                output_dir=out_dir,
            ) as scope:
                res = run_public_cli(
                    tmp_path,
                    build_cli_args(
                        ws,
                        output_dir=out_dir,
                        reconcile_only=reconcile_flag,
                    ),
                    history_root=ws["history_root"],
                    allow_loopback=False,
                    install_synthetic_wire=False,
                )
                scope.set_run_result(res)
                _assert_process_isolation_invariants(res)
                assert res.network_violations == []
                assert res.wire_trace == []
                assert res.returncode != 0
                combined = f"{res.stdout}\n{res.stderr}"
                if res.stdout_json is not None:
                    assert res.stdout_json["status"] == "Bloqueado"
                    assert res.stdout_json["reason_code"] == "history_lock_contended"
                else:
                    assert "history_lock_contended" in combined
    finally:
        release_file.write_text("release", encoding="utf-8")
        holder.wait(timeout=10)


# ---------------------------------------------------------------------------
# CLI-08 — Restrições, cleanup real/focal e sanitização (EVAL-FIN-008/009)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("forbidden_mode", ["baseline", "diff", "evaluate", "execute", "e10", "promote"])
def test_cli_08_forbidden_modes_rejected_via_cli(
    tmp_path: Path, forbidden_mode: str
) -> None:
    """CLI-08: modos `baseline`, `diff`, `evaluate`, `execute`, `e10` e `promote` são
    recusados pela entrada pública CLI antes de qualquer envio ou criação de artefato.
    """
    ws = setup_cli_workspace(tmp_path / f"cli08_mode_{forbidden_mode}")
    with evidence_export_scope(
        case_name=f"cli08_mode_{forbidden_mode}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, mode=forbidden_mode, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.wire_trace == []
        assert res.returncode == 2
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "unsupported_mode_only_calibrate_allowed"


@pytest.mark.parametrize(
    "restriction_case",
    ["sol_model", "divergent_endpoint_slug", "divergent_pricing_route"],
)
def test_cli_08_sol_model_and_route_swap_rejected_via_cli(
    tmp_path: Path,
    restriction_case: str,
    request: pytest.FixtureRequest,
) -> None:
    """CLI-08 (A3): modelo legado Sol e troca de rota/endpoint são recusados via CLI pela
    razão/estágio causal pertinente, com zero envio na rota proibida, sem promoção e sem
    métricas fabricadas.
    - `divergent_endpoint_slug` falha na fronteira real pré-bootstrap
      `EvalJudgeConfig.from_mapping` (`EvalConfigError` / `eval_judge_endpoint_slug_invalid`),
      sem Postgres, sem bootstrap, sem admissão no ledger e com `wire_trace == []`.
    - `divergent_pricing_route` falha em `guard.classify_external_request` com
      `divergent_route_deepseek_ragas_judge`, permitindo apenas prefixo Gemini e excluindo
      ambos os hosts (`openrouter.ai` e `rogue.openrouter.invalid`) e admissão DeepSeek.
    """
    judge_model = SOL_MODEL if restriction_case == "sol_model" else "openrouter/deepseek/deepseek-v4.1-flash-1017"
    endpoint_slug = (
        "other-provider/fp8/eu"
        if restriction_case == "divergent_endpoint_slug"
        else "sail-research/fp4/us"
    )
    rogue_host = "rogue.openrouter.invalid"
    pricing_overrides = (
        {"operations": {"deepseek_ragas_judge": {"host": rogue_host}}}
        if restriction_case == "divergent_pricing_route"
        else None
    )
    ws = setup_cli_workspace(
        tmp_path / f"cli08_{restriction_case}",
        judge_model=judge_model,
        endpoint_slug=endpoint_slug,
        pricing_overrides=pricing_overrides,
    )
    # Somente `divergent_pricing_route` requer bootstrap do sandbox local; `divergent_endpoint_slug`
    # é rejeitado pré-bootstrap em `EvalJudgeConfig.from_env` -> `from_mapping`.
    needs_sandbox = restriction_case == "divergent_pricing_route"
    pg_admin: PrivatePostgresAdmin | None = (
        request.getfixturevalue("private_postgres_admin") if needs_sandbox else None
    )

    with evidence_export_scope(
        case_name=f"cli08_{restriction_case}",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        if pg_admin is not None:
            scope.add_extra_secret(pg_admin.password)
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=needs_sandbox,
            install_synthetic_wire=needs_sandbox,
            wire_mode="calibration_e2e",
            postgres_env=pg_admin.to_validated_env() if pg_admin is not None else None,
            docker_env=pg_admin.docker_env if pg_admin is not None else None,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json.get("reason_code")
        assert "metrics" not in res.stdout_json or res.stdout_json["metrics"] is None

        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]

        if restriction_case == "sol_model":
            assert res.stdout_json["reason_code"] == "non_candidate_judge_forbidden"
            assert res.wire_trace == []
            assert admitted == []
        elif restriction_case == "divergent_endpoint_slug":
            _assert_boundary_trace_allowlist(res.boundary_trace)
            assert res.wire_trace == [], (
                "Endpoint divergente deve bloquear pré-bootstrap com zero envios no transporte"
            )
            assert admitted == [], "Endpoint divergente não pode admitir envio no ledger"
            assert not any(
                str(ev.get("stage", "")).startswith("sandbox.") for ev in res.boundary_trace
            ), "Nenhum bootstrap de sandbox deve ocorrer antes de `EvalJudgeConfig.from_mapping`"
            endpoint_rejections = [
                ev
                for ev in res.boundary_trace
                if ev.get("stage") == "judge_config.from_mapping"
                and ev.get("outcome") == "exception"
                and ev.get("exception_class") == "EvalConfigError"
                and ev.get("sanitized_code") == "eval_judge_endpoint_slug_invalid"
            ]
            assert endpoint_rejections, (
                "Recusa real pré-bootstrap de endpoint_slug divergente não comprovada "
                "em `EvalJudgeConfig.from_mapping`"
            )
        else:
            _assert_boundary_trace_allowlist(res.boundary_trace)
            assert res.stdout_json["reason_code"] == "divergent_route_deepseek_ragas_judge", (
                f"CLI-08[divergent_pricing_route] bloqueou por motivo alheio: "
                f"{res.stdout_json.get('reason_code')!r}"
            )
            for w in res.wire_trace:
                assert "openrouter.ai" not in w["url"]
                assert rogue_host not in w["url"]
                assert w.get("host") not in {"openrouter.ai", rogue_host}
                assert w.get("last_admitted_operation") in _ALLOWED_GEMINI_PREFIX_OPS
            assert len(admitted) == len(res.wire_trace)
            assert all(e.get("operation") in _ALLOWED_GEMINI_PREFIX_OPS for e in admitted)
            assert all(e.get("operation") != "deepseek_ragas_judge" for e in admitted)
            route_rejections = [
                ev
                for ev in res.boundary_trace
                if ev.get("stage") == "guard.classify_external_request"
                and ev.get("outcome") == "exception"
                and ev.get("sanitized_code") == "divergent_route_deepseek_ragas_judge"
            ]
            assert route_rejections, (
                "Chegada à classificação da rota divergente não comprovada em boundary_trace"
            )


def test_cli_08_existing_output_dir_refused_without_overwriting_history(
    tmp_path: Path,
) -> None:
    """CLI-08 (A3): diretório de saída já existente é recusado pelo motivo causal
    `output_dir_already_exists` sem sobrescrever artefatos de saída nem o histórico.
    """
    ws = setup_cli_workspace(tmp_path / "cli08_existing_out")
    seed_prior_history_ledger(
        ws["history_root"],
        settled_usd=Decimal("0.50"),
        retained_usd=Decimal("0.10"),
    )
    ws["output_dir"].mkdir(parents=True, exist_ok=False)
    sentinel_file = ws["output_dir"] / "historical-record.json"
    sentinel_content = '{"preserved": true}\n'
    sentinel_file.write_text(sentinel_content, encoding="utf-8")

    output_hashes_before = _snapshot_tree_hashes(ws["output_dir"])
    history_hashes_before = _snapshot_tree_hashes(ws["history_root"])

    with evidence_export_scope(
        case_name="cli08_existing_out",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        assert res.network_violations == []
        assert res.wire_trace == []
        assert res.returncode != 0
        if res.stdout_json is not None:
            assert res.stdout_json["status"] == "Bloqueado"
            assert res.stdout_json["reason_code"] == "output_dir_already_exists"
        else:
            assert "output_dir_already_exists" in f"{res.stdout}\n{res.stderr}", (
                "Recusa de diretório existente não reportou o motivo causal `output_dir_already_exists`"
            )
        assert _snapshot_tree_hashes(ws["output_dir"]) == output_hashes_before
        assert _snapshot_tree_hashes(ws["history_root"]) == history_hashes_before


def test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts(
    tmp_path: Path,
) -> None:
    """CLI-08 (PROVA FOCAL DE SANITIZAÇÃO E `finally` COM DUBLÊS DE FRONTEIRA — A4):
    exercita o caminho de `finally` e a sanitização de artefatos sob exceção contendo
    sentinelas sensíveis usando `install_sandbox_boundary_spy=True`.

    AVISO EXPLÍCITO (A4): este caso prova exclusivamente sanitização e o fluxo de
    `finally` com dublês locais; NÃO comprova infraestrutura real nem substitui
    `test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts`
    ou os inventários reais de CLI-01/CLI-05.
    """
    ws = setup_cli_workspace(tmp_path / "cli08_cleanup")
    own_container = "eval-disposable-qdrant-t054-own"
    foreign_container_label = "foreign-shared-qdrant-do-not-touch"
    foreign_db_label = "training_system_shared_do_not_touch"

    with evidence_export_scope(
        case_name="cli08_focal_sanitization_doubles",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=True,
            wire_mode="leak_error_on_first_call",
            install_sandbox_boundary_spy=True,
            own_container_name=own_container,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)

        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json.get("reason_code")
        assert "metrics" not in res.stdout_json or res.stdout_json["metrics"] is None

        started_qdrants = [e["container"] for e in res.sandbox_events if e["event"] == "start_qdrant"]
        stopped_qdrants = [e["container"] for e in res.sandbox_events if e["event"] == "stop_qdrant"]
        dropped_sqls = [
            e["statement"]
            for e in res.sandbox_events
            if e["event"] == "sql" and "DROP DATABASE" in e["statement"]
        ]
        assert started_qdrants == [own_container]
        assert stopped_qdrants == [own_container]
        assert foreign_container_label not in stopped_qdrants
        assert len(dropped_sqls) == 1 and "eval_ressalvas_" in dropped_sqls[0]
        assert all(foreign_db_label not in sql for sql in dropped_sqls)

        all_text = "\n".join(
            [
                res.stdout,
                res.stderr,
                read_all_artifacts_text(ws["output_dir"]),
                read_all_artifacts_text(ws["history_root"]),
            ]
        )
        _assert_no_secret_leakage(all_text)

        manifest_files = list(ws["output_dir"].glob("*manifest*.json"))
        assert manifest_files, "Manifesto sanitizado ausente no diretório novo de saída"
        manifest = json.loads(manifest_files[0].read_text(encoding="utf-8"))
        assert manifest["status"] == "Bloqueado"
        assert manifest.get("reason_code")
        assert Decimal(str(manifest["budget_cap_usd"])) == CAP_USD
        assert manifest["pricing_table"]["sha256"] == ws["pricing_sha"]
        assert manifest["pricing_table"].get("source")
        assert manifest["pricing_table"].get("captured_at_utc")
        assert not (ws["output_dir"] / "calibration-report.json").exists()


def test_cli_08_real_sandbox_failure_cleanup_preserves_sentinels_and_sanitizes_artifacts(
    tmp_path: Path,
    private_postgres_admin: PrivatePostgresAdmin,
) -> None:
    """Complemento A4 — CLEANUP REAL EM FALHA CONTROLADA PÓS-BOOTSTRAP:
    provisiona sandbox REAL (PostgreSQL privado + Qdrant real + migração real, sem dublês
    de infraestrutura), injeta falha controlada contendo sentinelas sensíveis exclusivamente
    no transporte externo sintético APÓS a criação efetiva do sandbox (nunca no GET local de
    Qdrant), e prova que:
    1. O container Qdrant descartável e o banco `eval_ressalvas_*` reais são criados (visíveis
       em `during` simultaneamente às sentinelas) e efetivamente removidos no teardown.
    2. Os recursos-sentinela reais sobrevivem ao teardown do runner e são removidos apenas no
       `finally` da fixture, enquanto containers compartilhados pré-existentes ficam intactos.
    3. A falha registra sinal fixo `synthetic_wire.injected_failure` e motivo real
       `provider_transport_error`, correlacionando o único envio externo ao `call_id` admitido
       no ledger com zero liquidações, reserva integral retida e zero envios posteriores.
    4. Saídas, manifesto, inventários e exportação durável permanecem sanitizados.
    """
    ws = setup_cli_workspace(tmp_path / "cli08_real_failure_cleanup")

    with evidence_export_scope(
        case_name="cli08_real_sandbox_failure_cleanup",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        fixture_cleanup: dict[str, Any] = {}
        with sentinel_resources_context(
            private_postgres_admin,
            cleanup_report_out=fixture_cleanup,
        ) as sentinels:
            docker_before = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)

            res = run_public_cli(
                tmp_path,
                build_cli_args(ws, reconcile_only=False),
                history_root=ws["history_root"],
                allow_loopback=True,
                install_synthetic_wire=True,
                wire_mode="leak_error_on_first_external_call",
                install_sandbox_boundary_spy=False,
                postgres_env=private_postgres_admin.to_validated_env(),
                docker_env=private_postgres_admin.docker_env,
            )
            scope.set_run_result(res)

            docker_after = capture_docker_container_inventory(
                docker_env=private_postgres_admin.docker_env
            )
            pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)

        inventory = _assert_real_sandbox_lifecycle_and_sentinels(
            res=res,
            pg_admin=private_postgres_admin,
            sentinels=sentinels,
            docker_before=docker_before,
            docker_after=docker_after,
            pg_dbs_before=pg_dbs_before,
            pg_dbs_after=pg_dbs_after,
            fixture_cleanup=fixture_cleanup,
            inventory_out_path=ws["root"] / "sanitized_resource_inventory.json",
        )
        scope.set_resource_inventory(inventory)

        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "provider_transport_error", (
            f"Motivo inesperado após falha controlada no transporte: {res.stdout_json.get('reason_code')!r}"
        )
        assert "metrics" not in res.stdout_json or res.stdout_json["metrics"] is None

        # Sinal fixo de injeção observado na fronteira externa.
        injected_events = [
            ev
            for ev in res.boundary_trace
            if ev.get("stage") == "synthetic_wire.injected_failure"
            and ev.get("outcome") == "injected"
            and ev.get("sanitized_code") == "controlled_external_transport_failure"
        ]
        assert len(injected_events) == 1, "Sinal fixo de injeção de falha externa não observado"

        # Correlação 1-a-1 do único wire externo com admissão no ledger, sem liquidação ou novo envio.
        assert len(res.wire_trace) == 1, (
            f"Esperada exatamente 1 chamada externa sintética antes da falha controlada; "
            f"observado={len(res.wire_trace)}"
        )
        assert res.wire_trace[0]["host"] not in {"127.0.0.1", "localhost", "::1"}
        ledger_events = _read_ledger_events(ws["history_root"])
        admitted = [e for e in ledger_events if e.get("event") == "admitted"]
        settled = [e for e in ledger_events if e.get("event") == "settled"]
        assert len(admitted) == 1
        assert settled == [], "Chamada com falha de transporte não pode ser liquidada"
        assert res.wire_trace[0]["last_admitted_call_id"] == admitted[0]["call_id"]
        assert Decimal(res.stdout_json["retained_usd"]) == Decimal(admitted[0]["reserved_usd"])

        all_text = "\n".join(
            [
                res.stdout,
                res.stderr,
                read_all_artifacts_text(ws["output_dir"]),
                read_all_artifacts_text(ws["history_root"]),
                json.dumps(inventory),
            ]
        )
        _assert_no_secret_leakage(all_text, extra_secrets=(private_postgres_admin.password,))

        manifest_files = list(ws["output_dir"].glob("*manifest*.json"))
        assert manifest_files, "Manifesto sanitizado ausente no diretório novo de saída"
        manifest = json.loads(manifest_files[0].read_text(encoding="utf-8"))
        assert manifest["status"] == "Bloqueado"
        assert manifest["reason_code"] == "provider_transport_error"
        assert not (ws["output_dir"] / "calibration-report.json").exists()


def test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets(
    tmp_path: Path,
) -> None:
    """Complemento A5: prova de ponta a ponta (unitária + caminho real da CLI) que:
    1. `sanitize_boundary_event` descarta campos fora da allowlist E redacta valores
       sensíveis mesmo quando injetados DENTRO de campos permitidos.
    2. `sanitize_url_no_secrets` remove userinfo, query e segredos de URLs.
    3. `export_sanitized_evidence_bundle` aplica schema por artefato sem copiar ledger,
       manifesto ou `calibration-report.json` brutos.
    4. `evidence_export_scope` sobre execução REAL da CLI exporta após teardown/oráculos
       tanto no caminho de sucesso quanto de falha, distinguindo `cli_status` de `oracle_outcome`.
    5. Falha de escrita no observador (`inject_observer_write_failure=True`) não altera o
       resultado/exceção real da CLI e registra erro separado em `observer_errors`.
    6. `_assert_no_secret_leakage` nunca ecoa o segredo na mensagem da `AssertionError`.
    """
    pg_secret = "T054-R3-UNIT-PG-SECRET-VALUE"

    # 1) Campos fora da allowlist + valores sensíveis DENTRO de campos permitidos.
    dirty_event = {
        "stage": "sandbox.create_lineage_engine",
        "outcome": "exception",
        "exception_class": "ValueError",
        "sanitized_code": f"err_{SECRET_SENTINEL_GEMINI}",
        "container_name": f"c_{pg_secret}",
        "pid": 12345,
        "in_isolated_child": True,
        "dsn": f"postgresql://user:{SECRET_SENTINEL_OPENROUTER}@127.0.0.1:5432/db",
        "password": SECRET_SENTINEL_GEMINI,
        "prompt": PROMPT_SENTINEL,
        "body": CONTENT_SENTINEL,
        "traceback": TRACEBACK_SENTINEL,
    }
    clean = sanitize_boundary_event(dirty_event, extra_secrets=(pg_secret,))
    assert set(clean.keys()) <= ALLOWED_BOUNDARY_EVENT_KEYS
    assert clean["sanitized_code"] == "[REDACTED_SENSITIVE]"
    assert clean["container_name"] == "[REDACTED_SENSITIVE]"
    _assert_no_secret_leakage(json.dumps(clean), extra_secrets=(pg_secret,))

    # 2) URL sem userinfo/query/segredos.
    dirty_url = f"https://admin:{pg_secret}@openrouter.ai/api/v1/chat/completions?key={SECRET_SENTINEL_OPENROUTER}#frag"
    clean_url = sanitize_url_no_secrets(dirty_url, extra_secrets=(pg_secret,))
    assert clean_url == "https://openrouter.ai/api/v1/chat/completions"
    _assert_no_secret_leakage(clean_url, extra_secrets=(pg_secret,))

    # 3) Exportação por schema (sem copiar manifesto, ledger ou calibration-report brutos).
    out_dir = tmp_path / "run_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "t053-manifest.json").write_text(
        json.dumps(
            {
                "schema": "t053-sanitized-manifest-v1",
                "status": "Bloqueado",
                "reason_code": "missing_pricing_table",
                "pricing_table": {"source": f"src_{SECRET_SENTINEL_GEMINI}", "currency": "USD"},
                "raw_secret_extra_field": SECRET_SENTINEL_OPENROUTER,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    (out_dir / "calibration-report.json").write_text(
        json.dumps(
            {
                "status": "Passou",
                "positive_controls_passed": True,
                "negative_controls_passed": True,
                "cases": [{"prompt": PROMPT_SENTINEL, "body": CONTENT_SENTINEL}],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    hist_dir = tmp_path / "hist"
    hist_dir.mkdir(parents=True, exist_ok=True)
    (hist_dir / "ledger.jsonl").write_text(
        json.dumps(
            {
                "event": "opening",
                "authorization_id": AUTHORIZATION_ID,
                "reason_code": f"bad_{SECRET_SENTINEL_OPENROUTER}",
                "raw_payload": PROMPT_SENTINEL,
            }
        )
        + "\n",
        encoding="utf-8",
    )
    synthetic_result = CliRunResult(
        returncode=1,
        stdout='{"status": "Bloqueado", "reason_code": "missing_pricing_table"}',
        stderr="",
        stdout_json={"status": "Bloqueado", "reason_code": "missing_pricing_table"},
        wire_trace=[
            {
                "transport": "async",
                "method": "POST",
                "url": dirty_url,
                "host": "openrouter.ai",
                "path": f"/api/v1/chat?key={SECRET_SENTINEL_OPENROUTER}",
                "raw_body": CONTENT_SENTINEL,
            }
        ],
        process_trace=[
            {
                "phase": "startup",
                "pid": 12345,
                "ppid": 12340,
                "in_isolated_child": True,
                "present_sensitive_env_keys": [],
                "admin_postgres_env_presence": {k: False for k in ADMIN_POSTGRES_ENV_KEYS},
                "litellm_local_model_cost_map": "True",
                "runner_imported": False,
                "cwd_has_dotenv": False,
            }
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[dirty_event],
    )
    durable_root = tmp_path / "durable_evidence"
    exported_dir = export_sanitized_evidence_bundle(
        durable_root,
        case_name="a5_allowlist_self_check",
        run_result=synthetic_result,
        history_root=hist_dir,
        output_dir=out_dir,
        resource_inventory={
            "pg_dbs_before": ["postgres"],
            "pg_dbs_after": ["postgres"],
            "leaked_field": pg_secret,
        },
        oracle_outcome="Bloqueado",
        oracle_failure_class="AssertionError",
        extra_secrets=(pg_secret,),
    )
    for expected_file in (
        "process_trace.jsonl",
        "wire_trace.jsonl",
        "boundary_trace.jsonl",
        "network_violations.jsonl",
        "observer_errors.jsonl",
        "summary.json",
        "resource_inventory.json",
        "t053-manifest.json",
        "calibration_report_sanitized.json",
        "ledger.jsonl",
    ):
        assert (exported_dir / expected_file).is_file(), f"Artefato ausente no bundle: {expected_file}"

    exported_text = read_all_artifacts_text(exported_dir)
    _assert_no_secret_leakage(exported_text, extra_secrets=(pg_secret,))
    exported_summary = json.loads((exported_dir / "summary.json").read_text(encoding="utf-8"))
    assert exported_summary["cli_status"] == "Bloqueado"
    assert exported_summary["oracle_outcome"] == "Bloqueado"
    assert exported_summary["has_calibration_report"] is True
    assert exported_summary["has_resource_inventory"] is True

    # 4) Caminho real da CLI com `evidence_export_scope` (distinguindo cli_status vs oracle_outcome
    #    no caminho de falha do oráculo, preservando inventário antes do fim do scope).
    ws_real = setup_cli_workspace(tmp_path / "a5_real_cli")
    real_export_root = tmp_path / "durable_real_cli"
    with pytest.raises(AssertionError, match="Bloqueado"):
        with evidence_export_scope(
            case_name="a5_real_cli_fail_oracle",
            history_root=ws_real["history_root"],
            output_dir=ws_real["output_dir"],
            durable_evidence_dir=real_export_root,
        ) as scope:
            real_res = run_public_cli(
                tmp_path,
                build_cli_args(ws_real, reconcile_only=True),
                history_root=ws_real["history_root"],
                allow_loopback=False,
                install_synthetic_wire=False,
            )
            scope.set_run_result(real_res)
            scope.set_resource_inventory({"pg_dbs_before": ["postgres"], "pg_dbs_after": ["postgres"]})
            assert real_res.returncode == 0
            raise AssertionError("Bloqueado: falha simulada do oráculo após CLI Passou")

    real_case_dir = real_export_root / "a5_real_cli_fail_oracle"
    real_summary = json.loads((real_case_dir / "summary.json").read_text(encoding="utf-8"))
    assert real_summary["cli_returncode"] == 0
    assert real_summary["cli_status"] == "Passou"
    assert real_summary["oracle_outcome"] == "Bloqueado"
    assert real_summary["has_resource_inventory"] is True
    assert (real_case_dir / "resource_inventory.json").is_file()
    _assert_no_secret_leakage(read_all_artifacts_text(real_case_dir))

    # 5) Falha de escrita no observador não altera resultado/exceção real da CLI e é registrada
    #    separadamente em `observer_errors` (ausência de prova nunca vira sucesso).
    ws_obs = setup_cli_workspace(tmp_path / "a5_obs_fail", endpoint_slug="other-provider/fp8/eu")
    res_obs = run_public_cli(
        tmp_path,
        build_cli_args(ws_obs, reconcile_only=False),
        history_root=ws_obs["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        inject_observer_write_failure=True,
    )
    assert res_obs.returncode != 0
    assert res_obs.stdout_json is not None
    assert res_obs.stdout_json["status"] == "Bloqueado"
    assert res_obs.observer_errors, (
        "Falha de escrita no observador deve ser registrada separadamente em `observer_errors`"
    )

    # 6) `_assert_no_secret_leakage` nunca ecoa o segredo na mensagem de AssertionError.
    with pytest.raises(AssertionError) as leak_exc:
        _assert_no_secret_leakage(f"texto com {pg_secret}", extra_secrets=(pg_secret,))
    assert pg_secret not in str(leak_exc.value)
