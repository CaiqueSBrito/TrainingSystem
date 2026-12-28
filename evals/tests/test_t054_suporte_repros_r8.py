"""Suíte versionada de repros isolados offline da rodada r8 (T-054).

Exercita exclusivamente fronteiras públicas OFFLINE pré-bootstrap / `reconcile_only` e
helpers de teste com dublês restritos a este arquivo, sem executar a focal CLI congelada
ou completa, sem infraestrutura real (Docker/Postgres/Qdrant), sem `.env` real e sem rede.

Cobre integralmente os 9 remanescentes de `revisao-openai-suporte-r7.md` e
`repro-pos-r7.md §Confronto`:
1. B08 (alto): `opening` real emitido pelo lançador público sem `run_id` no evento,
   vinculado ao caminho exato `history_root/run-<id>/ledger.jsonl` + stdout/manifesto +
   autorização real + negativos (diretório aninhado, divergência de ID/autorização).
2. B02 (alto): invocação direta de `_assert_real_sandbox_lifecycle_and_sentinels`
   sem `NameError` em `during_daemon`, confirmando JSON gravado e relido.
3. B02: `docker info` estrito de 1 linha e exatamente 2 colunas no pai e no filho,
   vetores inválidos (3ª coluna, 2ª linha, 1 coluna) e contagens individuais por braço
   (`verify`, `attempt`, `delegate`) + identidade do retorno e erro delegado.
4. B06: autocheck de assinatura admin extraído e reutilizado pelo candidato + repro
   (detectando regressão) + braço r6 portado de falha em `docker port` com Docker
   interceptado, remoção e rollback relido + 3 braços de identidade pré-`yield`.
5. B07/B10-1: integridade de `phase` com tipo `str` explícito e valor literal bruto
   comum nos 3 consumidores (`"phase": []`, `{}`, `" startup "`), motivos exatos,
   fallback seguro, troca só de papel, `state=""` separado de `image=""` e entradas
   reais CLI offline (modo proibido + tentativa segura pai+filho).
6. B08: segunda corrida CLI-07 offline com fronteira causal, zero manifesto novo e
   árvore histórica inalterada.
7. B08: `wire_trace` com `path=""`/espaços inválido antes da projeção, contagem de
   `malformed_trace_lines["wire_trace"]`, marcador B05 preservado e perfis faltantes
   (CLI-03, sandbox sem wire, fases ausente vs totalmente filtrada, parcial PG).
8. B09: paridade de marcador único fechado `[DIVERGENT_OR_INVALID_PROVIDER]` em
   `provider.only/order` (incluindo sentinela conhecida + `order` válido) entre linha
   temporária, durável e projetada diretamente pelo pai + distinção de digests/tags.
9. B10-2 e B10-3: equivalência pública offline para slug e `reconciled` com
   returncode/motivos explícitos e negativos de status/autorização; oráculo compartilhado
   `_assert_single_created_identity` em sonda nominal + wrappers SABOTADOS (clone
   pré/pós para os 4 tipos chamando o núcleo uma vez) e conferência de canais.
"""
from __future__ import annotations

from dataclasses import replace as dc_replace
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from typing import Any

import httpx
import pytest

from evals.lancador_teto_calibracao_deepseek import AUTHORIZATION_ID
from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig
from evals.tests import t054_cli_support_r8 as cli_r8
from evals.tests import t054_postgres_support_r8 as pg_r8
from evals.tests import test_t054_cli_calibracao_r8 as cal_r8
from evals.tests.t053_financeiro_fixtures import (
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_PROVIDER_MODEL,
)


def _make_dummy_admin(
    *,
    daemon_id: str = "REPRO:DAEMON:LOCAL:R801",
    daemon_version: str = "27.5.1",
) -> pg_r8.PrivatePostgresAdmin:
    return pg_r8.PrivatePostgresAdmin(
        container_name="t054-r8-pg-admin-a1b2c3d4e5f6",
        container_id="a1b2c3d4e5f67890abcdef1234567890abcdef1234567890abcdef1234567890",
        host="127.0.0.1",
        port=55432,
        database="t054_r8_admin_a1b2c3d4e5f6",
        user="t054_r8_user_a1b2c3d4e5f6",
        password="repro-local-only-not-real",
        owner_token="a1b2c3d4e5f6",
        docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"},
        daemon_metadata={
            "daemon_id": daemon_id,
            "daemon_id_sha256_prefix": sha256(daemon_id.encode("utf-8")).hexdigest()[:12],
            "server_version": daemon_version,
            "docker_host_scheme": "unix",
            "docker_host_is_local": "true",
            "docker_config_isolated": "true",
        },
    )


def _make_clean_process_trace(
    *,
    parent_pid: int = 10101,
    child_pid: int | None = 20202,
    admin_pg_present: bool = False,
) -> list[dict[str, Any]]:
    base_proc: dict[str, Any] = {
        "ppid": 1,
        "present_sensitive_env_keys": [],
        "present_libpq_env_keys": [],
        "present_docker_env_keys": [],
        "admin_postgres_env_presence": {k: admin_pg_present for k in cli_r8.ADMIN_POSTGRES_ENV_KEYS},
        "litellm_local_model_cost_map": "True",
        "litellm_mode": "PRODUCTION",
        "litellm_dev_env_hot_reload_present": False,
        "runner_imported": False,
        "cwd_has_dotenv": False,
    }
    rows: list[dict[str, Any]] = [
        {**base_proc, "phase": "startup", "pid": parent_pid, "in_isolated_child": False},
    ]
    if child_pid is not None:
        rows.append({**base_proc, "phase": "startup", "pid": child_pid, "in_isolated_child": True})
        rows.append(
            {
                **base_proc,
                "phase": "exit",
                "pid": child_pid,
                "in_isolated_child": True,
                "observer_failure_count": 0,
                "observer_failure_stages": [],
            }
        )
    rows.append(
        {
            **base_proc,
            "phase": "exit",
            "pid": parent_pid,
            "in_isolated_child": False,
            "observer_failure_count": 0,
            "observer_failure_stages": [],
        }
    )
    return rows


