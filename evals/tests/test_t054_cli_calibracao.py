"""Casos executáveis pré-G3 da tarefa T-054 — Habilitação operacional CLI (CLI-01–08).

Cobertura da proposta `evidencias/T-053/proposta-habilitacao-cli-pos-g4.md` e do delta
`EVAL-FIN-001`–`EVAL-FIN-009`:
- CLI-01: despacho real via entrada pública em subprocesso, alcançando `calibrate` no
  runner real (não `reconcile`), preservando isolamento e ausência de rede paga.
- CLI-02: `--reconcile-only` sem runner, sem rede externa e com idempotência.
- CLI-03: guarda ativa antes do bootstrap/import e isolamento de env/proxy/segredos.
- CLI-04: parâmetros financeiros inválidos, ausentes, vencidos, cap > US$ 5 e fixtures
  operacionais recusados via CLI antes de qualquer envio.
- CLI-05: fluxo positivo completo em subprocesso CLI com sandbox real descartável
  (Postgres + Qdrant locais) e transportes externos sintéticos exclusivamente de teste,
  provando vínculo 1-para-1 entre envio, reserva durável pré-I/O e liquidação, registro
  do `taskType` efetivo no payload de embeddings (sem inferir por ordem ou rótulo da
  guarda) e conferência da hipótese numérica (3 juízos, 22 documento, 6 consulta,
  48 DeepSeek = 79 envios) sem ajustar números para obter aprovação.
- CLI-06: teto/exaustão (prazo vencido, envelope insuficiente incluindo Gemini, limite
  por operação incluindo Gemini e retenção integral sob timeout/429/503 sem retry ou
  fallback).
- CLI-07: corrida única e concorrência sob a mesma raiz histórica, sem reset de ledger,
  com reconciliação posterior não habilitando segunda calibração.
- CLI-08: restrições de modo (`baseline`/`diff`/`evaluate`/`execute`/`e10`/`promote`),
  recusa do modelo Sol e troca de rota, recusa de sobrescrita de diretório de saída,
  teardown exclusivo do sandbox próprio preservando recursos compartilhados e artefatos
  sanitizados sem promoção.

AVISO DE GOVERNANÇA:
- Valores tarifários e limites nas fixtures são FICTÍCIOS e exclusivos de teste.
- Rede externa é fisicamente negada no processo de teste e em todos os subprocessos CLI.
- Nenhum `.env` real é carregado; nenhuma API paga é acionada.
"""
from __future__ import annotations

from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import pytest

