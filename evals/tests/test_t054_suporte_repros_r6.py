"""Repros offline isolados exclusivos do suporte T-054 r6 (B02 e B05–B10).

ESCOPO E REGRAS:
- Exercita exclusivamente funções reais dos módulos r6 (`t054_postgres_support_r6`,
  `t054_cli_support_r6` e helpers de `test_t054_cli_calibracao_r6`) com controles
  adversariais que falhariam sem a proteção correspondente.
- Não executa focal CLI-01–08, casos congelados, containers/daemons Docker reais,
  PostgreSQL/Qdrant reais nem APIs pagas.
- Dublês existem estritamente neste arquivo de teste para simular fronteiras de
  processo/daemon/engine offline.
"""
from __future__ import annotations

import ast
from dataclasses import fields as dataclass_fields
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
from typing import Any

import pytest

from evals.deepseek_judge import DEEPSEEK_ENDPOINT as PROD_DEEPSEEK_ENDPOINT
from evals.deepseek_judge import DEEPSEEK_MODEL as PROD_DEEPSEEK_MODEL
from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig
from evals.tests.t053_financeiro_fixtures import (
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_PROVIDER_MODEL,
)
from evals.tests import t054_cli_support_r6 as cli_r6
from evals.tests import t054_postgres_support_r6 as pg_r6
from evals.tests import test_t054_cli_calibracao_r6 as cal_r6


def _make_dummy_admin(
    *,
    daemon_id: str = "DAEMON-R6-LOCAL-0001",
    server_version: str = "27.5.1",
) -> pg_r6.PrivatePostgresAdmin:
    return pg_r6.PrivatePostgresAdmin(
        container_name="t054-r6-pg-admin-0123456789ab",
        container_id="abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
        host="127.0.0.1",
        port=55432,
        database="t054_r6_admin_0123456789ab",
        user="t054_r6_user_0123456789ab",
        password="t054-r6-pg-synth-password",
        owner_token="0123456789ab",
        docker_env={
            "DOCKER_HOST": "unix:///var/run/docker.sock",
            "DOCKER_CONFIG": "/tmp/t054_r6_dummy_cfg",
            "HOME": "/tmp/t054_r6_dummy_cfg",
        },
        daemon_metadata={
            "daemon_id": daemon_id,
            "daemon_id_sha256_prefix": pg_r6._compute_daemon_id_digest(daemon_id),
            "server_version": server_version,
            "docker_host_scheme": "unix",
            "docker_host_is_local": "true",
            "docker_config_isolated": "true",
        },
    )


def _complete_trace_integrity(**overrides: Any) -> dict[str, Any]:
    base = {
        "boundary_trace_exists": True,
        "boundary_malformed_lines": 0,
        "boundary_invalid_records": 0,
        "total_malformed_lines": 0,
        "observer_error_count": 0,
        "stderr_observer_error_count": 0,
        "process_trace_exists": True,
        "process_exit_present": True,
        "process_exit_counter_valid": True,
        "process_exit_observer_failure_count": 0,
        "sandbox_absence_proven": False,
    }
    base.update(overrides)
    return base


def _write_fake_docker_script(bin_dir: Path, log_path: Path, body: str) -> Path:
    bin_dir.mkdir(parents=True, exist_ok=True)
    script = bin_dir / "docker"
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, pathlib, sys\n"
        f"LOG = pathlib.Path({str(log_path)!r})\n"
        "with LOG.open('a', encoding='utf-8') as f:\n"
        "    f.write(json.dumps(sys.argv[1:]) + '\\n')\n"
        + body,
        encoding="utf-8",
    )
    script.chmod(script.stat().st_mode | stat.S_IXUSR)
    return script


# ---------------------------------------------------------------------------
# B02 — Par daemon ID+versão obrigatório antes de sentinelas, rollbacks,
# remove, PG destrutivo e docker rm do runner real; CLI-04 real exige filho
# ---------------------------------------------------------------------------


