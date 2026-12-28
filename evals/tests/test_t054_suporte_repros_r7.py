"""Suíte isolada e reproduzível de repros offline do suporte T-054 (rodada r7).

Implementa exclusivamente os repros acordados em `alinhamento-openai-pos-r6.md`
(`ctx_dc14f46f5d16`, opção 2) para B02 e B06–B10, utilizando apenas dublês restritos
a teste, sem infraestrutura real, sem API paga, sem `.env` real e sem executar
a focal congelada CLI-01–08.
"""
from __future__ import annotations

from collections.abc import Mapping
import hashlib
import inspect
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import types
from typing import Any

import httpx
import pytest
from sqlalchemy import create_engine, text

from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig
from evals.tests import t054_cli_support_r7 as cli_mod
from evals.tests import t054_postgres_support_r7 as pg_mod
from evals.tests import test_t054_cli_calibracao_r7 as cal_mod
from evals.tests.t053_financeiro_fixtures import (
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_PROVIDER_MODEL,
)


def _write_jsonl(path: Path, rows: list[dict[str, Any] | str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines: list[str] = []
    for row in rows:
        if isinstance(row, str):
            lines.append(row)
        else:
            lines.append(json.dumps(row, sort_keys=True, ensure_ascii=False))
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


def _make_clean_process_trace(parent_pid: int = 1001, child_pid: int = 2002) -> list[dict[str, Any]]:
    base = {
        "ppid": 1,
        "present_sensitive_env_keys": [],
        "present_libpq_env_keys": [],
        "present_docker_env_keys": [],
        "admin_postgres_env_presence": {k: False for k in cli_mod.ADMIN_POSTGRES_ENV_KEYS},
        "litellm_local_model_cost_map": "True",
        "litellm_mode": "PRODUCTION",
        "litellm_dev_env_hot_reload_present": False,
        "runner_imported": False,
        "cwd_has_dotenv": False,
    }
    return [
        {**base, "phase": "startup", "pid": parent_pid, "in_isolated_child": False},
        {**base, "phase": "startup", "pid": child_pid, "in_isolated_child": True},
        {
            **base,
            "phase": "exit",
            "pid": child_pid,
            "in_isolated_child": True,
            "observer_failure_count": 0,
            "observer_failure_stages": [],
        },
        {
            **base,
            "phase": "exit",
            "pid": parent_pid,
            "in_isolated_child": False,
            "observer_failure_count": 0,
            "observer_failure_stages": [],
        },
    ]


def _make_cli_result_for_bundle(
    *,
    process_trace: list[dict[str, Any]] | None = None,
    wire_trace: list[dict[str, Any]] | None = None,
    boundary_trace: list[dict[str, Any]] | None = None,
    stdout_json: dict[str, Any] | None = None,
    returncode: int = 0,
    observer_errors: list[dict[str, Any]] | None = None,
    malformed_trace_lines: dict[str, int] | None = None,
) -> cli_mod.CliRunResult:
    return cli_mod.CliRunResult(
        returncode=returncode,
        stdout=json.dumps(stdout_json) if stdout_json is not None else "",
        stderr="",
        stdout_json=stdout_json,
        wire_trace=list(wire_trace or []),
        process_trace=list(process_trace if process_trace is not None else _make_clean_process_trace()),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=list(boundary_trace or []),
        observer_errors=list(observer_errors or []),
        malformed_trace_lines=dict(malformed_trace_lines or {}),
    )


def _run_sitecustomize_probe(
    tmp_path: Path,
    name: str,
    probe_code: str,
    cfg_overrides: Mapping[str, Any] | None = None,
    *,
    in_child: bool = True,
) -> tuple[subprocess.CompletedProcess[str], Path]:
    pdir = tmp_path / name
    sdir = pdir / "site"
    sdir.mkdir(parents=True, exist_ok=True)
    (sdir / "sitecustomize.py").write_text(cli_mod._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    cpath = pdir / "cfg.json"
    cfg = {
        "allow_loopback": False,
        "install_synthetic_wire": False,
        "wire_mode": "calibration_e2e",
        "install_boundary_observer": True,
        "wire_trace_path": str(pdir / "wire.jsonl"),
        "observer_errors_path": str(pdir / "obs_err.jsonl"),
        "process_trace_path": str(pdir / "proc.jsonl"),
        "boundary_trace_path": str(pdir / "boundary.jsonl"),
        "during_inventory_path": str(pdir / "during.json"),
        **(dict(cfg_overrides) if cfg_overrides else {}),
    }
    cpath.write_text(json.dumps(cfg), encoding="utf-8")
    env = cli_mod._build_clean_subprocess_env(
        site_dir=sdir, harness_config_path=cpath, private_home=pdir
    )
    argv = [sys.executable, "-c", probe_code]
    if in_child:
        argv.append("--_in-isolated-child")
    proc = subprocess.run(
        argv,
        cwd=str(pdir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    return proc, pdir


# ---------------------------------------------------------------------------
# B02 — Quatro fronteiras no filho + pré-condição de isolamento + zero Docker sob par inválido
# ---------------------------------------------------------------------------


def test_repro_b02_four_child_boundaries_and_daemon_pair_isolation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1) Mesmo conjunto de pares inválidos no pai e no filho -> ZERO consultas a Docker.
    invalid_pairs: list[tuple[Any, Any]] = [
        ("", "27.0.1"),
        ("unknown", "27.0.1"),
        ("valid-daemon-id-01", ""),
        ("valid-daemon-id-01", "unknown"),
        ("valid-daemon-id-01", "n/a"),
        (None, "27.0.1"),
    ]

    def _forbid_docker(*_a: Any, **_kw: Any) -> Any:
        raise AssertionError("Docker não pode ser consultado sob par esperado inválido (B02)")

    monkeypatch.setattr(pg_mod, "_run_docker", _forbid_docker)
    for bad_id, bad_ver in invalid_pairs:
        with pytest.raises(pg_mod.BlockedInfrastructureError):
            pg_mod.verify_docker_daemon_identity(
                {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                expected_daemon_id=bad_id,  # type: ignore[arg-type]
                expected_server_version=bad_ver,  # type: ignore[arg-type]
            )

    # Mesmo conjunto de pares inválidos no filho (`sitecustomize._verify_child_daemon_identity_or_raise`):
    # intercepta `_run_child_docker_info` com falha imediata para provar 0 consultas Docker.
    for idx, (bad_id, bad_ver) in enumerate(invalid_pairs):
        probe_invalid = (
            "import json, sitecustomize\n"
            "def _forbid():\n"
            "    raise AssertionError('must_not_query_docker')\n"
            "sitecustomize._run_child_docker_info = _forbid\n"
            "try:\n"
            "    sitecustomize._verify_child_daemon_identity_or_raise('sandbox.docker_run_daemon_verify')\n"
            "    raised = None\n"
            "except Exception as exc:\n"
            "    raised = [type(exc).__name__, str(exc)]\n"
            "print(json.dumps({'raised': raised}))\n"
        )
        proc, _ = _run_sitecustomize_probe(
            tmp_path,
            f"b02_invalid_pair_{idx}",
            probe_invalid,
            cfg_overrides={
                "expected_daemon_id": bad_id,
                "expected_daemon_version": bad_ver,
            },
        )
        assert proc.returncode == 0, proc.stderr
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        assert out["raised"] is not None and out["raised"][0] == "RuntimeError"

    # 2) Quatro fronteiras reais no filho (`docker run`, `docker rm` proxy direto + wrapper stop,
    #    `CREATE DATABASE`, `DROP DATABASE`) + falha de instalação do listener + falha de escrita do evento B02.
    four_boundaries_probe = r"""
import json, sqlite3, subprocess, types
from sqlalchemy import create_engine, text
import sitecustomize

class _State:
    info_mode = "match"
    sub_calls = []
    sql_calls = []

def _fake_info():
    if _State.info_mode == "match":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OK\t27.3.1\n", "")
    if _State.info_mode == "bad_id":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OTHER\t27.3.1\n", "")
    if _State.info_mode == "bad_ver":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OK\t26.0.0\n", "")
    if _State.info_mode == "rc1":
        return subprocess.CompletedProcess(["docker", "info"], 1, "", "err")
    if _State.info_mode == "timeout":
        raise subprocess.TimeoutExpired(cmd=["docker", "info"], timeout=10.0)
    if _State.info_mode == "missing":
        raise FileNotFoundError("docker")
    raise AssertionError("unknown mode")

sitecustomize._run_child_docker_info = _fake_info

# Import real modules wrapped by _BoundaryObserverFinder
import evals.runner_ressalvas as rr
import training_lineage as tl

# Replace underlying _orig_sub_run inside _SubprocessObserverProxy by wrapping a fake runner module
# Wait: better, invoke the real proxy ALREADY installed on rr.subprocess and real _stop_disposable_qdrant_container!
# Patch the captured _orig_sub_run closure? No: we can trigger _BoundaryObserverFinder on a clean reload
# or patch subprocess.run BEFORE importing evals.runner_ressalvas!
print(json.dumps({"ready": True}))
"""
    # Let's patch subprocess.run BEFORE importing `evals.runner_ressalvas` and patch
    # `training_lineage.create_lineage_engine` via a real SQLAlchemy SQLite engine with counting cursor!
    full_child_probe = r"""
import json, sqlite3, subprocess, sys
import sqlalchemy
from sqlalchemy import create_engine, text
import sitecustomize

state = {
    "info_mode": "match",
    "sub_calls": [],
    "sql_calls": [],
}

def _fake_info():
    m = state["info_mode"]
    if m == "match":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OK\t27.3.1\n", "")
    if m == "bad_id":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OTHER\t27.3.1\n", "")
    if m == "bad_ver":
        return subprocess.CompletedProcess(["docker", "info"], 0, "DAEMON-ID-OK\t26.0.0\n", "")
    if m == "rc1":
        return subprocess.CompletedProcess(["docker", "info"], 1, "", "boom")
    if m == "timeout":
        raise subprocess.TimeoutExpired(cmd=["docker", "info"], timeout=10.0)
    if m == "missing":
        raise FileNotFoundError("docker")
    raise AssertionError(m)

sitecustomize._run_child_docker_info = _fake_info

# Intercept subprocess.run BEFORE importing runner_ressalvas so _SubprocessObserverProxy wraps our counter!
_orig_real_sub_run = subprocess.run
def _counting_sub_run(cmd, *a, **kw):
    state["sub_calls"].append(list(cmd) if isinstance(cmd, (list, tuple)) else [str(cmd)])
    return subprocess.CompletedProcess(cmd, 0, "abcdef1234567890\n", "")

subprocess.run = _counting_sub_run

class _CountingCursor(sqlite3.Cursor):
    def execute(self, sql, *a, **kw):
        s = str(sql)
        if "CREATE DATABASE" in s.upper() or "DROP DATABASE" in s.upper():
            state["sql_calls"].append(s)
            return self
        return super().execute(sql, *a, **kw)

class _CountingConnection(sqlite3.Connection):
    def cursor(self, *a, **kw):
        return super().cursor(_CountingCursor)

def _make_test_engine():
    return create_engine("sqlite:///:memory:", creator=lambda: sqlite3.connect(":memory:", factory=_CountingConnection))

# Import runner_ressalvas and training_lineage through real _BoundaryObserverFinder
import evals.runner_ressalvas as rr
import training_lineage as tl

# Patch underlying orig_create inside training_lineage._obs_create_engine by replacing tl.create_lineage_engine's
# target? Even simpler: inspect the closure or re-run the real wrapper by calling tl.create_lineage_engine
# after setting a fake create_lineage_engine before import? We already imported tl; let's test the REAL
# _obs_create_engine by patching training_lineage.config.load_lineage_settings? No, we want SQLite engine!
# So let's test BOTH:
# (a) rr.subprocess.run (docker run + docker rm proxy directly) and rr._stop_disposable_qdrant_container
# (b) tl.create_lineage_engine wrapping _make_test_engine by installing a fresh engine through the real listener!
import training_lineage.config as tl_cfg
tl_cfg.create_engine = lambda *a, **kw: _make_test_engine()
tl_cfg.database_url = lambda *a, **kw: "sqlite:///:memory:"
engine = tl.create_lineage_engine()

def _exercise(mode):
    state["info_mode"] = mode
    res = {}
    # 1) docker run via proxy
    state["sub_calls"].clear()
    try:
        rr.subprocess.run(["docker", "run", "-d", "--name", "eval-disposable-qdrant-b02", "qdrant:v1"])
        res["docker_run"] = ("ok", len(state["sub_calls"]))
    except Exception as e:
        res["docker_run"] = (type(e).__name__, len(state["sub_calls"]))
    # 2a) docker rm directly via proxy (bypassing _stop_disposable_qdrant_container)
    state["sub_calls"].clear()
    try:
        rr.subprocess.run(["docker", "rm", "-f", "eval-disposable-qdrant-b02"])
        res["docker_rm_proxy"] = ("ok", len(state["sub_calls"]))
    except Exception as e:
        res["docker_rm_proxy"] = (type(e).__name__, len(state["sub_calls"]))
    # 2b) docker rm via wrapper _stop_disposable_qdrant_container
    state["sub_calls"].clear()
    try:
        rr._stop_disposable_qdrant_container("eval-disposable-qdrant-b02")
        res["docker_stop_wrapper"] = ("ok", len(state["sub_calls"]))
    except Exception as e:
        res["docker_stop_wrapper"] = (type(e).__name__, len(state["sub_calls"]))
    # 3) CREATE DATABASE via real SQLAlchemy listener
    state["sql_calls"].clear()
    try:
        with engine.connect() as conn:
            conn.execute(text('CREATE DATABASE "eval_ressalvas_b02test" TEMPLATE template0'))
        res["create_db"] = ("ok", len(state["sql_calls"]))
    except Exception as e:
        res["create_db"] = (type(e).__name__, len(state["sql_calls"]))
    # 4) DROP DATABASE via real SQLAlchemy listener
    state["sql_calls"].clear()
    try:
        with engine.connect() as conn:
            conn.execute(text('DROP DATABASE IF EXISTS "eval_ressalvas_b02test" WITH (FORCE)'))
        res["drop_db"] = ("ok", len(state["sql_calls"]))
    except Exception as e:
        res["drop_db"] = (type(e).__name__, len(state["sql_calls"]))
    return res

results = {}
for m in ("match", "bad_id", "bad_ver", "rc1", "timeout", "missing"):
    results[m] = _exercise(m)

# 5) Listener installation failure must refuse engine (never return unprotected engine)
from sqlalchemy import event as sa_event
orig_listen = sa_event.listen
def _broken_listen(*a, **kw):
    raise RuntimeError("listen_boom")
sa_event.listen = _broken_listen
try:
    tl.create_lineage_engine()
    listener_fail_outcome = "returned_unprotected"
except RuntimeError:
    listener_fail_outcome = "refused_RuntimeError"
finally:
    sa_event.listen = orig_listen

print(json.dumps({"results": results, "listener_fail_outcome": listener_fail_outcome}))
"""
    proc, pdir = _run_sitecustomize_probe(
        tmp_path,
        "b02_four_boundaries",
        full_child_probe,
        cfg_overrides={
            "expected_daemon_id": "DAEMON-ID-OK",
            "expected_daemon_version": "27.3.1",
        },
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout.strip().splitlines()[-1])
    res_map = payload["results"]
    assert payload["listener_fail_outcome"] == "refused_RuntimeError"
    for boundary_key in ("docker_run", "docker_rm_proxy", "docker_stop_wrapper", "create_db", "drop_db"):
        assert res_map["match"][boundary_key] == ["ok", 1], f"match falhou em {boundary_key}: {res_map['match']}"
        for bad_mode in ("bad_id", "bad_ver", "rc1", "timeout", "missing"):
            assert res_map[bad_mode][boundary_key] == ["RuntimeError", 0], (
                f"{bad_mode} não bloqueou {boundary_key} com 0 chamadas: {res_map[bad_mode]}"
            )
    b_rows, b_bad = cli_mod.read_jsonl_records_tolerant(pdir / "boundary.jsonl")
    assert b_bad == 0
    stages_seen = {(r.get("stage"), r.get("outcome"), r.get("sanitized_code")) for r in b_rows}
    for st in (
        "sandbox.docker_run_daemon_verify",
        "sandbox.docker_rm_daemon_verify",
        "sandbox.create_database_daemon_verify",
        "sandbox.drop_database_daemon_verify",
    ):
        assert (st, "exception", "daemon_identity_mismatch") in stages_seen
    assert any(r.get("stage") == "sandbox.drop_database_attempt" and r.get("outcome") == "attempt" for r in b_rows)

    # 3) Falha de gravação do evento B02 NÃO altera a decisão do isolador (nem autorizado nem recusado).
    for decision_mode, expected_outcome in (("match", ["ok", 1]), ("bad_id", ["RuntimeError", 0])):
        write_fail_probe = full_child_probe.replace(
            'for m in ("match", "bad_id", "bad_ver", "rc1", "timeout", "missing"):',
            f'for m in ({decision_mode!r},):',
        )
        proc_wf, pdir_wf = _run_sitecustomize_probe(
            tmp_path,
            f"b02_write_fail_{decision_mode}",
            write_fail_probe,
            cfg_overrides={
                "expected_daemon_id": "DAEMON-ID-OK",
                "expected_daemon_version": "27.3.1",
                "inject_observer_write_failure": True,
                "inject_observer_failure_stages": [
                    "sandbox.docker_run_daemon_verify",
                    "sandbox.docker_rm_daemon_verify",
                    "sandbox.create_database_daemon_verify",
                    "sandbox.drop_database_daemon_verify",
                    "sandbox.docker_run_attempt",
                    "sandbox.create_database_attempt",
                    "sandbox.drop_database_attempt",
                ],
            },
        )
        assert proc_wf.returncode == 0, proc_wf.stderr
        wf_payload = json.loads(proc_wf.stdout.strip().splitlines()[-1])
        for bk in ("docker_run", "docker_rm_proxy", "docker_stop_wrapper", "create_db", "drop_db"):
            assert wf_payload["results"][decision_mode][bk] == expected_outcome
        obs_errs, _ = cli_mod.read_jsonl_records_tolerant(pdir_wf / "obs_err.jsonl")
        assert len(obs_errs) > 0


# ---------------------------------------------------------------------------
# B06 — Assinatura exata do dublê admin, exportação de rollback e identidade de bootstrap_exc
# ---------------------------------------------------------------------------


def test_repro_b06_admin_signature_bootstrap_rollback_identity_and_sentinels(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1) Captura da assinatura real ANTES do monkeypatch + remoção da keyword deve reprovar.
    real_sig = inspect.signature(pg_mod.start_private_postgres_admin)
    real_params = [(p.name, p.kind, p.default) for p in real_sig.parameters.values()]
    assert any(name == "bootstrap_rollback_out" for name, _, _ in real_params)
    assert len(real_params) == 6

    def _bad_old_fake(
        *,
        image: str = pg_mod.PRIVATE_POSTGRES_IMAGE,
        ready_timeout_seconds: float = 30.0,
        docker_config_dir: Path | None = None,
        docker_env: Mapping[str, str] | None = None,
        daemon_meta: Mapping[str, str] | None = None,
    ) -> Any:
        return None

    bad_params = [
        (p.name, p.kind, p.default) for p in inspect.signature(_bad_old_fake).parameters.values()
    ]
    assert bad_params != real_params, "Dublê sem bootstrap_rollback_out deve divergir da assinatura real"

    # 2) Executa o bloco candidato real com o dublê de 6 keywords.
    dummy_admin = pg_mod.PrivatePostgresAdmin(
        container_name="t054-r7-pg-admin-0123456789ab",
        container_id="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        host="127.0.0.1",
        port=55432,
        database="t054_r7_admin_0123456789ab",
        user="t054_r7_user_0123456789ab",
        password="t054-r7-pg-synth-password",
        image=pg_mod.PRIVATE_POSTGRES_IMAGE,
        docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"},
        daemon_metadata={
            "daemon_id": "daemon1234567890",
            "daemon_id_sha256_prefix": hashlib.sha256(b"daemon1234567890").hexdigest()[:12],
            "server_version": "27.3.1",
            "docker_host_scheme": "unix",
            "docker_host_is_local": "true",
            "docker_config_isolated": "true",
        },
        docker_config_dir=tmp_path / "cfg_dummy",
    )

    with monkeypatch.context() as mp:
        export_dir = tmp_path / "b06_nominal_export"
        resolve_calls = {"n": 0}
        seen_rollback_args: list[Any] = []

        def _good_fake(
            *,
            image: str = pg_mod.PRIVATE_POSTGRES_IMAGE,
            ready_timeout_seconds: float = 30.0,
            docker_config_dir: Path | None = None,
            docker_env: Mapping[str, str] | None = None,
            daemon_meta: Mapping[str, str] | None = None,
            bootstrap_rollback_out: dict[str, Any] | None = None,
        ) -> pg_mod.PrivatePostgresAdmin:
            seen_rollback_args.append(bootstrap_rollback_out)
            return dummy_admin

        assert [
            (p.name, p.kind, p.default) for p in inspect.signature(_good_fake).parameters.values()
        ] == real_params

        def _resolve(base_env=None, *, docker_config_dir=None):
            resolve_calls["n"] += 1
            return dict(dummy_admin.docker_env), dict(dummy_admin.daemon_metadata)

        mp.setattr(pg_mod, "resolve_verified_local_docker_env", _resolve)
        mp.setattr(pg_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp.setattr(pg_mod, "capture_docker_container_inventory", lambda *, docker_env=None: [])
        mp.setattr(pg_mod, "start_private_postgres_admin", _good_fake)
        mp.setattr(
            pg_mod,
            "remove_owned_container",
            lambda *a, **kw: {"status": "removed", "conclusive": True, "removed": True, "existed": True},
        )
        rep: dict[str, Any] = {}
        with pg_mod.private_postgres_admin_context(
            teardown_report_out=rep, teardown_evidence_dir=export_dir
        ) as yielded:
            assert yielded is dummy_admin
        assert resolve_calls["n"] == 1
        assert len(seen_rollback_args) == 1 and isinstance(seen_rollback_args[0], dict)
        assert rep["conclusive"] is True and rep["durable_export_confirmed"] is True
        files = list(export_dir.glob("admin_postgres_teardown_*.json"))
        assert len(files) == 1
        parsed = json.loads(files[0].read_text(encoding="utf-8"))
        assert parsed["schema"] == "t054-r7-admin-teardown-v1"

    # 3) Falha de bootstrap ANTES do yield com identidade exata de `bootstrap_exc`:
    #    (a) sem destino (e T054_R7_EVIDENCE_DIR removida), (b) destino bloqueado por arquivo, (c) destino válido.
    for arm in ("no_dest", "io_fail", "valid_dest"):
        with monkeypatch.context() as mp:
            mp.delenv("T054_R7_EVIDENCE_DIR", raising=False)
            bootstrap_exc = pg_mod.BlockedInfrastructureError(f"bootstrap_sentinel_{arm}")

            def _failing_start(
                *,
                image: str = pg_mod.PRIVATE_POSTGRES_IMAGE,
                ready_timeout_seconds: float = 30.0,
                docker_config_dir: Path | None = None,
                docker_env: Mapping[str, str] | None = None,
                daemon_meta: Mapping[str, str] | None = None,
                bootstrap_rollback_out: dict[str, Any] | None = None,
            ) -> pg_mod.PrivatePostgresAdmin:
                if bootstrap_rollback_out is not None:
                    bootstrap_rollback_out.update(
                        {
                            "bootstrap_failed": True,
                            "admin_container_name": dummy_admin.container_name,
                            "admin_container_id": dummy_admin.container_id,
                            "creation_uncertain": False,
                            "daemon": dict(dummy_admin.daemon_metadata),
                            "removal": {"status": "removed", "conclusive": True, "removed": True},
                            "conclusive": False,
                            "cleanup_errors": ["bootstrap_failed_before_ready"],
                        }
                    )
                raise bootstrap_exc

            mp.setattr(
                pg_mod,
                "resolve_verified_local_docker_env",
                lambda base_env=None, *, docker_config_dir=None: (
                    dict(dummy_admin.docker_env),
                    dict(dummy_admin.daemon_metadata),
                ),
            )
            mp.setattr(pg_mod, "capture_docker_container_inventory", lambda *, docker_env=None: [])
            mp.setattr(pg_mod, "start_private_postgres_admin", _failing_start)

            if arm == "no_dest":
                dest: Path | None = None
            elif arm == "io_fail":
                dest = tmp_path / "b06_file_blocking_dir"
                dest.write_text("blocker", encoding="utf-8")
            else:
                dest = tmp_path / "b06_valid_bootstrap_export"

            out_rep: dict[str, Any] = {}
            with pytest.raises(pg_mod.BlockedInfrastructureError) as caught:
                with pg_mod.private_postgres_admin_context(
                    teardown_report_out=out_rep,
                    teardown_evidence_dir=dest,
                ):
                    pass
            assert caught.value is bootstrap_exc, f"Identidade de bootstrap_exc perdida em {arm}"
            # Controle de mutação: outra instância com mesma classe/mensagem não satisfaz `is`.
            same_msg_clone = pg_mod.BlockedInfrastructureError(str(bootstrap_exc))
            assert caught.value is not same_msg_clone
            assert out_rep["bootstrap_failed"] is True
            assert out_rep["conclusive"] is False
            if arm in ("no_dest", "io_fail"):
                assert out_rep["durable_export_confirmed"] is False
                assert any(e.startswith("admin_teardown_export:") for e in out_rep["cleanup_errors"])
            else:
                assert out_rep["durable_export_confirmed"] is True
                assert dest is not None
                rb_files = list(dest.glob("admin_postgres_teardown_*.json"))
                assert len(rb_files) == 1
                rb_parsed = json.loads(rb_files[0].read_text(encoding="utf-8"))
                assert rb_parsed["bootstrap_failed"] is True

    # 4) Preservação do esquema de incerteza das sentinelas no inventário sanitizado.
    san_inv = cli_mod.sanitize_resource_inventory(
        {
            "fixture_cleanup": {
                "sentinel_qdrant_container": "t054-r7-sentinel-qdrant-1",
                "sentinel_qdrant_id": "abcdef123456",
                "sentinel_qdrant_absent_after_fixture": True,
                "sentinel_db": "t054_r7_sentinel_db_1",
                "sentinel_db_creation_uncertain": True,
                "sentinel_db_cleanup": "inconclusive_creation_uncertain",
                "conclusive": False,
                "post_inventory_complete": True,
                "cleanup_errors": ["sentinel_db_creation_uncertain"],
            }
        }
    )
    assert san_inv["fixture_cleanup"]["sentinel_db_creation_uncertain"] is True
    assert san_inv["fixture_cleanup"]["sentinel_db_cleanup"] == "inconclusive_creation_uncertain"


# ---------------------------------------------------------------------------
# B07 e B10-1 — Integridade compartilhada, derivação de JSONLs e inventário Docker estrito
# ---------------------------------------------------------------------------


def test_repro_b07_and_b10_1_shared_integrity_derivation_and_docker_inventory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _run_fallback_from_files(
        subdir: str,
        *,
        proc_rows: list[dict[str, Any] | str],
        boundary_rows: list[dict[str, Any] | str],
        expect_child: bool = True,
        forbid_child: bool = False,
    ) -> tuple[dict[str, Any], dict[str, Any], list[list[str]]]:
        d = tmp_path / subdir
        p_proc = d / "process_trace.jsonl"
        p_bound = d / "boundary_trace.jsonl"
        _write_jsonl(p_proc, proc_rows)
        _write_jsonl(p_bound, boundary_rows)
        derived = cli_mod.derive_trace_integrity_from_files(
            boundary_trace_path=p_bound,
            process_trace_path=p_proc,
            expect_parent=True,
            expect_child=expect_child,
            forbid_child=forbid_child,
        )
        sub_calls: list[list[str]] = []

        def _fake_sub_run(cmd: list[str], *a: Any, **kw: Any) -> subprocess.CompletedProcess[str]:
            sub_calls.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with monkeypatch.context() as mp:
            mp.setattr(cli_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
            mp.setattr(cli_mod.subprocess, "run", _fake_sub_run)
            tc = cli_mod._cleanup_timed_out_sandbox_resources(
                derived["sanitized_boundary"],
                docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"},
                admin_container_id="abcdef123456",
                postgres_env={
                    "APP_POSTGRES_PASSWORD": "synth",
                    "APP_POSTGRES_USER": "u",
                    "APP_POSTGRES_DB": "d",
                },
                trace_integrity=derived["trace_integrity"],
                expected_daemon_id="DAEMON-OK",
                expected_daemon_version="27.3.1",
            )
        return derived, tc, sub_calls

    good_boundary = [
        {"stage": "sandbox.create_database_attempt", "outcome": "attempt", "database_name": "eval_ressalvas_ok1"},
        {"stage": "sandbox.migrate", "outcome": "ok", "database_name": "eval_ressalvas_ok1"},
    ]
    good_proc = _make_clean_process_trace(101, 202)

    # Controle positivo: deve resultar em `clean`!
    derived_ok, tc_ok, calls_ok = _run_fallback_from_files(
        "b07_control_clean", proc_rows=good_proc, boundary_rows=good_boundary
    )
    assert derived_ok["trace_integrity"]["process_integrity_ok"] is True
    assert tc_ok["status"] == "clean" and tc_ok["conclusive"] is True
    assert len(calls_ok) == 2  # DROP + SELECT

    # Vetores de processo (um defeito por braço) -> TODOS inconclusivos, preservando DROP+SELECT seguro!
    proc_mutations: dict[str, list[dict[str, Any] | str]] = {
        "missing_child_exit": [r for r in good_proc if not (r["phase"] == "exit" and r["in_isolated_child"])],
        "mismatched_child_pid": [
            ({**r, "pid": 999} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "reused_pid_across_roles": _make_clean_process_trace(555, 555),
        "exit_missing_pid": [
            ({k: v for k, v in r.items() if k != "pid"} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "exit_missing_role": [
            ({k: v for k, v in r.items() if k != "in_isolated_child"} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "exit_missing_counter": [
            ({k: v for k, v in r.items() if k != "observer_failure_count"} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "missing_parent": [r for r in good_proc if r["in_isolated_child"]],
        "orphan_exit": [
            *good_proc,
            {**good_proc[2], "pid": 8888, "in_isolated_child": True},
        ],
        "truncated_jsonl_line": [*good_proc, '{"phase": "exit", "pid": '],
        "bool_pid": [
            ({**r, "pid": True} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "bool_counter": [
            ({**r, "observer_failure_count": True} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
        "positive_counter_empty_channels": [
            ({**r, "observer_failure_count": 1} if (r["phase"] == "exit" and r["in_isolated_child"]) else r)
            for r in good_proc
        ],
    }

    for mut_name, mut_proc in proc_mutations.items():
        _, tc_mut, calls_mut = _run_fallback_from_files(
            f"b07_proc_{mut_name}", proc_rows=mut_proc, boundary_rows=good_boundary
        )
        assert tc_mut["status"] == "inconclusive" and tc_mut["conclusive"] is False, (
            f"Vetor {mut_name} deveria gerar fallback inconclusivo: {tc_mut}"
        )
        assert len(calls_mut) == 2, f"Remoção segura de DB conferido deve continuar em {mut_name}"

        # Exercitar os mesmos vetores (quando dict) no bundle E no oráculo `_assert_process_isolation_invariants`!
        dict_rows = [r for r in mut_proc if isinstance(r, dict)]
        malformed_map = {"process_trace": 1} if any(isinstance(r, str) for r in mut_proc) else {}
        cli_res = _make_cli_result_for_bundle(
            process_trace=dict_rows, malformed_trace_lines=malformed_map
        )
        out_dir = tmp_path / f"b07_bundle_out_{mut_name}"
        hist_dir = tmp_path / f"b07_bundle_hist_{mut_name}"
        out_dir.mkdir(parents=True)
        hist_dir.mkdir(parents=True)
        bdir = cli_mod.export_sanitized_evidence_bundle(
            tmp_path / f"b07_bundle_dest_{mut_name}",
            case_name="cli06_deadline",
            run_result=cli_res,
            history_root=hist_dir,
            output_dir=out_dir,
            scenario_requirements={"require_parent_exit": True, "require_child_exit": True},
        )
        summary = json.loads((bdir / "summary.json").read_text(encoding="utf-8"))
        assert summary["bundle_complete"] is False, f"Bundle deveria falhar em {mut_name}"
        with pytest.raises(AssertionError):
            cal_mod._assert_process_isolation_invariants(cli_res, expect_isolated_child=True)

    # Controle positivo só-pai em modo proibido (forbid_child=True) e rejeição de filho indevido:
    parent_only_proc = [r for r in good_proc if not r["in_isolated_child"]]
    eval_parent_only = cli_mod.evaluate_process_trace_integrity(
        parent_only_proc, expect_parent=True, expect_child=False, forbid_child=True
    )
    assert eval_parent_only["integrity_ok"] is True
    eval_forbid_with_child = cli_mod.evaluate_process_trace_integrity(
        good_proc, expect_parent=True, expect_child=False, forbid_child=True
    )
    assert eval_forbid_with_child["integrity_ok"] is False
    assert "unexpected_child_process_event" in eval_forbid_with_child["reasons"]

    # Vetores de fronteira de recurso (mantendo process_trace limpo e DB comprovado):
    # (a) docker_run_attempt sem nome utilizável; (b) docker_run_attempt com outcome indevido;
    # (c) criação incerta: substituir APENAS migrate/ok por migrate/exception.
    for bname, bad_boundary in (
        (
            "docker_run_attempt_bad_name",
            [*good_boundary, {"stage": "sandbox.docker_run_attempt", "outcome": "attempt", "container_name": "eval-disposable-qdrant-"}],
        ),
        (
            "docker_run_attempt_bad_outcome",
            [*good_boundary, {"stage": "sandbox.docker_run_attempt", "outcome": "ok", "container_name": "eval-disposable-qdrant-abc"}],
        ),
        (
            "migrate_exception_uncertain",
            [
                {"stage": "sandbox.create_database_attempt", "outcome": "attempt", "database_name": "eval_ressalvas_ok1"},
                {"stage": "sandbox.migrate", "outcome": "exception", "database_name": "eval_ressalvas_ok1"},
            ],
        ),
    ):
        _, tc_b, calls_b = _run_fallback_from_files(
            f"b07_bound_{bname}", proc_rows=good_proc, boundary_rows=bad_boundary
        )
        assert tc_b["status"] == "inconclusive" and tc_b["conclusive"] is False, (
            f"Vetor {bname} deveria resultar em inconclusivo: {tc_b}"
        )
        assert len(calls_b) == 2

    # Inventário Docker estrito (pai e filho): imagem vazia ou estado vazio (inclusive espaços) rejeitados;
    # listagem vazia legítima preservada.
    with monkeypatch.context() as mp:
        mp.setattr(
            pg_mod,
            "_run_docker",
            lambda *a, **kw: subprocess.CompletedProcess(["docker", "ps"], 0, "", ""),
        )
        assert pg_mod.capture_docker_container_inventory(docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"}) == []

        for bad_line in (
            "abcdef123456\tqdrant-1\t\trunning\n",
            "abcdef123456\tqdrant-1\t   \trunning\n",
            "abcdef123456\tqdrant-1\tqdrant:v1\t\n",
            "abcdef123456\tqdrant-1\tqdrant:v1\t  \n",
        ):
            mp.setattr(
                pg_mod,
                "_run_docker",
                lambda *a, _l=bad_line, **kw: subprocess.CompletedProcess(["docker", "ps"], 0, _l, ""),
            )
            with pytest.raises(pg_mod.BlockedInfrastructureError):
                pg_mod.capture_docker_container_inventory(
                    docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"}
                )

    # No filho (`_capture_during_inventory_safe`): imagem/estado vazios geram observer_error,
    # mas preservam a captura parcial de `daemon` e `pg_dbs_during`!
    child_inv_probe = r"""
import json, subprocess
import sitecustomize

def _fake_sub_run(cmd, *a, **kw):
    if cmd[:2] == ["docker", "ps"]:
        return subprocess.CompletedProcess(cmd, 0, "abcdef123456\tqdrant-1\t   \trunning\n", "")
    if cmd[:2] == ["docker", "info"]:
        return subprocess.CompletedProcess(cmd, 0, "DAEMON-OK\t27.3.1\n", "")
    raise AssertionError(cmd)

sitecustomize.subprocess.run = _fake_sub_run

class _FakeConn:
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def execute(self, q):
        return type("R", (), {"fetchall": lambda self: [("postgres",)]})()

class _FakeEngine:
    def connect(self): return _FakeConn()

sitecustomize._capture_during_inventory_safe(_FakeEngine())
print(json.dumps({"done": True}))
"""
    proc_ci, pdir_ci = _run_sitecustomize_probe(
        tmp_path,
        "b07_child_during_inv",
        child_inv_probe,
        cfg_overrides={"expected_daemon_id": "DAEMON-OK", "expected_daemon_version": "27.3.1"},
    )
    assert proc_ci.returncode == 0, proc_ci.stderr
    during_data = json.loads((pdir_ci / "during.json").read_text(encoding="utf-8"))
    assert "docker_during" not in during_data
    assert during_data["daemon"]["daemon_identity_valid"] is True
    assert during_data["pg_dbs_during"] == ["postgres"]
    ci_errs, _ = cli_mod.read_jsonl_records_tolerant(pdir_ci / "obs_err.jsonl")
    assert any(e.get("stage") == "sandbox.during_inventory" for e in ci_errs)


# ---------------------------------------------------------------------------
# B08 — Perfis de ledger, abertura vinculada, contradição de ausência, fases e wire
# ---------------------------------------------------------------------------


def test_repro_b08_profiles_bound_opening_contradiction_phases_and_wire(tmp_path: Path) -> None:
    run_id = "t053-abcdef012345"

    def _export_and_read(
        name: str,
        *,
        profile: Mapping[str, Any],
        ledger_files: Mapping[str, list[dict[str, Any]]] | None = None,
        write_manifest: bool = True,
        wire_trace: list[dict[str, Any]] | None = None,
        boundary_trace: list[dict[str, Any]] | None = None,
        resource_inventory: Mapping[str, Any] | None = None,
    ) -> tuple[dict[str, Any], Path]:
        base = tmp_path / name
        hist = base / "history"
        out = base / "output"
        dest = base / "dest"
        hist.mkdir(parents=True, exist_ok=True)
        out.mkdir(parents=True, exist_ok=True)
        if write_manifest:
            (out / "t053-manifest.json").write_text(
                json.dumps(
                    {
                        "schema": "t053-sanitized-manifest-v1",
                        "run_id": run_id,
                        "authorization_id": cli_mod.AUTHORIZATION_ID,
                        "status": "Bloqueado",
                        "reason_code": "non_candidate_judge_forbidden",
                    }
                ),
                encoding="utf-8",
            )
        if ledger_files:
            for rel, rows in ledger_files.items():
                _write_jsonl(hist / rel, rows)
        res = _make_cli_result_for_bundle(
            wire_trace=wire_trace,
            boundary_trace=boundary_trace,
            stdout_json=(
                {"run_id": run_id, "status": "Bloqueado", "reason_code": "non_candidate_judge_forbidden"}
                if write_manifest
                else None
            ),
        )
        bdir = cli_mod.export_sanitized_evidence_bundle(
            dest,
            case_name="cli08_sol_model",
            run_result=res,
            history_root=hist,
            output_dir=out,
            resource_inventory=resource_inventory,
            scenario_requirements=profile,
        )
        return json.loads((bdir / "summary.json").read_text(encoding="utf-8")), bdir

    valid_opening = {
        "event": "opening",
        "run_id": run_id,
        "authorization_id": cli_mod.AUTHORIZATION_ID,
    }
    valid_bound = [{"stage": "judge_config.from_mapping", "outcome": "ok"}]

    # 1) Perfil sessão aberta sem admissão (perfil real importado de `test_t054_cli_calibracao_r7`):
    s_ok, _ = _export_and_read(
        "b08_open_ok",
        profile=cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION,
        ledger_files={f"run-{run_id}/ledger.jsonl": [valid_opening]},
        boundary_trace=valid_bound,
    )
    assert s_ok["bundle_complete"] is True, s_ok

    # Retirar arquivo ledger -> missing_required_ledger
    s_no_led, _ = _export_and_read(
        "b08_open_no_ledger",
        profile=cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION,
        ledger_files=None,
        boundary_trace=valid_bound,
    )
    assert s_no_led["bundle_complete"] is False
    assert "missing_required_ledger" in s_no_led["incomplete_reasons"]

    # Retirar apenas `opening` -> missing_required_ledger_opening
    s_no_open, _ = _export_and_read(
        "b08_open_no_opening",
        profile=cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION,
        ledger_files={f"run-{run_id}/ledger.jsonl": [{"event": "closed", "run_id": run_id, "authorization_id": cli_mod.AUTHORIZATION_ID}]},
        boundary_trace=valid_bound,
    )
    assert s_no_open["bundle_complete"] is False
    assert "missing_required_ledger_opening" in s_no_open["incomplete_reasons"]

    # Mover `opening` para tentativa vizinha -> missing_required_ledger_opening
    s_sibling, _ = _export_and_read(
        "b08_open_sibling",
        profile=cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION,
        ledger_files={"run-t053-999999999999/ledger.jsonl": [{**valid_opening, "run_id": "t053-999999999999"}]},
        boundary_trace=valid_bound,
    )
    assert s_sibling["bundle_complete"] is False
    assert "missing_required_ledger_opening" in s_sibling["incomplete_reasons"]

    # Adicionar `admitted` -> unexpected_ledger_admitted
    s_adm, _ = _export_and_read(
        "b08_open_admitted",
        profile=cal_mod._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION,
        ledger_files={
            f"run-{run_id}/ledger.jsonl": [
                valid_opening,
                {"event": "admitted", "run_id": run_id, "authorization_id": cli_mod.AUTHORIZATION_ID},
            ]
        },
        boundary_trace=valid_bound,
    )
    assert s_adm["bundle_complete"] is False
    assert "unexpected_ledger_admitted" in s_adm["incomplete_reasons"]

    # 2) Contradição em pré-sessão vazio + colisão com histórico semeado + reconciliadores:
    s_pre_contrad, _ = _export_and_read(
        "b08_pre_contrad",
        profile=cal_mod._SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY,
        ledger_files={f"run-{run_id}/ledger.jsonl": [valid_opening]},
    )
    assert s_pre_contrad["bundle_complete"] is False
    assert "unexpected_present_artifact:ledger" in s_pre_contrad["incomplete_reasons"]

    s_collision_ok, _ = _export_and_read(
        "b08_collision_ok",
        profile=cal_mod._SCENARIO_REQ_OUTPUT_DIR_COLLISION_SEEDED_HISTORY,
        ledger_files={"run-t053-000000000001/ledger.jsonl": [{"event": "opening", "run_id": "t053-000000000001", "authorization_id": cli_mod.AUTHORIZATION_ID}]},
        write_manifest=False,
        boundary_trace=[{"stage": "launcher.uncaught_exception", "outcome": "exception", "sanitized_code": "output_dir_already_exists"}],
    )
    assert s_collision_ok["bundle_complete"] is True, s_collision_ok

    s_rec_empty_bad, _ = _export_and_read(
        "b08_rec_empty_bad",
        profile=cal_mod._SCENARIO_REQ_RECONCILE_EMPTY_HISTORY,
        ledger_files={f"run-{run_id}/ledger.jsonl": [valid_opening]},
    )
    assert "unexpected_present_artifact:ledger" in s_rec_empty_bad["incomplete_reasons"]

    s_rec_with_ok, _ = _export_and_read(
        "b08_rec_with_ok",
        profile=cal_mod._SCENARIO_REQ_RECONCILE_WITH_LEDGER,
        ledger_files={f"run-{run_id}/ledger.jsonl": [valid_opening]},
    )
    assert s_rec_with_ok["bundle_complete"] is True

    # 3) Fases de inventário: ausente, não-lista, lista com item inválido, lista mista, `[]` válido:
    inv_profile = {
        "require_parent_exit": True,
        "require_child_exit": True,
        "require_resource_inventory": True,
        "required_inventory_phases": ["docker_during", "pg_dbs_during"],
    }
    s_empty_ok, _ = _export_and_read(
        "b08_inv_empty_valid",
        profile=inv_profile,
        write_manifest=False,
        resource_inventory={"docker_during": [], "pg_dbs_during": []},
    )
    assert s_empty_ok["bundle_complete"] is True

    s_none, _ = _export_and_read(
        "b08_inv_non_list",
        profile=inv_profile,
        write_manifest=False,
        resource_inventory={"docker_during": None, "pg_dbs_during": "postgres"},
    )
    assert s_none["bundle_complete"] is False
    assert "invalid_inventory_phase:docker_during" in s_none["incomplete_reasons"]
    assert "invalid_inventory_phase:pg_dbs_during" in s_none["incomplete_reasons"]

    s_mixed, bdir_mixed = _export_and_read(
        "b08_inv_mixed",
        profile=inv_profile,
        write_manifest=False,
        resource_inventory={
            "docker_during": [
                {"id": "abcdef123456", "name": "ok-1", "image": "qdrant:v1", "state": "running"},
                {"bad": 1},
            ],
            "pg_dbs_during": ["postgres", "invalid db!"],
        },
    )
    assert s_mixed["bundle_complete"] is False
    assert "filtered_inventory_phase:docker_during" in s_mixed["incomplete_reasons"]
    assert "filtered_inventory_phase:pg_dbs_during" in s_mixed["incomplete_reasons"]
    saved_inv = json.loads((bdir_mixed / "resource_inventory.json").read_text(encoding="utf-8"))
    assert len(saved_inv["docker_during"]) == 1  # projeção parcial preservada para diagnóstico
    assert saved_inv["pg_dbs_during"] == ["postgres"]

    # 4) Wire trace estrutural: `{}` de chaves alheias e linha parcial junto de linha válida.
    wire_profile = {"require_parent_exit": True, "require_child_exit": True, "require_wire_trace": True}
    s_wire_empty_obj, _ = _export_and_read(
        "b08_wire_unrelated",
        profile=wire_profile,
        write_manifest=False,
        wire_trace=[{"unrelated_key": "value"}],
    )
    assert s_wire_empty_obj["bundle_complete"] is False
    assert "invalid_wire_trace_records" in s_wire_empty_obj["incomplete_reasons"]
    assert "missing_required_wire_trace" in s_wire_empty_obj["incomplete_reasons"]

    valid_wire_row = {
        "transport": "sync",
        "method": "POST",
        "host": "openrouter.ai",
        "path": "/api/v1/chat/completions",
    }
    s_wire_mixed, _ = _export_and_read(
        "b08_wire_mixed",
        profile=wire_profile,
        write_manifest=False,
        wire_trace=[valid_wire_row, {"transport": "sync", "method": "POST"}],
    )
    assert s_wire_mixed["valid_wire_trace_count"] == 1
    assert s_wire_mixed["bundle_complete"] is False
    assert "invalid_wire_trace_records" in s_wire_mixed["incomplete_reasons"]
    assert "missing_required_wire_trace" not in s_wire_mixed["incomplete_reasons"]


# ---------------------------------------------------------------------------
# B09 — Erro neutro em _run_docker, idempotência container_id, digest durável e OpenRouter
# ---------------------------------------------------------------------------


def test_repro_b09_neutral_docker_error_idempotency_daemon_digest_and_openrouter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # 1) `_run_docker`: `__cause__ is None`, `__context__ is None` em FileNotFoundError e TimeoutExpired,
    #    sem contexto externo, sob RuntimeError com sentinela e sob TimeoutExpired com sentinela no argv.
    outer_secret = "B09_OUTER_SECRET_TOKEN_999"
    inner_secret = "B09_INNER_ARGV_SECRET_777"

    def _check_chain_clean(exc: BaseException) -> None:
        assert exc.__cause__ is None
        assert exc.__context__ is None
        assert outer_secret not in str(exc)
        assert inner_secret not in str(exc)

    for inner_kind in ("missing", "timeout"):
        def _fake_run(cmd: list[str], *a: Any, _k=inner_kind, **kw: Any) -> Any:
            if _k == "missing":
                raise FileNotFoundError(f"docker not found {inner_secret}")
            raise subprocess.TimeoutExpired(cmd=["docker", "run", inner_secret], timeout=1.0)

        with monkeypatch.context() as mp:
            mp.setattr(pg_mod.subprocess, "run", _fake_run)
            # (a) Sem erro externo
            with pytest.raises(pg_mod.BlockedInfrastructureError) as c0:
                pg_mod._run_docker(["ps", "-q"])
            _check_chain_clean(c0.value)

            # (b) Dentro de except RuntimeError com sentinela
            try:
                raise RuntimeError(f"outer_err_{outer_secret}")
            except RuntimeError:
                with pytest.raises(pg_mod.BlockedInfrastructureError) as c1:
                    pg_mod._run_docker(["ps", "-q"])
                _check_chain_clean(c1.value)

            # (c) Dentro de except TimeoutExpired com sentinela no argv
            try:
                raise subprocess.TimeoutExpired(cmd=["docker", outer_secret], timeout=1.0)
            except subprocess.TimeoutExpired:
                with pytest.raises(pg_mod.BlockedInfrastructureError) as c2:
                    pg_mod._run_docker(["ps", "-q"])
                _check_chain_clean(c2.value)

            # Controle de caller: erro ativo original sobrevive por identidade após falha auxiliar.
            orig_caller_err = ValueError("caller_active_err")
            with pytest.raises(ValueError) as caught_caller:
                try:
                    raise orig_caller_err
                except ValueError:
                    try:
                        pg_mod._run_docker(["ps", "-q"])
                    except pg_mod.BlockedInfrastructureError as aux:
                        _check_chain_clean(aux)
                    raise
            assert caught_caller.value is orig_caller_err

    # Controle negativo: limpar __context__ ANTES do primeiro raise deixaria o contexto externo vazar!
    try:
        raise RuntimeError(outer_secret)
    except RuntimeError:
        try:
            bad_err = pg_mod.BlockedInfrastructureError("neutral")
            bad_err.__context__ = None
            raise bad_err from None
        except pg_mod.BlockedInfrastructureError as leaked:
            assert leaked.__context__ is not None, "Python preenche __context__ no primeiro raise dentro de except"

    # 2) Idempotência estrita em `removal.container_id` com espaço inicial e após exportação em disco.
    raw_admin_rep = {
        "schema": "t054-r7-admin-teardown-v1",
        "admin_container_name": "t054-r7-pg-admin-0123456789ab",
        "admin_container_id": "abcdef1234567890",
        "removal": {
            "status": "removed",
            "conclusive": True,
            "existed": True,
            "removed": True,
            "checked_by_id": True,
            "checked_by_name": True,
            "container_id": " abcdef1234567890",
        },
        "pre_existing_foreign": [
            {"id": "111111111111", "name": "foreign-alpha", "image": "postgres:17", "state": "running"},
            {"id": "222222222222", "name": "foreign-beta", "image": "qdrant:v1", "state": "running"},
        ],
    }
    p1 = pg_mod.sanitize_admin_teardown_report(raw_admin_rep)
    p2 = pg_mod.sanitize_admin_teardown_report(p1)
    assert p1["removal"]["container_id"] == "abcdef123456"
    assert p2 == p1
    exported_path = pg_mod.export_admin_teardown_report(
        raw_admin_rep, target_dir=tmp_path / "b09_admin_exp", require_destination=True
    )
    assert exported_path is not None
    reloaded = json.loads(exported_path.read_text(encoding="utf-8"))
    assert reloaded["removal"]["container_id"] == "abcdef123456"
    assert pg_mod.sanitize_admin_teardown_report(reloaded) == reloaded

    # 3) Digest durável do daemon em `resource_inventory.json` (maiúsculas -> minúsculas, fallback SHA-256,
    #    redação, ausência de `daemon_id_prefix` e de ID bruto, e verificação de `during_daemon`).
    raw_daemon_secret = "RAW_DAEMON_ID_SENSITIVE_XYZ"
    expected_sha = hashlib.sha256(raw_daemon_secret.encode("utf-8")).hexdigest()[:12]
    for case_tag, daemon_in, expected_digest in (
        (
            "upper_digest",
            {
                "daemon_id_sha256_prefix": "ABCDEF012345",
                "daemon_id_prefix": "LEGACY_PREFIX_SHOULD_VANISH",
                "daemon_id": raw_daemon_secret,
                "server_version": "27.3.1",
            },
            "abcdef012345",
        ),
        (
            "fallback_raw_id",
            {
                "daemon_id_prefix": "LEGACY_PREFIX_SHOULD_VANISH",
                "daemon_id": raw_daemon_secret,
                "server_version": "27.3.1",
            },
            expected_sha,
        ),
        (
            "redacted",
            {
                "daemon_id_prefix": "LEGACY_PREFIX_SHOULD_VANISH",
                "daemon_id": "unknown",
                "server_version": "27.3.1",
            },
            "[REDACTED_DAEMON_DIGEST]",
        ),
    ):
        bdir = cli_mod.export_sanitized_evidence_bundle(
            tmp_path / f"b09_inv_{case_tag}",
            case_name="cli01_dispatch_real",
            run_result=_make_cli_result_for_bundle(),
            history_root=tmp_path / f"b09_h_{case_tag}",
            output_dir=tmp_path / f"b09_o_{case_tag}",
            resource_inventory={
                "private_postgres_admin": {"daemon": daemon_in},
                "during_daemon": {"daemon_id_sha256_prefix": "123456abcdef", "server_version": "27.3.1"},
                "docker_during": [],
            },
        )
        inv_text = (bdir / "resource_inventory.json").read_text(encoding="utf-8")
        inv_json = json.loads(inv_text)
        assert inv_json["private_postgres_admin"]["daemon"]["daemon_id_sha256_prefix"] == expected_digest
        assert "daemon_id_prefix" not in inv_json["private_postgres_admin"]["daemon"]
        assert "LEGACY_PREFIX_SHOULD_VANISH" not in inv_text
        assert raw_daemon_secret not in inv_text
        assert inv_json["during_daemon"]["daemon_id_sha256_prefix"] == "123456abcdef"

    # 4) Projeção OpenRouter em duas fronteiras (filho -> disco -> pai vs pai direto):
    or_probe = r"""
import json, httpx
payloads = [
    {"model": "deepseek/deepseek-v4.1-flash-1017", "provider": {"only": "SECRET_SCALAR_PROV", "order": 123, "data_collection": ["deny"]}},
    {"model": "deepseek/deepseek-v4.1-flash-1017", "provider": {"only": ["sail-research/fp4/us"], "data_collection": "deny"}},
    {"model": "deepseek/deepseek-v4.1-flash-1017", "provider": {"data_collection": None}},
    {"model": "deepseek/deepseek-v4.1-flash-1017", "provider": {"data_collection": "SECRET_ENUM"}},
    {"model": "deepseek/deepseek-v4.1-flash-1017", "provider": {"zdr": True}},
]
with httpx.Client() as c:
    for p in payloads:
        r = c.post("https://openrouter.ai/api/v1/chat/completions", json=p)
        assert r.status_code == 200
print(json.dumps({"sent": len(payloads)}))
"""
    proc_or, pdir_or = _run_sitecustomize_probe(
        tmp_path,
        "b09_openrouter_parity",
        or_probe,
        cfg_overrides={"install_synthetic_wire": True, "wire_mode": "calibration_e2e"},
    )
    assert proc_or.returncode == 0, proc_or.stderr
    or_obs_errs, _ = cli_mod.read_jsonl_records_tolerant(pdir_or / "obs_err.jsonl")
    assert or_obs_errs == [], f"Não deve haver observer_errors em formatos OpenRouter: {or_obs_errs}"
    tmp_wire_raw = (pdir_or / "wire.jsonl").read_text(encoding="utf-8")
    assert "SECRET_SCALAR_PROV" not in tmp_wire_raw
    assert "SECRET_ENUM" not in tmp_wire_raw
    tmp_wire_rows, wire_bad = cli_mod.read_jsonl_records_tolerant(pdir_or / "wire.jsonl")
    assert wire_bad == 0 and len(tmp_wire_rows) == 5

    # Comparar projeção durável do bundle com projeção direta no pai sobre as mesmas entradas brutas!
    bdir_or = cli_mod.export_sanitized_evidence_bundle(
        tmp_path / "b09_or_bundle",
        case_name="cli01_dispatch_real",
        run_result=_make_cli_result_for_bundle(wire_trace=tmp_wire_rows),
        history_root=tmp_path / "b09_or_h",
        output_dir=tmp_path / "b09_or_o",
    )
    durable_wire_rows, dur_bad = cli_mod.read_jsonl_records_tolerant(bdir_or / "wire_trace.jsonl")
    assert dur_bad == 0 and len(durable_wire_rows) == 5

    raw_provider_inputs = [
        {"only": "SECRET_SCALAR_PROV", "order": 123, "data_collection": ["deny"]},
        {"only": ["sail-research/fp4/us"], "data_collection": "deny"},
        {"data_collection": None},
        {"data_collection": "SECRET_ENUM"},
        {"zdr": True},
    ]
    expected_providers = [
        {"only": "[INVALID_PROVIDER_LIST_FORMAT]", "order": "[INVALID_PROVIDER_LIST_FORMAT]", "data_collection": "[NON_STRING:list]"},
        {"only": ["sail-research/fp4/us"], "data_collection": "deny"},
        {"data_collection": "[NON_STRING:NoneType]"},
        {"data_collection": "[REDACTED_INVALID_ENUM]"},
        {"zdr": True},
    ]
    for idx, (raw_p, exp_p) in enumerate(zip(raw_provider_inputs, expected_providers, strict=True)):
        direct_parent = cli_mod.sanitize_wire_record(
            {
                "transport": "sync",
                "method": "POST",
                "host": "openrouter.ai",
                "path": "/api/v1/chat/completions",
                "provider": raw_p,
            }
        )
        assert tmp_wire_rows[idx]["provider"] == exp_p
        assert durable_wire_rows[idx]["provider"] == exp_p
        assert direct_parent["provider"] == exp_p


# ---------------------------------------------------------------------------
# B10-2 e B10-3 — Vínculo simétrico run_id->manifesto e identidade de objeto + mutação
# ---------------------------------------------------------------------------


def test_repro_b10_2_and_b10_3_manifest_binding_and_object_identity_mutation(
    tmp_path: Path,
) -> None:
    # 1) B10-2: vínculo simétrico baseline + actual com `output_dir / "t053-manifest.json"`
    def _make_attempt(
        dirname: str,
        run_id: str,
        *,
        manifest_name: str = "t053-manifest.json",
        manifest_overrides: Mapping[str, Any] | None = None,
        stdout_overrides: Mapping[str, Any] | None = None,
        symlink_outside: bool = False,
    ) -> tuple[Path, dict[str, Any]]:
        out_dir = tmp_path / dirname
        out_dir.mkdir(parents=True, exist_ok=True)
        m_payload: dict[str, Any] = {
            "run_id": run_id,
            "authorization_id": cli_mod.AUTHORIZATION_ID,
            "status": "Bloqueado",
            "reason_code": "calibration_execution_blocked",
        }
        if manifest_overrides:
            for k, v in manifest_overrides.items():
                if v is None:
                    m_payload.pop(k, None)
                else:
                    m_payload[k] = v
        if symlink_outside:
            ext_file = tmp_path / f"outside_{dirname}.json"
            ext_file.write_text(json.dumps(m_payload), encoding="utf-8")
            mpath = out_dir / manifest_name
            mpath.symlink_to(ext_file)
        else:
            mpath = out_dir / manifest_name
            mpath.write_text(json.dumps(m_payload), encoding="utf-8")
        s_payload: dict[str, Any] = {
            "run_id": run_id,
            "authorization_id": cli_mod.AUTHORIZATION_ID,
            "status": "Bloqueado",
            "reason_code": "calibration_execution_blocked",
            "manifest_path": str(mpath),
        }
        if stdout_overrides:
            for k, v in stdout_overrides.items():
                if v is None:
                    s_payload.pop(k, None)
                else:
                    s_payload[k] = v
        return out_dir, s_payload

    d_base, j_base = _make_attempt("b10_base_ok", "t053-111111111111")
    d_act, j_act = _make_attempt("b10_act_ok", "t053-222222222222")
    cal_mod._assert_cli_json_stable_equivalence(
        j_act, j_base, actual_output_dir=d_act, baseline_output_dir=d_base
    )

    # Mutações (cada uma deve falhar com AssertionError — tanto no actual quanto no baseline!)
    bad_variants = [
        ("wrong_basename", _make_attempt("b10_m1", "t053-333333333333", manifest_name="fake.json")),
        ("symlink_outside", _make_attempt("b10_m2", "t053-333333333334", symlink_outside=True)),
        ("other_attempt_path", (tmp_path / "b10_m3_empty", {**j_act, "manifest_path": str(d_base / "t053-manifest.json")})),
        ("missing_status", _make_attempt("b10_m4", "t053-333333333335", manifest_overrides={"status": None})),
        ("mismatched_run_id", _make_attempt("b10_m5", "t053-333333333336", manifest_overrides={"run_id": "t053-aaaaaaaaaaaa"})),
        ("mismatched_auth", _make_attempt("b10_m6", "t053-333333333337", manifest_overrides={"authorization_id": "T-999"})),
        ("mismatched_reason", _make_attempt("b10_m7", "t053-333333333338", manifest_overrides={"reason_code": "ok"})),
        ("repeated_run_id", _make_attempt("b10_m8", "t053-111111111111")),
    ]
    (tmp_path / "b10_m3_empty").mkdir(parents=True, exist_ok=True)
    for label, (d_bad, j_bad) in bad_variants:
        with pytest.raises(AssertionError, match=r".+"):
            cal_mod._assert_cli_json_stable_equivalence(
                j_bad, j_base, actual_output_dir=d_bad, baseline_output_dir=d_base
            )
        if label != "repeated_run_id":
            # Invalidar SOMENTE a baseline deve falhar igualmente!
            with pytest.raises(AssertionError, match=r".+"):
                cal_mod._assert_cli_json_stable_equivalence(
                    j_act, j_bad, actual_output_dir=d_act, baseline_output_dir=d_bad
                )

    # 2) B10-3: Identidade única (`len(created) == 1 and observed is created[0]`) nos 4 tipos
    #    + canais `file` / `stderr_fallback` separados para prep/write em calibration_e2e e gemini_timeout.
    modes = (
        ("clean", {}, None),
        (
            "prep_file",
            {
                "inject_observer_prep_failure": True,
                "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
            },
            "file",
        ),
        (
            "write_file",
            {
                "inject_observer_write_failure": True,
                "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
            },
            "file",
        ),
        (
            "write_stderr",
            {
                "inject_observer_write_failure": True,
                "inject_observer_error_channel_failure": True,
                "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"],
            },
            "stderr_fallback",
        ),
    )

    e2e_identity_probe = (
        "import json, httpx\n"
        "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
        f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
        f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
        "c_cfg, c_exc, c_resp = [], [], []\n"
        "o_cfg = EvalJudgeConfig.__init__\n"
        "EvalJudgeConfig.__init__ = lambda self, *a, **kw: (o_cfg(self, *a, **kw), c_cfg.append(self))[0]\n"
        "o_exc = EvalConfigError.__init__\n"
        "EvalConfigError.__init__ = lambda self, *a, **kw: (o_exc(self, *a, **kw), c_exc.append(self))[0]\n"
        "o_resp = httpx.Response.__init__\n"
        "httpx.Response.__init__ = lambda self, *a, **kw: (o_resp(self, *a, **kw), c_resp.append(self))[0]\n"
        "base_env = {\n"
        "    'EVAL_JUDGE_MODEL': DEEPSEEK_MODEL,\n"
        "    'EVAL_JUDGE_ENDPOINT_SLUG': DEEPSEEK_ENDPOINT,\n"
        "    'EVAL_JUDGE_MAX_TOKENS': '2048',\n"
        "    'EVAL_JUDGE_MAX_CALLS': '48',\n"
        "    'EVAL_JUDGE_TIMEOUT_SECONDS': '60',\n"
        "    'OPENROUTER_API_KEY': 'T054-SYNTH-KEY',\n"
        "    'EMBEDDING_MODEL': 'gemini-embedding-2',\n"
        "    'EMBEDDING_DIM': '3072',\n"
        "    'EMBEDDING_FORMAT_VERSION': 'fmt-v1',\n"
        "}\n"
        "c_exc.clear()\n"
        "try:\n"
        "    EvalJudgeConfig.from_mapping(dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug'))\n"
        "except EvalConfigError as e:\n"
        "    exc_ok = (len(c_exc) == 1 and e is c_exc[0])\n"
        "c_cfg.clear()\n"
        "cfg = EvalJudgeConfig.from_mapping(base_env)\n"
        "cfg_ok = (len(c_cfg) == 1 and cfg is c_cfg[0])\n"
        "with httpx.Client() as c:\n"
        "    c_resp.clear()\n"
        "    r = c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': DEEPSEEK_MODEL, 'provider': {'only': ['sail-research/fp4/us'], 'zdr': True}})\n"
        "    resp_ok = (len(c_resp) == 1 and r is c_resp[0])\n"
        "print(json.dumps({'exc_ok': exc_ok, 'cfg_ok': cfg_ok, 'resp_ok': resp_ok, 'provider_model': cfg.provider_model}))\n"
    )
    timeout_identity_probe = (
        "import json, httpx\n"
        "c_to = []\n"
        "o_to = httpx.ReadTimeout.__init__\n"
        "httpx.ReadTimeout.__init__ = lambda self, *a, **kw: (o_to(self, *a, **kw), c_to.append(self))[0]\n"
        "with httpx.Client() as c:\n"
        "    c_to.clear()\n"
        "    try:\n"
        "        c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent', json={'contents': [{'parts': [{'text': 'hi'}]}]})\n"
        "    except httpx.ReadTimeout as e:\n"
        "        to_ok = (len(c_to) == 1 and e is c_to[0])\n"
        "print(json.dumps({'to_ok': to_ok}))\n"
    )

    for label, extra_cfg, exp_ch in modes:
        p1, d1 = _run_sitecustomize_probe(
            tmp_path,
            f"b10_e2e_{label}",
            e2e_identity_probe,
            cfg_overrides={"install_synthetic_wire": True, "wire_mode": "calibration_e2e", **extra_cfg},
        )
        assert p1.returncode == 0, p1.stderr
        out1 = json.loads(p1.stdout.strip().splitlines()[-1])
        assert out1 == {"exc_ok": True, "cfg_ok": True, "resp_ok": True, "provider_model": DEEPSEEK_PROVIDER_MODEL}
        errs1 = [
            *cli_mod.read_jsonl_records_tolerant(d1 / "obs_err.jsonl")[0],
            *cli_mod._parse_stderr_observer_errors(p1.stderr or ""),
        ]
        if exp_ch is None:
            assert errs1 == []
        else:
            sc1 = {(e.get("stage"), e.get("channel")) for e in errs1}
            assert ("judge_config.from_mapping", exp_ch) in sc1
            assert ("wire_trace", exp_ch) in sc1

        p2, d2 = _run_sitecustomize_probe(
            tmp_path,
            f"b10_to_{label}",
            timeout_identity_probe,
            cfg_overrides={"install_synthetic_wire": True, "wire_mode": "gemini_timeout", **extra_cfg},
        )
        assert p2.returncode == 0, p2.stderr
        out2 = json.loads(p2.stdout.strip().splitlines()[-1])
        assert out2 == {"to_ok": True}
        errs2 = [
            *cli_mod.read_jsonl_records_tolerant(d2 / "obs_err.jsonl")[0],
            *cli_mod._parse_stderr_observer_errors(p2.stderr or ""),
        ]
        if exp_ch is None:
            assert errs2 == []
            assert (d2 / "wire.jsonl").read_text(encoding="utf-8").strip()
        else:
            sc2 = {(e.get("stage"), e.get("channel")) for e in errs2}
            assert ("wire_trace", exp_ch) in sc2

    # 3) Controles de mutação (B10-3) usando o MESMO oráculo `_assert_single_created_identity`
    #    para todos os 4 tipos: clone criado depois E clone pré-criado antes da chamada devem falhar!
    valid_env_map = {
        "EVAL_JUDGE_MODEL": DEEPSEEK_MODEL,
        "EVAL_JUDGE_ENDPOINT_SLUG": DEEPSEEK_ENDPOINT,
        "EVAL_JUDGE_MAX_TOKENS": "2048",
        "EVAL_JUDGE_MAX_CALLS": "48",
        "EVAL_JUDGE_TIMEOUT_SECONDS": "60",
        "OPENROUTER_API_KEY": "T054-SYNTH-KEY",
        "EMBEDDING_MODEL": "gemini-embedding-2",
        "EMBEDDING_DIM": "3072",
        "EMBEDDING_FORMAT_VERSION": "fmt-v1",
    }
    pre_cfg = EvalJudgeConfig.from_mapping(valid_env_map)
    pre_exc = EvalConfigError("EVAL_JUDGE_ENDPOINT_SLUG inválido")
    pre_resp = httpx.Response(200, json={"ok": True})
    pre_to = httpx.ReadTimeout("timeout")

    # (a) EvalJudgeConfig
    created_cfg = [EvalJudgeConfig.from_mapping(valid_env_map)]
    cal_mod._assert_single_created_identity(created_cfg, created_cfg[0], label="EvalJudgeConfig")
    clone_cfg = EvalJudgeConfig.from_mapping(valid_env_map)
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity([created_cfg[0], clone_cfg], clone_cfg, label="EvalJudgeConfig_post_clone")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity(created_cfg, pre_cfg, label="EvalJudgeConfig_pre_clone")

    # (b) EvalConfigError
    created_exc = [EvalConfigError("EVAL_JUDGE_ENDPOINT_SLUG inválido")]
    cal_mod._assert_single_created_identity(created_exc, created_exc[0], label="EvalConfigError")
    clone_exc = EvalConfigError("EVAL_JUDGE_ENDPOINT_SLUG inválido")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity([created_exc[0], clone_exc], clone_exc, label="EvalConfigError_post_clone")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity(created_exc, pre_exc, label="EvalConfigError_pre_clone")

    # (c) httpx.Response
    created_resp = [httpx.Response(200, json={"ok": True})]
    cal_mod._assert_single_created_identity(created_resp, created_resp[0], label="httpx.Response")
    clone_resp = httpx.Response(200, json={"ok": True})
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity([created_resp[0], clone_resp], clone_resp, label="httpx.Response_post_clone")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity(created_resp, pre_resp, label="httpx.Response_pre_clone")

    # (d) httpx.ReadTimeout
    created_to = [httpx.ReadTimeout("timeout")]
    cal_mod._assert_single_created_identity(created_to, created_to[0], label="httpx.ReadTimeout")
    clone_to = httpx.ReadTimeout("timeout")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity([created_to[0], clone_to], clone_to, label="httpx.ReadTimeout_post_clone")
    with pytest.raises(AssertionError):
        cal_mod._assert_single_created_identity(created_to, pre_to, label="httpx.ReadTimeout_pre_clone")