from evals.tests.t053_financeiro_fixtures import install_offline_network_guard
from evals.tests.t054_cli_support import (
    AUTHORIZATION_ID,
    CAP_USD,
    CONTENT_SENTINEL,
    DEEPSEEK_POLICY,
    DEEPSEEK_PROVIDER_MODEL,
    PROMPT_SENTINEL,
    REPO_ROOT,
    RESSALVAS_DATASET_PATH,
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    SOL_MODEL,
    T048_FROZEN_DIR,
    TRACEBACK_SENTINEL,
    build_cli_args,
    compute_triage_expected_judge_calls,
    read_all_artifacts_text,
    run_public_cli,
    seed_prior_history_ledger,
    setup_cli_workspace,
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


@pytest.fixture(autouse=True)
def _offline_parent_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    install_offline_network_guard(monkeypatch, allow_loopback=False)


def _read_ledger_events(history_root: Path) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    for ledger_file in sorted(history_root.rglob("*.jsonl")):
        if ledger_file.is_file() and not ledger_file.name.startswith("."):
            for line in ledger_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    events.append(json.loads(line))
    return events


def _assert_no_secret_leakage(text: str) -> None:
    for forbidden in (
        SECRET_SENTINEL_GEMINI,
        SECRET_SENTINEL_OPENROUTER,
        CONTENT_SENTINEL,
        PROMPT_SENTINEL,
        TRACEBACK_SENTINEL,
        "Authorization",
        "Traceback (most recent call last)",
    ):
        assert forbidden not in text, f"Vazamento proibido detectado: {forbidden}"


# ---------------------------------------------------------------------------
# CLI-01 — Despacho real na entrada pública operacional (EVAL-FIN-001/008/009)
# ---------------------------------------------------------------------------


def test_cli_01_public_cli_dispatches_real_calibrate_in_isolated_subprocess(
    tmp_path: Path,
) -> None:
    """CLI-01: chama a entrada pública operacional (`python -m evals.lancador_teto_calibracao_deepseek`)
    com argumentos completos em subprocesso; observa geração do filho isolado (`--_in-isolated-child`),
    despacho real para fase `calibrate` (não `reconcile`) no runner real e ausência de rede externa.
    """
    ws = setup_cli_workspace(tmp_path / "cli01")
    cli_args = build_cli_args(ws, reconcile_only=False)

    res = run_public_cli(
        tmp_path,
        cli_args,
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=True,
        wire_mode="calibration_e2e",
    )

    assert res.network_violations == [], f"Tentativa de rede externa: {res.network_violations}"
    assert res.returncode == 0, f"CLI falhou (rc={res.returncode}): {res.stdout}\n{res.stderr}"
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Passou"
    assert res.stdout_json["reason_code"] == "ok"

    # Prova de isolamento em subprocesso filho (`--_in-isolated-child`) e execução do runner real.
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
    for out_dir in (out_1, out_2):
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, output_dir=out_dir, reconcile_only=True),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        assert res.network_violations == []
        assert res.wire_trace == []
        assert res.returncode == 0, f"Reconciliação falhou: {res.stdout}\n{res.stderr}"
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
    bloqueada pela guarda financeira já ativa, sem tráfego externo e sem vazamento.
    """
    ws = setup_cli_workspace(tmp_path / f"cli03_{probe_kind}")
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        bootstrap_probe=probe_kind,
    )

    assert res.network_violations == [], (
        "Guarda do lançador deve bloquear antes do bloqueador físico de socket do teste"
    )
    assert res.wire_trace == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json.get("reason_code")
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
) -> None:
    """CLI-03: variáveis sensíveis e proxies do processo pai não vazam para o subprocesso
    isolado nem para stdout/stderr/artefatos; `LITELLM_LOCAL_MODEL_COST_MAP=True` é fixado.
    """
    ws = setup_cli_workspace(tmp_path / "cli03_env")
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
    }

    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=True),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        extra_parent_env=poisoned_parent_env,
    )

    assert res.returncode == 0, f"Reconciliação isolada falhou: {res.stdout}\n{res.stderr}"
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

    all_output = "\n".join(
        [
            res.stdout,
            res.stderr,
            read_all_artifacts_text(ws["output_dir"]),
            read_all_artifacts_text(ws["history_root"]),
        ]
    )
    _assert_no_secret_leakage(all_output)
    assert "T054-QDRANT-SECRET-NAO-VAZAR" not in all_output
    assert "proxy.invalid" not in all_output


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
    tmp_path: Path, vector: str
) -> None:
    """CLI-04: tabela/limites ausentes, inválidos, vencidos, cap > US$ 5, retry DeepSeek != 0
    ou backend/proxy externo bloqueiam via entrada pública CLI antes de qualquer envio.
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

    # Para `missing_operation_tariff`, a recusa ocorre ao classificar o primeiro envio
    # (se tabela não cobre a operação) ou no carregamento; negar rede fisicamente em todos.
    allow_loopback = vector == "missing_operation_tariff"
    install_wire = vector == "missing_operation_tariff"

    res = run_public_cli(
        tmp_path,
        build_cli_args(
            ws,
            pricing_path=pricing_path,
            limits_path=limits_path,
            reconcile_only=False,
        ),
        history_root=ws["history_root"],
        allow_loopback=allow_loopback,
        install_synthetic_wire=install_wire,
    )

    assert res.network_violations == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json.get("reason_code")
    if vector != "missing_operation_tariff":
        assert res.wire_trace == []
    else:
        assert all("openrouter.ai" not in w["url"] for w in res.wire_trace)


def test_cli_04_operational_fixture_table_blocked_against_real_httpx_transport(
    tmp_path: Path,
) -> None:
    """CLI-04: tabela/limites marcados como fixture operacional (`fixture_only: true`) são
    recusados via CLI quando o transporte `httpx` real está ativo (sem wire sintético),
    bloqueando com `fixture_table_cannot_access_real_network` antes de qualquer I/O externo.
    """
    ws = setup_cli_workspace(tmp_path / "cli04_fixture_real_httpx")
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=False,
    )

    assert res.network_violations == [], "Fixture não pode alcançar socket externo"
    assert res.wire_trace == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json["reason_code"] == "fixture_table_cannot_access_real_network"


# ---------------------------------------------------------------------------
# CLI-05 — Fluxo positivo completo, 1-a-1, task_type e hipótese numérica
# ---------------------------------------------------------------------------


