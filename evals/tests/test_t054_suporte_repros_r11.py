"""Repro defensivo offline isolado EXCLUSIVO dos 4 defeitos pontuais da r11 (T-054).

AVISO DE GOVERNANÇA:
- Exercita exclusivamente helpers/oráculos/contratos das 4 correções pontuais pós-focal r10:
  1) CLI-01 `resolve_verified_local_docker_env` (saída `\\t\\n` com exit 0 → `identidade`; exit != 0 → `indisponível`).
  2) CLI-06 `gemini_ingestion_judge` (contrato por estágio com prefixo real `gemini_embedding_document`,
     cotas, reservas 1:1, liquidações, wire e manifesto + controles negativos).
  3) CLI-06 `gemini_embedding_document` (primeiro estágio antes de qualquer envio; ausência esperada de
     `wire_trace` e `admitted` + prova causal em `boundary_trace` + controles negativos).
  4) CLI-08 `DEEPSEEK_MODEL` / `DEEPSEEK_ENDPOINT` importados da fixture canônica `t053_financeiro_fixtures.py`
     sem `NameError` e sem inventar modelo.
- NÃO executa a focal completa, nenhum dos 49 casos congelados, Docker/PostgreSQL/Qdrant reais,
  rede paga ou casos de exploração. Os bundles históricos `focal-r10/bundles/` são lidos em modo
  estritamente somente leitura.
- NÃO altera nem relaxa CLI-05 (identidade efetiva 22/6 permanece `Bloqueado`).
"""
from __future__ import annotations

import ast
import builtins
import copy
import json
from pathlib import Path
import subprocess
from typing import Any

import pytest

from evals.tests import t053_financeiro_fixtures as t053_fix
from evals.tests import t054_cli_support_r11 as cli_r11
from evals.tests import t054_postgres_support_r11 as pg_r11
from evals.tests import test_t054_cli_calibracao_r11 as cal_r11

REPO_ROOT = Path(__file__).resolve().parents[2]
FOCAL_R10_BUNDLES = (
    REPO_ROOT
    / "governanca"
    / "mudancas"
    / "2026-12-11-teto-calibracao-deepseek"
    / "evidencias"
    / "T-054"
    / "focal-r10"
    / "bundles"
)

_BASE_MAX_CALLS: dict[str, int] = {
    "deepseek_ragas_judge": 48,
    "gemini_ingestion_judge": 33,
    "gemini_embedding_document": 33,
    "gemini_embedding_query": 6,
}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            rows.append(json.loads(line))
    return rows


def _find_focal_r10_bundle(prefix: str) -> Path:
    matches = sorted(p for p in FOCAL_R10_BUNDLES.iterdir() if p.is_dir() and p.name.startswith(prefix))
    assert len(matches) == 1, f"Esperado exatamente 1 bundle para {prefix!r}, encontrado {matches}"
    return matches[0]


