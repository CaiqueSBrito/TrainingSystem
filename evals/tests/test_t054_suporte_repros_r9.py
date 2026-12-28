"""T-054 (r9) — Suíte versionada de 5 repros offline isolados dos remanescentes da revisão r8.

Regras estritas:
- Cobre exclusivamente os 5 remanescentes demonstrados em `revisao-openai-suporte-r8.md`
  (`ctx_d774bb4e0396`):
  1. Manifesto canônico + `run_id` e `authorization_id` obrigatórios em stdout e manifesto canônico
     (sem fallback por glob/outro JSON), preservando `opening` real sem `run_id` no evento.
  2. B02 repro: controle de cursor r7 portado para vetores `docker info` malformados r8 em
     `CREATE/DROP DATABASE` + `docker run` + `docker rm` + `_stop_disposable_qdrant_container`
     no filho `sitecustomize` real, sem descartar probe DDL, contando `docker info` separado
     de eventos/tentativas/delegações e preservando identidade de retorno/erro.
  3. B07 repro: derivação a partir dos JSONLs reais do adaptador sobre o controle r7 (DB com
     tentativa + `sandbox.migrate` `ok`), aplicando `phase` lista/objeto/espaço e troca APENAS
     do papel, chamando o fallback REAL `_cleanup_timed_out_sandbox_resources` e exigindo
     inconclusivo com `trace_process:<motivo>` mantendo `DROP` + `SELECT` seguros executados
     (dublês no teste, sem Docker/PG reais).
  4. B10-2 comparação pública offline: baseline LIMPO vs braços com injeção PERTINENTE por
     cenário (`divergent_endpoint_slug` e `reconcile_only`), comparando `returncode` + campos
     estáveis, validando cada manifesto canônico/`run_id` próprios e afirmando estágio/canal
     atingidos (não duas chamadas limpas).
  5. B10-3 sabotagem no SUBPROCESSO instrumentado com `sitecustomize` real: sabotar retorno/erro
     dos wrappers reais para os 4 tipos (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`,
     `httpx.ReadTimeout`), com núcleo real observado 1 vez por braço, clones pré-criado (sem
     chamar parser/send real segunda vez) e pós-criado com os mesmos dados, rejeitados pelo
     oráculo compartilhado `_assert_single_created_identity`, além dos modos `clean`,
     `prep_file`, `write_file` e `write_stderr` incluindo `gemini_timeout` e todos os canais
     por estágio exigidos.
- Execução 100% offline: sem focal 49, sem infra real, sem API paga, sem `.env` real.
- Importa exclusivamente os módulos r9 próprios (`t054_cli_support_r9`, `t054_postgres_support_r9`,
  `test_t054_cli_calibracao_r9`) e a fixture congelada `t053_financeiro_fixtures`.
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from evals.tests import t054_cli_support_r9 as cli_r9
from evals.tests import test_t054_cli_calibracao_r9 as cal_r9
from evals.tests.t053_financeiro_fixtures import (
    AUTHORIZATION_ID,
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_PROVIDER_MODEL,
)

pytestmark = pytest.mark.t054_suporte_repro_r9


def _run_sitecustomize_probe(
    work_dir: Path,
    probe_code: str,
    harness_cfg: dict[str, Any],
    *,
    extra_args: tuple[str, ...] = ("--_in-isolated-child",),
) -> subprocess.CompletedProcess[str]:
    """Executa uma sonda Python isolada carregando o `_SITECUSTOMIZE_SOURCE` real da r9."""
    site_dir = work_dir / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "sitecustomize.py").write_text(cli_r9._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    cfg_path = work_dir / "harness_cfg.json"
    cfg_path.write_text(json.dumps(harness_cfg), encoding="utf-8")
    env = cli_r9._build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        private_home=work_dir,
    )
    return subprocess.run(
        [sys.executable, "-c", probe_code, *extra_args],
        cwd=str(work_dir),
        env=env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )


def _make_clean_process_trace(parent_pid: int = 10101, child_pid: int = 20202) -> list[dict[str, Any]]:
    base = {
        "present_sensitive_env_keys": [],
        "present_libpq_env_keys": [],
        "present_docker_env_keys": [],
        "admin_postgres_env_presence": {k: False for k in cli_r9.ADMIN_POSTGRES_ENV_KEYS},
        "litellm_local_model_cost_map": "True",
        "litellm_mode": "PRODUCTION",
        "litellm_dev_env_hot_reload_present": False,
        "runner_imported": False,
        "cwd_has_dotenv": False,
    }
    return [
        {**base, "phase": "startup", "pid": parent_pid, "ppid": 1, "in_isolated_child": False},
        {**base, "phase": "startup", "pid": child_pid, "ppid": parent_pid, "in_isolated_child": True},
        {
            **base,
            "phase": "exit",
            "pid": child_pid,
            "ppid": parent_pid,
            "in_isolated_child": True,
            "observer_failure_count": 0,
        },
        {
            **base,
            "phase": "exit",
            "pid": parent_pid,
            "ppid": 1,
            "in_isolated_child": False,
            "observer_failure_count": 0,
        },
    ]


def _write_jsonl(path: Path, rows: list[dict[str, Any] | str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [r if isinstance(r, str) else json.dumps(r, ensure_ascii=False) for r in rows]
    path.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")


# ---------------------------------------------------------------------------
# 1. Manifesto canônico + run_id e authorization_id em stdout E manifesto canônico
# ---------------------------------------------------------------------------


def test_repro_r9_01_b08_canonical_manifest_and_stdout_binding_isolated_omissions(
    tmp_path: Path,
) -> None:
    """Entrada pública offline real (`divergent_endpoint_slug`) com bytes emitidos pelo lançador:
    - Preserva `opening` real emitido SEM `run_id` no evento.
    - Exige `run_id` e `authorization_id` presentes em stdout E no manifesto CANÔNICO
      (`output_dir / "t053-manifest.json"`), com igualdade e autorização T-048, sem fallback por
      glob/outro JSON.
    - Retira cada campo isoladamente (stdout `run_id`, stdout `authorization_id`, manifesto
      `run_id`, manifesto `authorization_id`) e retira o arquivo canônico deixando outro JSON
      que casa com `*manifest*.json`; cada vetor impede `bundle_complete` com motivo específico.
    """
    ws = cli_r9.setup_cli_workspace(
        tmp_path / "r9_01_slug_real",
        endpoint_slug="other-provider/fp8/eu",
    )
    res = cli_r9.run_public_cli(
        tmp_path,
        cli_r9.build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )

    cal_r9._assert_process_isolation_invariants(res)
    cal_r9._assert_boundary_trace_allowlist(res.boundary_trace)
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
    assert isinstance(stdout_run_id, str) and cal_r9._CLI_RUN_ID_RE.fullmatch(stdout_run_id)
    assert res.stdout_json.get("authorization_id") == AUTHORIZATION_ID

    canonical_manifest_path = ws["output_dir"] / "t053-manifest.json"
    assert canonical_manifest_path.is_file() and not canonical_manifest_path.is_symlink()
    orig_manifest = json.loads(canonical_manifest_path.read_text(encoding="utf-8"))
    assert orig_manifest.get("run_id") == stdout_run_id
    assert orig_manifest.get("authorization_id") == AUTHORIZATION_ID

    ledger_path = ws["history_root"] / f"run-{stdout_run_id}" / "ledger.jsonl"
    assert ledger_path.is_file()
    raw_lines = [ln for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert len(raw_lines) == 1
    literal_opening = json.loads(raw_lines[0])
    assert literal_opening["event"] == "opening"
    assert literal_opening["authorization_id"] == AUTHORIZATION_ID
    assert "run_id" not in literal_opening

    # Controle positivo sobre os bytes reais emitidos.
    profile = cal_r9._SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION
    exp_ok = cli_r9.export_sanitized_evidence_bundle(
        tmp_path / "r9_01_bundle_ok",
        case_name="r9_01_ok",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        oracle_outcome="Passou",
        scenario_requirements=profile,
    )
    sum_ok = cli_r9.read_json_object(exp_ok / "summary.json")
    assert isinstance(sum_ok, dict)
    assert sum_ok["bundle_complete"] is True
    assert sum_ok["incomplete_reasons"] == []
    assert sum_ok["effective_evidence_status"] == "Passou"

    with cli_r9.evidence_export_scope(
        case_name="r9_01_scope_ok",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        durable_evidence_dir=tmp_path / "r9_01_scope_ok",
        fail_closed_on_incomplete=True,
        scenario_requirements=profile,
    ) as scope:
        scope.set_run_result(res)

    def _assert_negative_bundle(
        label: str,
        *,
        run_result: cli_r9.CliRunResult,
        history_root: Path,
        output_dir: Path,
        expected_reason: str,
    ) -> None:
        exp_dir = cli_r9.export_sanitized_evidence_bundle(
            tmp_path / f"r9_01_bundle_{label}",
            case_name=f"r9_01_{label}",
            run_result=run_result,
            history_root=history_root,
            output_dir=output_dir,
            oracle_outcome="Passou",
            scenario_requirements=profile,
        )
        summary = cli_r9.read_json_object(exp_dir / "summary.json")
        assert isinstance(summary, dict)
        assert summary["bundle_complete"] is False, f"[{label}] deveria impedir bundle completo"
        assert summary["effective_evidence_status"] == "Bloqueado"
        assert expected_reason in summary["incomplete_reasons"], (
            f"[{label}] motivo específico {expected_reason!r} ausente em {summary['incomplete_reasons']}"
        )
        assert "missing_required_ledger_opening" in summary["incomplete_reasons"], (
            f"[{label}] opening não pode ser considerado vinculado: {summary['incomplete_reasons']}"
        )

    # Negativo 1: retirar isoladamente `run_id` do stdout_json.
    stdout_no_run_id = {k: v for k, v in res.stdout_json.items() if k != "run_id"}
    _assert_negative_bundle(
        "stdout_missing_run_id",
        run_result=dataclasses.replace(res, stdout_json=stdout_no_run_id),
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        expected_reason="missing_stdout_run_id",
    )

    # Negativo 2: retirar isoladamente `authorization_id` do stdout_json.
    stdout_no_auth_id = {k: v for k, v in res.stdout_json.items() if k != "authorization_id"}
    _assert_negative_bundle(
        "stdout_missing_auth_id",
        run_result=dataclasses.replace(res, stdout_json=stdout_no_auth_id),
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        expected_reason="missing_stdout_authorization_id",
    )

    # Negativo 3: retirar isoladamente `run_id` do manifesto canônico `t053-manifest.json`.
    out_m_no_run = tmp_path / "r9_01_out_manifest_no_run_id"
    out_m_no_run.mkdir(parents=True)
    m_no_run = {k: v for k, v in orig_manifest.items() if k != "run_id"}
    (out_m_no_run / "t053-manifest.json").write_text(json.dumps(m_no_run), encoding="utf-8")
    _assert_negative_bundle(
        "manifest_missing_run_id",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=out_m_no_run,
        expected_reason="missing_canonical_manifest_run_id",
    )

    # Negativo 4: retirar isoladamente `authorization_id` do manifesto canônico `t053-manifest.json`.
    out_m_no_auth = tmp_path / "r9_01_out_manifest_no_auth_id"
    out_m_no_auth.mkdir(parents=True)
    m_no_auth = {k: v for k, v in orig_manifest.items() if k != "authorization_id"}
    (out_m_no_auth / "t053-manifest.json").write_text(json.dumps(m_no_auth), encoding="utf-8")
    _assert_negative_bundle(
        "manifest_missing_auth_id",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=out_m_no_auth,
        expected_reason="missing_canonical_manifest_authorization_id",
    )

    # Negativo 5: retirar o arquivo canônico `t053-manifest.json` deixando outro JSON com nome glob.
    out_glob_only = tmp_path / "r9_01_out_glob_fallback_only"
    out_glob_only.mkdir(parents=True)
    (out_glob_only / "extra-manifest-copy.json").write_text(
        json.dumps(orig_manifest), encoding="utf-8"
    )
    assert not (out_glob_only / "t053-manifest.json").exists()
    _assert_negative_bundle(
        "canonical_missing_with_glob_json",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=out_glob_only,
        expected_reason="missing_required_canonical_manifest",
    )

    # Negativo 6: divergência de `run_id` entre stdout e manifesto canônico.
    out_div_run = tmp_path / "r9_01_out_divergent_run_id"
    out_div_run.mkdir(parents=True)
    (out_div_run / "t053-manifest.json").write_text(
        json.dumps(dict(orig_manifest, run_id="t053-deadbeef0000")), encoding="utf-8"
    )
    _assert_negative_bundle(
        "divergent_run_id",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=out_div_run,
        expected_reason="mismatched_stdout_manifest_run_id",
    )

    # Negativo 7: autorização divergente no manifesto canônico (não T-048).
    out_bad_auth = tmp_path / "r9_01_out_bad_auth_manifest"
    out_bad_auth.mkdir(parents=True)
    (out_bad_auth / "t053-manifest.json").write_text(
        json.dumps(dict(orig_manifest, authorization_id="T-999")), encoding="utf-8"
    )
    _assert_negative_bundle(
        "bad_auth_manifest",
        run_result=res,
        history_root=ws["history_root"],
        output_dir=out_bad_auth,
        expected_reason="mismatched_canonical_manifest_authorization_id",
    )

    # Negativo 8: autorização divergente no stdout (não T-048).
    _assert_negative_bundle(
        "bad_auth_stdout",
        run_result=dataclasses.replace(res, stdout_json=dict(res.stdout_json, authorization_id="T-999")),
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        expected_reason="mismatched_stdout_authorization_id",
    )

    # Negativo 9: ledger em diretório aninhado sob history_root.
    nested_hist = tmp_path / "r9_01_nested_hist"
    nested_run_dir = nested_hist / "nested" / f"run-{stdout_run_id}"
    nested_run_dir.mkdir(parents=True)
    (nested_run_dir / "ledger.jsonl").write_text(
        ledger_path.read_text(encoding="utf-8"), encoding="utf-8"
    )
    _assert_negative_bundle(
        "nested_ledger_path",
        run_result=res,
        history_root=nested_hist,
        output_dir=ws["output_dir"],
        expected_reason="missing_required_ledger_opening",
    )


# ---------------------------------------------------------------------------
# 2. B02 repro — controle de cursor r7 portado para vetores info malformados r8
#    em CREATE/DROP DATABASE + docker run/rm/stop no filho sitecustomize real
# ---------------------------------------------------------------------------


def test_repro_r9_02_b02_child_sitecustomize_four_boundaries_cursor_and_info_counts(
    tmp_path: Path,
) -> None:
    """Porta o controle de `_CountingCursor` (r7) para todos os vetores `docker info` r8
    (incluindo 3ª coluna, 2ª linha e 1 coluna) nas 4 fronteiras do filho `sitecustomize` real:
    `docker run`, `docker rm` (proxy + `_stop_disposable_qdrant_container`), `CREATE DATABASE`
    e `DROP DATABASE`. Conta `docker info` separadamente de eventos de recusa, tentativas e
    delegações/cursor, e preserva identidade exata de retorno/erro.
    """
    exp_id = "DAEMON-R9-B02-ID"
    exp_ver = "27.4.0"

    child_branches = [
        ("ok", f"{exp_id}\t{exp_ver}\n", "ok", True),
        ("ok_delegate_exc", f"{exp_id}\t{exp_ver}\n", "raise_delegate", True),
        ("third_col", f"{exp_id}\t{exp_ver}\textra\n", "ok", False),
        ("second_line", f"{exp_id}\t{exp_ver}\n{exp_id}\t{exp_ver}\n", "ok", False),
        ("one_col", f"{exp_id}\n", "ok", False),
        ("id_mismatch", f"OTHER-DAEMON\t{exp_ver}\n", "ok", False),
        ("ver_mismatch", f"{exp_id}\t99.0.0\n", "ok", False),
        ("exit_nonzero", "RC_ERR", "ok", False),
        ("timeout_err", "TIMEOUT", "ok", False),
        ("fnf_err", "FNF", "ok", False),
    ]

    for label, info_mode, delegate_mode, expect_allow in child_branches:
        bdir = tmp_path / f"r9_02_child_{label}"
        bpath = bdir / "boundary.jsonl"
        ppath = bdir / "proc.jsonl"
        epath = bdir / "obs_err.jsonl"

        probe_code = (
            "import json, sqlite3, subprocess\n"
            "from sqlalchemy import create_engine, text\n"
            f"INFO_MODE = {info_mode!r}\n"
            f"DELEGATE_MODE = {delegate_mode!r}\n"
            "sentinel_run_ret = subprocess.CompletedProcess(args=['docker', 'run'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_rm_ret = subprocess.CompletedProcess(args=['docker', 'rm'], returncode=0, stdout='abcdef123456\\n', stderr='')\n"
            "sentinel_docker_exc = ValueError('sentinel_docker_delegate_failure')\n"
            "sentinel_sql_exc = sqlite3.OperationalError('sentinel_sql_cursor_failure')\n"
            "current_op = {'name': None}\n"
            "info_calls = {'docker_run': 0, 'docker_rm_proxy': 0, 'docker_stop_wrapper': 0, 'create_db': 0, 'drop_db': 0}\n"
            "delegated = {'docker_run': 0, 'docker_rm_proxy': 0, 'docker_stop_wrapper': 0, 'create_db': 0, 'drop_db': 0}\n"
            "orig_sub_run = subprocess.run\n"
            "def _fake_sub_run(cmd, *a, **kw):\n"
            "    if isinstance(cmd, (list, tuple)) and len(cmd) >= 2 and cmd[0] == 'docker':\n"
            "        if cmd[1] == 'info':\n"
            "            op = current_op['name']\n"
            "            if op in info_calls:\n"
            "                info_calls[op] += 1\n"
            "            if INFO_MODE == 'RC_ERR':\n"
            "                return subprocess.CompletedProcess(args=cmd, returncode=1, stdout='', stderr='err')\n"
            "            if INFO_MODE == 'TIMEOUT':\n"
            "                raise subprocess.TimeoutExpired(cmd=cmd, timeout=1.0)\n"
            "            if INFO_MODE == 'FNF':\n"
            "                raise FileNotFoundError('docker')\n"
            "            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout=INFO_MODE, stderr='')\n"
            "        if cmd[1] == 'run':\n"
            "            delegated['docker_run'] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_docker_exc\n"
            "            return sentinel_run_ret\n"
            "        if cmd[1] == 'rm':\n"
            "            op = current_op['name']\n"
            "            if op in ('docker_rm_proxy', 'docker_stop_wrapper'):\n"
            "                delegated[op] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_docker_exc\n"
            "            return sentinel_rm_ret\n"
            "    return orig_sub_run(cmd, *a, **kw)\n"
            "subprocess.run = _fake_sub_run\n"
            "class _CountingCursor(sqlite3.Cursor):\n"
            "    def execute(self, sql, *a, **kw):\n"
            "        s = str(sql).upper()\n"
            "        if 'CREATE DATABASE' in s:\n"
            "            delegated['create_db'] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_sql_exc\n"
            "            return self\n"
            "        if 'DROP DATABASE' in s:\n"
            "            delegated['drop_db'] += 1\n"
            "            if DELEGATE_MODE == 'raise_delegate':\n"
            "                raise sentinel_sql_exc\n"
            "            return self\n"
            "        return super().execute(sql, *a, **kw)\n"
            "class _CountingConnection(sqlite3.Connection):\n"
            "    def cursor(self, *a, **kw):\n"
            "        return super().cursor(_CountingCursor)\n"
            "def _make_test_engine():\n"
            "    return create_engine('sqlite:///:memory:', creator=lambda: sqlite3.connect(':memory:', factory=_CountingConnection))\n"
            "import evals.runner_ressalvas as rr\n"
            "import training_lineage as tl\n"
            "import training_lineage.config as tl_cfg\n"
            "tl_cfg.create_engine = lambda *a, **kw: _make_test_engine()\n"
            "tl_cfg.database_url = lambda *a, **kw: 'sqlite:///:memory:'\n"
            "engine = tl.create_lineage_engine()\n"
            "out = {}\n"
            "# 1) docker run via proxy\n"
            "current_op['name'] = 'docker_run'\n"
            "try:\n"
            "    r = rr.subprocess.run(['docker', 'run', '-d', '--name', 'eval-disposable-qdrant-r902', 'img'])\n"
            "    out['docker_run'] = {'ok': True, 'same_ret': (r is sentinel_run_ret), 'same_exc': False, 'exc_cls': None}\n"
            "except Exception as exc:\n"
            "    out['docker_run'] = {'ok': False, 'same_ret': False, 'same_exc': (exc is sentinel_docker_exc), 'exc_cls': type(exc).__name__}\n"
            "# 2a) docker rm via proxy\n"
            "current_op['name'] = 'docker_rm_proxy'\n"
            "try:\n"
            "    r2 = rr.subprocess.run(['docker', 'rm', '-f', 'eval-disposable-qdrant-r902'])\n"
            "    out['docker_rm_proxy'] = {'ok': True, 'same_ret': (r2 is sentinel_rm_ret), 'same_exc': False, 'exc_cls': None}\n"
            "except Exception as exc:\n"
            "    out['docker_rm_proxy'] = {'ok': False, 'same_ret': False, 'same_exc': (exc is sentinel_docker_exc), 'exc_cls': type(exc).__name__}\n"
            "# 2b) docker rm via _stop_disposable_qdrant_container wrapper\n"
            "current_op['name'] = 'docker_stop_wrapper'\n"
            "try:\n"
            "    rr._stop_disposable_qdrant_container('eval-disposable-qdrant-r902')\n"
            "    out['docker_stop_wrapper'] = {'ok': True, 'same_exc': False, 'exc_cls': None}\n"
            "except Exception as exc:\n"
            "    out['docker_stop_wrapper'] = {'ok': False, 'same_exc': (exc is sentinel_docker_exc), 'exc_cls': type(exc).__name__}\n"
            "# 3) CREATE DATABASE via real SQLAlchemy listener\n"
            "current_op['name'] = 'create_db'\n"
            "try:\n"
            "    with engine.connect() as conn:\n"
            "        conn.execute(text('CREATE DATABASE \"eval_ressalvas_r902\" TEMPLATE template0'))\n"
            "    out['create_db'] = {'ok': True, 'same_exc': False, 'exc_cls': None}\n"
            "except Exception as exc:\n"
            "    orig = getattr(exc, 'orig', None)\n"
            "    out['create_db'] = {'ok': False, 'same_exc': (exc is sentinel_sql_exc or orig is sentinel_sql_exc), 'exc_cls': type(exc).__name__}\n"
            "# 4) DROP DATABASE via real SQLAlchemy listener\n"
            "current_op['name'] = 'drop_db'\n"
            "try:\n"
            "    with engine.connect() as conn:\n"
            "        conn.execute(text('DROP DATABASE IF EXISTS \"eval_ressalvas_r902\" WITH (FORCE)'))\n"
            "    out['drop_db'] = {'ok': True, 'same_exc': False, 'exc_cls': None}\n"
            "except Exception as exc:\n"
            "    orig = getattr(exc, 'orig', None)\n"
            "    out['drop_db'] = {'ok': False, 'same_exc': (exc is sentinel_sql_exc or orig is sentinel_sql_exc), 'exc_cls': type(exc).__name__}\n"
            "out['info_calls'] = info_calls\n"
            "out['delegated'] = delegated\n"
            "print(json.dumps(out))\n"
        )

        proc = _run_sitecustomize_probe(
            bdir,
            probe_code,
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
        b_events, b_bad = cli_r9.read_jsonl_records_tolerant(bpath)
        assert b_bad == 0

        verify_run = [e for e in b_events if e.get("stage") == "sandbox.docker_run_daemon_verify"]
        verify_rm = [e for e in b_events if e.get("stage") == "sandbox.docker_rm_daemon_verify"]
        verify_create = [e for e in b_events if e.get("stage") == "sandbox.create_database_daemon_verify"]
        verify_drop = [e for e in b_events if e.get("stage") == "sandbox.drop_database_daemon_verify"]
        attempt_run = [e for e in b_events if e.get("stage") == "sandbox.docker_run_attempt"]
        attempt_create = [e for e in b_events if e.get("stage") == "sandbox.create_database_attempt"]
        attempt_drop = [e for e in b_events if e.get("stage") == "sandbox.drop_database_attempt"]

        # Contagem de consultas `docker info` separada de eventos de recusa, tentativas e delegações.
        assert out["info_calls"]["docker_run"] == 1
        assert out["info_calls"]["docker_rm_proxy"] == 1
        assert out["info_calls"]["create_db"] == 1
        assert out["info_calls"]["drop_db"] == 1

        if expect_allow:
            # No positivo, `_stop_disposable_qdrant_container` verifica o daemon e delega ao proxy
            # que também verifica o daemon antes de `docker rm` (2 consultas info no total).
            assert out["info_calls"]["docker_stop_wrapper"] == 2
            assert verify_run == [] and verify_rm == [] and verify_create == [] and verify_drop == []
            assert len(attempt_run) == 1
            assert len(attempt_create) == 1
            assert len(attempt_drop) == 1
            for op_key in ("docker_run", "docker_rm_proxy", "docker_stop_wrapper", "create_db", "drop_db"):
                assert out["delegated"][op_key] == 1, f"[{label}] {op_key} deveria atingir delegação/cursor 1 vez"
            if delegate_mode == "ok":
                assert out["docker_run"]["ok"] is True and out["docker_run"]["same_ret"] is True
                assert out["docker_rm_proxy"]["ok"] is True and out["docker_rm_proxy"]["same_ret"] is True
                assert out["docker_stop_wrapper"]["ok"] is True
                assert out["create_db"]["ok"] is True
                assert out["drop_db"]["ok"] is True
            else:
                assert out["docker_run"]["same_exc"] is True
                assert out["docker_rm_proxy"]["same_exc"] is True
                assert out["docker_stop_wrapper"]["same_exc"] is True
                assert out["create_db"]["same_exc"] is True
                assert out["drop_db"]["same_exc"] is True
        else:
            # Na recusa, `_stop_disposable_qdrant_container` bloqueia na própria pré-condição (1 info).
            assert out["info_calls"]["docker_stop_wrapper"] == 1
            assert len(verify_run) == 1
            assert len(verify_rm) == 2  # 1 do proxy direto + 1 do wrapper `_stop_disposable_qdrant_container`
            assert len(verify_create) == 1
            assert len(verify_drop) == 1
            assert attempt_run == [] and attempt_create == [] and attempt_drop == []
            for op_key in ("docker_run", "docker_rm_proxy", "docker_stop_wrapper", "create_db", "drop_db"):
                assert out["delegated"][op_key] == 0, f"[{label}] {op_key} deve ter 0 delegações/cursor após recusa"
                assert out[op_key]["ok"] is False
                assert out[op_key]["exc_cls"] == "RuntimeError"


# ---------------------------------------------------------------------------
# 3. B07 repro — derivação JSONL real + fallback REAL continuando DROP+SELECT
#    seguro com `phase` malformado (lista/objeto/espaço) e troca APENAS de papel
# ---------------------------------------------------------------------------


def test_repro_r9_03_b07_malformed_phase_and_role_flip_real_fallback_continues_safe_drop_select(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Parte do controle r7 (DB com `create_database_attempt` + `sandbox.migrate` `ok`),
    deriva `trace_integrity` dos JSONLs reais via `derive_trace_integrity_from_files`,
    aplica `phase` lista/objeto/espaço e troca APENAS do papel, chama o fallback REAL
    `_cleanup_timed_out_sandbox_resources` (com dublês no teste, sem Docker/PG reais) e
    exige `status == "inconclusive"`, `conclusive is False`, `trace_process:<motivo>` em
    `errors`, mas `DROP` + `SELECT` seguros efetivamente executados.
    """
    good_boundary = [
        {"stage": "sandbox.create_database_attempt", "outcome": "attempt", "database_name": "eval_ressalvas_r9ok"},
        {"stage": "sandbox.migrate", "outcome": "ok", "database_name": "eval_ressalvas_r9ok"},
    ]
    good_proc = _make_clean_process_trace(parent_pid=101, child_pid=202)

    def _run_fallback_from_files(
        subdir: str,
        *,
        proc_rows: list[dict[str, Any]],
        boundary_rows: list[dict[str, Any]],
    ) -> tuple[dict[str, Any], dict[str, Any], list[list[str]]]:
        d = tmp_path / subdir
        p_proc = d / "process_trace.jsonl"
        p_bound = d / "boundary_trace.jsonl"
        _write_jsonl(p_proc, proc_rows)
        _write_jsonl(p_bound, boundary_rows)
        derived = cli_r9.derive_trace_integrity_from_files(
            boundary_trace_path=p_bound,
            process_trace_path=p_proc,
            expect_parent=True,
            expect_child=True,
            forbid_child=False,
        )
        sub_calls: list[list[str]] = []

        def _fake_sub_run(cmd: list[str], *a: Any, **kw: Any) -> subprocess.CompletedProcess[str]:
            sub_calls.append(list(cmd))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        with monkeypatch.context() as mp:
            mp.setattr(cli_r9, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
            mp.setattr(cli_r9.subprocess, "run", _fake_sub_run)
            tc = cli_r9._cleanup_timed_out_sandbox_resources(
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

    def _assert_safe_drop_and_select(calls: list[list[str]], label: str) -> None:
        assert len(calls) == 2, f"[{label}] esperado exatamente 2 comandos (DROP + SELECT), obtido {calls}"
        drop_cmd_str = " ".join(calls[0])
        select_cmd_str = " ".join(calls[1])
        assert "DROP DATABASE IF EXISTS" in drop_cmd_str and "eval_ressalvas_r9ok" in drop_cmd_str
        assert "SELECT" in select_cmd_str and "eval_ressalvas_r9ok" in select_cmd_str

    # Controle positivo r7: limpo e conclusivo, com DROP + SELECT executados.
    derived_ok, tc_ok, calls_ok = _run_fallback_from_files(
        "r9_03_control_clean", proc_rows=good_proc, boundary_rows=good_boundary
    )
    assert derived_ok["trace_integrity"]["process_integrity_ok"] is True
    assert tc_ok["status"] == "clean"
    assert tc_ok["conclusive"] is True
    assert tc_ok["errors"] == []
    _assert_safe_drop_and_select(calls_ok, "control_clean")

    # 4 vetores: `phase` lista, objeto, string com espaços e troca APENAS de papel (`in_isolated_child`).
    mutations: list[tuple[str, list[dict[str, Any]], list[str]]] = [
        (
            "phase_list",
            [{**good_proc[0], "phase": []}, *good_proc[1:]],
            ["invalid_process_trace_records"],
        ),
        (
            "phase_dict",
            [{**good_proc[0], "phase": {"x": 1}}, *good_proc[1:]],
            ["invalid_process_trace_records"],
        ),
        (
            "phase_padded_str",
            [{**good_proc[0], "phase": " startup "}, *good_proc[1:]],
            ["invalid_process_trace_records"],
        ),
        (
            "role_flip_only",
            [*good_proc[:-1], {**good_proc[-1], "in_isolated_child": True}],
            [
                "reused_pid_across_process_roles",
                "unmatched_process_startup_identity",
                "orphan_process_exit_identity",
            ],
        ),
    ]

    for label, mut_proc, expected_reasons in mutations:
        derived_mut, tc_mut, calls_mut = _run_fallback_from_files(
            f"r9_03_{label}", proc_rows=mut_proc, boundary_rows=good_boundary
        )
        assert derived_mut["trace_integrity"]["process_integrity_ok"] is False
        for reason in expected_reasons:
            assert reason in derived_mut["trace_integrity"]["process_integrity_reasons"]
            assert f"trace_process:{reason}" in tc_mut["errors"], (
                f"[{label}] esperado trace_process:{reason} em {tc_mut['errors']}"
            )
        assert tc_mut["status"] == "inconclusive"
        assert tc_mut["conclusive"] is False
        # Remoção segura do DB comprovado continua mesmo com trace inconclusivo.
        _assert_safe_drop_and_select(calls_mut, label)

        # Concordância dos 3 consumidores: bundle e oráculo de isolamento rejeitam com os mesmos motivos.
        fake_res = cli_r9.CliRunResult(
            returncode=0,
            stdout="",
            stderr="",
            stdout_json={"status": "Passou", "reason_code": "ok"},
            wire_trace=[],
            process_trace=mut_proc,
            network_violations=[],
            sandbox_events=[],
            boundary_trace=[],
            observer_errors=[],
            stderr_observer_error_count=0,
            malformed_trace_lines={},
            timed_out=False,
        )
        bdir = cli_r9.export_sanitized_evidence_bundle(
            tmp_path / f"r9_03_bundle_{label}",
            case_name=f"r9_03_{label}",
            run_result=fake_res,
            history_root=tmp_path / f"r9_03_hist_{label}",
            output_dir=tmp_path / f"r9_03_out_{label}",
            oracle_outcome="Passou",
        )
        bsum = cli_r9.read_json_object(bdir / "summary.json")
        assert isinstance(bsum, dict)
        assert bsum["bundle_complete"] is False
        for reason in expected_reasons:
            assert reason in bsum["incomplete_reasons"]
        with pytest.raises(AssertionError, match=expected_reasons[0]):
            cal_r9._assert_process_isolation_invariants(fake_res)


# ---------------------------------------------------------------------------
# 4. B10-2 comparação pública offline: baseline LIMPO vs injeção PERTINENTE
#    por cenário (`divergent_endpoint_slug` e `reconcile_only`)
# ---------------------------------------------------------------------------


def test_repro_r9_04_b10_2_public_offline_clean_vs_injected_slug_and_reconcile(
    tmp_path: Path,
) -> None:
    """Compara baseline LIMPO vs braços com injeção PERTINENTE na entrada pública offline
    `run_public_cli` para ambos os cenários (`divergent_endpoint_slug` e `reconcile_only`),
    validando `returncode` + campos estáveis, vínculo de manifesto canônico/`run_id` próprios
    e estágio/canal efetivamente atingidos. Também preserva negativos de vínculo.
    """
    # 4a) Cenário `divergent_endpoint_slug` (reconcile_only=False): limpo vs injeções pertinentes.
    ws_slug_clean = cli_r9.setup_cli_workspace(
        tmp_path / "r9_04_slug_clean", endpoint_slug="other-provider/fp8/eu"
    )
    res_slug_clean = cli_r9.run_public_cli(
        tmp_path,
        cli_r9.build_cli_args(ws_slug_clean, reconcile_only=False),
        history_root=ws_slug_clean["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    cal_r9._assert_process_isolation_invariants(res_slug_clean)
    assert res_slug_clean.returncode != 0
    assert isinstance(res_slug_clean.stdout_json, dict)
    assert res_slug_clean.stdout_json["status"] == "Bloqueado"
    assert res_slug_clean.stdout_json["reason_code"] == "calibration_execution_blocked"
    assert res_slug_clean.observer_errors == []

    for mode_label, inject_kw, expected_channel in (
        (
            "prep_file",
            {
                "inject_observer_prep_failure": True,
                "inject_observer_failure_stages": ["judge_config.from_mapping"],
            },
            "file",
        ),
        (
            "write_stderr",
            {
                "inject_observer_write_failure": True,
                "inject_observer_error_channel_failure": True,
                "inject_observer_failure_stages": ["judge_config.from_mapping"],
            },
            "stderr_fallback",
        ),
    ):
        ws_slug_inj = cli_r9.setup_cli_workspace(
            tmp_path / f"r9_04_slug_{mode_label}", endpoint_slug="other-provider/fp8/eu"
        )
        res_slug_inj = cli_r9.run_public_cli(
            tmp_path,
            cli_r9.build_cli_args(ws_slug_inj, reconcile_only=False),
            history_root=ws_slug_inj["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
            **inject_kw,
        )
        assert res_slug_inj.returncode == res_slug_clean.returncode != 0
        assert isinstance(res_slug_inj.stdout_json, dict)
        assert res_slug_inj.stdout_json["status"] == "Bloqueado"
        assert res_slug_inj.stdout_json["reason_code"] == "calibration_execution_blocked"
        cal_r9._assert_cli_json_stable_equivalence(
            res_slug_inj.stdout_json,
            res_slug_clean.stdout_json,
            actual_output_dir=ws_slug_inj["output_dir"],
            baseline_output_dir=ws_slug_clean["output_dir"],
        )
        assert any(
            e.get("stage") == "judge_config.from_mapping" and e.get("channel") == expected_channel
            for e in res_slug_inj.observer_errors
        ), f"slug[{mode_label}] não atingiu estágio/canal esperado: {res_slug_inj.observer_errors}"
        with pytest.raises(AssertionError, match="instrumentação do observador"):
            cal_r9._assert_process_isolation_invariants(res_slug_inj)

    # 4b) Cenário `reconcile_only=True`: limpo vs injeções pertinentes em `process_state.startup`.
    ws_rec_clean = cli_r9.setup_cli_workspace(tmp_path / "r9_04_rec_clean")
    res_rec_clean = cli_r9.run_public_cli(
        tmp_path,
        cli_r9.build_cli_args(ws_rec_clean, reconcile_only=True),
        history_root=ws_rec_clean["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    cal_r9._assert_process_isolation_invariants(res_rec_clean)
    assert res_rec_clean.returncode == 0
    assert isinstance(res_rec_clean.stdout_json, dict)
    assert res_rec_clean.stdout_json["status"] == "Passou"
    assert res_rec_clean.stdout_json["reason_code"] == "reconciled"
    assert res_rec_clean.observer_errors == []

    for mode_label, inject_kw, expected_channel in (
        (
            "prep_file",
            {
                "inject_observer_prep_failure": True,
                "inject_observer_failure_stages": ["process_state.startup"],
            },
            "file",
        ),
        (
            "write_stderr",
            {
                "inject_observer_write_failure": True,
                "inject_observer_error_channel_failure": True,
                "inject_observer_failure_stages": ["process_state.startup"],
            },
            "stderr_fallback",
        ),
    ):
        ws_rec_inj = cli_r9.setup_cli_workspace(tmp_path / f"r9_04_rec_{mode_label}")
        res_rec_inj = cli_r9.run_public_cli(
            tmp_path,
            cli_r9.build_cli_args(ws_rec_inj, reconcile_only=True),
            history_root=ws_rec_inj["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
            **inject_kw,
        )
        assert res_rec_inj.returncode == res_rec_clean.returncode == 0
        assert isinstance(res_rec_inj.stdout_json, dict)
        assert res_rec_inj.stdout_json["status"] == "Passou"
        assert res_rec_inj.stdout_json["reason_code"] == "reconciled"
        cal_r9._assert_cli_json_stable_equivalence(
            res_rec_inj.stdout_json,
            res_rec_clean.stdout_json,
            actual_output_dir=ws_rec_inj["output_dir"],
            baseline_output_dir=ws_rec_clean["output_dir"],
        )
        assert any(
            e.get("stage") == "process_state.startup" and e.get("channel") == expected_channel
            for e in res_rec_inj.observer_errors
        ), f"reconcile[{mode_label}] não atingiu estágio/canal esperado: {res_rec_inj.observer_errors}"
        with pytest.raises(AssertionError, match="instrumentação do observador"):
            cal_r9._assert_process_isolation_invariants(res_rec_inj)

    # 4c) Negativos de vínculo de manifesto por tentativa (status divergente e auth errada coerente).
    bad_status_dir = tmp_path / "r9_04_neg_status"
    bad_status_dir.mkdir(parents=True)
    m_status = dict(res_rec_clean.stdout_json, status="Bloqueado")
    (bad_status_dir / "t053-manifest.json").write_text(json.dumps(m_status), encoding="utf-8")
    stdout_status = dict(res_rec_clean.stdout_json, manifest_path=str(bad_status_dir / "t053-manifest.json"))
    with pytest.raises(AssertionError, match="Divergência entre manifesto em disco e stdout CLI em 'status'"):
        cal_r9._assert_single_attempt_manifest_binding(stdout_status, expected_output_dir=bad_status_dir)

    bad_auth_dir = tmp_path / "r9_04_neg_auth"
    bad_auth_dir.mkdir(parents=True)
    m_auth = dict(res_rec_clean.stdout_json, authorization_id="T-999")
    (bad_auth_dir / "t053-manifest.json").write_text(json.dumps(m_auth), encoding="utf-8")
    stdout_auth = dict(
        res_rec_clean.stdout_json,
        authorization_id="T-999",
        manifest_path=str(bad_auth_dir / "t053-manifest.json"),
    )
    with pytest.raises(AssertionError, match="authorization_id divergente no manifesto"):
        cal_r9._assert_single_attempt_manifest_binding(stdout_auth, expected_output_dir=bad_auth_dir)


# ---------------------------------------------------------------------------
# 5. B10-3 sabotagem no SUBPROCESSO instrumentado com sitecustomize real +
#    todos os canais (clean, prep_file, write_file, write_stderr) inclusive gemini_timeout
# ---------------------------------------------------------------------------


def test_repro_r9_05_b10_3_subprocess_sitecustomize_sabotaged_wrappers_and_all_channels_including_timeout(
    tmp_path: Path,
) -> None:
    """No SUBPROCESSO instrumentado com `sitecustomize` real:
    - Exercita `clean`, `prep_file`, `write_file` e `write_stderr` para a sonda principal
      (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`) E para `gemini_timeout`
      (`httpx.ReadTimeout`), exigindo todos os canais por estágio.
    - Sabota o retorno/erro dos WRAPPERS REAIS (`EvalJudgeConfig.from_mapping` e `httpx.Client.send`)
      para os 4 tipos (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`)
      em 8 braços subprocesso (`pre_clone` e `post_clone`): núcleo real observado 1 única vez por
      braço (confirmado também em `boundary.jsonl` / `wire.jsonl`), clone pré-criado via construtor
      com campos idênticos sem chamar o parser/send real segunda vez ou clone pós-criado com mesmos
      dados, e rejeição pelo oráculo compartilhado `_assert_single_created_identity`.
    """
    all_modes = (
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

    # 5a) Sonda nominal principal nos 4 modos (`clean`, `prep_file`, `write_file`, `write_stderr`).
    nominal_main_probe = (
        "import json, httpx\n"
        "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
        "from evals.tests.test_t054_cli_calibracao_r9 import _assert_single_created_identity\n"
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
        "print(json.dumps({'ok': True, 'provider_model': cfg.provider_model, 'status': resp.status_code}))\n"
    )
    nominal_outputs: dict[str, dict[str, Any]] = {}
    for mode_label, extra_cfg, expected_channel in all_modes:
        ndir = tmp_path / f"r9_05_nominal_main_{mode_label}"
        epath = ndir / "obs_err.jsonl"
        p_nom = _run_sitecustomize_probe(
            ndir,
            nominal_main_probe,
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
        assert p_nom.returncode == 0, f"Sonda nominal main[{mode_label}] falhou: {p_nom.stderr}"
        nominal_outputs[mode_label] = json.loads(p_nom.stdout.strip().splitlines()[-1])
        assert nominal_outputs[mode_label] == {
            "ok": True,
            "provider_model": DEEPSEEK_PROVIDER_MODEL,
            "status": 200,
        }
        errs = [
            *cli_r9.read_jsonl_records_tolerant(epath)[0],
            *cli_r9._parse_stderr_observer_errors(p_nom.stderr or ""),
        ]
        if expected_channel is None:
            assert errs == []
        else:
            stage_ch = {(e.get("stage"), e.get("channel")) for e in errs}
            assert ("judge_config.from_mapping", expected_channel) in stage_ch
            assert ("wire_trace", expected_channel) in stage_ch

    # 5b) Sonda nominal `gemini_timeout` (`httpx.ReadTimeout`) nos 4 modos (`clean`, `prep_file`, `write_file`, `write_stderr`).
    nominal_timeout_probe = (
        "import json, httpx\n"
        "from evals.tests.test_t054_cli_calibracao_r9 import _assert_single_created_identity\n"
        "created_tos = []\n"
        "o_to = httpx.ReadTimeout.__init__\n"
        "httpx.ReadTimeout.__init__ = lambda self, *a, **kw: (o_to(self, *a, **kw), created_tos.append(self))[0]\n"
        "caught_cls = None\n"
        "with httpx.Client() as c:\n"
        "    created_tos.clear()\n"
        "    try:\n"
        "        c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent', json={'contents': [{'parts': [{'text': 'hi'}]}]})\n"
        "    except httpx.ReadTimeout as exc:\n"
        "        caught_cls = type(exc).__name__\n"
        "        _assert_single_created_identity(created_tos, exc, label='httpx.ReadTimeout')\n"
        "print(json.dumps({'caught_cls': caught_cls}))\n"
    )
    for mode_label, extra_cfg, expected_channel in all_modes:
        tdir = tmp_path / f"r9_05_nominal_timeout_{mode_label}"
        tepath = tdir / "obs_err.jsonl"
        twpath = tdir / "wire.jsonl"
        p_to = _run_sitecustomize_probe(
            tdir,
            nominal_timeout_probe,
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": "gemini_timeout",
                "install_boundary_observer": True,
                "wire_trace_path": str(twpath),
                "observer_errors_path": str(tepath),
                "process_trace_path": str(tdir / "proc.jsonl"),
                "boundary_trace_path": str(tdir / "boundary.jsonl"),
                **extra_cfg,
            },
        )
        assert p_to.returncode == 0, f"Sonda nominal gemini_timeout[{mode_label}] falhou: {p_to.stderr}"
        assert json.loads(p_to.stdout.strip().splitlines()[-1]) == {"caught_cls": "ReadTimeout"}
        terrs = [
            *cli_r9.read_jsonl_records_tolerant(tepath)[0],
            *cli_r9._parse_stderr_observer_errors(p_to.stderr or ""),
        ]
        if expected_channel is None:
            assert terrs == []
            assert twpath.is_file() and twpath.read_text(encoding="utf-8").strip()
        else:
            t_stage_ch = {(e.get("stage"), e.get("channel")) for e in terrs}
            assert ("wire_trace", expected_channel) in t_stage_ch

    # 5c) Sabotagem dos WRAPPERS REAIS no SUBPROCESSO instrumentado com `sitecustomize` real
    #     para os 4 tipos (`EvalJudgeConfig`, `EvalConfigError`, `httpx.Response`, `httpx.ReadTimeout`)
    #     × 2 timings (`pre_clone` e `post_clone`) = 8 braços subprocesso.
    sabotage_cases = [
        ("EvalJudgeConfig", "pre_clone", "calibration_e2e", "boundary"),
        ("EvalJudgeConfig", "post_clone", "calibration_e2e", "boundary"),
        ("EvalConfigError", "pre_clone", "calibration_e2e", "boundary"),
        ("EvalConfigError", "post_clone", "calibration_e2e", "boundary"),
        ("httpx.Response", "pre_clone", "calibration_e2e", "wire"),
        ("httpx.Response", "post_clone", "calibration_e2e", "wire"),
        ("httpx.ReadTimeout", "pre_clone", "gemini_timeout", "wire"),
        ("httpx.ReadTimeout", "post_clone", "gemini_timeout", "wire"),
    ]

    for target_type, timing, wire_mode, trace_kind in sabotage_cases:
        sdir = tmp_path / f"r9_05_sabotage_{target_type.replace('.', '_')}_{timing}"
        bpath = sdir / "boundary.jsonl"
        wpath = sdir / "wire.jsonl"
        sabotage_probe = (
            "import dataclasses, json, httpx\n"
            "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
            "from evals.tests.test_t054_cli_calibracao_r9 import _assert_single_created_identity\n"
            f"TARGET_TYPE = {target_type!r}\n"
            f"TIMING = {timing!r}\n"
            f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
            f"DEEPSEEK_PROVIDER_MODEL = {DEEPSEEK_PROVIDER_MODEL!r}\n"
            f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
            "base_env = {\n"
            "    'EVAL_JUDGE_MODEL': DEEPSEEK_MODEL, 'EVAL_JUDGE_ENDPOINT_SLUG': DEEPSEEK_ENDPOINT,\n"
            "    'EVAL_JUDGE_MAX_TOKENS': '2048', 'EVAL_JUDGE_MAX_CALLS': '48', 'EVAL_JUDGE_TIMEOUT_SECONDS': '60',\n"
            "    'OPENROUTER_API_KEY': 'T054-SYNTH-KEY', 'EMBEDDING_MODEL': 'gemini-embedding-2',\n"
            "    'EMBEDDING_DIM': '3072', 'EMBEDDING_FORMAT_VERSION': 'fmt-v1',\n"
            "}\n"
            "bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug')\n"
            "core_calls = {'n': 0}\n"
            "created = []\n"
            "same_data = False\n"
            "distinct_identity = False\n"
            "oracle_rejected = False\n"
            "if TARGET_TYPE == 'EvalJudgeConfig':\n"
            "    orig_init = EvalJudgeConfig.__init__\n"
            "    EvalJudgeConfig.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_wrapper = EvalJudgeConfig.from_mapping\n"
            "    @classmethod\n"
            "    def _sabotaged_from_mapping(cls, env_map, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = EvalJudgeConfig(\n"
            "                judge_model=DEEPSEEK_MODEL,\n"
            "                provider='openrouter',\n"
            "                provider_model=DEEPSEEK_PROVIDER_MODEL,\n"
            "                api_key='T054-SYNTH-KEY',\n"
            "                temperature=0.0,\n"
            "                top_p=1.0,\n"
            "                seed=42,\n"
            "                embedding_key='gemini-embedding-2@3072@fmt-v1',\n"
            "                config_version='ragas-0.4-litellm-instructor-v1',\n"
            "                endpoint_slug=DEEPSEEK_ENDPOINT,\n"
            "                max_tokens=2048,\n"
            "                max_calls=48,\n"
            "                timeout_seconds=60.0,\n"
            "            )\n"
            "            core_calls['n'] += 1\n"
            "            orig = real_wrapper(env_map, *a, **kw)\n"
            "            same_data = (clone == orig)\n"
            "            distinct_identity = (clone is not orig)\n"
            "            return clone\n"
            "        core_calls['n'] += 1\n"
            "        orig = real_wrapper(env_map, *a, **kw)\n"
            "        clone = dataclasses.replace(orig)\n"
            "        same_data = (clone == orig)\n"
            "        distinct_identity = (clone is not orig)\n"
            "        return clone\n"
            "    EvalJudgeConfig.from_mapping = _sabotaged_from_mapping\n"
            "    observed = EvalJudgeConfig.from_mapping(base_env)\n"
            "    try:\n"
            "        _assert_single_created_identity(created, observed, label='EvalJudgeConfig')\n"
            "    except AssertionError:\n"
            "        oracle_rejected = True\n"
            "elif TARGET_TYPE == 'EvalConfigError':\n"
            "    orig_init = EvalConfigError.__init__\n"
            "    EvalConfigError.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_wrapper = EvalJudgeConfig.from_mapping\n"
            "    @classmethod\n"
            "    def _sabotaged_from_mapping_err(cls, env_map, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = EvalConfigError('EVAL_JUDGE_ENDPOINT_SLUG ausente ou inválido para DeepSeek')\n"
            "            core_calls['n'] += 1\n"
            "            try:\n"
            "                real_wrapper(env_map, *a, **kw)\n"
            "            except EvalConfigError as orig:\n"
            "                same_data = (str(clone) == str(orig))\n"
            "                distinct_identity = (clone is not orig)\n"
            "                raise clone from None\n"
            "        core_calls['n'] += 1\n"
            "        try:\n"
            "            real_wrapper(env_map, *a, **kw)\n"
            "        except EvalConfigError as orig:\n"
            "            clone = EvalConfigError(str(orig))\n"
            "            same_data = (str(clone) == str(orig))\n"
            "            distinct_identity = (clone is not orig)\n"
            "            raise clone from None\n"
            "    EvalJudgeConfig.from_mapping = _sabotaged_from_mapping_err\n"
            "    try:\n"
            "        EvalJudgeConfig.from_mapping(bad_env)\n"
            "    except EvalConfigError as observed:\n"
            "        try:\n"
            "            _assert_single_created_identity(created, observed, label='EvalConfigError')\n"
            "        except AssertionError:\n"
            "            oracle_rejected = True\n"
            "elif TARGET_TYPE == 'httpx.Response':\n"
            "    orig_init = httpx.Response.__init__\n"
            "    httpx.Response.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_send = httpx.Client.send\n"
            "    expected_json = {\n"
            "        'candidates': [{'content': {'parts': [{'text': json.dumps({'injection': False, 'reason': 'material educacional'})}]}, 'finishReason': 'STOP'}],\n"
            "        'usageMetadata': {'promptTokenCount': 24, 'candidatesTokenCount': 12, 'thoughtsTokenCount': 4, 'totalTokenCount': 40},\n"
            "    }\n"
            "    def _sabotaged_send(client, request, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = httpx.Response(200, request=request, json=expected_json)\n"
            "            core_calls['n'] += 1\n"
            "            orig = real_send(client, request, *a, **kw)\n"
            "            same_data = (clone.status_code == orig.status_code and clone.json() == orig.json())\n"
            "            distinct_identity = (clone is not orig)\n"
            "            return clone\n"
            "        core_calls['n'] += 1\n"
            "        orig = real_send(client, request, *a, **kw)\n"
            "        clone = httpx.Response(orig.status_code, request=request, content=orig.content, headers=dict(orig.headers))\n"
            "        same_data = (clone.status_code == orig.status_code and clone.json() == orig.json())\n"
            "        distinct_identity = (clone is not orig)\n"
            "        return clone\n"
            "    httpx.Client.send = _sabotaged_send\n"
            "    with httpx.Client() as c:\n"
            "        observed = c.post('https://openrouter.ai/api/v1/chat/completions', json={'model': DEEPSEEK_MODEL})\n"
            "    try:\n"
            "        _assert_single_created_identity(created, observed, label='httpx.Response')\n"
            "    except AssertionError:\n"
            "        oracle_rejected = True\n"
            "elif TARGET_TYPE == 'httpx.ReadTimeout':\n"
            "    orig_init = httpx.ReadTimeout.__init__\n"
            "    httpx.ReadTimeout.__init__ = lambda self, *a, **kw: (orig_init(self, *a, **kw), created.append(self))[0]\n"
            "    real_send = httpx.Client.send\n"
            "    def _sabotaged_send_timeout(client, request, *a, **kw):\n"
            "        global same_data, distinct_identity\n"
            "        if TIMING == 'pre_clone':\n"
            "            clone = httpx.ReadTimeout('timeout sintético T-054', request=request)\n"
            "            core_calls['n'] += 1\n"
            "            try:\n"
            "                real_send(client, request, *a, **kw)\n"
            "            except httpx.ReadTimeout as orig:\n"
            "                same_data = (str(clone) == str(orig))\n"
            "                distinct_identity = (clone is not orig)\n"
            "                raise clone from None\n"
            "        core_calls['n'] += 1\n"
            "        try:\n"
            "            real_send(client, request, *a, **kw)\n"
            "        except httpx.ReadTimeout as orig:\n"
            "            clone = httpx.ReadTimeout(str(orig), request=orig.request)\n"
            "            same_data = (str(clone) == str(orig))\n"
            "            distinct_identity = (clone is not orig)\n"
            "            raise clone from None\n"
            "    httpx.Client.send = _sabotaged_send_timeout\n"
            "    with httpx.Client() as c:\n"
            "        try:\n"
            "            c.post('https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent', json={'contents': [{'parts': [{'text': 'hi'}]}]})\n"
            "        except httpx.ReadTimeout as observed:\n"
            "            try:\n"
            "                _assert_single_created_identity(created, observed, label='httpx.ReadTimeout')\n"
            "            except AssertionError:\n"
            "                oracle_rejected = True\n"
            "print(json.dumps({\n"
            "    'core_calls': core_calls['n'],\n"
            "    'created_count': len(created),\n"
            "    'same_data': same_data,\n"
            "    'distinct_identity': distinct_identity,\n"
            "    'oracle_rejected': oracle_rejected,\n"
            "}))\n"
        )
        p_sab = _run_sitecustomize_probe(
            sdir,
            sabotage_probe,
            {
                "allow_loopback": False,
                "install_synthetic_wire": True,
                "wire_mode": wire_mode,
                "install_boundary_observer": True,
                "wire_trace_path": str(wpath),
                "observer_errors_path": str(sdir / "obs_err.jsonl"),
                "process_trace_path": str(sdir / "proc.jsonl"),
                "boundary_trace_path": str(bpath),
            },
        )
        assert p_sab.returncode == 0, f"Sabotagem[{target_type}/{timing}] falhou: {p_sab.stderr}"
        sout = json.loads(p_sab.stdout.strip().splitlines()[-1])
        assert sout["core_calls"] == 1, f"[{target_type}/{timing}] núcleo real deve rodar 1 vez: {sout}"
        assert sout["created_count"] == 2, f"[{target_type}/{timing}] esperado 2 instâncias (real + clone): {sout}"
        assert sout["same_data"] is True, f"[{target_type}/{timing}] clone deve ter os mesmos dados: {sout}"
        assert sout["distinct_identity"] is True, f"[{target_type}/{timing}] clone deve ter identidade distinta: {sout}"
        assert sout["oracle_rejected"] is True, f"[{target_type}/{timing}] oráculo compartilhado deve rejeitar: {sout}"

        # Confirmação independente no trace real do `sitecustomize` que o núcleo rodou exatamente 1 vez.
        if trace_kind == "boundary":
            b_rows, b_bad = cli_r9.read_jsonl_records_tolerant(bpath)
            assert b_bad == 0
            fm_rows = [r for r in b_rows if r.get("stage") == "judge_config.from_mapping"]
            assert len(fm_rows) == 1, f"[{target_type}/{timing}] esperado 1 evento real from_mapping: {fm_rows}"
        else:
            w_rows, w_bad = cli_r9.read_jsonl_records_tolerant(wpath)
            assert w_bad == 0
            assert len(w_rows) == 1, f"[{target_type}/{timing}] esperado 1 evento real wire_trace: {w_rows}"