def _run_sitecustomize_probe(
    work_dir: Path,
    probe_code: str,
    harness_cfg: dict[str, Any],
    *,
    extra_argv: list[str] | None = None,
) -> subprocess.CompletedProcess[str]:
    site_dir = work_dir / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "sitecustomize.py").write_text(cli_r8._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    cfg_path = work_dir / "harness_cfg.json"
    cfg_path.write_text(json.dumps(harness_cfg), encoding="utf-8")
    env = cli_r8._build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        private_home=work_dir,
    )
    argv = [sys.executable, "-c", probe_code, *(extra_argv or ["--_in-isolated-child"])]
    return subprocess.run(
        argv,
        cwd=str(work_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )


# ---------------------------------------------------------------------------
# 1. B08 (alto) — opening real sem run_id no evento + negativos independentes
# ---------------------------------------------------------------------------


def test_repro_r8_01_b08_real_launcher_opening_and_negative_bindings(tmp_path: Path) -> None:
    """Controle público offline real (`divergent_endpoint_slug`) via `run_public_cli`:
    o lançador emite `opening` sem `run_id`, e o exportador r8 aprova pelo caminho exato
    `history_root/run-<id>/ledger.jsonl` + stdout/manifesto + autorização real.
    Negativos independentes: diretório aninhado, divergência de autorização e divergência de ID.
    """
    ws = cli_r8.setup_cli_workspace(
        tmp_path / "r8_01_opening_real",
        endpoint_slug="other-provider/fp8/eu",
    )
    res = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )

    cal_r8._assert_process_isolation_invariants(res)
    cal_r8._assert_boundary_trace_allowlist(res.boundary_trace)
    assert res.network_violations == []
    assert res.wire_trace == []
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
    )

    stdout_run_id = res.stdout_json["run_id"]
    assert isinstance(stdout_run_id, str) and cal_r8._CLI_RUN_ID_RE.fullmatch(stdout_run_id)

    ledger_path = ws["history_root"] / f"run-{stdout_run_id}" / "ledger.jsonl"
    assert ledger_path.is_file()
    raw_lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(raw_lines) == 1
    literal_opening = json.loads(raw_lines[0])
    assert literal_opening["event"] == "opening"
    assert literal_opening["authorization_id"] == AUTHORIZATION_ID
    assert "run_id" not in literal_opening

    # Positivo: exportador r8 + evidence_export_scope(fail_closed_on_incomplete=True) sobre bytes reais.
    profile = cal_r8._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION
    exported_dir = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_01_bundle_ok",
        case_name="r8_01_opening_real_ok",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    summary = cli_r8.read_json_object(exported_dir / "summary.json")
    assert isinstance(summary, dict)
    assert summary["bundle_complete"] is True
    assert summary["incomplete_reasons"] == []
    assert summary["effective_evidence_status"] == "Passou"
    assert summary["ledger_events_count"] == 1

    with cli_r8.evidence_export_scope(
        case_name="r8_01_opening_scope_ok",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        durable_evidence_dir=tmp_path / "r8_01_scope_ok",
        fail_closed_on_incomplete=True,
        scenario_requirements=profile,
    ) as scope:
        scope.set_run_result(res)

    # Negativo 1: diretório aninhado `history_root/nested/run-<id>/ledger.jsonl`.
    nested_hist = tmp_path / "r8_01_neg_nested"
    nested_run_dir = nested_hist / "nested" / f"run-{stdout_run_id}"
    nested_run_dir.mkdir(parents=True)
    (nested_run_dir / "ledger.jsonl").write_text(ledger_path.read_text(encoding="utf-8"), encoding="utf-8")
    exp_nested = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_01_bundle_nested",
        case_name="r8_01_nested",
        run_result=res,
        history_root=nested_hist,
        output_dir=ws["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    sum_nested = cli_r8.read_json_object(exp_nested / "summary.json")
    assert isinstance(sum_nested, dict)
    assert sum_nested["bundle_complete"] is False
    assert "missing_required_ledger_opening" in sum_nested["incomplete_reasons"]

    # Negativo 2: divergência de authorization_id no opening.
    bad_auth_hist = tmp_path / "r8_01_neg_auth"
    bad_auth_dir = bad_auth_hist / f"run-{stdout_run_id}"
    bad_auth_dir.mkdir(parents=True)
    bad_opening = dict(literal_opening, authorization_id="T-999")
    (bad_auth_dir / "ledger.jsonl").write_text(json.dumps(bad_opening) + "\n", encoding="utf-8")
    exp_auth = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_01_bundle_auth",
        case_name="r8_01_bad_auth",
        run_result=res,
        history_root=bad_auth_hist,
        output_dir=ws["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    sum_auth = cli_r8.read_json_object(exp_auth / "summary.json")
    assert isinstance(sum_auth, dict)
    assert sum_auth["bundle_complete"] is False
    assert "missing_required_ledger_opening" in sum_auth["incomplete_reasons"]

    # Negativo 3: divergência de run_id entre stdout e manifesto canônico em output_dir.
    bad_out_dir = tmp_path / "r8_01_neg_manifest_id"
    bad_out_dir.mkdir(parents=True)
    orig_manifest = json.loads((ws["output_dir"] / "t053-manifest.json").read_text(encoding="utf-8"))
    orig_manifest["run_id"] = "t053-deadbeef0000"
    (bad_out_dir / "t053-manifest.json").write_text(json.dumps(orig_manifest), encoding="utf-8")
    exp_id_div = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_01_bundle_id_div",
        case_name="r8_01_id_div",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=bad_out_dir,
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    sum_id_div = cli_r8.read_json_object(exp_id_div / "summary.json")
    assert isinstance(sum_id_div, dict)
    assert sum_id_div["bundle_complete"] is False
    assert "missing_required_ledger_opening" in sum_id_div["incomplete_reasons"]


# ---------------------------------------------------------------------------
# 2. B02 (alto) — during_daemon sem NameError e JSON gravado em disco
# ---------------------------------------------------------------------------


def test_repro_r8_02_b02_during_daemon_lifecycle_oracle_and_json_persistence(tmp_path: Path) -> None:
    """Chama `_assert_real_sandbox_lifecycle_and_sentinels` inteira com dados válidos
    de teste (sem infra), confirmando retorno sem `NameError` e JSON final relido em disco.
    """
    pg_admin = _make_dummy_admin()
    sentinels = pg_r8.RealSentinelBundle(
        sentinel_db="t054_r8_sentinel_db_repro01",
        sentinel_qdrant_container="t054-r8-sentinel-qdrant-repro01",
        sentinel_qdrant_id="111111111111aaaa99990000",
        sentinel_qdrant_port=16333,
        owner_token="a1b2c3d4e5f6",
    )
    disposable_qdrant_name = "eval-disposable-qdrant-repro01"
    disposable_db_name = "eval_ressalvas_repro01"

    sentinel_entry = {
        "id": "111111111111aaaa",
        "name": sentinels.sentinel_qdrant_container,
        "image": "qdrant/qdrant:v1.20.2",
        "state": "running",
    }
    disposable_entry = {
        "id": "222222222222bbbb",
        "name": disposable_qdrant_name,
        "image": "qdrant/qdrant:v1.20.2",
        "state": "running",
    }
    during_daemon_map = {
        "daemon_identity_valid": True,
        "matches_fixture": True,
        "matches_version": True,
        "server_version": pg_admin.daemon_metadata["server_version"],
        "daemon_id_sha256_prefix": pg_admin.daemon_metadata["daemon_id_sha256_prefix"],
    }
    res = cli_r8.CliRunResult(
        returncode=0,
        stdout="",
        stderr="",
        stdout_json={"status": "Passou", "reason_code": "ok"},
        wire_trace=[],
        process_trace=_make_clean_process_trace(admin_pg_present=True),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[
            {"stage": "sandbox.create_lineage_engine", "outcome": "ok", "host": pg_admin.host, "port": pg_admin.port},
            {"stage": "sandbox.start_qdrant", "outcome": "ok", "container_name": disposable_qdrant_name},
            {"stage": "sandbox.migrate", "outcome": "ok", "database_name": disposable_db_name},
            {"stage": "sandbox.stop_qdrant", "outcome": "ok", "container_name": disposable_qdrant_name},
        ],
        during_inventory={
            "daemon": dict(during_daemon_map),
            "docker_during": [dict(sentinel_entry), dict(disposable_entry)],
            "pg_dbs_during": ["postgres", sentinels.sentinel_db, disposable_db_name],
        },
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={},
        timed_out=False,
    )
    fixture_cleanup = {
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
    inv_path = tmp_path / "r8_02_inventory.json"
    payload = cal_r8._assert_real_sandbox_lifecycle_and_sentinels(
        res=res,
        pg_admin=pg_admin,
        sentinels=sentinels,
        docker_before=[dict(sentinel_entry)],
        docker_after=[dict(sentinel_entry)],
        pg_dbs_before=["postgres", sentinels.sentinel_db],
        pg_dbs_after=["postgres", sentinels.sentinel_db],
        fixture_cleanup=fixture_cleanup,
        inventory_out_path=inv_path,
    )
    assert payload["during_daemon"] == during_daemon_map
    assert inv_path.is_file()
    persisted = json.loads(inv_path.read_text(encoding="utf-8"))
    assert persisted["during_daemon"] == during_daemon_map
    assert persisted["observed_sandbox"]["qdrant_container_created_and_removed"] == disposable_qdrant_name
    assert persisted["observed_sandbox"]["postgres_db_created_and_removed"] == disposable_db_name
    assert persisted["fixture_cleanup"]["conclusive"] is True


# ---------------------------------------------------------------------------
# 3. B02 — docker info 1 linha / 2 colunas exatas pai+filho e contagens por braço
# ---------------------------------------------------------------------------


def test_repro_r8_03_b02_strict_docker_info_1line_2cols_and_per_branch_counts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Valida rejeição de 3ª coluna, 2ª linha e 1 coluna em `docker info` no pai e no filho,
    além de contagens individuais por braço (`verify`, `attempt`, `delegate`) e identidade
    do retorno / exceção delegada.
    """
    exp_id = "DAEMON:R8:STRICT:0001"
    exp_ver = "27.5.1"

    # 3a) Pai: `verify_docker_daemon_identity` e `resolve_verified_local_docker_env`.
    malformed_info_outputs = [
        f"{exp_id}\t{exp_ver}\textra_col\n",
        f"{exp_id}\t{exp_ver}\nsecond_line\n",
        f"{exp_id}\n",
        f"unknown\t{exp_ver}\n",
    ]
    for bad_out in malformed_info_outputs:
        with monkeypatch.context() as mp:
            mp.setattr(
                pg_r8,
                "_run_docker",
                lambda args, *, timeout=15.0, docker_env=None, _o=bad_out: subprocess.CompletedProcess(
                    args=["docker", *args], returncode=0, stdout=_o, stderr=""
                ),
            )
            with pytest.raises(pg_r8.BlockedInfrastructureError):
                pg_r8.verify_docker_daemon_identity(
                    {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                    expected_daemon_id=exp_id,
                    expected_server_version=exp_ver,
                )
            with pytest.raises(pg_r8.BlockedInfrastructureError):
                pg_r8.resolve_verified_local_docker_env(
                    {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                    docker_config_dir=tmp_path / "cfg_bad",
                )

    with monkeypatch.context() as mp:
        mp.setattr(
            pg_r8,
            "_run_docker",
            lambda args, *, timeout=15.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout=f"{exp_id}\t{exp_ver}\n",
                stderr="",
            ),
        )
        ok_res = pg_r8.verify_docker_daemon_identity(
            {"DOCKER_HOST": "unix:///var/run/docker.sock"},
            expected_daemon_id=exp_id,
            expected_server_version=exp_ver,
        )
        assert ok_res["matches_fixture"] is True
        assert ok_res["server_version"] == exp_ver

    # 3b) Filho: cada braço em diretório/boundary próprio, conferindo contagens individuais
    #     de verify/attempt/delegate e identidade exata de retorno e erro delegado.
    child_branches: list[tuple[str, str, str, bool]] = [
        ("ok_return", f"{exp_id}\t{exp_ver}\n", "ok", True),
        ("ok_delegate_exc", f"{exp_id}\t{exp_ver}\n", "raise_delegate", True),
        ("third_col", f"{exp_id}\t{exp_ver}\tEXTRA\n", "ok", False),
        ("second_line", f"{exp_id}\t{exp_ver}\nEXTRA_LINE\n", "ok", False),
        ("one_col", f"{exp_id}\n", "ok", False),
        ("id_mismatch", f"OTHER:ID\t{exp_ver}\n", "ok", False),
        ("ver_mismatch", f"{exp_id}\t99.0.0\n", "ok", False),
        ("exit_nonzero", "RC_ERR", "ok", False),
        ("timeout_err", "TIMEOUT", "ok", False),
        ("fnf_err", "FNF", "ok", False),
    ]
    for label, info_mode, delegate_mode, expect_allow in child_branches:
        bdir = tmp_path / f"r8_03_child_{label}"
        bpath = bdir / "boundary.jsonl"
        ppath = bdir / "proc.jsonl"
        epath = bdir / "obs_err.jsonl"
        probe_code = (
            "import json, subprocess, types\n"
            "import evals.runner_ressalvas as rr\n"
            "from sqlalchemy import create_engine, text\n"
            "import training_lineage.config as tl_cfg\n"
            f"INFO_MODE = {info_mode!r}\n"
            f"DELEGATE_MODE = {delegate_mode!r}\n"
            "sentinel_ret = subprocess.CompletedProcess(args=['docker', 'run'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_rm_ret = subprocess.CompletedProcess(args=['docker', 'rm'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_exc = ValueError('sentinel_delegate_failure')\n"
            "counts = {'docker_run_delegated': 0, 'docker_rm_delegated': 0, 'create_db_delegated': 0, 'drop_db_delegated': 0}\n"
            "orig_real_sub_run = subprocess.run\n"
            "def _fake_info_or_delegate(cmd, *a, **kw):\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker' and cmd[1] == 'info':\n"
            "        if INFO_MODE == 'RC_ERR':\n"
            "            return subprocess.CompletedProcess(args=cmd, returncode=1, stdout='', stderr='err')\n"
            "        if INFO_MODE == 'TIMEOUT':\n"
            "            raise subprocess.TimeoutExpired(cmd=cmd, timeout=1.0)\n"
            "        if INFO_MODE == 'FNF':\n"
            "            raise FileNotFoundError('docker')\n"
            "        return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=INFO_MODE, stderr='')\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker' and cmd[1] == 'run':\n"
            "        counts['docker_run_delegated'] += 1\n"
            "        if DELEGATE_MODE == 'raise_delegate':\n"
            "            raise sentinel_exc\n"
            "        return sentinel_ret\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker' and cmd[1] == 'rm':\n"
            "        counts['docker_rm_delegated'] += 1\n"
            "        if DELEGATE_MODE == 'raise_delegate':\n"
            "            raise sentinel_exc\n"
            "        return sentinel_rm_ret\n"
            "    return orig_real_sub_run(cmd, *a, **kw)\n"
            "subprocess.run = _fake_info_or_delegate\n"
            "rr.subprocess._orig_sub_run = _fake_info_or_delegate\n"
            "out = {}\n"
            "# 1) docker run\n"
            "try:\n"
            "    r = rr.subprocess.run(['docker', 'run', '-d', '--name', 'eval-disposable-qdrant-r803', 'img'])\n"
            "    out['run_ok'] = (r is sentinel_ret)\n"
            "    out['run_exc_same'] = False\n"
            "except Exception as exc:\n"
            "    out['run_ok'] = False\n"
            "    out['run_exc_same'] = (exc is sentinel_exc)\n"
            "    out['run_exc_cls'] = type(exc).__name__\n"
            "# 2) docker rm\n"
            "try:\n"
            "    r2 = rr.subprocess.run(['docker', 'rm', '-f', 'eval-disposable-qdrant-r803'])\n"
            "    out['rm_ok'] = (r2 is sentinel_rm_ret)\n"
            "    out['rm_exc_same'] = False\n"
            "except Exception as exc:\n"
            "    out['rm_ok'] = False\n"
            "    out['rm_exc_same'] = (exc is sentinel_exc)\n"
            "    out['rm_exc_cls'] = type(exc).__name__\n"
            "# 3) SQL CREATE/DROP DATABASE via create_lineage_engine listener\n"
            "orig_create = tl_cfg.create_lineage_engine\n"
            "eng = create_engine('sqlite:///:memory:')\n"
            "tl_cfg.create_lineage_engine = lambda *a, **kw: eng\n"
            "# Instala listener chamando o wrapper de sitecustomize em training_lineage\n"
            "import training_lineage\n"
            "wrapped_eng = training_lineage.create_lineage_engine()\n"
            "def _exec_sql(sql_stmt, key_name):\n"
            "    try:\n"
            "        with wrapped_eng.connect() as conn:\n"
            "            conn.execute(text(sql_stmt))\n"
            "        out[key_name] = 'executed'\n"
            "    except RuntimeError:\n"
            "        out[key_name] = 'blocked_runtime'\n"
            "    except Exception as exc:\n"
            "        out[key_name] = f'reached_sql:{type(exc).__name__}'\n"
            "_exec_sql('CREATE DATABASE eval_ressalvas_r803', 'create_db')\n"
            "_exec_sql('DROP DATABASE IF EXISTS eval_ressalvas_r803', 'drop_db')\n"
            "out['counts'] = counts\n"
            "print(json.dumps(out))\n"
        )
        # Nota: _SubprocessObserverProxy captura _orig_sub_run em closure; para interceptar
        # docker info + delegação de forma limpa, ajustamos subprocess.run antes da importação
        # de evals.runner_ressalvas!
        probe_code_clean = (
            "import json, subprocess\n"
            f"INFO_MODE = {info_mode!r}\n"
            f"DELEGATE_MODE = {delegate_mode!r}\n"
            "sentinel_ret = subprocess.CompletedProcess(args=['docker', 'run'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_rm_ret = subprocess.CompletedProcess(args=['docker', 'rm'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_exc = ValueError('sentinel_delegate_failure')\n"
            "counts = {'docker_run_delegated': 0, 'docker_rm_delegated': 0}\n"
            "orig_sub_run = subprocess.run\n"
            "def _fake_sub_run(cmd, *a, **kw):\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker':\n"
            "        if cmd[1] == 'info':\n"
            "            if INFO_MODE == 'RC_ERR':\n"
            "                return subprocess.CompletedProcess(args=cmd, returncode=1, stdout='', stderr='err')\n"
            "            if INFO_MODE == 'TIMEOUT':\n"
            "                raise subprocess.TimeoutExpired(cmd=cmd, timeout=1.0)\n"
            "            if INFO_MODE == 'FNF':\n"
            "                raise FileNotFoundError('docker')\n"
            "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=INFO_MODE, stderr='')\n"
            "        if cmd[1] == 'run':\n"
            "            counts['docker_run_delegated'] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_exc\n"
            "            return sentinel_ret\n"
            "        if cmd[1] == 'rm':\n"
            "            counts['docker_rm_delegated'] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_exc\n"
            "            return sentinel_rm_ret\n"
            "    return orig_sub_run(cmd, *a, **kw)\n"
            "subprocess.run = _fake_sub_run\n"
            "import evals.runner_ressalvas as rr\n"
            "out = {}\n"
            "try:\n"
            "    r = rr.subprocess.run(['docker', 'run', '-d', '--name', 'eval-disposable-qdrant-r803', 'img'])\n"
            "    out['run_ok'] = (r is sentinel_ret)\n"
            "    out['run_exc_same'] = False\n"
            "    out['run_exc_cls'] = None\n"
            "except Exception as exc:\n"
            "    out['run_ok'] = False\n"
            "    out['run_exc_same'] = (exc is sentinel_exc)\n"
            "    out['run_exc_cls'] = type(exc).__name__\n"
            "try:\n"
            "    r2 = rr.subprocess.run(['docker', 'rm', '-f', 'eval-disposable-qdrant-r803'])\n"
            "    out['rm_ok'] = (r2 is sentinel_rm_ret)\n"
            "    out['rm_exc_same'] = False\n"
            "    out['rm_exc_cls'] = None\n"
            "except Exception as exc:\n"
            "    out['rm_ok'] = False\n"
            "    out['rm_exc_same'] = (exc is sentinel_exc)\n"
            "    out['rm_exc_cls'] = type(exc).__name__\n"
            "out['counts'] = counts\n"
            "print(json.dumps(out))\n"
        )
        del probe_code
        proc = _run_sitecustomize_probe(
            bdir,
            probe_code_clean,
            {
                "allow_loopback": False,
                "install_synthetic_wire": False,
                "install_boundary_observer": True,
                "boundary_trace_path": str(bpath),
                "process_trace_path": str(ppath),
                "observer_errors_path": str(epath),
                "expected_daemon_id": exp_id,
                "expected_daemon_version": exp_ver,
            },
        )
        assert proc.returncode == 0, f"Probe B02[{label}] falhou: {proc.stderr}"
        out = json.loads(proc.stdout.strip().splitlines()[-1])
        b_events, b_bad = cli_r8.read_jsonl_records_tolerant(bpath)
        assert b_bad == 0
        run_verify_excs = [e for e in b_events if e.get("stage") == "sandbox.docker_run_daemon_verify"]
        rm_verify_excs = [e for e in b_events if e.get("stage") == "sandbox.docker_rm_daemon_verify"]
        run_attempts = [e for e in b_events if e.get("stage") == "sandbox.docker_run_attempt"]
        if expect_allow:
            assert len(run_verify_excs) == 0, f"[{label}] verify run falhou indevidamente"
            assert len(rm_verify_excs) == 0, f"[{label}] verify rm falhou indevidamente"
            assert len(run_attempts) == 1, f"[{label}] esperado exatamente 1 docker_run_attempt"
            assert out["counts"]["docker_run_delegated"] == 1
            assert out["counts"]["docker_rm_delegated"] == 1
            if delegate_mode == "ok":
                assert out["run_ok"] is True
                assert out["rm_ok"] is True
            else:
                assert out["run_exc_same"] is True
                assert out["rm_exc_same"] is True
        else:
            assert len(run_verify_excs) == 1, f"[{label}] esperado 1 verify exception em docker run"
            assert len(rm_verify_excs) == 1, f"[{label}] esperado 1 verify exception em docker rm"
            assert len(run_attempts) == 0, f"[{label}] zero attempt após recusa de verify"
            assert out["counts"]["docker_run_delegated"] == 0
            assert out["counts"]["docker_rm_delegated"] == 0
            assert out["run_exc_cls"] == "RuntimeError"
            assert out["rm_exc_cls"] == "RuntimeError"


# ---------------------------------------------------------------------------
# 4. B06 — autocheck assinatura extraído/reusado + braço r6 docker port rollback
# ---------------------------------------------------------------------------


def test_repro_r8_04_b06_reused_admin_signature_autocheck_and_real_docker_port_rollback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Reutiliza o autocheck de assinatura do próprio candidato (detectando regressão)
    e porta o braço r6 que executa o bootstrap real até falha em `docker port`,
    verificando remoção e releitura do rollback `t054-r8-admin-teardown-v1`.
    """
    # 4a) Autocheck reutilizado diretamente contra o dublê real do candidato.
    real_params, fake_params = cal_r8._assert_fake_start_admin_signature_matches_real()
    assert len(real_params) == 6
    assert fake_params == real_params

    # Regressão simulada (dublê antigo sem `bootstrap_rollback_out`) é detectada.
    def _old_stale_fake(*, image: str = pg_r8.PRIVATE_POSTGRES_IMAGE, ready_timeout_seconds: float = 30.0):
        return _make_dummy_admin()

    with pytest.raises(AssertionError, match="Assinatura do dublê start_private_postgres_admin"):
        cal_r8._assert_fake_start_admin_signature_matches_real(fake_fn=_old_stale_fake)

    # 4b) Braço r6 portado: bootstrap real do helper até falha em `docker port` com Docker interceptado.
    admin = _make_dummy_admin()
    cid = admin.container_id
    evidence_dir = tmp_path / "r8_04_b06_port_fail_evidence"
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
                if isinstance(item, str) and item.startswith(f"{pg_r8.TOKEN_LABEL_KEY}="):
                    owner_token_seen["token"] = item.split("=", 1)[1]
            return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout=f"{cid}\n", stderr="")
        if sub == "port":
            return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="port error")
        if sub == "inspect":
            if not removed_flag["done"]:
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{cid}\t{pg_r8.OWNER_LABEL_VALUE}\t{owner_token_seen['token']}\n",
                    stderr="",
                )
            return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="")
        if sub == "rm":
            removed_flag["done"] = True
            return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout=cid, stderr="")
        return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")

    with monkeypatch.context() as mp:
        mp.setattr(pg_r8, "_run_docker", _fake_bootstrap_fail_docker)
        mp.setattr(pg_r8, "ensure_local_docker_images", lambda *a, **kw: None)
        mp.setenv("DOCKER_HOST", "unix:///var/run/docker.sock")

        teardown_out: dict[str, Any] = {}
        with pytest.raises(pg_r8.BlockedInfrastructureError, match="porta loopback") as caught:
            with pg_r8.private_postgres_admin_context(
                teardown_report_out=teardown_out,
                teardown_evidence_dir=evidence_dir,
            ):
                raise AssertionError("Não deve alcançar o yield quando bootstrap falha em docker port")

        assert isinstance(caught.value, pg_r8.BlockedInfrastructureError)
        assert removed_flag["done"] is True
        assert teardown_out.get("bootstrap_failed") is True
        assert teardown_out.get("durable_export_confirmed") is True
        assert teardown_out.get("removal", {}).get("status") == "removed"
        exported_name = teardown_out.get("durable_export_filename")
        assert exported_name and (evidence_dir / exported_name).is_file()
        persisted = json.loads((evidence_dir / exported_name).read_text(encoding="utf-8"))
        assert persisted["bootstrap_failed"] is True
        assert persisted["schema"] == "t054-r8-admin-teardown-v1"
        assert persisted["removal"]["status"] == "removed"

    # 4c) 3 braços de identidade pré-yield (sem destino, destino bloqueado por arquivo, nominal).
    blocked_file_dest = tmp_path / "not_a_dir"
    blocked_file_dest.write_text("file_blocks_mkdir", encoding="utf-8")
    valid_dest = tmp_path / "r8_04_b06_valid_dest"
    for dest_label, dest_val in (
        ("no_dest", None),
        ("blocked_file", blocked_file_dest),
        ("nominal", valid_dest),
    ):
        bootstrap_exc = pg_r8.BlockedInfrastructureError(f"bootstrap_boom_{dest_label}")

        def _failing_start(*, bootstrap_rollback_out=None, _exc=bootstrap_exc, **kw):
            if bootstrap_rollback_out is not None:
                bootstrap_rollback_out.update(
                    pg_r8.sanitize_admin_teardown_report(
                        {
                            "bootstrap_failed": True,
                            "admin_container_name": admin.container_name,
                            "admin_container_id": admin.container_id,
                            "daemon": dict(admin.daemon_metadata),
                            "daemon_verified_before_cleanup": True,
                            "removal": {"status": "removed", "conclusive": True},
                            "admin_absent_after_teardown": True,
                            "post_inventory_complete": True,
                            "cleanup_errors": ["admin_bootstrap_rollback:bootstrap_failed"],
                            "conclusive": False,
                        }
                    )
                )
            raise _exc

        with monkeypatch.context() as mp:
            mp.delenv("T054_R8_EVIDENCE_DIR", raising=False)
            mp.setattr(
                pg_r8,
                "resolve_verified_local_docker_env",
                lambda *a, **kw: (dict(admin.docker_env), dict(admin.daemon_metadata)),
            )
            mp.setattr(pg_r8, "capture_docker_container_inventory", lambda **kw: [])
            mp.setattr(pg_r8, "start_private_postgres_admin", _failing_start)
            rep: dict[str, Any] = {}
            with pytest.raises(pg_r8.BlockedInfrastructureError) as caught_id:
                with pg_r8.private_postgres_admin_context(
                    teardown_report_out=rep,
                    teardown_evidence_dir=dest_val,
                ):
                    raise AssertionError("Não deve alcançar yield")
            assert caught_id.value is bootstrap_exc, f"[{dest_label}] identidade do erro pré-yield violada"
            assert rep.get("bootstrap_failed") is True
            if dest_label == "nominal":
                assert rep.get("durable_export_confirmed") is True