def test_cli_05_full_positive_calibration_in_disposable_sandbox_with_1to1_ledger_and_transport_trace(
    tmp_path: Path,
) -> None:
    """CLI-05: subprocesso CLI com sandbox real descartável (Postgres + Qdrant locais, zero
    dublê de sandbox/runner/guarda) e transportes externos sintéticos exclusivamente de teste
    executa a única calibração, obtém controles aprovados, prova relação 1-para-1 entre envio,
    reserva durável pré-I/O e liquidação, registra `taskType` efetivo no payload de embeddings
    e confere a hipótese numérica (3 juízos, 22 documento, 6 consulta, 48 DeepSeek = 79).
    """
    ws = setup_cli_workspace(tmp_path / "cli05")
    total_chunks, expected_judge_calls = compute_triage_expected_judge_calls(
        RESSALVAS_DATASET_PATH
    )
    assert total_chunks >= 1
    assert expected_judge_calls >= 1

    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=True,
        wire_mode="calibration_e2e",
    )

    assert res.network_violations == [], f"Violação de rede externa: {res.network_violations}"
    assert res.returncode == 0, f"CLI-05 falhou (rc={res.returncode}): {res.stdout}\n{res.stderr}"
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

    # 1) Separação pelo transporte efetivo (sem inferir por ordem ou rótulo da guarda).
    gemini_judge_obs = [w for w in res.wire_trace if "generateContent" in w["url"]]
    gemini_embed_obs = [w for w in res.wire_trace if "embed" in w["url"].lower()]
    deepseek_obs = [w for w in res.wire_trace if "openrouter.ai" in w["url"]]
    assert len(res.wire_trace) == (
        len(gemini_judge_obs) + len(gemini_embed_obs) + len(deepseek_obs)
    )

    # 2) Embeddings: exige campo `wire_task_type` registrado (mesmo quando `None` no payload
    #    atual de `training_llm`) e classifica documento/consulta pelo conteúdo do payload,
    #    cruzando com o rótulo gravado no ledger sem depender dele.
    embed_doc_obs: list[dict[str, Any]] = []
    embed_query_obs: list[dict[str, Any]] = []
    for obs in gemini_embed_obs:
        assert "wire_task_type" in obs, "Observador deve registrar taskType efetivo do payload"
        wire_tt = obs["wire_task_type"]
        payload_kind = obs["payload_text_kind"]
        assert payload_kind in {"document", "query"}, (
            f"Payload de embedding não reconhecido no transporte: {obs}"
        )
        if wire_tt is not None:
            if wire_tt == "RETRIEVAL_DOCUMENT":
                assert payload_kind == "document"
            elif wire_tt == "RETRIEVAL_QUERY":
                assert payload_kind == "query"
        if payload_kind == "document":
            embed_doc_obs.append(obs)
            assert obs["last_admitted_operation"] == "gemini_embedding_document"
        else:
            embed_query_obs.append(obs)
            assert obs["last_admitted_operation"] == "gemini_embedding_query"

    # 3) Oráculo da triagem real + conferência da hipótese numérica (3 / 22 / 6 / 48 = 79).
    #    Divergência bloqueia consolidação do pacote numérico e não deve ser mascarada.
    assert len(gemini_judge_obs) == expected_judge_calls, (
        f"Divergência entre juízos Gemini observados ({len(gemini_judge_obs)}) e "
        f"triagem real ({expected_judge_calls}); consolidação do pacote numérico bloqueada"
    )
    observed_tuple = (
        len(gemini_judge_obs),
        len(embed_doc_obs),
        len(embed_query_obs),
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
    assert len(res.wire_trace) == HYPOTHESIS_TOTAL_CALLS

    # 4) Vínculo estrito 1-para-1 entre envio, reserva durável pré-I/O e liquidação.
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

    # 5) Invariantes do transporte DeepSeek RAGAS.
    for obs in deepseek_obs:
        assert obs["model"] == DEEPSEEK_PROVIDER_MODEL
        assert obs["provider"] == DEEPSEEK_POLICY
        assert obs["max_tokens"] == 2048
        assert obs["response_format_type"] == "json_schema"
        assert obs["response_format_strict"] is True

    # 6) Preservação bit-a-bit dos manifestos congelados T-048.
    for manifest_name in ("SHA256SUMS", "preservados.sha256"):
        manifest_path = T048_FROZEN_DIR / manifest_name
        for line in manifest_path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            expected_digest, rel_path = line.split("  ", 1)
            actual_digest = sha256((REPO_ROOT / rel_path).read_bytes()).hexdigest()
            assert actual_digest == expected_digest, f"Artefato congelado alterado: {rel_path}"


# ---------------------------------------------------------------------------
# CLI-06 — Teto, exaustão por operação, prazo e retenção (EVAL-FIN-002/004/005/008)
# ---------------------------------------------------------------------------


def test_cli_06_expired_deadline_blocks_via_cli_before_any_send(tmp_path: Path) -> None:
    """CLI-06: prazo vencido (`--deadline-seconds 0`) bloqueia antes de qualquer envio."""
    ws = setup_cli_workspace(tmp_path / "cli06_deadline")
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, deadline_seconds=0.0, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res.network_violations == []
    assert res.wire_trace == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json["reason_code"] == "deadline_exceeded"


def test_cli_06_insufficient_budget_envelope_blocks_before_first_gemini_send(
    tmp_path: Path,
) -> None:
    """CLI-06: envelope financeiro insuficiente (menor que o pior custo do primeiro envio
    Gemini) impede o primeiro envio Gemini e qualquer fase subsequente.
    """
    ws = setup_cli_workspace(
        tmp_path / "cli06_envelope",
        limits_overrides={"budget_cap_usd": "0.0001"},
    )
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=True,
        wire_mode="calibration_e2e",
    )
    assert res.network_violations == []
    assert res.wire_trace == [], "Nenhum envio Gemini ou DeepSeek pode sair com envelope insuficiente"
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json["reason_code"] == "budget_cap_exceeded"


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
    tmp_path: Path, limited_op: str, limits_key: str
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
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=True,
        wire_mode="calibration_e2e",
    )

    assert res.network_violations == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json["reason_code"] == f"operation_call_limit_exceeded_{limited_op}"
    assert all(w["last_admitted_operation"] != limited_op for w in res.wire_trace)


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
    tmp_path: Path, failure_mode: str, expected_reason: str
) -> None:
    """CLI-06: timeout, HTTP 429 ou HTTP 503 em Gemini ou DeepSeek bloqueiam sem nova
    chamada/fallback, conservam a reserva integral (`retained_usd > 0`) e a conciliação
    posterior via CLI preserva exatamente o valor retido.
    """
    ws = setup_cli_workspace(tmp_path / f"cli06_{failure_mode}")
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=True,
        install_synthetic_wire=True,
        wire_mode=failure_mode,
    )

    assert res.network_violations == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json["reason_code"] == expected_reason
    retained = Decimal(res.stdout_json["retained_usd"])
    assert retained > Decimal("0"), "Reserva integral deve permanecer retida sob incerteza"

    if failure_mode.startswith("gemini_"):
        assert len(res.wire_trace) == 1, (
            f"Sem retry/fallback após {failure_mode}: esperado 1 envio, observado {len(res.wire_trace)}"
        )
    else:
        deepseek_calls = [w for w in res.wire_trace if "openrouter.ai" in w["url"]]
        assert len(deepseek_calls) == 1, (
            f"DeepSeek zero retries após {failure_mode}: esperado 1 envio, observado {len(deepseek_calls)}"
        )

    # Reconciliação posterior via CLI deve preservar exatamente o saldo retido.
    rec = run_public_cli(
        tmp_path,
        build_cli_args(ws, output_dir=ws["root"] / "reconcile_after_uncertainty", reconcile_only=True),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert rec.returncode == 0
    assert rec.stdout_json is not None
    assert Decimal(rec.stdout_json["retained_usd"]) == retained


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

    # 1) Reconciliação inicial via CLI.
    rec1 = run_public_cli(
        tmp_path,
        build_cli_args(ws, output_dir=ws["root"] / "rec_1", reconcile_only=True),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert rec1.returncode == 0
    assert rec1.stdout_json is not None
    assert Decimal(rec1.stdout_json["charged_usd"]) == Decimal("1.75")

    # 2) Tentativa de segunda calibração via CLI deve bloquear sem envio nem reset.
    second = run_public_cli(
        tmp_path,
        build_cli_args(ws, output_dir=ws["root"] / "second_run", reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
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

    # 3) Reconciliação posterior confirma saldo intacto (sem reset).
    rec2 = run_public_cli(
        tmp_path,
        build_cli_args(ws, output_dir=ws["root"] / "rec_2", reconcile_only=True),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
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
            res = run_public_cli(
                tmp_path,
                build_cli_args(
                    ws,
                    output_dir=ws["root"] / f"concurrent_out_{idx}",
                    reconcile_only=reconcile_flag,
                ),
                history_root=ws["history_root"],
                allow_loopback=False,
                install_synthetic_wire=False,
            )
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
# CLI-08 — Restrições, cleanup e sanitização (EVAL-FIN-008/009)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("forbidden_mode", ["baseline", "diff", "evaluate", "execute", "e10", "promote"])
def test_cli_08_forbidden_modes_rejected_via_cli(
    tmp_path: Path, forbidden_mode: str
) -> None:
    """CLI-08: modos `baseline`, `diff`, `evaluate`, `execute`, `e10` e `promote` são
    recusados pela entrada pública CLI antes de qualquer envio ou criação de artefato.
    """
    ws = setup_cli_workspace(tmp_path / f"cli08_mode_{forbidden_mode}")
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, mode=forbidden_mode, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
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
    tmp_path: Path, restriction_case: str
) -> None:
    """CLI-08: modelo legado Sol e troca de rota/endpoint são recusados via CLI sem envio
    externo, sem promoção e sem métricas fabricadas.
    """
    judge_model = SOL_MODEL if restriction_case == "sol_model" else "openrouter/deepseek/deepseek-v4.1-flash-1017"
    endpoint_slug = (
        "other-provider/fp8/eu"
        if restriction_case == "divergent_endpoint_slug"
        else "sail-research/fp4/us"
    )
    pricing_overrides = (
        {"operations": {"deepseek_ragas_judge": {"host": "rogue.openrouter.invalid"}}}
        if restriction_case == "divergent_pricing_route"
        else None
    )
    ws = setup_cli_workspace(
        tmp_path / f"cli08_{restriction_case}",
        judge_model=judge_model,
        endpoint_slug=endpoint_slug,
        pricing_overrides=pricing_overrides,
    )
    needs_sandbox = restriction_case == "divergent_pricing_route"
    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=needs_sandbox,
        install_synthetic_wire=needs_sandbox,
        wire_mode="calibration_e2e",
    )
    assert res.network_violations == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json.get("reason_code")
    assert "metrics" not in res.stdout_json or res.stdout_json["metrics"] is None
    if restriction_case == "sol_model":
        assert res.stdout_json["reason_code"] == "non_candidate_judge_forbidden"
        assert res.wire_trace == []
    elif restriction_case == "divergent_endpoint_slug":
        assert res.wire_trace == []
    else:
        assert all("openrouter.ai" not in w["url"] for w in res.wire_trace)


def test_cli_08_existing_output_dir_refused_without_overwriting_history(
    tmp_path: Path,
) -> None:
    """CLI-08: diretório de saída já existente é recusado sem sobrescrever artefatos históricos."""
    ws = setup_cli_workspace(tmp_path / "cli08_existing_out")
    ws["output_dir"].mkdir(parents=True, exist_ok=False)
    sentinel_file = ws["output_dir"] / "historical-record.json"
    sentinel_content = '{"preserved": true}\n'
    sentinel_file.write_text(sentinel_content, encoding="utf-8")

    res = run_public_cli(
        tmp_path,
        build_cli_args(ws, reconcile_only=False),
        history_root=ws["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    assert res.network_violations == []
    assert res.wire_trace == []
    assert res.returncode != 0
    assert sentinel_file.read_text(encoding="utf-8") == sentinel_content


def test_cli_08_failure_cleanup_preserves_foreign_resources_and_sanitizes_artifacts(
    tmp_path: Path,
) -> None:
    """CLI-08: em falha durante a execução via CLI com erro contendo sentinelas sensíveis,
    o sandbox privado é desmontado preservando recursos compartilhados/alheios, sem métricas
    fabricadas, sem promoção e com manifesto/saídas inteiramente sanitizados.
    """
    ws = setup_cli_workspace(tmp_path / "cli08_cleanup")
    own_container = "eval-disposable-qdrant-t054-own"
    foreign_container = "foreign-shared-qdrant-do-not-touch"
    foreign_db = "training_system_shared_do_not_touch"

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

    assert res.network_violations == []
    assert res.returncode != 0
    assert res.stdout_json is not None
    assert res.stdout_json["status"] == "Bloqueado"
    assert res.stdout_json.get("reason_code")
    assert "metrics" not in res.stdout_json or res.stdout_json["metrics"] is None

    # Teardown exclusivo do sandbox próprio, sem tocar em recursos compartilhados/alheios.
    started_qdrants = [e["container"] for e in res.sandbox_events if e["event"] == "start_qdrant"]
    stopped_qdrants = [e["container"] for e in res.sandbox_events if e["event"] == "stop_qdrant"]
    dropped_sqls = [
        e["statement"]
        for e in res.sandbox_events
        if e["event"] == "sql" and "DROP DATABASE" in e["statement"]
    ]
    assert started_qdrants == [own_container]
    assert stopped_qdrants == [own_container]
    assert foreign_container not in stopped_qdrants
    assert len(dropped_sqls) == 1 and "eval_ressalvas_" in dropped_sqls[0]
    assert all(foreign_db not in sql for sql in dropped_sqls)

    # Artefatos sanitizados no diretório novo, zero vazamento de segredos/prompt/traceback.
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
