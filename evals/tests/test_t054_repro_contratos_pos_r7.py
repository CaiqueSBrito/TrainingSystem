"""Repros curtos e isolados (offline) dos dois defeitos altos apontados em
`revisao-openai-suporte-r7.md`, antes de qualquer nova variante r8:

1. Opening real emitido pelo lançador público (`evals.lancador_teto_calibracao_deepseek`)
   em caminho que abre `GuardSession` e recusa antes de bootstrap (`divergent_endpoint_slug`,
   sem infraestrutura real nem rede externa), confrontado com o perfil/exportador r7
   (`_SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION` / `export_sanitized_evidence_bundle`
   / `evidence_export_scope`), demonstrando `missing_required_ledger_opening` pela ausência
   real de `run_id` no evento `opening`.
2. Invocação direta de `test_t054_cli_calibracao_r7._assert_real_sandbox_lifecycle_and_sentinels`
   em escopo de função real com dados de teste válidos no formato esperado pelos helpers/dataclasses
   r7 (dublês locais restritos a este arquivo, sem criar containers ou bancos), demonstrando
   `NameError: name 'during_daemon' is not defined` ao alcançar a montagem integral do inventário.

Não altera produto, r7, casos congelados nem executa a focal CLI-01–08.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import traceback
from typing import Any

import pytest

from evals.lancador_teto_calibracao_deepseek import AUTHORIZATION_ID
from evals.tests import t054_cli_support_r7 as cli_mod
from evals.tests import t054_postgres_support_r7 as pg_mod
from evals.tests import test_t054_cli_calibracao_r7 as cal_mod


def test_repro_pos_r7_01_real_launcher_opening_rejected_by_r7_exporter_missing_run_id(
    tmp_path: Path,
) -> None:
    """Defeito alto B08 (opening real): o lançador público emite `opening` sem `run_id`;
    o exportador r7 com o perfil real de `divergent_endpoint_slug` rejeita os bytes reais
    do disco com `missing_required_ledger_opening` (sem qualquer campo sintético adicionado).
    """
    ws = cli_mod.setup_cli_workspace(
        tmp_path / "repro_opening_real",
        endpoint_slug="other-provider/fp8/eu",
    )
    res = cli_mod.run_public_cli(
        tmp_path,
        cli_mod.build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )

    # 1. Confirma recusa pré-bootstrap real sem rede externa, sem sandbox e sem admissão.
    cal_mod._assert_process_isolation_invariants(res)
    cal_mod._assert_boundary_trace_allowlist(res.boundary_trace)
    assert res.network_violations == [], "Nenhuma tentativa de rede externa permitida no repro"
    assert res.wire_trace == [], "Slug divergente deve falhar antes de qualquer envio HTTP"
    assert not any(
        str(ev.get("stage", "")).startswith("sandbox.") for ev in res.boundary_trace
    ), "Nenhum bootstrap de sandbox deve ocorrer no caminho de slug divergente"
    assert res.returncode != 0
    assert isinstance(res.stdout_json, dict)
    assert res.stdout_json.get("status") == "Bloqueado"
    assert res.stdout_json.get("reason_code") == "calibration_execution_blocked"
    assert any(
        ev.get("stage") == "judge_config.from_mapping"
        and ev.get("outcome") == "exception"
        and ev.get("exception_class") == "EvalConfigError"
        and ev.get("sanitized_code") == "eval_judge_endpoint_slug_invalid"
        for ev in res.boundary_trace
    ), "Fronteira real EvalJudgeConfig.from_mapping não registrada em boundary_trace"

    stdout_run_id = res.stdout_json.get("run_id")
    assert isinstance(stdout_run_id, str) and cal_mod._CLI_RUN_ID_RE.fullmatch(stdout_run_id)

    # 2. Lê o manifesto canônico de saída e o ledger literal emitidos pelo lançador real.
    out_manifest_path = ws["output_dir"] / "t053-manifest.json"
    assert out_manifest_path.is_file(), "Manifesto t053-manifest.json não emitido pelo lançador"
    out_manifest = json.loads(out_manifest_path.read_text(encoding="utf-8"))
    assert out_manifest.get("run_id") == stdout_run_id
    assert out_manifest.get("authorization_id") == AUTHORIZATION_ID
    assert out_manifest.get("status") == "Bloqueado"
    assert out_manifest.get("reason_code") == "calibration_execution_blocked"

    run_dir = ws["history_root"] / f"run-{stdout_run_id}"
    ledger_path = run_dir / "ledger.jsonl"
    run_manifest_path = run_dir / "manifest.json"
    assert ledger_path.is_file(), f"Ledger real ausente no diretório exato: {ledger_path}"
    assert run_manifest_path.is_file(), f"Manifesto de tentativa ausente: {run_manifest_path}"

    run_manifest = json.loads(run_manifest_path.read_text(encoding="utf-8"))
    assert run_manifest.get("run_id") == stdout_run_id
    assert run_manifest.get("authorization_id") == AUTHORIZATION_ID
    assert run_manifest.get("ledger_file") == "ledger.jsonl"

    raw_ledger_lines = [
        line for line in ledger_path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    assert len(raw_ledger_lines) == 1, f"Esperado apenas evento opening; obtido {len(raw_ledger_lines)}"
    literal_opening = json.loads(raw_ledger_lines[0])
    assert literal_opening.get("event") == "opening"
    assert literal_opening.get("authorization_id") == AUTHORIZATION_ID
    # Fato real do lançador: `opening` não contém `run_id`.
    assert "run_id" not in literal_opening, (
        f"Lançador real passou a emitir run_id no opening: {sorted(literal_opening.keys())}"
    )
    assert set(literal_opening.keys()) == {
        "authorization_id",
        "cumulative_actual_usd",
        "cumulative_charged_usd",
        "cumulative_retained_usd",
        "event",
        "prior_charged_usd",
        "utc",
    }

    # Sanitização: nenhum segredo nos artefatos reais emitidos.
    cal_mod._assert_no_secret_leakage(
        "\n".join(
            [
                res.stdout,
                res.stderr,
                cli_mod.read_all_artifacts_text(ws["output_dir"]),
                cli_mod.read_all_artifacts_text(ws["history_root"]),
            ]
        )
    )

    # 3. Invoca o exportador r7 com o perfil real de `divergent_endpoint_slug` e os bytes reais
    #    do lançador (sem adicionar nenhum campo sintético ao ledger).
    profile = cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION
    assert profile.get("require_ledger_opening") is True

    bundle_root = tmp_path / "durable_r7_export"
    exported_dir = cli_mod.export_sanitized_evidence_bundle(
        bundle_root,
        case_name="repro_pos_r7_opening_real",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    summary = cli_mod.read_json_object(exported_dir / "summary.json")
    assert isinstance(summary, dict)
    assert summary["ledger_events_count"] == 1
    assert summary["invalid_ledger_lines_count"] == 0
    assert summary["manifest_count"] == 1
    assert summary["boundary_trace_count"] >= 1
    # Discrepância comprovada: única causa de incompletude é `missing_required_ledger_opening`.
    assert summary["bundle_complete"] is False
    assert summary["incomplete_reasons"] == ["missing_required_ledger_opening"]
    assert summary["effective_evidence_status"] == "Bloqueado"

    exported_ledger_lines = [
        json.loads(line)
        for line in (exported_dir / "ledger.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(exported_ledger_lines) == 1
    assert exported_ledger_lines[0].get("event") == "opening"
    assert exported_ledger_lines[0].get("authorization_id") == AUTHORIZATION_ID
    assert "run_id" not in exported_ledger_lines[0]

    # 4. Confirma também o fail-closed do `evidence_export_scope` r7 sobre esses mesmos bytes reais.
    scope_bundle_root = tmp_path / "durable_r7_scope"
    with pytest.raises(AssertionError, match="missing_required_ledger_opening"):
        with cli_mod.evidence_export_scope(
            case_name="repro_pos_r7_opening_scope",
            history_root=ws["history_root"],
            output_dir=ws["output_dir"],
            durable_evidence_dir=scope_bundle_root,
            fail_closed_on_incomplete=True,
            scenario_requirements=profile,
        ) as scope:
            scope.set_run_result(res)


def test_repro_pos_r7_02_direct_inventory_oracle_raises_nameerror_during_daemon(
    tmp_path: Path,
) -> None:
    """Defeito alto B02 (inventário integrado): invocação direta de
    `test_t054_cli_calibracao_r7._assert_real_sandbox_lifecycle_and_sentinels` em escopo de
    função real com dados de teste válidos (sem criar containers ou bancos) atravessa todas as
    asserções anteriores e levanta `NameError: name 'during_daemon' is not defined` na montagem
    do `inventory_payload`.
    """
    daemon_id = "REPRO:DAEMON:LOCAL:0001"
    daemon_version = "27.5.1"
    pg_admin = pg_mod.PrivatePostgresAdmin(
        container_name="t054-repro-pg-admin",
        container_id="a1b2c3d4e5f67890abcdef1234567890",
        host="127.0.0.1",
        port=55432,
        database="postgres",
        user="t054_repro_user",
        password="repro-local-only-not-real",
        owner_token="repro-owner-01",
        docker_env={},
        daemon_metadata={
            "daemon_id": daemon_id,
            "server_version": daemon_version,
        },
    )
    sentinels = pg_mod.RealSentinelBundle(
        sentinel_db="sentinel_db_repro01",
        sentinel_qdrant_container="sentinel-qdrant-repro01",
        sentinel_qdrant_id="111111111111aaaa99990000",
        sentinel_qdrant_port=16333,
        owner_token="repro-owner-01",
    )

    disposable_qdrant_name = "eval-disposable-qdrant-repro01"
    disposable_db_name = "eval_ressalvas_repro01"

    base_proc: dict[str, Any] = {
        "ppid": 1,
        "present_sensitive_env_keys": [],
        "present_libpq_env_keys": [],
        "present_docker_env_keys": [],
        "admin_postgres_env_presence": {k: True for k in cli_mod.ADMIN_POSTGRES_ENV_KEYS},
        "litellm_local_model_cost_map": "True",
        "litellm_mode": "PRODUCTION",
        "litellm_dev_env_hot_reload_present": False,
        "runner_imported": True,
        "cwd_has_dotenv": False,
    }
    process_trace = [
        {**base_proc, "phase": "startup", "pid": 10101, "in_isolated_child": False},
        {**base_proc, "phase": "startup", "pid": 20202, "in_isolated_child": True},
        {
            **base_proc,
            "phase": "exit",
            "pid": 20202,
            "in_isolated_child": True,
            "observer_failure_count": 0,
            "observer_failure_stages": [],
        },
        {
            **base_proc,
            "phase": "exit",
            "pid": 10101,
            "in_isolated_child": False,
            "observer_failure_count": 0,
            "observer_failure_stages": [],
        },
    ]

    boundary_trace = [
        {
            "stage": "sandbox.create_lineage_engine",
            "outcome": "ok",
            "host": pg_admin.host,
            "port": pg_admin.port,
        },
        {
            "stage": "sandbox.start_qdrant",
            "outcome": "ok",
            "container_name": disposable_qdrant_name,
        },
        {
            "stage": "sandbox.migrate",
            "outcome": "ok",
            "database_name": disposable_db_name,
        },
        {
            "stage": "sandbox.stop_qdrant",
            "outcome": "ok",
            "container_name": disposable_qdrant_name,
        },
    ]

    sentinel_entry = {
        "id": "111111111111aaaa",
        "name": sentinels.sentinel_qdrant_container,
        "state": "running",
    }
    disposable_entry = {
        "id": "222222222222bbbb",
        "name": disposable_qdrant_name,
        "state": "running",
    }
    docker_before = [dict(sentinel_entry)]
    docker_after = [dict(sentinel_entry)]
    pg_dbs_before = ["postgres", sentinels.sentinel_db]
    pg_dbs_after = ["postgres", sentinels.sentinel_db]

    during_inventory: dict[str, Any] = {
        "daemon": {
            "daemon_identity_valid": True,
            "matches_fixture": True,
            "matches_version": True,
            "server_version": daemon_version,
            "daemon_id_digest": hashlib.sha256(daemon_id.encode("utf-8")).hexdigest()[:16],
        },
        "docker_during": [dict(sentinel_entry), dict(disposable_entry)],
        "pg_dbs_during": ["postgres", sentinels.sentinel_db, disposable_db_name],
    }

    res = cli_mod.CliRunResult(
        returncode=0,
        stdout="",
        stderr="",
        stdout_json={"status": "Passou", "reason_code": "ok"},
        wire_trace=[],
        process_trace=process_trace,
        network_violations=[],
        sandbox_events=[],
        boundary_trace=boundary_trace,
        during_inventory=during_inventory,
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={},
        timed_out=False,
    )

    fixture_cleanup: dict[str, Any] = {
        "sentinel_qdrant_container": sentinels.sentinel_qdrant_container,
        "sentinel_qdrant_id": sentinels.sentinel_qdrant_id[:12],
        "sentinel_qdrant_absent_after_fixture": True,
        "sentinel_db": sentinels.sentinel_db,
        "sentinel_db_absent_after_fixture": True,
        "post_inventory_complete": True,
        "conclusive": True,
        "cleanup_errors": [],
        "docker_after_fixture": [],
        "pg_dbs_after_fixture": ["postgres"],
    }

    inventory_out_path = tmp_path / "sanitized_resource_inventory.json"

    with pytest.raises(NameError, match=r"name 'during_daemon' is not defined") as exc_info:
        cal_mod._assert_real_sandbox_lifecycle_and_sentinels(
            res=res,
            pg_admin=pg_admin,
            sentinels=sentinels,
            docker_before=docker_before,
            docker_after=docker_after,
            pg_dbs_before=pg_dbs_before,
            pg_dbs_after=pg_dbs_after,
            fixture_cleanup=fixture_cleanup,
            inventory_out_path=inventory_out_path,
        )

    # Confirma que a exceção ocorreu dentro da própria função de oráculo r7 na montagem do payload.
    frames = traceback.extract_tb(exc_info.tb)
    assert frames[-1].name == "_assert_real_sandbox_lifecycle_and_sentinels"
    assert Path(frames[-1].filename).name == "test_t054_cli_calibracao_r7.py"
    assert not inventory_out_path.exists(), (
        "O arquivo de inventário não deve ter sido gravado após NameError na montagem do payload"
    )