def test_repro_b02_daemon_id_and_version_pair_required_everywhere(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = _make_dummy_admin()
    docker_env = dict(admin.docker_env)

    # 1) verify_docker_daemon_identity exige par completo (rejeita versão vazia/unknown).
    with pytest.raises(pg_r6.BlockedInfrastructureError, match="expected_server_version"):
        pg_r6.verify_docker_daemon_identity(
            docker_env,
            expected_daemon_id=admin.daemon_metadata["daemon_id"],
            expected_server_version="unknown",
        )
    with pytest.raises(pg_r6.BlockedInfrastructureError, match="expected_server_version"):
        pg_r6.verify_docker_daemon_identity(
            docker_env,
            expected_daemon_id=admin.daemon_metadata["daemon_id"],
            expected_server_version="",
        )

    # 2) sentinel_resources_context verifica par ANTES de criar DB/Qdrant (falha antes de qualquer criação).
    db_created: list[str] = []
    qdrant_started: list[str] = []
    with monkeypatch.context() as mp:
        mp.setattr(
            pg_r6,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout="DAEMON-WRONG-ID\t27.5.1\n",
                stderr="",
            ),
        )
        mp.setattr(pg_r6, "_create_sentinel_database", lambda a, db: db_created.append(db))
        mp.setattr(pg_r6, "_start_sentinel_qdrant_container", lambda *a, **kw: qdrant_started.append("x"))
        cleanup_rep: dict[str, Any] = {}
        with pytest.raises(pg_r6.BlockedInfrastructureError, match="divergência de `daemon_id`"):
            with pg_r6.sentinel_resources_context(admin, cleanup_report_out=cleanup_rep):
                pass
        assert db_created == [], "Não pode criar DB sentinela antes de verificar par daemon ID+versão"
        assert qdrant_started == [], "Não pode criar Qdrant sentinela antes de verificar par daemon ID+versão"
        assert cleanup_rep["daemon_verified_before_cleanup"] is False

    # 3) remove_owned_container verifica par ID+versão ANTES de inspecionar/remover.
    with monkeypatch.context() as mp:
        cmds: list[list[str]] = []

        def _fake_mismatch(args: list[str], *, timeout: float = 30.0, docker_env: Any = None) -> subprocess.CompletedProcess[str]:
            cmds.append(list(args))
            return subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout=f"{admin.daemon_metadata['daemon_id']}\t26.0.0-WRONG\n",
                stderr="",
            )

        mp.setattr(pg_r6, "_run_docker", _fake_mismatch)
        with pytest.raises(pg_r6.BlockedInfrastructureError, match="divergência de `ServerVersion`"):
            pg_r6.remove_owned_container(
                admin.container_name,
                expected_token=admin.owner_token,
                docker_env=docker_env,
                expected_daemon_id=admin.daemon_metadata["daemon_id"],
                expected_server_version=admin.daemon_metadata["server_version"],
            )
        assert cmds == [["info", "--format", "{{.ID}}\t{{.ServerVersion}}"]], (
            "Divergência de versão deve abortar antes de docker inspect/rm"
        )

    # 4) Fallback de timeout NUNCA inicia com daemon_ok=True sem par (bloqueia PG/docker destrutivo).
    with monkeypatch.context() as mp:
        sub_calls: list[list[str]] = []
        mp.setattr(
            cli_r6.subprocess,
            "run",
            lambda cmd, **kw: (sub_calls.append(list(cmd)) or subprocess.CompletedProcess(cmd, 0, "", "")),
        )
        tc_missing_pair = cli_r6._cleanup_timed_out_sandbox_resources(
            [{"stage": "sandbox.create_database_attempt", "outcome": "attempt", "database_name": "eval_ressalvas_b02"}],
            docker_env=docker_env,
            admin_container_id=admin.container_id,
            postgres_env=admin.to_validated_env(),
            expected_daemon_id=admin.daemon_metadata["daemon_id"],
            expected_daemon_version=None,
            trace_integrity=_complete_trace_integrity(),
        )
        assert tc_missing_pair["conclusive"] is False
        assert "daemon_identity_pair_missing" in tc_missing_pair["errors"]
        assert tc_missing_pair["identified_databases"][0]["status"] == "inconclusive_daemon_unverified"
        assert sub_calls == [], "Não pode executar DROP DATABASE sem par daemon ID+versão"

    # 5) Proxy no filho (_SITECUSTOMIZE_SOURCE) bloqueia `docker rm` do runner real sob divergência de daemon.
    pdir = tmp_path / "b02_child_rm_guard"
    sdir = pdir / "site"
    sdir.mkdir(parents=True)
    (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    fake_bin = pdir / "bin"
    docker_log = pdir / "docker_calls.jsonl"
    _write_fake_docker_script(
        fake_bin,
        docker_log,
        "if sys.argv[1:2] == ['info']:\n"
        "    print('WRONG-DAEMON-ID\\t27.5.1')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
    )
    bpath = pdir / "boundary.jsonl"
    cpath = pdir / "cfg.json"
    cpath.write_text(
        json.dumps(
            {
                "allow_loopback": False,
                "install_synthetic_wire": False,
                "install_boundary_observer": True,
                "expected_daemon_id": admin.daemon_metadata["daemon_id"],
                "expected_daemon_version": admin.daemon_metadata["server_version"],
                "boundary_trace_path": str(bpath),
                "process_trace_path": str(pdir / "proc.jsonl"),
                "observer_errors_path": str(pdir / "obs.jsonl"),
            }
        ),
        encoding="utf-8",
    )
    penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
    penv["PATH"] = f"{fake_bin}{os.pathsep}{penv.get('PATH', '')}"
    probe = (
        "import json\n"
        "from evals import runner_ressalvas as rr\n"
        "try:\n"
        "    rr._stop_disposable_qdrant_container('eval-disposable-qdrant-b02test')\n"
        "    print(json.dumps({'blocked': False}))\n"
        "except RuntimeError as exc:\n"
        "    print(json.dumps({'blocked': True, 'msg': str(exc)}))\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe, "--_in-isolated-child"],
        cwd=str(pdir),
        env=penv,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    out_obj = json.loads(proc.stdout.strip().splitlines()[-1])
    assert out_obj["blocked"] is True
    logged_cmds = [json.loads(line) for line in docker_log.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert any(c[:1] == ["info"] for c in logged_cmds)
    assert all(c[:1] != ["rm"] for c in logged_cmds), f"docker rm não deveria ter sido delegado: {logged_cmds}"
    boundary_evs = cli_r6.read_jsonl_records(bpath)
    assert any(
        ev.get("stage") == "sandbox.docker_rm_daemon_verify"
        and ev.get("sanitized_code") == "daemon_identity_mismatch"
        for ev in boundary_evs
    )

    # 6) CLI-04 com transporte real exige identidade do daemon no filho (checagem AST em r6).
    src_r6 = Path("evals/tests/test_t054_cli_calibracao_r6.py").read_text(encoding="utf-8")
    tree_r6 = ast.parse(src_r6)
    cli04_real_fn = next(
        n
        for n in ast.walk(tree_r6)
        if isinstance(n, ast.FunctionDef)
        and n.name == "test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport"
    )
    cli04_calls = {
        (c.func.id if isinstance(c.func, ast.Name) else c.func.attr)
        for c in ast.walk(cli04_real_fn)
        if isinstance(c, ast.Call) and isinstance(c.func, (ast.Name, ast.Attribute))
    }
    assert "_assert_during_daemon_identity_verified" in cli04_calls


# ---------------------------------------------------------------------------
# B05 — Método HTTP desconhecido (OPTIONS bruto) nunca vira POST sintético
# e é rejeitado pelo oráculo de prefixo Gemini
# ---------------------------------------------------------------------------


def test_repro_b05_unknown_method_options_never_coerced_to_post(tmp_path: Path) -> None:
    pdir = tmp_path / "b05_options_raw"
    sdir = pdir / "site"
    sdir.mkdir(parents=True)
    (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    wpath = pdir / "wire.jsonl"
    cpath = pdir / "cfg.json"
    cpath.write_text(
        json.dumps(
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "calibration_e2e",
                "install_boundary_observer": True,
                "wire_trace_path": str(wpath),
                "process_trace_path": str(pdir / "proc.jsonl"),
                "observer_errors_path": str(pdir / "obs.jsonl"),
            }
        ),
        encoding="utf-8",
    )
    penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
    probe = (
        "import httpx\n"
        "with httpx.Client() as c:\n"
        "    req = c.build_request(\n"
        "        'OPTIONS',\n"
        "        'https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent',\n"
        "        json={'content': {'parts': [{'text': 'title: T | text: B'}]}},\n"
        "    )\n"
        "    c.send(req)\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe, "--_in-isolated-child"],
        cwd=str(pdir),
        env=penv,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    wire_rows = cli_r6.read_jsonl_records(wpath)
    assert len(wire_rows) == 1
    assert wire_rows[0]["method"] == "[UNKNOWN_HTTP_METHOD]"
    assert wire_rows[0]["method"] != "POST"

    # Sanitização durável preserva o marcador (nunca converte para POST).
    san = cli_r6.sanitize_wire_record(wire_rows[0])
    assert san["method"] == "[UNKNOWN_HTTP_METHOD]"

    # Oráculo real rejeita o registro OPTIONS observado, enquanto controle com POST passa.
    observed_wire = dict(wire_rows[0])
    observed_wire["admitted_count_before_response"] = 1
    observed_wire["last_admitted_call_id"] = "call-b05-1"
    observed_wire["last_admitted_operation"] = "gemini_embedding_document"
    admitted = [{"call_id": "call-b05-1", "operation": "gemini_embedding_document", "provider": "gemini"}]

    with pytest.raises(AssertionError, match="!= 'POST'"):
        cal_r6._assert_gemini_prefix_exclusivity([observed_wire], admitted, context_label="B05-OPTIONS")

    control_post = dict(observed_wire, method="POST")
    cal_r6._assert_gemini_prefix_exclusivity([control_post], admitted, context_label="B05-POST-CONTROL")


# ---------------------------------------------------------------------------
# B06 — Falha no bootstrap antes do yield exporta rollback parcial admin
# com escrita confirmada preservando erro ativo; schema conserva campos sentinel
# ---------------------------------------------------------------------------


def test_repro_b06_bootstrap_failure_exports_rollback_and_preserves_sentinel_schema(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = _make_dummy_admin()
    cid = admin.container_id
    evidence_dir = tmp_path / "b06_admin_evidence"
    removed_flag = {"done": False}
    owner_token_seen: dict[str, str] = {}

    def _fake_bootstrap_fail_docker(
        args: list[str], *, timeout: float = 30.0, docker_env: Any = None
    ) -> subprocess.CompletedProcess[str]:
        sub = args[0] if args else ""
        if sub == "info":
            return subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout=f"{admin.daemon_metadata['daemon_id']}\t{admin.daemon_metadata['server_version']}\n",
                stderr="",
            )
        if sub == "ps":
            return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")
        if sub == "run":
            for item in args:
                if isinstance(item, str) and item.startswith(f"{pg_r6.TOKEN_LABEL_KEY}="):
                    owner_token_seen["token"] = item.split("=", 1)[1]
            return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout=f"{cid}\n", stderr="")
        if sub == "port":
            # Falha controlada no bootstrap ANTES do yield!
            return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="port error")
        if sub == "inspect":
            if not removed_flag["done"]:
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{cid}\t{pg_r6.OWNER_LABEL_VALUE}\t{owner_token_seen['token']}\n",
                    stderr="",
                )
            return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="")
        if sub == "rm":
            removed_flag["done"] = True
            return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout=cid, stderr="")
        return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")

    with monkeypatch.context() as mp:
        mp.setattr(pg_r6, "_run_docker", _fake_bootstrap_fail_docker)
        mp.setattr(pg_r6, "ensure_local_docker_images", lambda *a, **kw: None)
        mp.setenv("DOCKER_HOST", "unix:///var/run/docker.sock")

        teardown_out: dict[str, Any] = {}
        with pytest.raises(pg_r6.BlockedInfrastructureError, match="porta loopback") as caught:
            with pg_r6.private_postgres_admin_context(
                teardown_report_out=teardown_out,
                teardown_evidence_dir=evidence_dir,
            ):
                raise AssertionError("Não deve alcançar o yield quando bootstrap falha")

        assert isinstance(caught.value, pg_r6.BlockedInfrastructureError)
        assert teardown_out.get("bootstrap_failed") is True
        assert teardown_out.get("durable_export_confirmed") is True
        assert teardown_out.get("removal", {}).get("status") == "removed"
        exported_name = teardown_out.get("durable_export_filename")
        assert exported_name and (evidence_dir / exported_name).is_file()
        persisted = json.loads((evidence_dir / exported_name).read_text(encoding="utf-8"))
        assert persisted["bootstrap_failed"] is True
        assert persisted["schema"] == "t054-r6-admin-teardown-v1"

    # Schema do bundle conserva `sentinel_db_creation_uncertain` e `sentinel_db_cleanup`.
    inv = cli_r6.sanitize_resource_inventory(
        {
            "docker_before": [],
            "fixture_cleanup": {
                "sentinel_qdrant_container": "t054-r6-sentinel-qdrant-1",
                "sentinel_qdrant_absent_after_fixture": True,
                "sentinel_db": "t054_r6_sentinel_db_1",
                "sentinel_db_creation_uncertain": True,
                "sentinel_db_cleanup": "inconclusive_creation_uncertain",
                "sentinel_db_absent_after_fixture": True,
                "post_inventory_complete": True,
                "conclusive": False,
                "cleanup_errors": ["sentinel_db:creation_uncertain_unconfirmed"],
            },
        }
    )
    assert inv["fixture_cleanup"]["sentinel_db_creation_uncertain"] is True
    assert inv["fixture_cleanup"]["sentinel_db_cleanup"] == "inconclusive_creation_uncertain"