def test_repro_r11_01_cli01_docker_info_whitespace_raises_identidade_and_nonzero_raises_indisponivel(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Defeito 1 (CLI-01): `docker info` com exit 0 e stdout vazio/whitespace (`\\t\\n`) ou tokens
    inválidos deve falhar por `identidade` sem enfraquecer o oráculo; exit != 0 continua falhando
    por `indisponível`; saída válida continua aceita.
    """
    for bad_stdout in ("\t\n", "   \n", "", "unknown\t27.0.0\n", "daemon123456\tunknown\n", "UNKNOWN\tN/A\n"):
        with monkeypatch.context() as mp:
            mp.setattr(
                pg_r11,
                "_run_docker",
                lambda args, *, timeout=30.0, docker_env=None, _out=bad_stdout: subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=_out,
                    stderr="",
                ),
            )
            with pytest.raises(pg_r11.BlockedInfrastructureError, match="identidade"):
                pg_r11.resolve_verified_local_docker_env(
                    {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                    docker_config_dir=tmp_path / "bad_info_cfg",
                )

    with monkeypatch.context() as mp_unavail:
        mp_unavail.setattr(
            pg_r11,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=1,
                stdout="",
                stderr="Cannot connect to the Docker daemon",
            ),
        )
        with pytest.raises(pg_r11.BlockedInfrastructureError, match="indisponível"):
            pg_r11.resolve_verified_local_docker_env(
                {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                docker_config_dir=tmp_path / "unavail_cfg",
            )

    with monkeypatch.context() as mp_ok:
        mp_ok.setattr(
            pg_r11,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout="daemon1234567890\t27.0.1\n",
                stderr="",
            ),
        )
        pinned_env, meta = pg_r11.resolve_verified_local_docker_env(
            {"DOCKER_HOST": "unix:///var/run/docker.sock"},
            docker_config_dir=tmp_path / "ok_cfg",
        )
        assert pinned_env["DOCKER_HOST"] == "unix:///var/run/docker.sock"
        assert meta["daemon_id"] == "daemon1234567890"
        assert meta["server_version"] == "27.0.1"


@pytest.mark.parametrize(
    "limited_op,bundle_prefix,expected_expect_wire,expected_prefix_ops",
    [
        ("gemini_embedding_document", "cli06_limit_gemini_embedding_document__", False, frozenset()),
        (
            "gemini_ingestion_judge",
            "cli06_limit_gemini_ingestion_judge__",
            True,
            frozenset({"gemini_embedding_document"}),
        ),
        (
            "gemini_embedding_query",
            "cli06_limit_gemini_embedding_query__",
            True,
            frozenset({"gemini_embedding_document", "gemini_ingestion_judge"}),
        ),
        (
            "deepseek_ragas_judge",
            "cli06_limit_deepseek_ragas_judge__",
            True,
            frozenset({"gemini_embedding_document", "gemini_ingestion_judge", "gemini_embedding_query"}),
        ),
    ],
)
def test_repro_r11_02_cli06_stage_contract_and_bundle_profile_against_focal_r10_artifacts(
    tmp_path: Path,
    limited_op: str,
    bundle_prefix: str,
    expected_expect_wire: bool,
    expected_prefix_ops: frozenset[str],
) -> None:
    """Defeitos 2 e 3 (CLI-06): comprova o contrato exato por estágio e perfil de evidência
    lendo (somente leitura) os 4 bundles históricos da focal-r10, sem reexecutar a focal.
    """
    bundle_dir = _find_focal_r10_bundle(bundle_prefix)
    manifest = json.loads((bundle_dir / "manifest_01_sanitized.json").read_text(encoding="utf-8"))
    ledger_events = _read_jsonl(bundle_dir / "ledger.jsonl")
    wire_trace = _read_jsonl(bundle_dir / "wire_trace.jsonl")
    boundary_trace = _read_jsonl(bundle_dir / "boundary_trace.jsonl")
    process_trace = _read_jsonl(bundle_dir / "process_trace.jsonl")
    resource_inventory = json.loads((bundle_dir / "resource_inventory.json").read_text(encoding="utf-8"))

    contract = cal_r11._CLI06_OPERATION_LIMIT_STAGE_CONTRACT[limited_op]
    assert contract["expect_wire_before_block"] is expected_expect_wire
    assert contract["allowed_prefix_ops"] == expected_prefix_ops

    req = cal_r11._select_cli06_operation_limit_scenario_requirements(limited_op)
    if expected_expect_wire:
        assert req is cal_r11._SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE
    else:
        assert req is cal_r11._SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE

    stdout_json = {
        "status": manifest["status"],
        "reason_code": manifest["reason_code"],
        "authorization_id": manifest["authorization_id"],
        "run_id": manifest["run_id"],
    }
    cal_r11._assert_cli06_operation_limit_stage_contract(
        limited_op=limited_op,
        stdout_json=stdout_json,
        manifest=manifest,
        ledger_events=ledger_events,
        wire_trace=wire_trace,
        boundary_trace=boundary_trace,
        configured_max_calls=_BASE_MAX_CALLS,
    )

    # Reexporta em diretório temporário com o perfil r11 para comprovar bundle_complete=True
    # sem tocar nos arquivos históricos da focal-r10.
    hist_dir = tmp_path / f"hist_{limited_op}"
    run_hist_dir = hist_dir / f"run-{manifest['run_id']}"
    out_dir = tmp_path / f"out_{limited_op}"
    export_dir = tmp_path / f"export_{limited_op}"
    run_hist_dir.mkdir(parents=True)
    out_dir.mkdir(parents=True)
    (run_hist_dir / "ledger.jsonl").write_text(
        (bundle_dir / "ledger.jsonl").read_text(encoding="utf-8"), encoding="utf-8"
    )
    (out_dir / "t053-manifest.json").write_text(
        (bundle_dir / "manifest_01_sanitized.json").read_text(encoding="utf-8"), encoding="utf-8"
    )
    dummy_res = cli_r11.CliRunResult(
        returncode=1,
        stdout=json.dumps(stdout_json),
        stderr="",
        stdout_json=stdout_json,
        wire_trace=wire_trace,
        network_violations=[],
        process_trace=process_trace,
        sandbox_events=[],
        boundary_trace=boundary_trace,
        observer_errors=[],
    )
    exported = cli_r11.export_sanitized_evidence_bundle(
        export_dir,
        case_name=f"repro_r11_{limited_op}",
        run_result=dummy_res,
        history_root=hist_dir,
        output_dir=out_dir,
        resource_inventory=resource_inventory,
        oracle_outcome="Passou",
        scenario_requirements=req,
    )
    summary = json.loads((exported / "summary.json").read_text(encoding="utf-8"))
    assert summary["bundle_complete"] is True, f"Bundle incompleto para {limited_op}: {summary['incomplete_reasons']}"
    assert summary["incomplete_reasons"] == []
    assert summary["effective_evidence_status"] == "Passou"


def test_repro_r11_03_cli06_stage_contract_negative_controls() -> None:
    """Controles negativos do oráculo CLI-06: prova que o oráculo rejeita motivo genérico,
    ausência de chegada causal, prefixo fora de ordem, estouro de cota, divergência ledger/wire,
    envio indevido antes do bloqueio em `gemini_embedding_document` e ausência de prefixo real
    em `gemini_ingestion_judge`.
    """
    judge_bundle = _find_focal_r10_bundle("cli06_limit_gemini_ingestion_judge__")
    judge_manifest = json.loads((judge_bundle / "manifest_01_sanitized.json").read_text(encoding="utf-8"))
    judge_ledger = _read_jsonl(judge_bundle / "ledger.jsonl")
    judge_wire = _read_jsonl(judge_bundle / "wire_trace.jsonl")
    judge_boundary = _read_jsonl(judge_bundle / "boundary_trace.jsonl")
    judge_stdout = {"status": "Bloqueado", "reason_code": "operation_call_limit_exceeded_gemini_ingestion_judge"}

    # 1. Motivo genérico rejeitado.
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json={"status": "Bloqueado", "reason_code": "calibration_execution_blocked"},
            manifest=judge_manifest,
            ledger_events=judge_ledger,
            wire_trace=judge_wire,
            boundary_trace=judge_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )

    # 2. Ausência de chegada causal a `guard.classify_external_request` para `gemini_ingestion_judge`.
    no_classify_boundary = [
        ev for ev in judge_boundary if ev.get("operation") != "gemini_ingestion_judge"
    ]
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json=judge_stdout,
            manifest=judge_manifest,
            ledger_events=judge_ledger,
            wire_trace=judge_wire,
            boundary_trace=no_classify_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )

    # 3. Operação de fase futura (`gemini_embedding_query`) infiltrada no prefixo de `gemini_ingestion_judge`.
    bad_ledger = copy.deepcopy(judge_ledger)
    bad_wire = copy.deepcopy(judge_wire)
    bad_ledger[1]["operation"] = "gemini_embedding_query"
    bad_ledger[2]["operation"] = "gemini_embedding_query"
    bad_wire[0]["last_admitted_operation"] = "gemini_embedding_query"
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json=judge_stdout,
            manifest=judge_manifest,
            ledger_events=bad_ledger,
            wire_trace=bad_wire,
            boundary_trace=judge_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )

    # 4. Estouro de cota no prefixo `gemini_embedding_document` (11 > 5).
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json=judge_stdout,
            manifest=judge_manifest,
            ledger_events=judge_ledger,
            wire_trace=judge_wire,
            boundary_trace=judge_boundary,
            configured_max_calls={**_BASE_MAX_CALLS, "gemini_embedding_document": 5},
        )

    # 5. Divergência ledger vs wire_trace.
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json=judge_stdout,
            manifest=judge_manifest,
            ledger_events=judge_ledger,
            wire_trace=judge_wire[:-1],
            boundary_trace=judge_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )

    # 6. `gemini_ingestion_judge` com zero prefixo real (não aceita bloqueio precoce antes de wire).
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_ingestion_judge",
            stdout_json=judge_stdout,
            manifest={**judge_manifest, "calls_by_operation": {}, "actual_usd": "0", "charged_usd": "0"},
            ledger_events=[judge_ledger[0]],
            wire_trace=[],
            boundary_trace=judge_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )

    # 7. `gemini_embedding_document` rejeita qualquer envio admitido ou wire_trace presente.
    doc_bundle = _find_focal_r10_bundle("cli06_limit_gemini_embedding_document__")
    doc_manifest = json.loads((doc_bundle / "manifest_01_sanitized.json").read_text(encoding="utf-8"))
    doc_boundary = _read_jsonl(doc_bundle / "boundary_trace.jsonl")
    doc_stdout = {"status": "Bloqueado", "reason_code": "operation_call_limit_exceeded_gemini_embedding_document"}
    with pytest.raises(AssertionError):
        cal_r11._assert_cli06_operation_limit_stage_contract(
            limited_op="gemini_embedding_document",
            stdout_json=doc_stdout,
            manifest={**doc_manifest, "calls_by_operation": {"gemini_embedding_document": 1}},
            ledger_events=judge_ledger[:3],
            wire_trace=judge_wire[:1],
            boundary_trace=doc_boundary,
            configured_max_calls=_BASE_MAX_CALLS,
        )


def test_repro_r11_04_cli08_deepseek_canonical_constants_imported_and_ast_clean() -> None:
    """Defeito 4 (CLI-08): `DEEPSEEK_MODEL` e `DEEPSEEK_ENDPOINT` importados da fixture canônica
    `t053_financeiro_fixtures.py` em `test_t054_cli_calibracao_r11.py`, sem `NameError` e sem
    nomes indefinidos em `test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets`.
    """
    assert cal_r11.DEEPSEEK_MODEL == t053_fix.DEEPSEEK_MODEL
    assert cal_r11.DEEPSEEK_ENDPOINT == t053_fix.DEEPSEEK_ENDPOINT
    assert cli_r11.DEEPSEEK_MODEL == t053_fix.DEEPSEEK_MODEL
    assert cli_r11.DEEPSEEK_ENDPOINT == t053_fix.DEEPSEEK_ENDPOINT

    src_path = Path(cal_r11.__file__).resolve()
    tree = ast.parse(src_path.read_text(encoding="utf-8"))
    defined = set(dir(builtins))
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            defined.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                defined.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                defined.add(alias.asname or alias.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    defined.add(target.id)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            defined.add(node.target.id)

    target_fn = next(
        fn
        for fn in tree.body
        if isinstance(fn, ast.FunctionDef)
        and fn.name == "test_cli_08_telemetry_allowlist_and_durable_evidence_export_sanitize_secrets"
    )
    local_names = set(defined)
    for node in ast.walk(target_fn):
        if isinstance(node, ast.arg):
            local_names.add(node.arg)
        elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            local_names.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                local_names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                local_names.add(alias.asname or alias.name)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            local_names.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            local_names.add(node.name)

    undefined = sorted(
        {
            node.id
            for node in ast.walk(target_fn)
            if isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load) and node.id not in local_names
        }
    )
    assert undefined == [], f"Nomes indefinidos remanescentes em CLI-08 telemetry: {undefined}"