# ---------------------------------------------------------------------------
# 5. B07/B10-1 — phase tipo explícito/bruto nos 3 consumidores + CLI real segura
# ---------------------------------------------------------------------------


def test_repro_r8_05_b07_b10_1_phase_type_raw_three_consumers_and_real_cli_modes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Valida `"phase": []`, `{}`, `" startup "` e troca só de papel nos 3 consumidores
    (adaptador JSONL/fallback, bundle e oráculo de isolamento), estado vazio separado de
    imagem vazia no pai/filho, e entradas reais CLI offline (modo proibido + pai+filho).
    """
    # 5a) 3 consumidores sobre a mesma entrada bruta com `phase` malformado.
    for bad_label, bad_phase in (("list", []), ("dict", {"x": 1}), ("padded_str", " startup ")):
        trace_bad = _make_clean_process_trace()
        trace_bad[0] = {**trace_bad[0], "phase": bad_phase}

        d = tmp_path / f"r8_05_phase_{bad_label}"
        d.mkdir(parents=True)
        bp = d / "boundary.jsonl"
        pp = d / "proc.jsonl"
        bp.write_text(
            json.dumps({"stage": "sandbox.docker_run_attempt", "outcome": "attempt", "container_name": "eval-disposable-qdrant-r805"}) + "\n",
            encoding="utf-8",
        )
        pp.write_text("\n".join(json.dumps(r) for r in trace_bad) + "\n", encoding="utf-8")

        # Consumidor 1: adaptador JSONL + fallback seguro (sem TypeError).
        derived = cli_r8.derive_trace_integrity_from_files(
            boundary_trace_path=bp,
            process_trace_path=pp,
        )
        assert derived["trace_integrity"]["process_integrity_ok"] is False
        assert "invalid_process_trace_records" in derived["trace_integrity"]["process_integrity_reasons"]

        # Consumidor 2: bundle exportador (mesma entrada bruta -> mesmo motivo exato).
        fake_res = cli_r8.CliRunResult(
            returncode=0,
            stdout="",
            stderr="",
            stdout_json={"status": "Passou", "reason_code": "ok"},
            wire_trace=[],
            process_trace=trace_bad,
            network_violations=[],
            sandbox_events=[],
            boundary_trace=[],
            observer_errors=[],
            stderr_observer_error_count=0,
            malformed_trace_lines={},
            timed_out=False,
        )
        exp_dir = cli_r8.export_sanitized_evidence_bundle(
            tmp_path / f"r8_05_bundle_{bad_label}",
            case_name=f"r8_05_{bad_label}",
            run_result=fake_res,
            history_root=d / "hist",
            output_dir=d / "out",
            oracle_outcome="Passou",
        )
        summary = cli_r8.read_json_object(exp_dir / "summary.json")
        assert isinstance(summary, dict)
        assert summary["bundle_complete"] is False
        assert "invalid_process_trace_records" in summary["incomplete_reasons"]

        # Consumidor 3: oráculo `_assert_process_isolation_invariants` (motivo exato).
        with pytest.raises(AssertionError, match="invalid_process_trace_records"):
            cal_r8._assert_process_isolation_invariants(fake_res)

    # 5b) Troca apenas do papel (`in_isolated_child`: False -> True no mesmo PID).
    role_flip_trace = _make_clean_process_trace(parent_pid=30303, child_pid=40404)
    role_flip_trace[-1] = {**role_flip_trace[-1], "in_isolated_child": True}
    eval_flip = cli_r8.evaluate_process_trace_integrity(role_flip_trace)
    assert eval_flip["integrity_ok"] is False
    assert "reused_pid_across_process_roles" in eval_flip["reasons"]
    assert "unmatched_process_startup_identity" in eval_flip["reasons"]
    assert "orphan_process_exit_identity" in eval_flip["reasons"]

    # 5c) Controle de estado vazio (`state=""`) separado de imagem vazia (`image=""`) no pai e no filho.
    for field_label, ps_line in (
        ("empty_state", "abcdef123456\tmy-container\tqdrant/qdrant:v1.20.2\t\n"),
        ("empty_image", "abcdef123456\tmy-container\t\trunning\n"),
    ):
        with monkeypatch.context() as mp:
            mp.setattr(
                pg_r8,
                "_run_docker",
                lambda args, *, timeout=15.0, docker_env=None, _l=ps_line: subprocess.CompletedProcess(
                    args=["docker", *args], returncode=0, stdout=_l, stderr=""
                ),
            )
            with pytest.raises(pg_r8.BlockedInfrastructureError):
                pg_r8.capture_docker_container_inventory(docker_env={"DOCKER_HOST": "unix:///var/run/docker.sock"})

        cdir = tmp_path / f"r8_05_child_inv_{field_label}"
        inv_file = cdir / "during.json"
        err_file = cdir / "obs_err.jsonl"
        probe = (
            "import subprocess, training_lineage\n"
            f"PS_LINE = {ps_line!r}\n"
            "orig_run = subprocess.run\n"
            "def _fake(cmd, *a, **kw):\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker':\n"
            "        if cmd[1] == 'ps':\n"
            "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=PS_LINE, stderr='')\n"
            "        if cmd[1] == 'info':\n"
            "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout='D1\\t27.5.1\\n', stderr='')\n"
            "    return orig_run(cmd, *a, **kw)\n"
            "subprocess.run = _fake\n"
            "fn = training_lineage.migrate\n"
            "capture_fn = fn.__globals__['_capture_during_inventory_safe']\n"
            "class _DummyEng:\n"
            "    def connect(self):\n"
            "        raise RuntimeError('skip_pg_in_docker_field_check')\n"
            "capture_fn(_DummyEng())\n"
        )
        p_inv = _run_sitecustomize_probe(
            cdir,
            probe,
            {
                "allow_loopback": False,
                "install_synthetic_wire": False,
                "install_boundary_observer": True,
                "during_inventory_path": str(inv_file),
                "observer_errors_path": str(err_file),
                "process_trace_path": str(cdir / "proc.jsonl"),
                "boundary_trace_path": str(cdir / "boundary.jsonl"),
                "expected_daemon_id": "D1",
                "expected_daemon_version": "27.5.1",
            },
        )
        assert p_inv.returncode == 0, f"Child inv probe[{field_label}] falhou: {p_inv.stderr}"
        errs, _ = cli_r8.read_jsonl_records_tolerant(err_file)
        assert any(e.get("stage") == "sandbox.during_inventory" for e in errs), (
            f"[{field_label}] esperado observer_error em sandbox.during_inventory"
        )
        if inv_file.is_file():
            parsed_inv = json.loads(inv_file.read_text(encoding="utf-8"))
            assert "docker_during" not in parsed_inv

    # 5d) Entradas CLI reais offline: modo proibido (`--mode baseline`) + tentativa pai+filho segura.
    ws_forbid = cli_r8.setup_cli_workspace(tmp_path / "r8_05_forbid_mode")
    res_forbid = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_forbid, mode="baseline", reconcile_only=False),
        history_root=ws_forbid["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res_forbid.returncode != 0
    cal_r8._assert_process_isolation_invariants(
        res_forbid, expect_isolated_child=False, forbid_isolated_child=True
    )
    exp_forbid = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_05_bundle_forbid",
        case_name="r8_05_forbid_mode",
        run_result=res_forbid,
        history_root=ws_forbid["history_root"],
        output_dir=ws_forbid["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=cal_r8._SCENARIO_REQ_PREBOOTSTRAP_NO_MANIFEST_PARENT_ONLY,
    )
    sum_forbid = cli_r8.read_json_object(exp_forbid / "summary.json")
    assert isinstance(sum_forbid, dict)
    assert sum_forbid["bundle_complete"] is True

    ws_safe = cli_r8.setup_cli_workspace(tmp_path / "r8_05_safe_parent_child")
    res_safe = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_safe, reconcile_only=True),
        history_root=ws_safe["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res_safe.returncode == 0
    cal_r8._assert_process_isolation_invariants(res_safe)


# ---------------------------------------------------------------------------
# 6. B08 — segunda corrida: fronteira causal, sem manifesto novo, árvore intacta
# ---------------------------------------------------------------------------


def test_repro_r8_06_b08_second_run_causal_boundary_no_manifest_and_unchanged_history_tree(
    tmp_path: Path,
) -> None:
    """Executa segunda corrida real offline via `run_public_cli` com histórico semeado,
    comprovando fronteira causal `second_run_forbidden_for_authorization`, ausência de
    manifesto novo e árvore histórica 100% inalterada.
    """
    ws = cli_r8.setup_cli_workspace(tmp_path / "r8_06_second_run")
    prior_dir = ws["history_root"] / "run-t053-prior0000001"
    prior_dir.mkdir(parents=True)
    prior_ledger = prior_dir / "ledger.jsonl"
    prior_ledger.write_text(
        json.dumps(
            {
                "event": "opening",
                "authorization_id": AUTHORIZATION_ID,
                "prior_charged_usd": "0",
                "cumulative_charged_usd": "0",
                "cumulative_actual_usd": "0",
                "cumulative_retained_usd": "0",
                "utc": "2026-12-13T10:00:00Z",
            }
        )
        + "\n",
        encoding="utf-8",
    )
    tree_before = cal_r8._snapshot_history_tree(ws["history_root"])
    second_out = ws["root"] / "second_run_out"

    with cli_r8.evidence_export_scope(
        case_name="r8_06_second_run",
        history_root=ws["history_root"],
        output_dir=second_out,
        durable_evidence_dir=tmp_path / "r8_06_bundle",
        fail_closed_on_incomplete=True,
        scenario_requirements={
            "require_parent_exit": True,
            "require_child_exit": True,
            "require_ledger": True,
            "require_boundary_trace": True,
            "expected_absent_artifacts": [
                "manifest",
                "calibration_report",
                "resource_inventory",
                "wire_trace",
            ],
        },
    ) as scope:
        second = cli_r8.run_public_cli(
            tmp_path,
            cli_r8.build_cli_args(ws, output_dir=second_out, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope.set_run_result(second)
        cal_r8._assert_process_isolation_invariants(second)
        cal_r8._assert_boundary_trace_allowlist(second.boundary_trace)
        assert second.returncode != 0
        assert second.network_violations == []
        assert second.wire_trace == []
        assert any(
            ev.get("stage") == "launcher.uncaught_exception"
            and ev.get("exception_class") == "FinancialGuardBlockedError"
            and ev.get("sanitized_code") == "second_run_forbidden_for_authorization"
            for ev in second.boundary_trace
        )
        assert list(second_out.glob("*manifest*.json")) == []
        assert cal_r8._snapshot_history_tree(ws["history_root"]) == tree_before


# ---------------------------------------------------------------------------
# 7. B08 — wire path vazio/espaços, malformed wire e perfis faltantes
# ---------------------------------------------------------------------------


def test_repro_r8_07_b08_wire_raw_path_malformed_count_and_missing_profiles(tmp_path: Path) -> None:
    """Comprova `path=""`/`"   "` inválido antes da projeção, contagem de `malformed_trace_lines`
    de wire em `invalid_wire_trace_records`, preservação do marcador OPTIONS (B05) e perfis
    reais CLI-03, sandbox sem wire, fases ausente vs totalmente filtrada e parcial PG.
    """
    # 7a) path="" e path="   " inválidos antes da projeção; OPTIONS preservado (B05).
    for bad_path in ("", "   "):
        raw_bad_wire = {
            "transport": "sync",
            "method": "POST",
            "host": "openrouter.ai",
            "path": bad_path,
        }
        assert cli_r8.is_valid_raw_wire_record_structure(raw_bad_wire) is False
        proj = cli_r8.sanitize_wire_record(raw_bad_wire)
        assert proj.get("path") is None
        assert cli_r8.is_valid_wire_record_structure(proj) is False

        res_bad_wire = cli_r8.CliRunResult(
            returncode=0,
            stdout="",
            stderr="",
            stdout_json={"status": "Passou", "reason_code": "ok"},
            wire_trace=[raw_bad_wire],
            process_trace=_make_clean_process_trace(),
            network_violations=[],
            sandbox_events=[],
            boundary_trace=[],
            observer_errors=[],
            stderr_observer_error_count=0,
            malformed_trace_lines={},
            timed_out=False,
        )
        exp = cli_r8.export_sanitized_evidence_bundle(
            tmp_path / f"r8_07_badpath_{len(bad_path)}",
            case_name=f"r8_07_badpath_{len(bad_path)}",
            run_result=res_bad_wire,
            history_root=tmp_path / "empty_h",
            output_dir=tmp_path / "empty_o",
            oracle_outcome="Passou",
        )
        s = cli_r8.read_json_object(exp / "summary.json")
        assert isinstance(s, dict)
        assert s["valid_wire_trace_count"] == 0
        assert "invalid_wire_trace_records" in s["incomplete_reasons"]

    # OPTIONS (B05) continua válido estruturalmente.
    opt_raw = {"transport": "sync", "method": "OPTIONS", "host": "openrouter.ai", "path": "/api/v1/chat/completions"}
    assert cli_r8.is_valid_raw_wire_record_structure(opt_raw) is True
    opt_proj = cli_r8.sanitize_wire_record(opt_raw)
    assert opt_proj["method"] == "[UNKNOWN_HTTP_METHOD]"
    assert cli_r8.is_valid_wire_record_structure(opt_proj) is True

    # 7b) Wire truncado junto de 1 registro válido -> `malformed_trace_lines` E `invalid_wire_trace_records`.
    valid_wire = {"transport": "sync", "method": "POST", "host": "openrouter.ai", "path": "/api/v1/chat/completions"}
    res_mixed_wire = cli_r8.CliRunResult(
        returncode=0,
        stdout="",
        stderr="",
        stdout_json={"status": "Passou", "reason_code": "ok"},
        wire_trace=[valid_wire],
        process_trace=_make_clean_process_trace(),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={"wire_trace": 1},
        timed_out=False,
    )
    exp_mix = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_07_mix_wire",
        case_name="r8_07_mix_wire",
        run_result=res_mixed_wire,
        history_root=tmp_path / "empty_h",
        output_dir=tmp_path / "empty_o",
        oracle_outcome="Passou",
    )
    sum_mix = cli_r8.read_json_object(exp_mix / "summary.json")
    assert isinstance(sum_mix, dict)
    assert sum_mix["valid_wire_trace_count"] == 1
    assert "malformed_trace_lines" in sum_mix["incomplete_reasons"]
    assert "invalid_wire_trace_records" in sum_mix["incomplete_reasons"]

    # 7c) Perfis reais CLI-03 e sandbox sem wire + fases ausente vs totalmente filtrada.
    run_id_prof = "t053-abcdef123456"
    prof_hist = tmp_path / "r8_07_prof_hist"
    prof_out = tmp_path / "r8_07_prof_out"
    (prof_hist / f"run-{run_id_prof}").mkdir(parents=True)
    prof_out.mkdir(parents=True)
    (prof_hist / f"run-{run_id_prof}" / "ledger.jsonl").write_text(
        json.dumps({"event": "opening", "authorization_id": AUTHORIZATION_ID, "utc": "2026-12-13T10:00:00Z"}) + "\n",
        encoding="utf-8",
    )
    (prof_out / "t053-manifest.json").write_text(
        json.dumps(
            {
                "run_id": run_id_prof,
                "authorization_id": AUTHORIZATION_ID,
                "status": "Bloqueado",
                "reason_code": "calibration_execution_blocked",
            }
        ),
        encoding="utf-8",
    )
    res_prof = cli_r8.CliRunResult(
        returncode=2,
        stdout="",
        stderr="",
        stdout_json={
            "run_id": run_id_prof,
            "authorization_id": AUTHORIZATION_ID,
            "status": "Bloqueado",
            "reason_code": "calibration_execution_blocked",
        },
        wire_trace=[],
        process_trace=_make_clean_process_trace(),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[{"stage": "sandbox.create_lineage_engine", "outcome": "ok"}],
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={},
        timed_out=False,
    )
    res_prof_sandbox = cli_r8.CliRunResult(
        returncode=2,
        stdout="",
        stderr="",
        stdout_json={
            "run_id": run_id_prof,
            "authorization_id": AUTHORIZATION_ID,
            "status": "Bloqueado",
            "reason_code": "calibration_execution_blocked",
        },
        wire_trace=[],
        process_trace=_make_clean_process_trace(),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[{"stage": "sandbox.create_lineage_engine", "outcome": "ok"}],
        during_inventory={
            "docker_during": [
                {"id": "abcdef123456", "name": "eval-disposable-qdrant-r807", "image": "qdrant/qdrant:v1.20.2", "state": "running"}
            ],
            "pg_dbs_during": ["postgres", "eval_ressalvas_r807"],
        },
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={},
        timed_out=False,
    )
    for prof_name, profile, prof_res in (
        ("cli03_profile", cal_r8._SCENARIO_REQ_SESSION_OPEN_PREBOOTSTRAP_NO_ADMISSION, res_prof),
        ("sandbox_no_wire", cal_r8._SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE, res_prof_sandbox),
    ):
        exp_p = cli_r8.export_sanitized_evidence_bundle(
            tmp_path / f"r8_07_{prof_name}",
            case_name=f"r8_07_{prof_name}",
            run_result=prof_res,
            history_root=prof_hist,
            output_dir=prof_out,
            oracle_outcome="Passou",
            scenario_requirements=profile,
        )
        sp = cli_r8.read_json_object(exp_p / "summary.json")
        assert isinstance(sp, dict)
        assert sp["bundle_complete"] is True, f"[{prof_name}] falhou: {sp['incomplete_reasons']}"

    # Fase ausente vs totalmente filtrada (separadamente).
    exp_absent = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_07_phase_absent",
        case_name="r8_07_phase_absent",
        run_result=res_prof,
        history_root=prof_hist,
        output_dir=prof_out,
        resource_inventory={"pg_dbs_before": ["postgres"]},
        oracle_outcome="Passou",
        scenario_requirements={"required_inventory_phases": ["docker_before", "pg_dbs_before"]},
    )
    s_abs = cli_r8.read_json_object(exp_absent / "summary.json")
    assert isinstance(s_abs, dict)
    assert "missing_required_inventory_phase:docker_before" in s_abs["incomplete_reasons"]
    assert "filtered_inventory_phase:docker_before" not in s_abs["incomplete_reasons"]

    exp_filt = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_07_phase_filtered",
        case_name="r8_07_phase_filtered",
        run_result=res_prof,
        history_root=prof_hist,
        output_dir=prof_out,
        resource_inventory={
            "docker_before": [{"id": "NOT_HEX", "name": "bad name!", "image": "", "state": ""}],
            "pg_dbs_before": ["postgres"],
        },
        oracle_outcome="Passou",
        scenario_requirements={"required_inventory_phases": ["docker_before", "pg_dbs_before"]},
    )
    s_filt = cli_r8.read_json_object(exp_filt / "summary.json")
    assert isinstance(s_filt, dict)
    assert "filtered_inventory_phase:docker_before" in s_filt["incomplete_reasons"]
    assert "missing_required_inventory_phase:docker_before" in s_filt["incomplete_reasons"]

    # 7d) Persistência parcial Docker/daemon quando a consulta PG falha no filho.
    pg_fail_dir = tmp_path / "r8_07_pg_fail_partial"
    during_file = pg_fail_dir / "during.json"
    err_file = pg_fail_dir / "obs_err.jsonl"
    pg_fail_probe = (
        "import subprocess, training_lineage\n"
        "orig_run = subprocess.run\n"
        "def _fake(cmd, *a, **kw):\n"
        "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker':\n"
        "        if cmd[1] == 'ps':\n"
        "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout='abcdef123456\\tqdrant-ok\\tqdrant/qdrant:v1.20.2\\trunning\\n', stderr='')\n"
        "        if cmd[1] == 'info':\n"
        "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout='DAEMON_PG_FAIL\\t27.5.1\\n', stderr='')\n"
        "    return orig_run(cmd, *a, **kw)\n"
        "subprocess.run = _fake\n"
        "fn = training_lineage.migrate\n"
        "capture_fn = fn.__globals__['_capture_during_inventory_safe']\n"
        "class _FailingEngine:\n"
        "    def connect(self):\n"
        "        raise RuntimeError('pg_query_failed_for_partial_test')\n"
        "capture_fn(_FailingEngine())\n"
    )
    p_pg_fail = _run_sitecustomize_probe(
        pg_fail_dir,
        pg_fail_probe,
        {
            "allow_loopback": False,
            "install_synthetic_wire": False,
            "install_boundary_observer": True,
            "during_inventory_path": str(during_file),
            "observer_errors_path": str(err_file),
            "process_trace_path": str(pg_fail_dir / "proc.jsonl"),
            "boundary_trace_path": str(pg_fail_dir / "boundary.jsonl"),
            "expected_daemon_id": "DAEMON_PG_FAIL",
            "expected_daemon_version": "27.5.1",
        },
    )
    assert p_pg_fail.returncode == 0, f"Probe parcial PG falhou: {p_pg_fail.stderr}"
    assert during_file.is_file()
    partial_inv = json.loads(during_file.read_text(encoding="utf-8"))
    assert len(partial_inv.get("docker_during", [])) == 1
    assert partial_inv.get("daemon", {}).get("daemon_identity_valid") is True
    assert "pg_dbs_during" not in partial_inv


# ---------------------------------------------------------------------------
# 8. B09 — paridade provider list com sentinela conhecida + order válido + digests
# ---------------------------------------------------------------------------


def test_repro_r8_08_b09_provider_list_parity_sentinel_and_digests(tmp_path: Path) -> None:
    """Comprova marcador único fechado `[DIVERGENT_OR_INVALID_PROVIDER]` no filho e no pai
    para TODO elemento não autorizado (incluindo sentinela conhecida) com `order` válido,
    comparando linha temporária, durável e projetada diretamente, além de digests distintos.
    """
    sentinel = "sk-or-v1-sentinel-provider-secret-r808"
    pdir = tmp_path / "r8_08_provider_parity"
    wpath = pdir / "wire.jsonl"
    probe_code = (
        "import httpx\n"
        f"SENTINEL = {sentinel!r}\n"
        f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
        "with httpx.Client() as c:\n"
        "    c.post(\n"
        "        'https://openrouter.ai/api/v1/chat/completions',\n"
        "        json={\n"
        "            'model': 'deepseek/deepseek-v3.2-20251201',\n"
        "            'provider': {\n"
        "                'only': [SENTINEL, 'other-provider', '', 123],\n"
        "                'order': [DEEPSEEK_ENDPOINT],\n"
        "                'allow_fallbacks': False,\n"
        "                'zdr': True,\n"
        "                'data_collection': 'deny',\n"
        "            },\n"
        "        },\n"
        "    )\n"
    )
    proc = _run_sitecustomize_probe(
        pdir,
        probe_code,
        {
            "allow_loopback": False,
            "install_synthetic_wire": True,
            "wire_mode": "calibration_e2e",
            "install_boundary_observer": True,
            "wire_trace_path": str(wpath),
            "process_trace_path": str(pdir / "proc.jsonl"),
            "boundary_trace_path": str(pdir / "boundary.jsonl"),
            "observer_errors_path": str(pdir / "obs_err.jsonl"),
        },
    )
    assert proc.returncode == 0, f"Probe B09 falhou: {proc.stderr}"
    raw_wire_text = wpath.read_text(encoding="utf-8")
    assert sentinel not in raw_wire_text
    temp_rows, bad_w = cli_r8.read_jsonl_records_tolerant(wpath)
    assert bad_w == 0 and len(temp_rows) == 1
    temp_row = temp_rows[0]

    # Exporta para o bundle durável e compara com projeção direta do pai.
    res_w = cli_r8.CliRunResult(
        returncode=0,
        stdout="",
        stderr="",
        stdout_json={"status": "Passou", "reason_code": "ok"},
        wire_trace=temp_rows,
        process_trace=_make_clean_process_trace(),
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
        observer_errors=[],
        stderr_observer_error_count=0,
        malformed_trace_lines={},
        timed_out=False,
    )
    exp_dir = cli_r8.export_sanitized_evidence_bundle(
        tmp_path / "r8_08_bundle",
        case_name="r8_08_parity",
        run_result=res_w,
        history_root=tmp_path / "empty_h",
        output_dir=tmp_path / "empty_o",
        extra_secrets=(sentinel,),
        oracle_outcome="Passou",
    )
    durable_text = (exp_dir / "wire_trace.jsonl").read_text(encoding="utf-8")
    assert sentinel not in durable_text
    durable_row = json.loads(durable_text.strip().splitlines()[0])

    # Projeção direta no pai sobre o payload bruto com a sentinela conhecida em `only`.
    direct_raw = dict(temp_row)
    direct_raw["provider"] = {
        "only": [sentinel, "other-provider", "", 123],
        "order": [DEEPSEEK_ENDPOINT],
        "allow_fallbacks": False,
        "zdr": True,
        "data_collection": "deny",
    }
    direct_row = cli_r8.sanitize_wire_record(direct_raw, extra_secrets=(sentinel,))

    expected_only = ["[DIVERGENT_OR_INVALID_PROVIDER]"] * 4
    assert temp_row["provider"]["only"] == expected_only
    assert temp_row["provider"]["order"] == [DEEPSEEK_ENDPOINT]
    assert durable_row == temp_row
    assert direct_row == temp_row

    # Distinção explícita de digests de dois nomes diferentes + tags fechadas no relatório admin.
    admin_rep = pg_r8.sanitize_admin_teardown_report(
        {
            "bootstrap_failed": False,
            "admin_container_name": "t054-r8-pg-admin-a1b2c3d4e5f6",
            "admin_container_id": "a1b2c3d4e5f67890",
            "daemon": {"daemon_id": "DAEMON:B09:TEST", "server_version": "27.5.1"},
            "removal": {"status": "removed", "conclusive": True, "container_id": "  a1b2c3d4e5f67890  "},
            "docker_after_admin_teardown": [
                {"id": "111111111111", "name": "foreign-alpha-secret", "image": "img:1", "state": "running"},
                {"id": "222222222222", "name": "foreign-beta-secret", "image": "img:2", "state": "running"},
            ],
            "cleanup_errors": ["admin_bootstrap_rollback:bootstrap_failed", "arbitrary free text secret!"],
        }
    )
    digests = [c["name_sha256_prefix"] for c in admin_rep["docker_after_admin_teardown"]]
    assert len(digests) == 2 and digests[0] != digests[1]
    assert "foreign-alpha-secret" not in json.dumps(admin_rep)
    assert "foreign-beta-secret" not in json.dumps(admin_rep)
    assert admin_rep["removal"]["container_id"] == "a1b2c3d4e5f6"
    assert pg_r8.sanitize_admin_teardown_report(admin_rep) == admin_rep
    assert "arbitrary free text secret!" not in json.dumps(admin_rep)


# ---------------------------------------------------------------------------
# 9. B10-2 e B10-3 — equivalência pública offline + shared oracle + wrappers sabotados
# ---------------------------------------------------------------------------


def test_repro_r8_09_b10_2_and_b10_3_public_offline_equivalence_and_sabotaged_wrappers(
    tmp_path: Path,
) -> None:
    """B10-2: equivalência pública offline real para slug e `reconciled` com returncode/motivos
    explícitos + negativos de status divergente e autorização errada coerente.
    B10-3: oráculo compartilhado `_assert_single_created_identity` na sonda nominal + wrappers
    SABOTADOS (clones pré e pós para os 4 tipos, chamando o núcleo uma única vez) + canais.
    """
    # 9a) B10-2: equivalência pública offline real para `divergent_endpoint_slug`.
    ws_slug_a = cli_r8.setup_cli_workspace(tmp_path / "r8_09_slug_a", endpoint_slug="other-provider/fp8/eu")
    ws_slug_b = cli_r8.setup_cli_workspace(tmp_path / "r8_09_slug_b", endpoint_slug="other-provider/fp8/eu")
    res_slug_a = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_slug_a, reconcile_only=False),
        history_root=ws_slug_a["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    res_slug_b = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_slug_b, reconcile_only=False),
        history_root=ws_slug_b["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res_slug_a.returncode != 0 and res_slug_b.returncode != 0
    assert res_slug_a.stdout_json is not None and res_slug_b.stdout_json is not None
    assert res_slug_a.stdout_json["status"] == "Bloqueado"
    assert res_slug_a.stdout_json["reason_code"] == "calibration_execution_blocked"
    assert res_slug_b.stdout_json["status"] == "Bloqueado"
    assert res_slug_b.stdout_json["reason_code"] == "calibration_execution_blocked"
    cal_r8._assert_cli_json_stable_equivalence(
        res_slug_b.stdout_json,
        res_slug_a.stdout_json,
        actual_output_dir=ws_slug_b["output_dir"],
        baseline_output_dir=ws_slug_a["output_dir"],
    )

    # 9b) B10-2: equivalência pública offline real para `reconciled` (`reconcile_only=True`).
    ws_rec_a = cli_r8.setup_cli_workspace(tmp_path / "r8_09_rec_a")
    ws_rec_b = cli_r8.setup_cli_workspace(tmp_path / "r8_09_rec_b")
    res_rec_a = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_rec_a, reconcile_only=True),
        history_root=ws_rec_a["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    res_rec_b = cli_r8.run_public_cli(
        tmp_path,
        cli_r8.build_cli_args(ws_rec_b, reconcile_only=True),
        history_root=ws_rec_b["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res_rec_a.returncode == 0 and res_rec_b.returncode == 0
    assert res_rec_a.stdout_json is not None and res_rec_b.stdout_json is not None
    assert res_rec_a.stdout_json["status"] == "Passou"
    assert res_rec_a.stdout_json["reason_code"] == "reconciled"
    assert res_rec_b.stdout_json["status"] == "Passou"
    assert res_rec_b.stdout_json["reason_code"] == "reconciled"
    cal_r8._assert_cli_json_stable_equivalence(
        res_rec_b.stdout_json,
        res_rec_a.stdout_json,
        actual_output_dir=ws_rec_b["output_dir"],
        baseline_output_dir=ws_rec_a["output_dir"],
    )

    # 9c) B10-2 negativos separados: status divergente e autorização errada coerente nos dois documentos.
    bad_status_dir = tmp_path / "r8_09_neg_status"
    bad_status_dir.mkdir(parents=True)
    m_status = dict(res_rec_a.stdout_json)
    m_status["status"] = "Bloqueado"
    (bad_status_dir / "t053-manifest.json").write_text(json.dumps(m_status), encoding="utf-8")
    stdout_status = dict(res_rec_a.stdout_json, manifest_path=str(bad_status_dir / "t053-manifest.json"))
    with pytest.raises(AssertionError, match="Divergência entre manifesto em disco e stdout CLI em 'status'"):
        cal_r8._assert_single_attempt_manifest_binding(stdout_status, expected_output_dir=bad_status_dir)

    bad_auth_dir = tmp_path / "r8_09_neg_auth_coherent"
    bad_auth_dir.mkdir(parents=True)
    m_auth = dict(res_rec_a.stdout_json, authorization_id="T-999")
    (bad_auth_dir / "t053-manifest.json").write_text(json.dumps(m_auth), encoding="utf-8")
    stdout_auth = dict(
        res_rec_a.stdout_json,
        authorization_id="T-999",
        manifest_path=str(bad_auth_dir / "t053-manifest.json"),
    )
    with pytest.raises(AssertionError, match="authorization_id divergente no manifesto"):
        cal_r8._assert_single_attempt_manifest_binding(stdout_auth, expected_output_dir=bad_auth_dir)

    # 9d) B10-3: sonda nominal usando o oráculo compartilhado `_assert_single_created_identity` +
    #     conferência de canais (`file` e `stderr_fallback`).
    b10_nominal_probe = (
        "import json, httpx\n"
        "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
        "from evals.tests.test_t054_cli_calibracao_r8 import _assert_single_created_identity\n"
        f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
        f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
        "created_cfgs, created_excs, created_resps = [], [], []\n"
        "o_cfg = EvalJudgeConfig.__init__\n"
        "EvalJudgeConfig.__init__ = lambda self, *a, **kw: (o_cfg(self, *a, **kw), created_cfgs.append(self))[0]\n"
        "o_exc = EvalConfigError.__init__\n"
        "EvalConfigError.__init__ = lambda self, *a, **kw: (o_exc(self, *a, **kw), created_excs.append(self))[0]\n"
        "o_resp = httpx.Response.__init__\n"
        "httpx.Response.__init__ = lambda self, *a, **kw: (o_resp(self, *a, **kw), created_resps.append(self))[0]\n"
        "base_env = {\n"
        "    'EVAL_JUDGE_MODEL': DEEPSEEK_MODEL, 'EVAL_JUDGE_ENDPOINT_SLUG': DEEPSEEK_ENDPOINT,\n"
        "    'EVAL_JUDGE_MAX_TOKENS': '2048', 'EVAL_JUDGE_MAX_CALLS': '48', 'EVAL_JUDGE_TIMEOUT_SECONDS': '60',\n"
        "    'OPENROUTER_API_KEY': 'T054-SYNTH-KEY', 'EMBEDDING_MODEL': 'gemini-embedding-2',\n"
        "    'EMBEDDING_DIM': '3072', 'EMBEDDING_FORMAT_VERSION': 'fmt-v1',\n"
        "}\n"
        "created_excs.clear()\n"
        "try:\n"
        "    EvalJudgeConfig.from_mapping(dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug'))\n"
        "except EvalConfigError as exc:\n"
        "    _assert_single_created_identity(created_excs, exc, label='EvalConfigError')\n"
        "created_cfgs.clear()\n"
        "cfg = EvalJudgeConfig.from_mapping(base_env)\n"
        "_assert_single_created_identity(created_cfgs, cfg, label='EvalJudgeConfig')\n"
        "with httpx.Client() as c:\n"
        "    created_resps.clear()\n"
        "    resp = c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': DEEPSEEK_MODEL})\n"
        "    _assert_single_created_identity(created_resps, resp, label='httpx.Response')\n"
        "print(json.dumps({'ok': True, 'provider_model': cfg.provider_model}))\n"
    )
    for mode_label, extra_cfg, expected_channel in (
        ("clean", {}, None),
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
    ):
        ndir = tmp_path / f"r8_09_nominal_{mode_label}"
        epath = ndir / "obs_err.jsonl"
        p_nom = _run_sitecustomize_probe(
            ndir,
            b10_nominal_probe,
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "calibration_e2e",
                "install_boundary_observer": True,
                "wire_trace_path": str(ndir / "wire.jsonl"),
                "observer_errors_path": str(epath),
                "process_trace_path": str(ndir / "proc.jsonl"),
                "boundary_trace_path": str(ndir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert p_nom.returncode == 0, f"Sonda nominal B10-3[{mode_label}] falhou: {p_nom.stderr}"
        out_nom = json.loads(p_nom.stdout.strip().splitlines()[-1])
        assert out_nom == {"ok": True, "provider_model": DEEPSEEK_PROVIDER_MODEL}
        errs = [
            *cli_r8.read_jsonl_records_tolerant(epath)[0],
            *cli_r8._parse_stderr_observer_errors(p_nom.stderr or ""),
        ]
        if expected_channel is None:
            assert errs == []
        else:
            stage_ch = {(e.get("stage"), e.get("channel")) for e in errs}
            assert ("judge_config.from_mapping", expected_channel) in stage_ch
            assert ("wire_trace", expected_channel) in stage_ch

    # 9e) B10-3: wrappers SABOTADOS na fronteira real para os 4 tipos (`EvalJudgeConfig`,
    #     `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`) com clones pré-criado e
    #     pós-criado tendo os MESMOS campos, chamando o núcleo exatamente 1 vez e sendo
    #     rejeitados pelo oráculo compartilhado `_assert_single_created_identity`.
    base_env = {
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
    bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG="bad/slug")

    for sabotage_timing in ("pre_clone", "post_clone"):
        # Tipo 1: EvalJudgeConfig (retorno)
        created_cfgs: list[Any] = []
        core_calls = {"n": 0}
        orig_cfg_init = EvalJudgeConfig.__init__

        def _spy_cfg_init(self: Any, *a: Any, **kw: Any) -> None:
            orig_cfg_init(self, *a, **kw)
            created_cfgs.append(self)

        def _core_cfg() -> EvalJudgeConfig:
            core_calls["n"] += 1
            return EvalJudgeConfig.from_mapping(base_env)

        def _sabotaged_cfg_wrapper() -> EvalJudgeConfig:
            if sabotage_timing == "pre_clone":
                clone = EvalJudgeConfig.from_mapping(base_env)
                _core_cfg()
                return clone
            orig = _core_cfg()
            return dc_replace(orig)

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(EvalJudgeConfig, "__init__", _spy_cfg_init)
            observed_cfg = _sabotaged_cfg_wrapper()
        assert core_calls["n"] == 1
        with pytest.raises(AssertionError):
            cal_r8._assert_single_created_identity(created_cfgs, observed_cfg, label=f"cfg_{sabotage_timing}")

        # Tipo 2: EvalConfigError (exceção)
        created_excs: list[Any] = []
        core_calls = {"n": 0}
        orig_exc_init = EvalConfigError.__init__

        def _spy_exc_init(self: Any, *a: Any, **kw: Any) -> None:
            orig_exc_init(self, *a, **kw)
            created_excs.append(self)

        def _core_exc() -> None:
            core_calls["n"] += 1
            EvalJudgeConfig.from_mapping(bad_env)

        def _sabotaged_exc_wrapper() -> None:
            if sabotage_timing == "pre_clone":
                clone_exc = EvalConfigError("eval_judge_endpoint_slug_invalid")
                try:
                    _core_exc()
                except EvalConfigError:
                    raise clone_exc from None
            try:
                _core_exc()
            except EvalConfigError as orig_err:
                raise EvalConfigError(str(orig_err)) from None

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(EvalConfigError, "__init__", _spy_exc_init)
            with pytest.raises(EvalConfigError) as caught_sab_exc:
                _sabotaged_exc_wrapper()
        assert core_calls["n"] == 1
        with pytest.raises(AssertionError):
            cal_r8._assert_single_created_identity(
                created_excs, caught_sab_exc.value, label=f"exc_{sabotage_timing}"
            )

        # Tipo 3: httpx.Response (retorno)
        created_resps: list[Any] = []
        core_calls = {"n": 0}
        orig_resp_init = httpx.Response.__init__

        def _spy_resp_init(self: Any, *a: Any, **kw: Any) -> None:
            orig_resp_init(self, *a, **kw)
            created_resps.append(self)

        def _core_resp() -> httpx.Response:
            core_calls["n"] += 1
            return httpx.Response(200, json={"ok": True})

        def _sabotaged_resp_wrapper() -> httpx.Response:
            if sabotage_timing == "pre_clone":
                clone_r = httpx.Response(200, json={"ok": True})
                _core_resp()
                return clone_r
            orig_r = _core_resp()
            return httpx.Response(orig_r.status_code, content=orig_r.content, headers=dict(orig_r.headers))

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(httpx.Response, "__init__", _spy_resp_init)
            observed_resp = _sabotaged_resp_wrapper()
        assert core_calls["n"] == 1
        with pytest.raises(AssertionError):
            cal_r8._assert_single_created_identity(
                created_resps, observed_resp, label=f"resp_{sabotage_timing}"
            )

        # Tipo 4: httpx.ReadTimeout (exceção)
        created_tos: list[Any] = []
        core_calls = {"n": 0}
        orig_to_init = httpx.ReadTimeout.__init__

        def _spy_to_init(self: Any, *a: Any, **kw: Any) -> None:
            orig_to_init(self, *a, **kw)
            created_tos.append(self)

        def _core_to() -> None:
            core_calls["n"] += 1
            raise httpx.ReadTimeout("synthetic_timeout")

        def _sabotaged_to_wrapper() -> None:
            if sabotage_timing == "pre_clone":
                clone_to = httpx.ReadTimeout("synthetic_timeout")
                try:
                    _core_to()
                except httpx.ReadTimeout:
                    raise clone_to from None
            try:
                _core_to()
            except httpx.ReadTimeout as orig_to:
                raise httpx.ReadTimeout(str(orig_to)) from None

        with pytest.MonkeyPatch.context() as mp:
            mp.setattr(httpx.ReadTimeout, "__init__", _spy_to_init)
            with pytest.raises(httpx.ReadTimeout) as caught_sab_to:
                _sabotaged_to_wrapper()
        assert core_calls["n"] == 1
        with pytest.raises(AssertionError):
            cal_r8._assert_single_created_identity(
                created_tos, caught_sab_to.value, label=f"timeout_{sabotage_timing}"
            )