# ---------------------------------------------------------------------------
# B07 — Integridade de process_trace + exit/contador, rejeição de {},
# config não prova bootstrap/ausência, Docker ps inválido não prova ausência,
# inconclusivo preserva tentativas seguras só em ID próprio
# ---------------------------------------------------------------------------


def test_repro_b07_timeout_cleanup_completeness_and_safe_own_id_attempts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = _make_dummy_admin()
    docker_env = dict(admin.docker_env)

    # 1) `{}` em JSONL é contado como linha malformada, não registro válido.
    jpath = tmp_path / "b07_empty_obj.jsonl"
    jpath.write_text("{}\n{\"stage\": \"judge_config.from_mapping\", \"outcome\": \"ok\"}\n", encoding="utf-8")
    rows, bad = cli_r6.read_jsonl_records_tolerant(jpath)
    assert bad == 1
    assert len(rows) == 1

    # 2) Listagem Docker inválida (sem 4 colunas) levanta BlockedInfrastructureError (nunca ausência!).
    with monkeypatch.context() as mp:
        mp.setattr(
            pg_r6,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout="malformed_only_two\tcolumns\n",
                stderr="",
            ),
        )
        with pytest.raises(pg_r6.BlockedInfrastructureError, match="listagem Docker inválida"):
            pg_r6.capture_docker_container_inventory(docker_env=docker_env)

    # 3) Ausência de process_trace ou exit/contador impede `clean`, e apenas `judge_config.from_mapping`
    #    não prova bootstrap nem ausência de recursos.
    tc_no_proc = cli_r6._cleanup_timed_out_sandbox_resources(
        [{"stage": "judge_config.from_mapping", "outcome": "ok"}],
        docker_env=docker_env,
        expected_daemon_id=admin.daemon_metadata["daemon_id"],
        expected_daemon_version=admin.daemon_metadata["server_version"],
        trace_integrity=_complete_trace_integrity(process_trace_exists=False, process_exit_present=False),
    )
    assert tc_no_proc["status"] == "inconclusive"
    assert tc_no_proc["conclusive"] is False
    assert "trace_missing:process_trace" in tc_no_proc["errors"]
    assert "bootstrap_unproven_empty_trace" in tc_no_proc["errors"]

    # 4) Mesmo inconclusivo (ex.: linha malformada no boundary), preserva tentativa segura sobre ID próprio!
    own_cid = "1122334455667788990011223344556677889900112233445566778899001122"
    own_cname = "eval-disposable-qdrant-b07own"
    rm_cmds: list[list[str]] = []
    with monkeypatch.context() as mp:
        mp.setattr(cli_r6, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp.setattr(cli_r6, "capture_docker_container_inventory", lambda **kw: [])

        def _fake_own_rm(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
            rm_cmds.append(list(cmd))
            if cmd[:2] == ["docker", "inspect"]:
                return subprocess.CompletedProcess(
                    cmd, 0, f"{own_cid}\t/{own_cname}\t{pg_r6.SENTINEL_QDRANT_IMAGE}\n", ""
                )
            if cmd[:3] == ["docker", "rm", "-f"]:
                return subprocess.CompletedProcess(cmd, 0, own_cid, "")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        mp.setattr(cli_r6.subprocess, "run", _fake_own_rm)
        tc_inconc_with_id = cli_r6._cleanup_timed_out_sandbox_resources(
            [
                {"stage": "sandbox.docker_run_attempt", "outcome": "attempt", "container_name": own_cname},
                {"stage": "sandbox.docker_run_result", "outcome": "ok", "container_name": own_cname, "container_id": own_cid},
            ],
            docker_env=docker_env,
            expected_daemon_id=admin.daemon_metadata["daemon_id"],
            expected_daemon_version=admin.daemon_metadata["server_version"],
            trace_integrity=_complete_trace_integrity(boundary_malformed_lines=1, total_malformed_lines=1),
        )
        assert tc_inconc_with_id["conclusive"] is False
        assert tc_inconc_with_id["status"] == "inconclusive"
        assert any(c == ["docker", "rm", "-f", own_cid] for c in rm_cmds), (
            "Mesmo inconclusivo, deve preservar tentativa segura de remoção pelo ID próprio verificado"
        )
        assert tc_inconc_with_id["identified_containers"][0]["status"] == "removed_by_id"

    # 5) Consulta PG pós-DROP com saída inesperada (não vazia) NÃO confirma ausência.
    with monkeypatch.context() as mp:
        mp.setattr(cli_r6, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})

        def _fake_pg_dirty_out(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
            if any("SELECT datname" in str(x) for x in cmd):
                return subprocess.CompletedProcess(cmd, 0, "unexpected_warning_line\n", "")
            return subprocess.CompletedProcess(cmd, 0, "", "")

        mp.setattr(cli_r6.subprocess, "run", _fake_pg_dirty_out)
        tc_pg_dirty = cli_r6._cleanup_timed_out_sandbox_resources(
            [{"stage": "sandbox.migrate", "outcome": "ok", "database_name": "eval_ressalvas_b07dirty"}],
            docker_env=docker_env,
            admin_container_id=admin.container_id,
            postgres_env=admin.to_validated_env(),
            expected_daemon_id=admin.daemon_metadata["daemon_id"],
            expected_daemon_version=admin.daemon_metadata["server_version"],
            trace_integrity=_complete_trace_integrity(),
        )
        assert tc_pg_dirty["conclusive"] is False
        assert tc_pg_dirty["identified_databases"][0]["status"] == "inconclusive_error"


# ---------------------------------------------------------------------------
# B08 — Todos 25 escopos ligados a scenario_requirements; inventário exige
# fases reais (não metadados); captura during persiste Docker/daemon antes PG
# ---------------------------------------------------------------------------


def test_repro_b08_all_25_scopes_real_inventory_phases_and_incremental_during(
    tmp_path: Path,
) -> None:
    # 1) Todos os 25 escopos candidatos em test_t054_cli_calibracao_r6.py passam scenario_requirements.
    src_r6 = Path("evals/tests/test_t054_cli_calibracao_r6.py").read_text(encoding="utf-8")
    tree_r6 = ast.parse(src_r6)
    scope_calls = [
        n
        for n in ast.walk(tree_r6)
        if isinstance(n, ast.Call)
        and (
            (isinstance(n.func, ast.Name) and n.func.id == "evidence_export_scope")
            or (isinstance(n.func, ast.Attribute) and n.func.attr == "evidence_export_scope")
        )
    ]
    assert len(scope_calls) == 25
    assert all(any(kw.arg == "scenario_requirements" for kw in c.keywords) for c in scope_calls)

    # 2) Metadados sozinhos no resource_inventory NÃO satisfazem has_resource_inventory.
    empty_hist = tmp_path / "hist_b08"
    empty_out = tmp_path / "out_b08"
    empty_hist.mkdir()
    empty_out.mkdir()
    fake_res = cli_r6.CliRunResult(
        returncode=0,
        stdout="{}",
        stderr="",
        stdout_json={},
        wire_trace=[],
        process_trace=[
            {"phase": "startup", "pid": 1, "ppid": 0, "in_isolated_child": False},
            {"phase": "exit", "pid": 1, "ppid": 0, "in_isolated_child": False, "observer_failure_count": 0},
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
    )
    meta_only_dir = cli_r6.export_sanitized_evidence_bundle(
        tmp_path / "bundles",
        case_name="b08_scenario_reqs",
        run_result=fake_res,
        history_root=empty_hist,
        output_dir=empty_out,
        resource_inventory={"during_daemon": {"server_version": "27.5.1"}},
        scenario_requirements={
            "require_resource_inventory": True,
            "required_inventory_phases": ["docker_during", "pg_dbs_during"],
            "expected_absent_artifacts": ["calibration_report"],
        },
    )
    meta_summary = json.loads((meta_only_dir / "summary.json").read_text(encoding="utf-8"))
    assert meta_summary["has_resource_inventory"] is False
    assert "missing_required_resource_inventory" in meta_summary["incomplete_reasons"]
    assert "missing_required_inventory_phase:docker_during" in meta_summary["incomplete_reasons"]
    assert "missing_required_inventory_phase:pg_dbs_during" in meta_summary["incomplete_reasons"]
    assert meta_summary["expected_absent_artifacts"] == ["calibration_report"]

    # 3) Durante captura: Docker e daemon são gravados ANTES da consulta PG (falha PG não perde parcial!).
    pdir = tmp_path / "b08_during_partial"
    sdir = pdir / "site"
    sdir.mkdir(parents=True)
    (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    fake_bin = pdir / "bin"
    docker_log = pdir / "docker_calls.jsonl"
    valid_cid = "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789"
    _write_fake_docker_script(
        fake_bin,
        docker_log,
        f"if sys.argv[1:2] == ['ps']:\n"
        f"    print('{valid_cid}\\teval-disposable-qdrant-x\\tqdrant/qdrant:v1.13.6\\trunning')\n"
        "    sys.exit(0)\n"
        "if sys.argv[1:2] == ['info']:\n"
        "    print('DAEMON-R6-LOCAL-0001\\t27.5.1')\n"
        "    sys.exit(0)\n"
        "sys.exit(0)\n",
    )
    during_path = pdir / "during.json"
    obs_path = pdir / "obs.jsonl"
    cpath = pdir / "cfg.json"
    cpath.write_text(
        json.dumps(
            {
                "allow_loopback": False,
                "install_synthetic_wire": False,
                "install_boundary_observer": True,
                "expected_daemon_id": "DAEMON-R6-LOCAL-0001",
                "expected_daemon_version": "27.5.1",
                "during_inventory_path": str(during_path),
                "observer_errors_path": str(obs_path),
                "process_trace_path": str(pdir / "proc.jsonl"),
                "boundary_trace_path": str(pdir / "boundary.jsonl"),
            }
        ),
        encoding="utf-8",
    )
    penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
    penv["PATH"] = f"{fake_bin}{os.pathsep}{penv.get('PATH', '')}"
    probe = (
        "import training_lineage\n"
        "class _FailingEngine:\n"
        "    url = type('U', (), {'host': '127.0.0.1', 'port': 55432, 'database': 'eval_ressalvas_x'})()\n"
        "    def connect(self):\n"
        "        raise RuntimeError('pg_query_failed_simulated')\n"
        "import sitecustomize\n"
        "sitecustomize._capture_during_inventory_safe(_FailingEngine())\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe, "--_in-isolated-child"],
        cwd=str(pdir),
        env=penv,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    during_data = json.loads(during_path.read_text(encoding="utf-8"))
    assert len(during_data["docker_during"]) == 1
    assert during_data["docker_during"][0]["name"] == "eval-disposable-qdrant-x"
    assert during_data["daemon"]["matches_fixture"] is True
    assert during_data["daemon"]["matches_version"] is True
    assert "pg_dbs_during" not in during_data
    obs_errs = cli_r6.read_jsonl_records(obs_path)
    assert any(e.get("stage") == "sandbox.during_inventory" for e in obs_errs)


# ---------------------------------------------------------------------------
# B09 — Contexto EXTERNO ativo em _run_docker, nomes de diretório canônicos,
# tags fechadas, daemon digest, projeção admin idempotente preservando digests
# distintos e literais/marcadores OpenRouter no wire temporário
# ---------------------------------------------------------------------------


def test_repro_b09_external_context_canonical_dir_idempotent_admin_and_openrouter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    secret_pw = "T054-B09-SECRET-PW-999"

    # 1) _run_docker sem exceção externa vs COM exceção externa ativa (semântica real sem TimeoutExpired/argv).
    with monkeypatch.context() as mp:
        def _raise_timeout(*a: Any, **kw: Any) -> Any:
            raise subprocess.TimeoutExpired(
                cmd=["docker", "run", "-e", f"POSTGRES_PASSWORD={secret_pw}"],
                timeout=5.0,
            )

        mp.setattr(pg_r6.subprocess, "run", _raise_timeout)

        with pytest.raises(pg_r6.BlockedInfrastructureError) as no_outer:
            pg_r6._run_docker(["run", "-e", f"POSTGRES_PASSWORD={secret_pw}"], timeout=5.0)
        assert no_outer.value.__context__ is None
        assert no_outer.value.__cause__ is None
        assert secret_pw not in str(no_outer.value)

        outer_exc = RuntimeError("outer_rollback_context")
        with pytest.raises(pg_r6.BlockedInfrastructureError) as with_outer:
            try:
                raise outer_exc
            except RuntimeError:
                pg_r6._run_docker(["run", "-e", f"POSTGRES_PASSWORD={secret_pw}"], timeout=5.0)
        assert with_outer.value.__cause__ is None
        assert with_outer.value.__context__ is outer_exc
        assert not isinstance(with_outer.value.__context__, subprocess.TimeoutExpired)
        assert secret_pw not in repr(with_outer.value)
        assert secret_pw not in repr(with_outer.value.__context__)

    # 2) Nomes de diretório canônicos rejeitam texto livre sem formato de token.
    assert cli_r6._sanitize_bundle_dir_prefix("private-label-12345") == "sanitized_case"
    assert cli_r6._sanitize_bundle_dir_prefix("cli01_dispatch_real") == "cli01_dispatch_real"

    # 3) Relatório admin: daemon digest, tags fechadas, projeção IDEMPOTENTE preserva digests distintos!
    raw_admin_report = {
        "admin_container_name": "t054-r6-pg-admin-0123456789ab",
        "admin_container_id": "abcdef0123456789abcdef0123456789abcdef0123456789abcdef0123456789",
        "daemon": {
            "daemon_id": "private-daemon-label-xyz",
            "server_version": "27.5.1",
            "docker_host_scheme": "unix",
            "docker_host_is_local": "true",
            "docker_config_isolated": "true",
        },
        "daemon_verified_before_cleanup": True,
        "removal": {"status": "removed", "conclusive": True, "error_class": "PrivateArbitraryTag"},
        "admin_absent_after_teardown": True,
        "docker_after_admin_teardown": [
            {"id": "111111111111", "name": "app-postgres-shared", "state": "running"},
            {"id": "222222222222", "name": "qdrant-shared", "state": "running"},
        ],
        "post_inventory_complete": True,
        "cleanup_errors": ["private-free-tag-123", "admin_daemon_verify:BlockedInfrastructureError"],
        "conclusive": False,
    }
    first_proj = pg_r6.sanitize_admin_teardown_report(raw_admin_report)
    second_proj = pg_r6.sanitize_admin_teardown_report(first_proj)
    assert second_proj == first_proj, "Projeção admin deve ser estritamente idempotente (B09)"
    assert "private-daemon-label-xyz" not in json.dumps(second_proj)
    assert first_proj["daemon"]["daemon_id_sha256_prefix"] == pg_r6._compute_daemon_id_digest("private-daemon-label-xyz")
    assert first_proj["removal"]["error_class"] == "UnknownError"
    assert first_proj["cleanup_errors"] == ["redacted_cleanup_error", "admin_daemon_verify:BlockedInfrastructureError"]
    digests = [c["name_sha256_prefix"] for c in second_proj["docker_after_admin_teardown"]]
    assert len(digests) == 2 and digests[0] != digests[1], (
        f"Nomes distintos devem preservar digests distintos após dupla projeção: {digests}"
    )

    # 4) OpenRouter temporário: modelo e provider aceitam SOMENTE literais da fixture ou marcadores.
    pdir = tmp_path / "b09_openrouter_wire"
    sdir = pdir / "site"
    sdir.mkdir(parents=True)
    (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    wpath = pdir / "wire.jsonl"
    cpath = pdir / "cfg.json"
    cpath.write_text(
        json.dumps(
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "calibration_e2e",
                "install_boundary_observer": True,
                "wire_trace_path": str(wpath),
                "process_trace_path": str(pdir / "proc.jsonl"),
                "observer_errors_path": str(pdir / "obs.jsonl"),
            }
        ),
        encoding="utf-8",
    )
    penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
    probe = (
        "import httpx\n"
        f"GOOD_MODEL = {DEEPSEEK_MODEL!r}\n"
        f"GOOD_PROV = {DEEPSEEK_ENDPOINT!r}\n"
        "with httpx.Client() as c:\n"
        "    c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': 'private-model-label', 'provider': {'only': ['private-provider-label'], 'order': ['other-free-prov']}})\n"
        "    c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': GOOD_MODEL, 'provider': {'only': [GOOD_PROV], 'zdr': True}})\n"
    )
    proc = subprocess.run(
        [sys.executable, "-c", probe, "--_in-isolated-child"],
        cwd=str(pdir),
        env=penv,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    raw_wire_text = wpath.read_text(encoding="utf-8")
    assert "private-model-label" not in raw_wire_text
    assert "private-provider-label" not in raw_wire_text
    assert "other-free-prov" not in raw_wire_text
    wrows = cli_r6.read_jsonl_records(wpath)
    assert wrows[0]["model"] == "[DIVERGENT_OR_INVALID_MODEL]"
    assert wrows[0]["provider"]["only"] == ["[DIVERGENT_OR_INVALID_PROVIDER]"]
    assert wrows[0]["provider"]["order"] == ["[DIVERGENT_OR_INVALID_PROVIDER]"]
    assert wrows[1]["model"] == DEEPSEEK_MODEL
    assert wrows[1]["provider"]["only"] == [DEEPSEEK_ENDPOINT]


# ---------------------------------------------------------------------------
# B10 — Exits pai/filho obrigatórios + contador inteiro válido no oráculo e
# bundle; comparação estável CLI; sonda direta com literais congelados, campos
# reais e MESMO OBJETO na fronteira wrapper/wire (prep e I/O independentes)
# ---------------------------------------------------------------------------


def test_repro_b10_exits_stable_comparison_and_same_object_boundary_identity(
    tmp_path: Path,
) -> None:
    # 0) Confronto estático com a classe real EvalJudgeConfig e literais congelados.
    field_names = {f.name for f in dataclass_fields(EvalJudgeConfig)}
    assert {"judge_model", "provider_model", "endpoint_slug"} <= field_names
    assert "model" not in field_names
    assert DEEPSEEK_MODEL == PROD_DEEPSEEK_MODEL
    assert DEEPSEEK_ENDPOINT == PROD_DEEPSEEK_ENDPOINT

    # 1) Exits pai/filho obrigatórios e contador inteiro válido no oráculo + bundle.
    parent_only_exit = cli_r6.CliRunResult(
        returncode=0,
        stdout="{}",
        stderr="",
        stdout_json={},
        wire_trace=[],
        process_trace=[
            {"phase": "startup", "pid": 10, "ppid": 1, "in_isolated_child": False, "cwd_has_dotenv": False, "litellm_mode": "PRODUCTION", "litellm_dev_env_hot_reload_present": False, "present_libpq_env_keys": []},
            {"phase": "exit", "pid": 10, "ppid": 1, "in_isolated_child": False, "observer_failure_count": 0, "cwd_has_dotenv": False, "litellm_mode": "PRODUCTION", "litellm_dev_env_hot_reload_present": False, "present_libpq_env_keys": []},
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
    )
    with pytest.raises(AssertionError, match="FILHO isolado ausente"):
        cal_r6._assert_process_isolation_invariants(parent_only_exit, expect_isolated_child=True)

    missing_counter_exit = cli_r6.CliRunResult(
        returncode=0,
        stdout="{}",
        stderr="",
        stdout_json={},
        wire_trace=[],
        process_trace=[
            {"phase": "startup", "pid": 10, "ppid": 1, "in_isolated_child": False, "cwd_has_dotenv": False, "litellm_mode": "PRODUCTION", "litellm_dev_env_hot_reload_present": False, "present_libpq_env_keys": []},
            {"phase": "exit", "pid": 10, "ppid": 1, "in_isolated_child": False, "cwd_has_dotenv": False, "litellm_mode": "PRODUCTION", "litellm_dev_env_hot_reload_present": False, "present_libpq_env_keys": []},
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
    )
    with pytest.raises(AssertionError, match="observer_failure_count"):
        cal_r6._assert_process_isolation_invariants(missing_counter_exit, expect_isolated_child=False)

    empty_h = tmp_path / "b10_h"
    empty_o = tmp_path / "b10_o"
    empty_h.mkdir()
    empty_o.mkdir()
    b_dir = cli_r6.export_sanitized_evidence_bundle(
        tmp_path / "b10_bundles",
        case_name="b08_scenario_reqs",
        run_result=missing_counter_exit,
        history_root=empty_h,
        output_dir=empty_o,
        scenario_requirements={"require_parent_exit": True, "require_child_exit": True},
    )
    b_sum = json.loads((b_dir / "summary.json").read_text(encoding="utf-8"))
    assert b_sum["bundle_complete"] is False
    assert "missing_child_process_exit_event" in b_sum["incomplete_reasons"]
    assert "invalid_process_exit_observer_counter" in b_sum["incomplete_reasons"]

    # 2) Comparação estável CLI + validação de run_id e manifest_path por tentativa.
    out_a = tmp_path / "attempt_a"
    out_b = tmp_path / "attempt_b"
    out_a.mkdir()
    out_b.mkdir()
    (out_a / "t053-manifest.json").write_text("{}\n", encoding="utf-8")
    (out_b / "t053-manifest.json").write_text("{}\n", encoding="utf-8")
    json_a = {
        "authorization_id": "T-048",
        "run_id": "t053-0123456789ab",
        "status": "Bloqueado",
        "reason_code": "calibration_execution_blocked",
        "manifest_path": str(out_a / "t053-manifest.json"),
    }
    json_b = {
        "authorization_id": "T-048",
        "run_id": "t053-fedcba987654",
        "status": "Bloqueado",
        "reason_code": "calibration_execution_blocked",
        "manifest_path": str(out_b / "t053-manifest.json"),
    }
    cal_r6._assert_cli_json_stable_equivalence(json_b, json_a, expected_output_dir=out_b)
    with pytest.raises(AssertionError, match="divergiram"):
        cal_r6._assert_cli_json_stable_equivalence(
            dict(json_b, reason_code="other_reason"), json_a, expected_output_dir=out_b
        )

    # 3) Sonda direta na fronteira wrapper (`EvalJudgeConfig.from_mapping`) e wire (`httpx.Client.post`)
    #    provando MESMO OBJETO de retorno e exceção original, prep e I/O independentes e canal por estágio!
    probe_code = (
        "import json, httpx\n"
        "from evals.runner_ressalvas import EvalJudgeConfig, EvalConfigError\n"
        f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
        f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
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
        "# Captura referência do objeto criado dentro do wrapper real de from_mapping\n"
        "orig_init = EvalJudgeConfig.__init__\n"
        "created_cfgs = []\n"
        "def _spy_init(self, *a, **kw):\n"
        "    orig_init(self, *a, **kw)\n"
        "    created_cfgs.append(self)\n"
        "EvalJudgeConfig.__init__ = _spy_init\n"
        "cfg = EvalJudgeConfig.from_mapping(base_env)\n"
        "same_cfg_obj = (cfg is created_cfgs[-1])\n"
        "# Captura referência da exceção original levantada dentro de from_mapping\n"
        "bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug')\n"
        "orig_exc_init = EvalConfigError.__init__\n"
        "created_excs = []\n"
        "def _spy_exc_init(self, *a, **kw):\n"
        "    orig_exc_init(self, *a, **kw)\n"
        "    created_excs.append(self)\n"
        "EvalConfigError.__init__ = _spy_exc_init\n"
        "same_exc_obj = False\n"
        "exc_name = None\n"
        "try:\n"
        "    EvalJudgeConfig.from_mapping(bad_env)\n"
        "except EvalConfigError as exc:\n"
        "    same_exc_obj = (exc is created_excs[-1])\n"
        "    exc_name = type(exc).__name__\n"
        "# Captura referência do objeto Response na fronteira wire\n"
        "orig_resp_init = httpx.Response.__init__\n"
        "created_resps = []\n"
        "def _spy_resp_init(self, *a, **kw):\n"
        "    orig_resp_init(self, *a, **kw)\n"
        "    created_resps.append(self)\n"
        "httpx.Response.__init__ = _spy_resp_init\n"
        "with httpx.Client() as c:\n"
        "    resp = c.post(\n"
        "        'https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent',\n"
        "        json={'content': {'parts': [{'text': 'title: T | text: B'}]}},\n"
        "    )\n"
        "same_resp_obj = (resp is created_resps[-1])\n"
        "print(json.dumps({\n"
        "    'judge_model': cfg.judge_model,\n"
        "    'provider_model': cfg.provider_model,\n"
        "    'endpoint_slug': cfg.endpoint_slug,\n"
        "    'same_cfg_obj': same_cfg_obj,\n"
        "    'same_exc_obj': same_exc_obj,\n"
        "    'exc_name': exc_name,\n"
        "    'same_resp_obj': same_resp_obj,\n"
        "    'wire_status': resp.status_code,\n"
        "}))\n"
    )

    modes = (
        ("clean", {}, "file"),
        (
            "prep_file",
            {"inject_observer_prep_failure": True, "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"]},
            "file",
        ),
        (
            "write_file",
            {"inject_observer_write_failure": True, "inject_observer_failure_stages": ["judge_config.from_mapping", "wire_trace"]},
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
    outputs: dict[str, dict[str, Any]] = {}
    for label, extra_cfg, expected_channel in modes:
        pdir = tmp_path / f"b10_direct_{label}"
        sdir = pdir / "site"
        sdir.mkdir(parents=True)
        (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
        epath = pdir / "obs_err.jsonl"
        cpath = pdir / "cfg.json"
        cpath.write_text(
            json.dumps(
                {
                    "allow_loopback": False,
                    "install_synthetic_wire": True,
                    "wire_mode": "calibration_e2e",
                    "install_boundary_observer": True,
                    "wire_trace_path": str(pdir / "wire.jsonl"),
                    "observer_errors_path": str(epath),
                    "process_trace_path": str(pdir / "proc.jsonl"),
                    "boundary_trace_path": str(pdir / "boundary.jsonl"),
                    **extra_cfg,
                }
            ),
            encoding="utf-8",
        )
        penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
        proc = subprocess.run(
            [sys.executable, "-c", probe_code, "--_in-isolated-child"],
            cwd=str(pdir),
            env=penv,
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        assert proc.returncode == 0, f"Sonda B10[{label}] falhou: {proc.stderr}"
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        assert out["same_cfg_obj"] is True
        assert out["same_exc_obj"] is True
        assert out["same_resp_obj"] is True
        assert out["judge_model"] == DEEPSEEK_MODEL
        assert out["provider_model"] == DEEPSEEK_PROVIDER_MODEL
        assert out["endpoint_slug"] == DEEPSEEK_ENDPOINT
        assert out["exc_name"] == "EvalConfigError"
        assert out["wire_status"] == 200
        outputs[label] = out

        if label != "clean":
            file_errs = cli_r6.read_jsonl_records(epath)
            stderr_errs = cli_r6._parse_stderr_observer_errors(proc.stderr)
            all_errs = [*file_errs, *stderr_errs]
            stage_channels = {(e.get("stage"), e.get("channel")) for e in all_errs}
            assert ("judge_config.from_mapping", expected_channel) in stage_channels
            assert ("wire_trace", expected_channel) in stage_channels

    assert outputs["prep_file"] == outputs["clean"]
    assert outputs["write_file"] == outputs["clean"]
    assert outputs["write_stderr"] == outputs["clean"]

    # 4) Exceção original na fronteira wire (`gemini_timeout` -> httpx.ReadTimeout) é MESMO OBJETO.
    wire_exc_probe = (
        "import json, httpx\n"
        "orig_init = httpx.ReadTimeout.__init__\n"
        "created = []\n"
        "def _spy(self, *a, **kw):\n"
        "    orig_init(self, *a, **kw)\n"
        "    created.append(self)\n"
        "httpx.ReadTimeout.__init__ = _spy\n"
        "same_wire_exc = False\n"
        "with httpx.Client() as c:\n"
        "    try:\n"
        "        c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent', json={'content': {'parts': [{'text': 'title: T | text: B'}]}})\n"
        "    except httpx.ReadTimeout as exc:\n"
        "        same_wire_exc = (exc is created[-1])\n"
        "print(json.dumps({'same_wire_exc': same_wire_exc}))\n"
    )
    for label, extra_cfg in (
        ("clean", {}),
        ("prep", {"inject_observer_prep_failure": True, "inject_observer_failure_stages": ["wire_trace"]}),
        ("write", {"inject_observer_write_failure": True, "inject_observer_failure_stages": ["wire_trace"]}),
    ):
        pdir = tmp_path / f"b10_wire_exc_{label}"
        sdir = pdir / "site"
        sdir.mkdir(parents=True)
        (sdir / "sitecustomize.py").write_text(cli_r6._SITECUSTOMIZE_SOURCE, encoding="utf-8")
        cpath = pdir / "cfg.json"
        cpath.write_text(
            json.dumps(
                {
                    "allow_loopback": False,
                    "install_synthetic_wire": True,
                    "wire_mode": "gemini_timeout",
                    "install_boundary_observer": True,
                    "wire_trace_path": str(pdir / "wire.jsonl"),
                    "observer_errors_path": str(pdir / "obs.jsonl"),
                    "process_trace_path": str(pdir / "proc.jsonl"),
                    "boundary_trace_path": str(pdir / "boundary.jsonl"),
                    **extra_cfg,
                }
            ),
            encoding="utf-8",
        )
        penv = cli_r6._build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
        proc = subprocess.run(
            [sys.executable, "-c", wire_exc_probe, "--_in-isolated-child"],
            cwd=str(pdir),
            env=penv,
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert json.loads(proc.stdout.strip().splitlines()[-1])["same_wire_exc"] is True
