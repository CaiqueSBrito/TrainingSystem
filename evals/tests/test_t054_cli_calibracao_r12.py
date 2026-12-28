"""Casos executáveis revisados (r5) da tarefa T-054 — Correções restritas B01–B10 (A1–A5, CLI-01–08).

Preserva integralmente todos os 49 seletores de `evals/tests/test_t054_cli_calibracao_r3.py`
(45 originais G3 v1 + 3 complementos r2 + 1 complemento r3), preservando intactos r3, r2
e v1 com seus hashes históricos, aplicando exclusivamente as correções B01–B10:
- B01 (A1): `LITELLM_MODE=PRODUCTION` (mecanismo oficial suportado em `litellm/_process_defaults.py`)
  impedindo busca implícita de `.env` em ancestrais + sentinela sintética cobrindo import.
- B02 (A1): ambiente Docker privado uniforme (`DOCKER_HOST`/`DOCKER_CONFIG`/`HOME`), remoção de
  todos `DOCKER_*` e overrides libpq (`PG*` incluindo `PGHOSTADDR`), rejeição de daemon `unknown`
  e confirmação do ID do daemon local dentro da CLI.
- B03 (A1/A4): remoção exclusiva por ID imutável comprovado (nunca por nome/prefixo) e tratamento
  fail-closed de criação incerta após timeout (`Teardown inconclusivo`).
- B04 (A2): validação integral do payload bruto de embeddings (`content.parts`/`text`/`requests`/
  `taskType`) sem `TypeError` e sem sintetizar identidade; 22/6 permanece `Bloqueado`.
- B05 (A3): exclusividade do prefixo Gemini por host/operação/`call_id`/reserva individual em
  CLI-04/CLI-08; observação causal `launcher.uncaught_exception` para `output_dir_already_exists`;
  motivo CLI complementar `calibration_execution_blocked` em `divergent_endpoint_slug`.
- B06 (A4): exportação durável do teardown do Postgres administrativo de módulo (ID ausente e
  recursos preservados), cleanup de banco sentinela desde tentativa (`db_attempted=True`) e
  registro completo de `cleanup_errors` antes da cópia do relatório.
- B07 (A4): observação desde tentativa (`sandbox.docker_run_attempt`/`sandbox.docker_run_result`
  com ID imutável, `sandbox.create_database_attempt`), leitor JSONL tolerante a linhas parciais,
  cleanup de timeout somente por ID comprovado (nunca por prefixo/nome) e sinal obrigatório de
  criação do processo descendente no autocheck de timeout.
- B08 (A5): captura incremental de inventário antes dos asserts, bundles exclusivos por tentativa
  (`__<attempt_id>`), `Decimal` finito exato incluindo expoente (`0E-7`), sinalização de linhas
  inválidas no ledger e bundle fail-closed sem mascarar exceção original no `finally`.
- B09 (A5): enums/schemas estritos por campo, allowlist de caminhos de URL, nomes fixos de
  manifestos sanitizados e exceções Docker sem chain de `argv` com senha.
- B10 (A5): proteção de preparação + escrita em todos os observadores sem alterar retorno/exceção
  real, captura do canal de fallback em stderr e comparação com/sem falha no sucesso e na recusa.

AVISO DE GOVERNANÇA:
- Este arquivo é candidato a revisão independente e novo Gate G3 humano; não
  alega G3, G4 nem testes verdes.
- Valores tarifários e limites nas fixtures são FICTÍCIOS e exclusivos de teste.
- Rede externa é fisicamente negada no processo de teste e em todos os subprocessos CLI.
- Nenhum `.env` real é carregado; nenhuma API paga é acionada.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import inspect
import json
import re
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import pytest

from evals.tests.t053_financeiro_fixtures import install_offline_network_guard
from evals.tests.t054_cli_support_r12 import (
    ADMIN_POSTGRES_ENV_KEYS,
    ALLOWED_BOUNDARY_EVENT_KEYS,
    AUTHORIZATION_ID,
    CAP_USD,
    CONTENT_SENTINEL,
    CliRunResult,
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_POLICY,
    DEEPSEEK_PROVIDER_MODEL,
    DOCKER_DAEMON_ENV_KEYS,
    LIBPQ_ENV_KEYS,
    LITERAL_GEMINI_EMBEDDING_PATHS,
    LITERAL_GEMINI_INGESTION_PATHS,
    LITERAL_OPENROUTER_CHAT_PATH,
    PROMPT_SENTINEL,
    REPO_ROOT,
    RESSALVAS_DATASET_PATH,
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    SOL_MODEL,
    T048_FROZEN_DIR,
    TRACEBACK_SENTINEL,
    _build_clean_subprocess_env,
    _cleanup_timed_out_sandbox_resources,
    _parse_stderr_observer_errors,
    build_cli_args,
    classify_effective_embedding_observations,
    compute_triage_expected_judge_calls,
    derive_trace_integrity_from_files,
    evaluate_process_trace_integrity,
    evidence_export_scope,
    export_sanitized_evidence_bundle,
    extract_embedding_wire_observation,
    is_valid_boundary_event_structure,
    read_all_artifacts_text,
    read_jsonl_records_tolerant,
    run_public_cli,
    sanitize_boundary_event,
    sanitize_ledger_event,
    sanitize_manifest_payload,
    sanitize_url_no_secrets,
    seed_prior_history_ledger,
    setup_cli_workspace,
)
from evals.tests.t054_postgres_support_r12 import (
    BlockedInfrastructureError,
    PrivatePostgresAdmin,
    RealSentinelBundle,
    capture_docker_container_inventory,
    capture_postgres_database_inventory,
    private_postgres_admin_context,
    remove_owned_container,
    resolve_verified_local_docker_env,
    sanitize_admin_teardown_report,
    sentinel_resources_context,
    verify_docker_daemon_identity,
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
    """Fixture privada de módulo (B02/B03/B06): verifica daemon Docker local e ambas as imagens
    locais (`postgres:17.11-alpine` e `qdrant/qdrant:v1.20.2`, `--pull=never`), inicia
    PostgreSQL em loopback com credenciais sintéticas, remove exclusivamente por ID imutável
    em `finally` e exporta relatório durável de teardown pós-admin (`T054_R12_EVIDENCE_DIR`).
    """
    teardown_report: dict[str, Any] = {}
    with private_postgres_admin_context(teardown_report_out=teardown_report) as admin:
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


def _assert_process_isolation_invariants(
    res: CliRunResult,
    *,
    expect_isolated_child: bool = True,
    forbid_isolated_child: bool = False,
) -> None:
    assert not res.timed_out, "Subprocesso CLI excedeu timeout (pai e filhos encerrados)"
    assert res.observer_errors == [], (
        f"Falha de instrumentação do observador (ausência de prova não é sucesso): "
        f"{len(res.observer_errors)} erro(s) (stderr_fallback={res.stderr_observer_error_count})"
    )
    assert res.malformed_trace_lines == {}, (
        f"Linhas JSONL malformadas/truncadas nos traces de evidência: {res.malformed_trace_lines}"
    )
    # B07/B10-1: delega integridade de processos ao helper puro compartilhado no pai.
    forbid_child = forbid_isolated_child or (not expect_isolated_child)
    proc_eval = evaluate_process_trace_integrity(
        res.process_trace,
        expect_parent=True,
        expect_child=expect_isolated_child,
        forbid_child=forbid_child,
    )
    assert proc_eval["integrity_ok"], (
        f"Integridade de process_trace reprovada (B07/B10-1): reasons={proc_eval['reasons']!r}, "
        f"unmatched_startups={proc_eval['unmatched_startup_identities']!r}, "
        f"orphan_exits={proc_eval['orphan_exit_identities']!r}, "
        f"reused_pids={proc_eval['reused_pids_across_roles']!r}"
    )
    for rec in res.process_trace:
        assert rec.get("cwd_has_dotenv") is False, (
            "Subprocesso CLI executou em diretório contendo `.env` real"
        )
        assert rec.get("litellm_mode") == "PRODUCTION", (
            f"LITELLM_MODE deve ser PRODUCTION para desabilitar busca implícita de `.env` (B01): "
            f"observado={rec.get('litellm_mode')!r}"
        )
        assert rec.get("litellm_dev_env_hot_reload_present") is False, (
            "LITELLM_DEV_ENV_HOT_RELOAD não pode estar presente no ambiente isolado (B01)"
        )
        assert rec.get("present_libpq_env_keys") == [], (
            f"Variáveis nativas libpq (`PG*`) vazaram para o processo CLI (B02): "
            f"{rec.get('present_libpq_env_keys')}"
        )


_CLI_RUN_ID_RE = re.compile(r"^t053-[0-9a-f]{12}$")


def _assert_single_created_identity(
    created: Sequence[Any],
    observed: Any,
    *,
    label: str,
) -> None:
    """Oráculo compartilhado (B10-3): exige criação única no núcleo e identidade exata
    com a primeira instância construída (`len(created) == 1 and observed is created[0]`).
    """
    assert len(created) == 1, (
        f"Substituição/duplicação detectada em {label} (B10-3): "
        f"esperado exatamente 1 instância criada, observado={len(created)}"
    )
    assert observed is created[0], (
        f"Identidade do objeto original violada em {label} (B10-3): "
        f"objeto observado não é a primeira instância criada"
    )


_OBSERVER_MODE_CHANNEL_SPECS: dict[str, tuple[str | None, str | None]] = {
    "clean": (None, None),
    "prep_file": ("file", "RuntimeError"),
    "write_file": ("file", "OSError"),
    "write_stderr": ("stderr_fallback", "OSError"),
}


def _parse_probe_call_windows(
    raw_windows: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Converte janelas brutas (`file_lines`, `stderr_text`) emitidas pela sonda
    em registros estruturados por chamada para o oráculo `_assert_exact_observer_error_channels`.
    """
    parsed_windows: list[dict[str, Any]] = []
    for raw in raw_windows:
        call_id = raw.get("call_id")
        assert isinstance(call_id, str) and call_id, f"call_id inválido na janela: {raw!r}"
        raw_lines = raw.get("file_lines")
        assert isinstance(raw_lines, list), f"file_lines inválido na janela {call_id}: {raw_lines!r}"
        file_records: list[dict[str, Any]] = []
        for ln in raw_lines:
            assert isinstance(ln, str), f"Linha JSONL não-string na janela {call_id}: {ln!r}"
            parsed = json.loads(ln)
            assert isinstance(parsed, dict), f"Registro JSONL não-objeto na janela {call_id}: {parsed!r}"
            file_records.append(parsed)
        raw_stderr = raw.get("stderr_text")
        assert isinstance(raw_stderr, str), f"stderr_text inválido na janela {call_id}: {raw_stderr!r}"
        stderr_records = _parse_stderr_observer_errors(raw_stderr)
        parsed_windows.append(
            {
                "call_id": call_id,
                "file_records": file_records,
                "stderr_records": stderr_records,
            }
        )
    return parsed_windows


def _assert_exact_observer_error_channels(
    *,
    mode_label: str,
    expected_calls: Sequence[tuple[str, str]],
    call_windows: Sequence[Mapping[str, Any]],
    physical_file_records: Sequence[Mapping[str, Any]],
    physical_stderr_records: Sequence[Mapping[str, Any]],
    bad_file_lines: int = 0,
    label: str = "B10-3",
) -> None:
    """Oráculo compartilhado (B10-3 r10): exige diagnósticos POR CHAMADA e separação
    física exata entre JSONL (`obs_err.jsonl`) e `stderr`, sem agregação em conjunto.

    - `clean`: zero eventos em JSONL e zero em `stderr`, em todas as janelas e fontes físicas.
    - `prep_file` / `write_file`: exatamente 1 registro JSONL por chamada com `stage`,
      `channel == "file"` e `error_class` exatos (`RuntimeError` / `OSError`) e AUSÊNCIA
      total no `stderr` (por chamada e fisicamente).
    - `write_stderr`: exatamente 1 registro `stderr_fallback` por chamada com `stage`,
      `channel == "stderr_fallback"` e `error_class == "OSError"` e AUSÊNCIA total no
      JSONL (por chamada e fisicamente).
    - Reconcilia a concatenação das janelas com as fontes físicas (`physical_file_records`
      e `physical_stderr_records`), rejeitando evento removido, duplicado, fora de janela
      ou em canal indevido.
    """
    assert bad_file_lines == 0, (
        f"[{label}/{mode_label}] linhas JSONL malformadas em obs_err.jsonl: {bad_file_lines}"
    )
    assert mode_label in _OBSERVER_MODE_CHANNEL_SPECS, (
        f"[{label}] modo desconhecido: {mode_label!r}"
    )
    expected_channel, expected_error_class = _OBSERVER_MODE_CHANNEL_SPECS[mode_label]

    expected_call_ids = [cid for cid, _ in expected_calls]
    observed_call_ids = [w.get("call_id") for w in call_windows]
    assert observed_call_ids == expected_call_ids, (
        f"[{label}/{mode_label}] sequência de janelas divergente: "
        f"esperado={expected_call_ids}, observado={observed_call_ids}"
    )

    concat_file: list[dict[str, Any]] = []
    concat_stderr: list[dict[str, Any]] = []
    for win in call_windows:
        wf = win.get("file_records")
        ws = win.get("stderr_records")
        assert isinstance(wf, list) and isinstance(ws, list), (
            f"[{label}/{mode_label}] registros de janela malformados em {win.get('call_id')!r}"
        )
        concat_file.extend(dict(r) for r in wf)
        concat_stderr.extend(dict(r) for r in ws)

    phys_file_list = [dict(r) for r in physical_file_records]
    phys_stderr_list = [dict(r) for r in physical_stderr_records]
    assert concat_file == phys_file_list, (
        f"[{label}/{mode_label}] divergência entre janelas JSONL e obs_err.jsonl físico: "
        f"janelas={concat_file!r}, fisico={phys_file_list!r}"
    )
    assert concat_stderr == phys_stderr_list, (
        f"[{label}/{mode_label}] divergência entre janelas stderr e stderr físico: "
        f"janelas={concat_stderr!r}, fisico={phys_stderr_list!r}"
    )

    if expected_channel is None:
        assert phys_file_list == [], (
            f"[{label}/{mode_label}] modo clean não deve gravar obs_err.jsonl: {phys_file_list!r}"
        )
        assert phys_stderr_list == [], (
            f"[{label}/{mode_label}] modo clean não deve emitir observer error no stderr: {phys_stderr_list!r}"
        )
        for (call_id, _), win in zip(expected_calls, call_windows):
            assert win["file_records"] == [], (
                f"[{label}/{mode_label}/{call_id}] JSONL inesperado em clean: {win['file_records']!r}"
            )
            assert win["stderr_records"] == [], (
                f"[{label}/{mode_label}/{call_id}] stderr inesperado em clean: {win['stderr_records']!r}"
            )
        return

    if expected_channel == "file":
        assert phys_stderr_list == [], (
            f"[{label}/{mode_label}] canal indevido: stderr deve estar vazio em {mode_label}: "
            f"{phys_stderr_list!r}"
        )
        assert len(phys_file_list) == len(expected_calls), (
            f"[{label}/{mode_label}] contagem total JSONL divergente: "
            f"esperado={len(expected_calls)}, observado={len(phys_file_list)} ({phys_file_list!r})"
        )
        for (call_id, expected_stage), win in zip(expected_calls, call_windows):
            assert win["stderr_records"] == [], (
                f"[{label}/{mode_label}/{call_id}] canal indevido no stderr na chamada: "
                f"{win['stderr_records']!r}"
            )
            assert len(win["file_records"]) == 1, (
                f"[{label}/{mode_label}/{call_id}] esperado exatamente 1 registro JSONL na chamada, "
                f"observado={len(win['file_records'])} ({win['file_records']!r})"
            )
            rec = win["file_records"][0]
            assert rec.get("stage") == expected_stage, (
                f"[{label}/{mode_label}/{call_id}] estágio JSONL divergente: "
                f"esperado={expected_stage!r}, observado={rec.get('stage')!r}"
            )
            assert rec.get("channel") == "file", (
                f"[{label}/{mode_label}/{call_id}] canal JSONL divergente: {rec!r}"
            )
            assert rec.get("error_class") == expected_error_class, (
                f"[{label}/{mode_label}/{call_id}] error_class JSONL divergente: "
                f"esperado={expected_error_class!r}, observado={rec.get('error_class')!r}"
            )
        return

    # expected_channel == "stderr_fallback"
    assert phys_file_list == [], (
        f"[{label}/{mode_label}] canal indevido: obs_err.jsonl deve estar vazio em {mode_label}: "
        f"{phys_file_list!r}"
    )
    assert len(phys_stderr_list) == len(expected_calls), (
        f"[{label}/{mode_label}] contagem total stderr divergente: "
        f"esperado={len(expected_calls)}, observado={len(phys_stderr_list)} ({phys_stderr_list!r})"
    )
    for (call_id, expected_stage), win in zip(expected_calls, call_windows):
        assert win["file_records"] == [], (
            f"[{label}/{mode_label}/{call_id}] canal indevido no JSONL na chamada: "
            f"{win['file_records']!r}"
        )
        assert len(win["stderr_records"]) == 1, (
            f"[{label}/{mode_label}/{call_id}] esperado exatamente 1 registro stderr na chamada, "
            f"observado={len(win['stderr_records'])} ({win['stderr_records']!r})"
        )
        rec = win["stderr_records"][0]
        assert rec.get("stage") == expected_stage, (
            f"[{label}/{mode_label}/{call_id}] estágio stderr divergente: "
            f"esperado={expected_stage!r}, observado={rec.get('stage')!r}"
        )
        assert rec.get("channel") == "stderr_fallback", (
            f"[{label}/{mode_label}/{call_id}] canal stderr divergente: {rec!r}"
        )
        assert rec.get("error_class") == expected_error_class, (
            f"[{label}/{mode_label}/{call_id}] error_class stderr divergente: "
            f"esperado={expected_error_class!r}, observado={rec.get('error_class')!r}"
        )


def _assert_single_attempt_manifest_binding(
    result_json: dict[str, Any] | None,
    *,
    expected_output_dir: Path,
    expected_authorization_id: str = AUTHORIZATION_ID,
) -> dict[str, Any]:
    """B10-2: valida vínculo completo de uma única tentativa CLI ao seu manifesto canônico
    `output_dir / 't053-manifest.json'` em disco.
    """
    assert isinstance(result_json, dict), (
        "JSON CLI ausente na validação de vínculo com manifesto (B10-2)"
    )
    run_id = result_json.get("run_id")
    assert isinstance(run_id, str) and _CLI_RUN_ID_RE.fullmatch(run_id), (
        f"run_id inválido na tentativa CLI (B10-2): {run_id!r}"
    )
    raw_mpath = result_json.get("manifest_path")
    assert isinstance(raw_mpath, str) and raw_mpath.strip(), (
        f"manifest_path ausente/inválido na tentativa CLI (B10-2): {raw_mpath!r}"
    )
    mpath_obj = Path(raw_mpath)
    assert mpath_obj.name == "t053-manifest.json", (
        f"manifest_path deve ter nome canônico 't053-manifest.json' (B10-2): {mpath_obj.name!r}"
    )
    assert not mpath_obj.is_symlink(), (
        f"manifest_path não pode ser symlink (B10-2): {mpath_obj}"
    )
    expected_canonical = (expected_output_dir.resolve() / "t053-manifest.json")
    resolved_mpath = mpath_obj.resolve()
    assert resolved_mpath == expected_canonical, (
        f"manifest_path fora do output_dir da tentativa (B10-2): {resolved_mpath} != {expected_canonical}"
    )
    assert resolved_mpath.is_file(), (
        f"manifest_path declarado não é arquivo regular em disco (B10-2): {resolved_mpath}"
    )
    try:
        manifest_data = json.loads(resolved_mpath.read_text(encoding="utf-8"))
    except Exception as exc:
        raise AssertionError(
            f"Manifesto da tentativa ilegível como JSON (B10-2): {type(exc).__name__}"
        ) from None
    assert isinstance(manifest_data, dict), (
        "Manifesto da tentativa deve ser objeto JSON (B10-2)"
    )
    for req_field in ("run_id", "authorization_id", "status", "reason_code"):
        assert req_field in result_json and result_json[req_field] not in (None, ""), (
            f"Campo obrigatório {req_field!r} ausente no JSON CLI (B10-2)"
        )
        assert req_field in manifest_data and manifest_data[req_field] not in (None, ""), (
            f"Campo obrigatório {req_field!r} ausente no manifesto em disco (B10-2)"
        )
        assert manifest_data[req_field] == result_json[req_field], (
            f"Divergência entre manifesto em disco e stdout CLI em {req_field!r} (B10-2): "
            f"manifest={manifest_data[req_field]!r} vs stdout={result_json[req_field]!r}"
        )
    assert manifest_data["authorization_id"] == expected_authorization_id, (
        f"authorization_id divergente no manifesto (B10-2): "
        f"{manifest_data['authorization_id']!r} != {expected_authorization_id!r}"
    )
    return manifest_data


def _assert_cli_json_stable_equivalence(
    actual_json: dict[str, Any] | None,
    baseline_json: dict[str, Any] | None,
    *,
    actual_output_dir: Path,
    baseline_output_dir: Path,
    require_distinct_attempts: bool = True,
    expected_authorization_id: str = AUTHORIZATION_ID,
) -> None:
    """B10-2: valida simetricamente baseline e tentativa injetada contra seus próprios
    manifestos `output_dir / 't053-manifest.json'`, exige tentativas distintas e compara
    todos os campos estáveis (excetuando apenas `run_id` e `manifest_path`).
    """
    _assert_single_attempt_manifest_binding(
        actual_json,
        expected_output_dir=actual_output_dir,
        expected_authorization_id=expected_authorization_id,
    )
    _assert_single_attempt_manifest_binding(
        baseline_json,
        expected_output_dir=baseline_output_dir,
        expected_authorization_id=expected_authorization_id,
    )
    assert isinstance(actual_json, dict) and isinstance(baseline_json, dict)
    variable_keys = {"run_id", "manifest_path"}
    stable_actual = {k: v for k, v in actual_json.items() if k not in variable_keys}
    stable_baseline = {k: v for k, v in baseline_json.items() if k not in variable_keys}
    assert stable_actual == stable_baseline, (
        f"Campos estáveis do JSON CLI divergiram (B10-2): atual={stable_actual!r} vs base={stable_baseline!r}"
    )
    if require_distinct_attempts:
        assert actual_output_dir.resolve() != baseline_output_dir.resolve(), (
            "Tentativas comparadas devem usar diretórios de saída distintos (B10-2)"
        )
        assert actual_json["run_id"] != baseline_json["run_id"], (
            f"Tentativas distintas não podem repetir o mesmo run_id (B10-2): {actual_json['run_id']!r}"
        )


# B08: perfis explícitos de requisitos de artefatos por cenário e fase de inventário.
_FULL_REAL_INVENTORY_PHASES = (
    "docker_before",
    "pg_dbs_before",
    "docker_during",
    "pg_dbs_during",
    "docker_after",
    "pg_dbs_after",
    "docker_after_fixture",
    "pg_dbs_after_fixture",
)
_SCENARIO_REQ_FULL_POSITIVE: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_manifest": True,
    "require_calibration_report": True,
    "require_wire_trace": True,
    "require_boundary_trace": True,
    "require_resource_inventory": True,
    "required_inventory_phases": list(_FULL_REAL_INVENTORY_PHASES),
    "expected_absent_artifacts": [],
}
_SCENARIO_REQ_REAL_FAILURE_CLEANUP: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_manifest": True,
    "require_calibration_report": False,
    "require_wire_trace": True,
    "require_boundary_trace": True,
    "require_resource_inventory": True,
    "required_inventory_phases": list(_FULL_REAL_INVENTORY_PHASES),
    "expected_absent_artifacts": ["calibration_report"],
}
_SCENARIO_REQ_RECONCILE_WITH_LEDGER: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_manifest": True,
    "expected_absent_artifacts": ["calibration_report", "resource_inventory", "wire_trace", "boundary_trace"],
}
_SCENARIO_REQ_RECONCILE_EMPTY_HISTORY: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_manifest": True,
    "expected_absent_artifacts": ["ledger", "calibration_report", "resource_inventory", "wire_trace", "boundary_trace"],
}
_SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_manifest": True,
    "expected_absent_artifacts": ["ledger", "calibration_report", "resource_inventory", "wire_trace", "boundary_trace"],
}
_SCENARIO_REQ_PREBOOTSTRAP_BOUNDARY_MANIFEST: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_manifest": True,
    "require_boundary_trace": True,
    "expected_absent_artifacts": ["ledger", "calibration_report", "resource_inventory", "wire_trace"],
}
_SCENARIO_REQ_PREBOOTSTRAP_NO_MANIFEST_PARENT_ONLY: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": False,
    "forbid_child_process": True,
    "expected_absent_artifacts": ["ledger", "manifest", "calibration_report", "resource_inventory", "wire_trace", "boundary_trace"],
}
_SCENARIO_REQ_PREBOOTSTRAP_UNCAUGHT_CHILD: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_boundary_trace": True,
    "expected_absent_artifacts": ["ledger", "manifest", "calibration_report", "resource_inventory", "wire_trace"],
}
_SCENARIO_REQ_OUTPUT_DIR_COLLISION_SEEDED_HISTORY: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_boundary_trace": True,
    "expected_absent_artifacts": ["manifest", "calibration_report", "resource_inventory", "wire_trace"],
}
_SCENARIO_REQ_SESSION_OPEN_PREBOOTSTRAP_NO_ADMISSION: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_ledger_opening": True,
    "forbid_ledger_admitted": True,
    "require_manifest": True,
    "expected_absent_artifacts": ["calibration_report", "resource_inventory", "wire_trace"],
}
_SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_ledger_opening": True,
    "forbid_ledger_admitted": True,
    "require_manifest": True,
    "require_boundary_trace": True,
    "expected_absent_artifacts": ["calibration_report", "resource_inventory", "wire_trace"],
}
_SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_manifest": True,
    "require_wire_trace": True,
    "require_boundary_trace": True,
    "require_resource_inventory": True,
    "required_inventory_phases": ["docker_during", "pg_dbs_during"],
    "expected_absent_artifacts": ["calibration_report"],
}
_SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_ledger_opening": True,
    "forbid_ledger_admitted": True,
    "require_manifest": True,
    "require_boundary_trace": True,
    "require_resource_inventory": True,
    "required_inventory_phases": ["docker_during", "pg_dbs_during"],
    "expected_absent_artifacts": ["calibration_report", "wire_trace"],
}
_SCENARIO_REQ_FOCAL_DOUBLES: dict[str, Any] = {
    "require_parent_exit": True,
    "require_child_exit": True,
    "require_ledger": True,
    "require_manifest": True,
    "require_wire_trace": True,
    "expected_absent_artifacts": ["calibration_report", "resource_inventory"],
}


def _build_fake_start_private_postgres_admin(
    dummy_admin: PrivatePostgresAdmin,
    rollback_out_seen: list[Any],
) -> Any:
    """B06 (r8): constrói o dublê canônico de `start_private_postgres_admin` usado por CLI-01,
    permitindo que o autocheck de assinatura seja reutilizado pelo caso e pelo repro para detectar
    regressões diretamente no candidato.
    """
    from evals.tests import t054_postgres_support_r12 as pg_mod

    def _fake_start_private_postgres_admin(
        *,
        image: str = pg_mod.PRIVATE_POSTGRES_IMAGE,
        ready_timeout_seconds: float = 30.0,
        docker_config_dir: Path | None = None,
        docker_env: Mapping[str, str] | None = None,
        daemon_meta: Mapping[str, str] | None = None,
        bootstrap_rollback_out: dict[str, Any] | None = None,
    ) -> PrivatePostgresAdmin:
        rollback_out_seen.append(bootstrap_rollback_out)
        return dummy_admin

    return _fake_start_private_postgres_admin


def _assert_fake_start_admin_signature_matches_real(
    *,
    fake_fn: Any | None = None,
    real_fn: Any | None = None,
) -> tuple[list[tuple[str, Any, Any]], list[tuple[str, Any, Any]]]:
    """B06 (r8): autocheck reutilizável de assinatura de `start_private_postgres_admin`.
    Quando `fake_fn` é omitido, inspeciona o dublê real construído pelo candidato.
    """
    from evals.tests import t054_postgres_support_r12 as pg_mod

    target_real = real_fn if real_fn is not None else pg_mod.start_private_postgres_admin
    if fake_fn is None:
        dummy_placeholder = PrivatePostgresAdmin(
            container_name="t054-r12-pg-admin-000000000000",
            container_id="a" * 64,
            host="127.0.0.1",
            port=55432,
            database="t054_r12_admin_000000000000",
            user="t054_r12_user_000000000000",
            password="placeholder-sig-check-only",
            owner_token="000000000000",
            docker_env={},
            daemon_metadata={},
        )
        target_fake = _build_fake_start_private_postgres_admin(dummy_placeholder, [])
    else:
        target_fake = fake_fn
    real_sig = inspect.signature(target_real)
    fake_sig = inspect.signature(target_fake)
    real_params = [(p.name, p.kind, p.default) for p in real_sig.parameters.values()]
    fake_params = [(p.name, p.kind, p.default) for p in fake_sig.parameters.values()]
    assert fake_params == real_params, (
        f"Assinatura do dublê start_private_postgres_admin divergiu da função real (B06): "
        f"{fake_params!r} != {real_params!r}"
    )
    return real_params, fake_params


def _snapshot_history_tree(history_root: Path) -> dict[str, str]:
    """B08 (r8): snapshot determinístico da árvore sob `history_root` (caminho relativo -> SHA-256),
    ignorando exclusivamente o arquivo de lock `.t048.lock`.
    """
    if not history_root.is_dir():
        return {}
    snap: dict[str, str] = {}
    for item in sorted(history_root.rglob("*")):
        if item.name == ".t048.lock":
            continue
        rel = item.relative_to(history_root).as_posix()
        if item.is_dir():
            snap[f"dir:{rel}"] = "DIR"
        elif item.is_file():
            snap[f"file:{rel}"] = sha256(item.read_bytes()).hexdigest()
    return snap


def _assert_during_daemon_identity_verified(
    res: CliRunResult,
    pg_admin: PrivatePostgresAdmin,
    *,
    context_label: str = "CLI",
) -> dict[str, Any]:
    """B02: confirma que o subprocesso CLI verificou ID e versão válidos do daemon local
    iguais aos da fixture administrativa privada, retornando o mapa validado para reuso.
    """
    assert isinstance(res.during_inventory, dict), (
        f"{context_label}: `during_inventory` ausente para comprovar identidade do daemon (B02)"
    )
    during_daemon = res.during_inventory.get("daemon")
    assert isinstance(during_daemon, dict), (
        f"{context_label}: metadados de daemon ausentes em `during_inventory` (B02)"
    )
    assert during_daemon.get("daemon_identity_valid") is True, (
        f"{context_label}: identidade do daemon na CLI é inválida/unknown (B02): {during_daemon!r}"
    )
    assert during_daemon.get("matches_fixture") is True, (
        f"{context_label}: ID do daemon na CLI não coincide com a fixture (B02): {during_daemon!r}"
    )
    assert during_daemon.get("matches_version") is True, (
        f"{context_label}: versão do daemon na CLI não coincide com a fixture (B02): {during_daemon!r}"
    )
    assert during_daemon.get("server_version") == pg_admin.daemon_metadata.get("server_version"), (
        f"{context_label}: ServerVersion divergente da fixture (B02)"
    )
    return during_daemon


def _assert_gemini_prefix_exclusivity(
    wire_trace: Sequence[dict[str, Any]],
    admitted: Sequence[dict[str, Any]],
    *,
    forbidden_hosts: Sequence[str] = ("openrouter.ai",),
    context_label: str,
) -> None:
    """B05 (A3): comprova que cada pedido no prefixo usa HTTPS POST, host Gemini literal,
    caminho literal da tabela fixture por operação e, para distinguir as duas operações
    financeiras de embeddings, diagnóstico do próprio payload coerente com o ledger
    (separado da identidade efetiva A2 por `wire_task_type`).
    """
    assert len(admitted) == len(wire_trace), (
        f"{context_label}: divergência entre envios ({len(wire_trace)}) e admissões ({len(admitted)})"
    )
    seen_call_ids: set[str] = set()
    for idx, (wire, adm) in enumerate(zip(wire_trace, admitted), start=1):
        method = wire.get("method")
        host = wire.get("host")
        url = str(wire.get("url", ""))
        path = str(wire.get("path", ""))
        for bad_host in forbidden_hosts:
            assert bad_host not in url, f"{context_label}: URL alcançou host proibido {bad_host}"
            assert host != bad_host, f"{context_label}: host proibido {bad_host} observado no wire"
        assert method == "POST", (
            f"{context_label}: pedido #{idx} usou método HTTP {method!r} != 'POST' (B05)"
        )
        assert url.startswith("https://generativelanguage.googleapis.com/"), (
            f"{context_label}: pedido #{idx} fora do prefixo HTTPS literal Gemini (url={url!r})"
        )
        assert host == "generativelanguage.googleapis.com", (
            f"{context_label}: pedido #{idx} fora do host Gemini autorizado (host={host!r})"
        )
        assert wire.get("admitted_count_before_response") == idx, (
            f"{context_label}: pedido #{idx} sem contagem sequencial individual de admissão"
        )
        call_id = wire.get("last_admitted_call_id")
        assert isinstance(call_id, str) and call_id and call_id == adm.get("call_id"), (
            f"{context_label}: pedido #{idx} não correlacionado à reserva individual do ledger"
        )
        assert call_id not in seen_call_ids, (
            f"{context_label}: call_id duplicado no prefixo ({call_id!r})"
        )
        seen_call_ids.add(call_id)
        op = adm.get("operation")
        assert op in _ALLOWED_GEMINI_PREFIX_OPS, (
            f"{context_label}: operação fora do prefixo Gemini autorizado ({op!r})"
        )
        assert wire.get("last_admitted_operation") == op, (
            f"{context_label}: operação do wire ({wire.get('last_admitted_operation')!r}) "
            f"diverge do ledger ({op!r})"
        )
        assert adm.get("provider") in {"google", "gemini"}, (
            f"{context_label}: provedor do ledger fora do prefixo Gemini ({adm.get('provider')!r})"
        )
        if op == "gemini_ingestion_judge":
            assert path in LITERAL_GEMINI_INGESTION_PATHS, (
                f"{context_label}: caminho HTTP {path!r} fora dos caminhos literais da fixture "
                f"para {op} ({sorted(LITERAL_GEMINI_INGESTION_PATHS)}) (B05)"
            )
        elif op == "gemini_embedding_document":
            assert path in LITERAL_GEMINI_EMBEDDING_PATHS, (
                f"{context_label}: caminho HTTP {path!r} fora dos caminhos literais da fixture "
                f"para {op} ({sorted(LITERAL_GEMINI_EMBEDDING_PATHS)}) (B05)"
            )
            assert wire.get("payload_text_kind_diagnostic") == "document", (
                f"{context_label}: diagnóstico financeiro do payload ({wire.get('payload_text_kind_diagnostic')!r}) "
                f"incompatível com {op} (separado da identidade efetiva A2) (B05)"
            )
        elif op == "gemini_embedding_query":
            assert path in LITERAL_GEMINI_EMBEDDING_PATHS, (
                f"{context_label}: caminho HTTP {path!r} fora dos caminhos literais da fixture "
                f"para {op} ({sorted(LITERAL_GEMINI_EMBEDDING_PATHS)}) (B05)"
            )
            assert wire.get("payload_text_kind_diagnostic") == "query", (
                f"{context_label}: diagnóstico financeiro do payload ({wire.get('payload_text_kind_diagnostic')!r}) "
                f"incompatível com {op} (separado da identidade efetiva A2) (B05)"
            )
    assert all(e.get("operation") != "deepseek_ragas_judge" for e in admitted), (
        f"{context_label}: admissão indevida de deepseek_ragas_judge encontrada no ledger"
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

    # Inventário real DURANTE o bootstrap (ID/estado Docker + bancos PG + daemon + sentinelas simultâneas).
    during_daemon = _assert_during_daemon_identity_verified(
        res, pg_admin, context_label="sandbox_lifecycle"
    )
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

    # Evidência de cleanup do `finally` da fixture de sentinelas (B06).
    assert fixture_cleanup.get("post_inventory_complete") is True, (
        "Inventário pós-fixture de sentinelas incompleto"
    )
    assert fixture_cleanup.get("sentinel_qdrant_absent_after_fixture") is True, (
        "Teardown da fixture não comprovou ausência do Qdrant sentinela"
    )
    assert fixture_cleanup.get("sentinel_db_absent_after_fixture") is True, (
        "Teardown da fixture não comprovou ausência do banco sentinela"
    )
    assert fixture_cleanup.get("cleanup_errors") == [], (
        f"Erros no teardown da fixture de sentinelas: {fixture_cleanup.get('cleanup_errors')}"
    )
    assert fixture_cleanup.get("conclusive") is True, (
        "Teardown da fixture de sentinelas não foi conclusivo"
    )

    inventory_payload: dict[str, Any] = {
        "private_postgres_admin": pg_admin.sanitized_metadata(),
        "sentinels": sentinels.sanitized_metadata(),
        "during_daemon": during_daemon,
        "observed_sandbox": {
            "qdrant_container_created_and_removed": started_qdrants[0],
            "qdrant_container_id_during": disposable_during["id"],
            "postgres_db_created_and_removed": created_db,
            "sentinel_qdrant_present_during": True,
            "sentinel_db_present_during": True,
            "daemon_id_matches_fixture": True,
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
            "sentinel_qdrant_id": fixture_cleanup.get("sentinel_qdrant_id"),
            "sentinel_qdrant_absent_after_fixture": fixture_cleanup.get(
                "sentinel_qdrant_absent_after_fixture"
            ),
            "sentinel_db": fixture_cleanup.get("sentinel_db"),
            "sentinel_db_absent_after_fixture": fixture_cleanup.get(
                "sentinel_db_absent_after_fixture"
            ),
            "post_inventory_complete": fixture_cleanup.get("post_inventory_complete"),
            "conclusive": fixture_cleanup.get("conclusive"),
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
        scenario_requirements=_SCENARIO_REQ_FULL_POSITIVE,
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        scope.update_resource_inventory(
            private_postgres_admin=private_postgres_admin.sanitized_metadata()
        )
        fixture_cleanup: dict[str, Any] = {}
        try:
            with sentinel_resources_context(
                private_postgres_admin,
                cleanup_report_out=fixture_cleanup,
            ) as sentinels:
                scope.update_resource_inventory(sentinels=sentinels.sanitized_metadata())
                docker_before = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_before=docker_before)
                pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_before=pg_dbs_before)

                res = run_public_cli(
                    tmp_path,
                    cli_args,
                    history_root=ws["history_root"],
                    allow_loopback=True,
                    install_synthetic_wire=True,
                    wire_mode="calibration_e2e",
                    postgres_env=private_postgres_admin.to_validated_env(),
                    docker_env=private_postgres_admin.docker_env,
                    expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
                    admin_container_id=private_postgres_admin.container_id,
                )
                scope.set_run_result(res)

                docker_after = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_after=docker_after)
                pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_after=pg_dbs_after)
        finally:
            if fixture_cleanup:
                scope.update_resource_inventory(
                    fixture_cleanup=fixture_cleanup,
                    docker_after_fixture=fixture_cleanup.get("docker_after_fixture", []),
                    pg_dbs_after_fixture=fixture_cleanup.get("pg_dbs_after_fixture", []),
                )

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
    """Complemento r5 (B01/B02/B03/B06/B07 — A1/A4): prova offline sem Docker que:
    1. B01: `LITELLM_MODE=PRODUCTION` impede carregamento implícito de `.env` ancestral
       no `import litellm` real (com sentinela sintética, sem ler `.env` real nem monkeypatch).
    2. B02: `_build_clean_subprocess_env` descarta todos `APP_POSTGRES_*`, `DOCKER_*`,
       `PG*` (libpq, incluindo `PGHOSTADDR`) e `LITELLM_DEV_ENV_HOT_RELOAD`, isola
       `DOCKER_CONFIG`/`HOME` uniformemente e `resolve_verified_local_docker_env` rejeita
       daemon remoto ou `ID`/`ServerVersion` vazios (nunca `unknown`).
    3. B03: `remove_owned_container` recusa container alheio, remove exclusivamente pelo
       ID imutável inspecionado (nunca por nome) e falha fail-closed em criação incerta.
    4. B06: `sentinel_resources_context` tenta `DROP DATABASE` mesmo após timeout na
       criação, inclui erros de ausência em `cleanup_errors` antes da cópia do relatório,
       e `private_postgres_admin_context` exporta relatório durável pós-teardown admin.
    5. B07: timeout encerra grupo pai/filho com sinal obrigatório de criação do descendente,
       leitor JSONL tolerante não bloqueia cleanup e `_cleanup_timed_out_sandbox_resources`
       nunca apaga por nome/prefixo sem ID imutável comprovado.
    """
    site_dir = tmp_path / "site"
    site_dir.mkdir()
    cfg_path = tmp_path / "cfg.json"
    cfg_path.write_text("{}", encoding="utf-8")
    private_docker_cfg = tmp_path / "private_docker_cfg"
    private_docker_cfg.mkdir()
    private_home = tmp_path / "private_home"
    private_home.mkdir()

    monkeypatch.setenv("APP_POSTGRES_HOST", "remote.pg.invalid")
    monkeypatch.setenv("APP_POSTGRES_PASSWORD", "T054-POISONED-ENV-PG-PWD")
    monkeypatch.setenv("PGHOSTADDR", "10.9.9.9")
    monkeypatch.setenv("PGHOST", "pg.native.invalid")
    monkeypatch.setenv("PGPORT", "6432")
    monkeypatch.setenv("PGPASSWORD", "T054-POISONED-LIBPQ-PWD")
    monkeypatch.setenv("PGSERVICE", "poisoned_svc")
    monkeypatch.setenv("DOCKER_HOST", "tcp://10.0.0.5:2375")
    monkeypatch.setenv("DOCKER_CONTEXT", "remote-ctx")
    monkeypatch.setenv("DOCKER_CONFIG", "/tmp/poisoned-docker-cfg")
    monkeypatch.setenv("DOCKER_API_VERSION", "1.40")
    monkeypatch.setenv("LITELLM_MODE", "DEV")
    monkeypatch.setenv("LITELLM_DEV_ENV_HOT_RELOAD", "True")

    valid_pg = {
        "APP_POSTGRES_HOST": "127.0.0.1",
        "APP_POSTGRES_PORT": "54321",
        "APP_POSTGRES_DB": "t054_r12_admin_ok",
        "APP_POSTGRES_USER": "t054_r12_user_ok",
        "APP_POSTGRES_PASSWORD": "t054-r12-synth-ok-password",
    }
    valid_docker_env = {
        "DOCKER_HOST": "unix:///var/run/docker.sock",
        "DOCKER_CONFIG": str(private_docker_cfg),
        "HOME": str(private_docker_cfg),
    }
    clean_env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        postgres_env=valid_pg,
        docker_env=valid_docker_env,
        private_home=private_home,
        extra_parent_env={
            "APP_POSTGRES_HOST": "evil.override.invalid",
            "APP_POSTGRES_PASSWORD": "T054-EXTRA-OVERRIDE-PWD",
            "PGHOSTADDR": "10.8.8.8",
            "PGPASSFILE": "/tmp/poisoned.pgpass",
            "DOCKER_HOST": "ssh://evil@remote.host",
            "DOCKER_TLS_VERIFY": "1",
            "DOCKER_CONFIG": "/tmp/evil-docker-cfg",
            "LITELLM_MODE": "DEV",
            "LITELLM_DEV_ENV_HOT_RELOAD": "True",
        },
    )
    assert clean_env["APP_POSTGRES_HOST"] == "127.0.0.1"
    assert clean_env["APP_POSTGRES_PORT"] == "54321"
    assert clean_env["APP_POSTGRES_PASSWORD"] == "t054-r12-synth-ok-password"
    assert clean_env["DOCKER_HOST"] == "unix:///var/run/docker.sock"
    assert clean_env["DOCKER_CONFIG"] == str(private_docker_cfg)
    assert clean_env["HOME"] == str(private_docker_cfg)
    assert clean_env["LITELLM_MODE"] == "PRODUCTION"
    assert "LITELLM_DEV_ENV_HOT_RELOAD" not in clean_env
    assert not any(k.startswith("PG") for k in clean_env), "Overrides libpq PG* não podem sobreviver"
    for stripped_key in ("DOCKER_CONTEXT", "DOCKER_TLS_VERIFY", "DOCKER_CERT_PATH", "DOCKER_API_VERSION"):
        assert stripped_key not in clean_env

    # Sem `postgres_env`/`docker_env`, nenhuma chave APP_POSTGRES_*, DOCKER_* ou PG* sobrevive.
    no_pg_env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        private_home=private_home,
        extra_parent_env={
            "APP_POSTGRES_HOST": "evil.invalid",
            "DOCKER_HOST": "tcp://10.0.0.1:2375",
            "PGHOSTADDR": "10.7.7.7",
        },
    )
    assert not any(k.startswith("APP_POSTGRES_") for k in no_pg_env)
    assert not any(k.startswith("DOCKER_") for k in no_pg_env)
    assert not any(k.startswith("PG") for k in no_pg_env)
    assert no_pg_env["HOME"] == str(private_home.resolve())
    assert no_pg_env["LITELLM_MODE"] == "PRODUCTION"

    # B01: sonda `python -c` com cwd sintético sob guarda offline:
    # - Controle positivo (LITELLM_MODE=DEV) DEVE carregar a sentinela do `.env` ancestral
    #   (comprova que a sonda detectaria regressão se a proteção fosse removida).
    # - Execução protegida (LITELLM_MODE=PRODUCTION via `_build_clean_subprocess_env`) DEVE
    #   manter a sentinela ausente.
    ancestor_root = tmp_path / "b01_ancestor"
    nested_cwd = ancestor_root / "nested" / "private_cwd"
    nested_cwd.mkdir(parents=True)
    (ancestor_root / ".env").write_text(
        "T054_B01_ANCESTOR_SENTINEL=SHOULD_NEVER_BE_LOADED\n",
        encoding="utf-8",
    )
    b01_probe_code = (
        "import json, os, litellm; "
        "print(json.dumps({"
        "'mode': os.environ.get('LITELLM_MODE'), "
        "'sentinel': os.environ.get('T054_B01_ANCESTOR_SENTINEL')"
        "}))"
    )
    b01_site_dir = tmp_path / "b01_site"
    b01_site_dir.mkdir(parents=True, exist_ok=True)
    from evals.tests import t054_cli_support_r12 as cli_mod
    (b01_site_dir / "sitecustomize.py").write_text(cli_mod._SITECUSTOMIZE_SOURCE, encoding="utf-8")
    b01_net_viol = tmp_path / "b01_net_violations.jsonl"
    b01_cfg_path = tmp_path / "b01_cfg.json"
    b01_cfg_path.write_text(
        json.dumps(
            {
                "allow_loopback": False,
                "install_synthetic_wire": False,
                "install_boundary_observer": False,
                "network_violations_path": str(b01_net_viol),
            }
        ),
        encoding="utf-8",
    )
    # 1) Controle positivo DEV: carrega sentinela ancestral real sob guarda offline.
    b01_dev_env = _build_clean_subprocess_env(
        site_dir=b01_site_dir,
        harness_config_path=b01_cfg_path,
        private_home=private_home,
    )
    b01_dev_env["LITELLM_MODE"] = "DEV"
    b01_dev_env.pop("T054_B01_ANCESTOR_SENTINEL", None)
    b01_dev_proc = subprocess.run(
        [sys.executable, "-c", b01_probe_code],
        cwd=str(nested_cwd),
        env=b01_dev_env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert b01_dev_proc.returncode == 0, f"Controle positivo DEV B01 falhou: {b01_dev_proc.stderr}"
    b01_dev_out = json.loads(b01_dev_proc.stdout.strip().splitlines()[-1])
    assert b01_dev_out["mode"] == "DEV"
    assert b01_dev_out["sentinel"] == "SHOULD_NEVER_BE_LOADED", (
        "Controle positivo DEV não carregou `.env` ancestral — sonda B01 seria insensível a regressão"
    )

    # 2) Execução protegida PRODUCTION: mantém sentinela ausente sob guarda offline.
    b01_prod_env = _build_clean_subprocess_env(
        site_dir=b01_site_dir,
        harness_config_path=b01_cfg_path,
        private_home=private_home,
    )
    b01_prod_env.pop("T054_B01_ANCESTOR_SENTINEL", None)
    b01_prod_proc = subprocess.run(
        [sys.executable, "-c", b01_probe_code],
        cwd=str(nested_cwd),
        env=b01_prod_env,
        capture_output=True,
        text=True,
        timeout=30.0,
        check=False,
    )
    assert b01_prod_proc.returncode == 0, f"Sonda PRODUCTION B01 falhou: {b01_prod_proc.stderr}"
    b01_prod_out = json.loads(b01_prod_proc.stdout.strip().splitlines()[-1])
    assert b01_prod_out["mode"] == "PRODUCTION"
    assert b01_prod_out["sentinel"] is None, (
        "LiteLLM carregou `.env` sintético de diretório ancestral apesar de LITELLM_MODE=PRODUCTION"
    )
    assert not b01_net_viol.exists() or not b01_net_viol.read_text(encoding="utf-8").strip()

    # B02: limpeza de proxies reaplicada após extra_parent_env ao compor ambiente Docker da CLI.
    poisoned_docker_cli_env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=cfg_path,
        docker_env=valid_docker_env,
        extra_parent_env={
            "HTTP_PROXY": "http://proxy.evil.invalid:8080",
            "HTTPS_PROXY": "http://proxy.evil.invalid:8080",
            "ALL_PROXY": "socks5://proxy.evil.invalid:1080",
            "NO_PROXY": "localhost",
            "http_proxy": "http://proxy.evil.invalid:8080",
            "DOCKER_HOST": "tcp://10.0.0.99:2375",
            "PGHOSTADDR": "10.0.0.99",
        },
        private_home=private_home,
    )
    for pkey in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY", "http_proxy"):
        assert pkey not in poisoned_docker_cli_env, f"Proxy {pkey} sobreviveu no ambiente Docker da CLI (B02)"
    assert poisoned_docker_cli_env["DOCKER_HOST"] == "unix:///var/run/docker.sock"
    assert not any(k.startswith("PG") for k in poisoned_docker_cli_env)

    # B02: daemon remoto em DOCKER_HOST é bloqueado e ID/ServerVersion vazios ou `unknown` são recusados.
    for remote_uri in ("tcp://10.0.0.5:2375", "ssh://user@remote.invalid", "https://docker.invalid:2376"):
        with pytest.raises(BlockedInfrastructureError, match="Bloqueado"):
            resolve_verified_local_docker_env(
                {"DOCKER_HOST": remote_uri},
                docker_config_dir=tmp_path / "bad_cfg",
            )

    from evals.tests import t054_postgres_support_r12 as pg_mod

    for bad_info_stdout in ("\t\n", "unknown\t27.0.0\n", "daemon123456\tunknown\n", "UNKNOWN\tN/A\n"):
        with monkeypatch.context() as mp_info:
            mp_info.setattr(
                pg_mod,
                "_run_docker",
                lambda args, *, timeout=30.0, docker_env=None, _out=bad_info_stdout: subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=_out,
                    stderr="",
                ),
            )
            with pytest.raises(BlockedInfrastructureError, match="identidade"):
                resolve_verified_local_docker_env(
                    {"DOCKER_HOST": "unix:///var/run/docker.sock"},
                    docker_config_dir=tmp_path / "bad_info_cfg",
                )

    with monkeypatch.context() as mp_ver:
        mp_ver.setattr(
            pg_mod,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args],
                returncode=0,
                stdout="daemon1234567890\t27.0.1\n",
                stderr="",
            ),
        )
        with pytest.raises(BlockedInfrastructureError, match="ServerVersion"):
            verify_docker_daemon_identity(
                valid_docker_env,
                expected_daemon_id="daemon1234567890",
                expected_server_version="27.0.0",
            )
        with pytest.raises(BlockedInfrastructureError, match="daemon_id"):
            verify_docker_daemon_identity(
                valid_docker_env,
                expected_daemon_id="otherdaemon99999",
                expected_server_version="27.0.1",
            )

    # Repr de PrivatePostgresAdmin não vaza senha.
    dummy_admin = PrivatePostgresAdmin(
        container_name="t054-r12-pg-admin-dummy",
        container_id="abcdef1234567890abcdef1234567890abcdef1234567890abcdef1234567890",
        host="127.0.0.1",
        port=54321,
        database="t054_r12_admin_dummy",
        user="t054_r12_user_dummy",
        password="T054-NEVER-SHOW-IN-REPR-PASSWORD",
        owner_token="tok123",
        docker_env=valid_docker_env,
        daemon_metadata={
            "daemon_id": "daemon1234567890",
            "daemon_id_prefix": "daemon123456",
            "server_version": "27.0.0",
            "docker_host_scheme": "unix",
            "docker_host_is_local": "true",
            "docker_config_isolated": "true",
        },
    )
    assert "T054-NEVER-SHOW-IN-REPR-PASSWORD" not in repr(dummy_admin)
    assert "T054-NEVER-SHOW-IN-REPR-PASSWORD" not in json.dumps(dummy_admin.sanitized_metadata())

    # B03: `remove_owned_container` recusa container alheio, remove por ID imutável e falha em criação incerta.
    owned_cid = "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    with monkeypatch.context() as mp_b03:
        called_cmds: list[list[str]] = []

        def _fake_foreign_docker(
            args: list[str], *, timeout: float = 30.0, docker_env: Any = None
        ) -> subprocess.CompletedProcess[str]:
            called_cmds.append(list(args))
            if args and args[0] == "info":
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{dummy_admin.daemon_metadata['daemon_id']}\t{dummy_admin.daemon_metadata['server_version']}\n",
                    stderr="",
                )
            if args and args[0] == "inspect":
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{owned_cid}\tforeign-owner\tforeign-token\n",
                    stderr="",
                )
            raise AssertionError(f"Não deve executar docker rm para container alheio: {args}")

        mp_b03.setattr(pg_mod, "_run_docker", _fake_foreign_docker)
        with pytest.raises(RuntimeError, match="divergência de propriedade"):
            remove_owned_container(
                "foreign-container",
                expected_token="my-token",
                docker_env=valid_docker_env,
                expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
                expected_server_version=dummy_admin.daemon_metadata["server_version"],
            )
        assert all(cmd[0] != "rm" for cmd in called_cmds)

    with monkeypatch.context() as mp_b03_id:
        rm_targets: list[str] = []
        removed_flag = {"done": False}

        def _fake_owned_docker(
            args: list[str], *, timeout: float = 30.0, docker_env: Any = None
        ) -> subprocess.CompletedProcess[str]:
            if args and args[0] == "info":
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{dummy_admin.daemon_metadata['daemon_id']}\t{dummy_admin.daemon_metadata['server_version']}\n",
                    stderr="",
                )
            if args and args[0] == "inspect":
                if not removed_flag["done"]:
                    return subprocess.CompletedProcess(
                        args=["docker", *args],
                        returncode=0,
                        stdout=f"{owned_cid}\t{pg_mod.OWNER_LABEL_VALUE}\tmy-token\n",
                        stderr="",
                    )
                return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="")
            if args and args[0] == "ps":
                return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")
            if args and args[0] == "rm":
                rm_targets.append(args[-1])
                removed_flag["done"] = True
                return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout=owned_cid, stderr="")
            raise AssertionError(f"Comando inesperado: {args}")

        mp_b03_id.setattr(pg_mod, "_run_docker", _fake_owned_docker)
        rm_report = remove_owned_container(
            "t054-r12-owned-container",
            expected_token="my-token",
            docker_env=valid_docker_env,
            expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
            expected_server_version=dummy_admin.daemon_metadata["server_version"],
        )
        assert rm_targets == [owned_cid], "Remoção deve usar exclusivamente o ID imutável inspecionado (B03)"
        assert rm_report["status"] == "removed"
        assert rm_report["conclusive"] is True

    with monkeypatch.context() as mp_b03_uncertain:
        def _fake_absent_docker(
            args: list[str], *, timeout: float = 30.0, docker_env: Any = None
        ) -> subprocess.CompletedProcess[str]:
            if args and args[0] == "info":
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{dummy_admin.daemon_metadata['daemon_id']}\t{dummy_admin.daemon_metadata['server_version']}\n",
                    stderr="",
                )
            if args and args[0] == "inspect":
                return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="")
            if args and args[0] == "ps":
                return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")
            raise AssertionError(f"Comando inesperado: {args}")

        mp_b03_uncertain.setattr(pg_mod, "_run_docker", _fake_absent_docker)
        with pytest.raises(RuntimeError, match="Teardown inconclusivo"):
            remove_owned_container(
                "t054-r12-uncertain-container",
                expected_token="my-token",
                docker_env=valid_docker_env,
                expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
                expected_server_version=dummy_admin.daemon_metadata["server_version"],
                creation_uncertain=True,
                settle_timeout_seconds=0.05,
                settle_poll_interval=0.01,
            )

    # B03: ID esperado ausente, mas nome ainda presente no daemon -> recusa/falha (nunca retorna absent).
    other_cid = "fedcba9876543210fedcba9876543210fedcba9876543210fedcba9876543210"
    with monkeypatch.context() as mp_b03_id_absent_name_present:
        def _fake_id_absent_name_present(
            args: list[str], *, timeout: float = 30.0, docker_env: Any = None
        ) -> subprocess.CompletedProcess[str]:
            if args and args[0] == "info":
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{dummy_admin.daemon_metadata['daemon_id']}\t{dummy_admin.daemon_metadata['server_version']}\n",
                    stderr="",
                )
            if args and args[0] == "inspect":
                target_ref = args[-1]
                if target_ref == owned_cid:
                    return subprocess.CompletedProcess(args=["docker", *args], returncode=1, stdout="", stderr="")
                return subprocess.CompletedProcess(
                    args=["docker", *args],
                    returncode=0,
                    stdout=f"{other_cid}\t{pg_mod.OWNER_LABEL_VALUE}\tmy-token\n",
                    stderr="",
                )
            if args and args[0] == "ps":
                return subprocess.CompletedProcess(args=["docker", *args], returncode=0, stdout="", stderr="")
            raise AssertionError(f"Não deve executar docker rm sob divergência de ID: {args}")

        mp_b03_id_absent_name_present.setattr(pg_mod, "_run_docker", _fake_id_absent_name_present)
        with pytest.raises(RuntimeError, match="divergência de ID imutável"):
            remove_owned_container(
                "t054-r12-id-absent-name-present",
                expected_token="my-token",
                docker_env=valid_docker_env,
                expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
                expected_server_version=dummy_admin.daemon_metadata["server_version"],
                expected_container_id=owned_cid,
            )

    # B03: retorno não zero de `docker run` sem ID marca `creation_uncertain=True` (inconclusivo se ausente).
    with monkeypatch.context() as mp_b03_nz:
        captured_uncertain_flags: list[bool] = []
        mp_b03_nz.setattr(pg_mod, "ensure_local_docker_images", lambda *a, **kw: None)
        mp_b03_nz.setattr(pg_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp_b03_nz.setattr(
            pg_mod,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args], returncode=125, stdout="", stderr="daemon error"
            ),
        )

        def _capture_rm(*a: Any, **kw: Any) -> dict[str, Any]:
            captured_uncertain_flags.append(bool(kw.get("creation_uncertain")))
            raise RuntimeError("Teardown inconclusivo (Bloqueado): criação incerta")

        mp_b03_nz.setattr(pg_mod, "remove_owned_container", _capture_rm)
        with pytest.raises(RuntimeError, match="teardown inconclusivo"):
            pg_mod.start_private_postgres_admin(
                docker_env=valid_docker_env,
                daemon_meta=dummy_admin.daemon_metadata,
            )
        assert captured_uncertain_flags == [True], (
            "Retorno não zero sem ID em `docker run` deve acionar creation_uncertain=True (B03)"
        )

    # B03: erro de comunicação (inspect rc=1 e ps rc=1) NÃO é tratado como ausência.
    with monkeypatch.context() as mp_b03_comm:
        mp_b03_comm.setattr(pg_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp_b03_comm.setattr(
            pg_mod,
            "_run_docker",
            lambda args, *, timeout=30.0, docker_env=None: subprocess.CompletedProcess(
                args=["docker", *args], returncode=1, stdout="", stderr="cannot connect to daemon"
            ),
        )
        with pytest.raises(RuntimeError, match="Teardown inconclusivo"):
            remove_owned_container(
                "t054-r12-comm-err",
                expected_token="my-token",
                docker_env=valid_docker_env,
                expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
                expected_server_version=dummy_admin.daemon_metadata["server_version"],
            )

    # B06: `sentinel_resources_context` tenta DROP DATABASE mesmo se CREATE DATABASE der timeout,
    # e permanece inconclusivo (`sentinel_db_creation_uncertain=True`, `conclusive=False`) MESMO
    # quando DROP retorna 0 e leitura pontual de `pg_database` não lista o banco.
    with monkeypatch.context() as mp_b06:
        dropped_dbs: list[str] = []

        def _fake_create_timeout(admin: PrivatePostgresAdmin, db_name: str) -> None:
            raise BlockedInfrastructureError("Bloqueado: timeout sintético na criação do banco sentinela")

        def _fake_drop_db(admin: PrivatePostgresAdmin, db_name: str) -> None:
            dropped_dbs.append(db_name)

        mp_b06.setattr(pg_mod, "_create_sentinel_database", _fake_create_timeout)
        mp_b06.setattr(pg_mod, "_drop_sentinel_database", _fake_drop_db)
        mp_b06.setattr(pg_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp_b06.setattr(pg_mod, "capture_docker_container_inventory", lambda *, docker_env=None: [])
        mp_b06.setattr(pg_mod, "capture_postgres_database_inventory", lambda admin: [])
        rep_b06: dict[str, Any] = {}
        with pytest.raises(BlockedInfrastructureError):
            with sentinel_resources_context(dummy_admin, cleanup_report_out=rep_b06):
                pass
        assert len(dropped_dbs) == 1, "DROP DATABASE deve ser tentado mesmo quando CREATE dá timeout (B06)"
        assert rep_b06["sentinel_db_creation_uncertain"] is True
        assert rep_b06["sentinel_db_cleanup"] == "inconclusive_creation_uncertain"
        assert "sentinel_db:creation_uncertain_unconfirmed" in rep_b06["cleanup_errors"]
        assert rep_b06["conclusive"] is False, (
            "DROP + ausência pontual após timeout em CREATE DATABASE não podem ser conclusivos (B06)"
        )

    # B02/B06: `private_postgres_admin_context` resolve daemon UMA única vez, exige destino durável
    # obrigatório com escrita confirmada e preserva erro ativo por identidade.
    with monkeypatch.context() as mp_b06_admin:
        admin_export_dir = tmp_path / "b06_admin_teardown"
        resolve_calls = {"n": 0}
        rollback_out_seen: list[Any] = []
        foreign_entry = {"id": "fedcba987654", "name": "shared-qdrant-secret-name", "image": "qdrant/qdrant:v1.20.2", "state": "running"}

        # B06 (r8): capturar a assinatura da função real ANTES do monkeypatch e validar via helper reutilizável.
        real_start_admin = pg_mod.start_private_postgres_admin
        _fake_start_private_postgres_admin = _build_fake_start_private_postgres_admin(
            dummy_admin, rollback_out_seen
        )
        _assert_fake_start_admin_signature_matches_real(
            fake_fn=_fake_start_private_postgres_admin,
            real_fn=real_start_admin,
        )

        def _count_resolve(base_env=None, *, docker_config_dir=None):
            resolve_calls["n"] += 1
            return valid_docker_env, dummy_admin.daemon_metadata

        mp_b06_admin.setattr(pg_mod, "resolve_verified_local_docker_env", _count_resolve)
        mp_b06_admin.setattr(pg_mod, "verify_docker_daemon_identity", lambda *a, **kw: {"matches_fixture": True})
        mp_b06_admin.setattr(pg_mod, "capture_docker_container_inventory", lambda *, docker_env=None: [foreign_entry])
        mp_b06_admin.setattr(
            pg_mod,
            "start_private_postgres_admin",
            _fake_start_private_postgres_admin,
        )
        mp_b06_admin.setattr(
            pg_mod,
            "remove_owned_container",
            lambda *a, **kw: {"status": "removed", "conclusive": True, "removed": True, "existed": True, "checked_by_id": True, "checked_by_name": True},
        )
        admin_rep: dict[str, Any] = {}
        with private_postgres_admin_context(
            teardown_report_out=admin_rep,
            teardown_evidence_dir=admin_export_dir,
        ) as yielded_admin:
            assert yielded_admin.container_id == dummy_admin.container_id
        assert resolve_calls["n"] == 1, "Daemon Docker deve ser resolvido UMA única vez (B02)"
        assert len(rollback_out_seen) == 1 and isinstance(rollback_out_seen[0], dict), (
            "Dublê de start_private_postgres_admin deve receber dicionário mutável em bootstrap_rollback_out (B06)"
        )
        assert admin_rep["conclusive"] is True
        assert admin_rep["durable_export_confirmed"] is True
        assert admin_rep["admin_absent_after_teardown"] is True
        assert admin_rep["foreign_resources_preserved"] is True
        exported_admin_files = list(admin_export_dir.glob("admin_postgres_teardown_*.json"))
        assert len(exported_admin_files) == 1
        exported_admin_text = exported_admin_files[0].read_text(encoding="utf-8")
        exported_admin_parsed = json.loads(exported_admin_text)
        assert exported_admin_parsed.get("schema") == "t054-r12-admin-teardown-v1"
        # B09: relatório admin exportado não vaza nome/imagem brutos de container alheio nem daemon_id completo.
        assert "shared-qdrant-secret-name" not in exported_admin_text
        assert "daemon1234567890" not in exported_admin_text

        # B06: sem destino durável falha fail-closed quando sem erro ativo, mas preserva erro ativo por identidade.
        mp_b06_admin.delenv("T054_R12_EVIDENCE_DIR", raising=False)
        with pytest.raises(RuntimeError, match="Teardown inconclusivo"):
            with private_postgres_admin_context(teardown_evidence_dir=None):
                pass
        active_sentinel_err = ValueError("active_error_must_survive_admin_export_failure")
        with pytest.raises(ValueError) as caught_active:
            with private_postgres_admin_context(teardown_evidence_dir=None):
                raise active_sentinel_err
        assert caught_active.value is active_sentinel_err, (
            "Falha de exportação do teardown admin não pode mascarar erro ativo por identidade (B06)"
        )

    # B07: leitor tolerante a JSONL parcial + integridade do trace no cleanup de timeout +
    # validação por inventário do daemon após rm e consulta PG exata após DROP.
    partial_jsonl = tmp_path / "partial_trace.jsonl"
    partial_jsonl.write_text('{"ok": 1}\n{"truncated": true\n', encoding="utf-8")
    parsed_rows, bad_count = read_jsonl_records_tolerant(partial_jsonl)
    assert parsed_rows == [{"ok": 1}]
    assert bad_count == 1

    tc_no_id = _cleanup_timed_out_sandbox_resources(
        [{"stage": "sandbox.docker_run_attempt", "outcome": "attempt", "container_name": "eval-disposable-qdrant-abc"}],
        docker_env=valid_docker_env,
    )
    assert tc_no_id["conclusive"] is False
    assert tc_no_id["status"] == "inconclusive"
    assert tc_no_id["identified_containers"][0]["status"] == "inconclusive_missing_container_id"

    # B07: trace vazio sem prova de bootstrap ou com linhas truncadas/observer_errors NÃO pode ser clean.
    tc_empty_unproven = _cleanup_timed_out_sandbox_resources(
        [],
        docker_env=valid_docker_env,
        trace_integrity={"boundary_trace_exists": True, "boundary_malformed_lines": 0, "total_malformed_lines": 0, "observer_error_count": 0, "stderr_observer_error_count": 0, "bootstrap_proven": False},
    )
    assert tc_empty_unproven["conclusive"] is False
    assert "bootstrap_unproven_empty_trace" in tc_empty_unproven["errors"]

    tc_partial_trace = _cleanup_timed_out_sandbox_resources(
        [],
        docker_env=valid_docker_env,
        trace_integrity={"boundary_trace_exists": True, "boundary_malformed_lines": 1, "total_malformed_lines": 1, "observer_error_count": 0, "stderr_observer_error_count": 0, "bootstrap_proven": True},
    )
    assert tc_partial_trace["conclusive"] is False
    assert "trace_malformed:boundary_trace" in tc_partial_trace["errors"]

    # B02/B07: após DROP de banco com create_database_attempt sem migrate, exige verificação do par daemon
    # (dublê no autocheck PG) e executa consulta PG exata mantendo inconclusivo.
    with monkeypatch.context() as mp_b07_pg:
        pg_cmds: list[list[str]] = []
        daemon_verify_calls: list[tuple[str, str]] = []

        def _fake_verify_daemon(docker_env: Any, *, expected_daemon_id: str, expected_server_version: str) -> dict[str, Any]:
            daemon_verify_calls.append((expected_daemon_id, expected_server_version))
            return {"daemon_id": expected_daemon_id, "server_version": expected_server_version, "matches_fixture": True}

        def _fake_pg_subproc(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
            pg_cmds.append(list(cmd))
            return subprocess.CompletedProcess(args=cmd, returncode=0, stdout="", stderr="")

        mp_b07_pg.setattr(cli_mod, "verify_docker_daemon_identity", _fake_verify_daemon)
        mp_b07_pg.setattr(cli_mod.subprocess, "run", _fake_pg_subproc)
        tc_pg_uncertain = _cleanup_timed_out_sandbox_resources(
            [{"stage": "sandbox.create_database_attempt", "outcome": "attempt", "database_name": "eval_ressalvas_uncertain1"}],
            docker_env=valid_docker_env,
            admin_container_id=dummy_admin.container_id,
            postgres_env=dummy_admin.to_validated_env(),
            expected_daemon_id=dummy_admin.daemon_metadata["daemon_id"],
            expected_daemon_version=dummy_admin.daemon_metadata["server_version"],
            trace_integrity={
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
            },
        )
        assert daemon_verify_calls == [
            (dummy_admin.daemon_metadata["daemon_id"], dummy_admin.daemon_metadata["server_version"])
        ]
        assert any("DROP DATABASE IF EXISTS" in " ".join(c) for c in pg_cmds)
        assert any("SELECT datname FROM pg_database WHERE datname =" in " ".join(c) for c in pg_cmds)
        assert tc_pg_uncertain["conclusive"] is False
        assert tc_pg_uncertain["identified_databases"][0]["status"] == "inconclusive_db_creation_uncertain"

    # B07: timeout encerra grupo pai+filho com sinal OBRIGATÓRIO de criação do descendente.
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
    monkeypatch.setattr("evals.tests.t054_cli_support_r12.LAUNCHER_MODULE", "t054_sleep_probe")
    res_to = run_public_cli(
        tmp_path,
        [],
        history_root=ws_to["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        timeout_seconds=1.5,
    )
    assert res_to.timed_out is True
    assert res_to.returncode != 0
    assert res_to.private_cwd is not None
    assert not (res_to.private_cwd / ".env").exists()
    assert res_to.process_trace and res_to.process_trace[0].get("cwd_has_dotenv") is False
    assert child_pid_file.is_file(), (
        "Sinal obrigatório de criação do processo descendente não foi gravado antes do timeout (B07)"
    )
    grandchild_pid = int(child_pid_file.read_text(encoding="utf-8").strip())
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
            scenario_requirements=_SCENARIO_REQ_RECONCILE_WITH_LEDGER,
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
        scenario_requirements=_SCENARIO_REQ_SESSION_OPEN_PREBOOTSTRAP_NO_ADMISSION,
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
    monkeypatch.setenv("PGHOSTADDR", "10.99.99.99")
    monkeypatch.setenv("DOCKER_CONFIG", "/tmp/poisoned-cli03-docker-cfg")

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
        "PGHOSTADDR": "10.88.88.88",
        "DOCKER_CONFIG": "/tmp/poisoned-extra-docker-cfg",
    }

    with evidence_export_scope(
        case_name="cli03_parent_env_isolation",
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        scenario_requirements=_SCENARIO_REQ_RECONCILE_EMPTY_HISTORY,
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
        scenario_requirements=(
            _SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE
            if needs_sandbox
            else _SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY
        ),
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
            expected_daemon_id=pg_admin.daemon_metadata.get("daemon_id") if pg_admin is not None else None,
            expected_daemon_version=pg_admin.daemon_metadata.get("server_version") if pg_admin is not None else None,
            admin_container_id=pg_admin.container_id if pg_admin is not None else None,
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
            assert pg_admin is not None
            _assert_during_daemon_identity_verified(
                res, pg_admin, context_label="CLI-04[missing_operation_tariff]"
            )
            _assert_boundary_trace_allowlist(res.boundary_trace)
            _assert_gemini_prefix_exclusivity(
                res.wire_trace,
                admitted,
                forbidden_hosts=("openrouter.ai",),
                context_label="CLI-04[missing_operation_tariff]",
            )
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
        scenario_requirements=_SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE,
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
            expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
            admin_container_id=private_postgres_admin.container_id,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        _assert_during_daemon_identity_verified(
            res, private_postgres_admin, context_label="CLI-04[fixture_real_httpx]"
        )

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
        scenario_requirements=_SCENARIO_REQ_FULL_POSITIVE,
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        scope.update_resource_inventory(
            private_postgres_admin=private_postgres_admin.sanitized_metadata()
        )
        fixture_cleanup: dict[str, Any] = {}
        try:
            with sentinel_resources_context(
                private_postgres_admin,
                cleanup_report_out=fixture_cleanup,
            ) as sentinels:
                scope.update_resource_inventory(sentinels=sentinels.sanitized_metadata())
                docker_before = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_before=docker_before)
                pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_before=pg_dbs_before)

                res = run_public_cli(
                    tmp_path,
                    build_cli_args(ws, reconcile_only=False),
                    history_root=ws["history_root"],
                    allow_loopback=True,
                    install_synthetic_wire=True,
                    wire_mode="calibration_e2e",
                    postgres_env=private_postgres_admin.to_validated_env(),
                    docker_env=private_postgres_admin.docker_env,
                    expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
                    admin_container_id=private_postgres_admin.container_id,
                )
                scope.set_run_result(res)

                docker_after = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_after=docker_after)
                pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_after=pg_dbs_after)
        finally:
            if fixture_cleanup:
                scope.update_resource_inventory(
                    fixture_cleanup=fixture_cleanup,
                    docker_after_fixture=fixture_cleanup.get("docker_after_fixture", []),
                    pg_dbs_after_fixture=fixture_cleanup.get("pg_dbs_after_fixture", []),
                )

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

    # 8) B04: extração direta do payload BRUTO de transporte (`extract_embedding_wire_observation`)
    #    valida `content.parts`, `text`, `requests` e `taskType` sem NUNCA levantar `TypeError`,
    #    marcando `wire_payload_malformed=True` e falhando no oráculo sem sintetizar identidade.
    malformed_raw_payloads: list[Any] = [
        None,
        ["not-a-dict"],
        123,
        {"taskType": "RETRIEVAL_DOCUMENT", "content": None},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": None}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": 42}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": ["not-a-dict"]}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": None}]}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": 123}]}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": ["a", "b"]}]}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": {"nested": 1}}]}},
        {"requests": []},
        {"requests": "not-a-list"},
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: A | text: B"}]}},
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": 999}]}},
            ]
        },
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": None}},
            ]
        },
        # B04: omissão estrutural de `content`, `parts`, `parts` vazio ou `text` (individual ou parcial em lote).
        {"taskType": "RETRIEVAL_DOCUMENT"},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": []}},
        {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{}]}},
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: A | text: B"}]}},
                {"taskType": "RETRIEVAL_DOCUMENT"},
            ]
        },
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: A | text: B"}]}},
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {}},
            ]
        },
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: A | text: B"}]}},
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": []}},
            ]
        },
    ]
    for raw_payload in malformed_raw_payloads:
        extracted = extract_embedding_wire_observation(
            raw_payload,
            last_admitted_operation="gemini_embedding_document",
        )
        assert extracted["wire_payload_malformed"] is True, (
            f"Payload bruto malformado não foi marcado: {raw_payload!r}"
        )
        assert extracted["wire_effective_embedding_kind"] is None
        with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
            classify_effective_embedding_observations([extracted])

    # Payload bruto válido sem `taskType` (espelha produto atual) preserva literais sem síntese.
    no_tt_obs = extract_embedding_wire_observation(
        {"content": {"parts": [{"text": "title: Doc | text: Conteudo"}]}},
        last_admitted_operation="gemini_embedding_document",
    )
    assert no_tt_obs["wire_payload_malformed"] is False
    assert no_tt_obs["wire_task_type_present"] is False
    assert no_tt_obs["wire_task_type"] is None
    assert no_tt_obs["wire_effective_embedding_kind"] is None
    assert no_tt_obs["payload_text_kind_diagnostic"] == "document"
    with pytest.raises(AssertionError, match=r"Bloqueado \(A2"):
        classify_effective_embedding_observations([no_tt_obs])

    # Payload bruto válido com `taskType` literal conhecido é extraído e aceito.
    valid_raw_batch = extract_embedding_wire_observation(
        {
            "requests": [
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: A | text: B"}]}},
                {"taskType": "RETRIEVAL_DOCUMENT", "content": {"parts": [{"text": "title: C | text: D"}]}},
            ]
        },
        last_admitted_operation="gemini_embedding_document",
    )
    assert valid_raw_batch["wire_payload_malformed"] is False
    assert valid_raw_batch["wire_effective_embedding_kind"] == "document"
    b_docs, b_queries = classify_effective_embedding_observations([valid_raw_batch])
    assert len(b_docs) == 1 and len(b_queries) == 0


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
        scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY,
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
        scenario_requirements=_SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE,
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
            expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
            admin_container_id=private_postgres_admin.container_id,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        _assert_during_daemon_identity_verified(
            res, private_postgres_admin, context_label="CLI-06[envelope]"
        )
        assert res.network_violations == []
        assert res.wire_trace == [], "Nenhum envio Gemini ou DeepSeek pode sair com envelope insuficiente"
        assert res.returncode != 0
        assert res.stdout_json is not None
        assert res.stdout_json["status"] == "Bloqueado"
        assert res.stdout_json["reason_code"] == "budget_cap_exceeded"
        admitted = [e for e in _read_ledger_events(ws["history_root"]) if e.get("event") == "admitted"]
        assert admitted == []


_CLI06_OPERATION_LIMIT_STAGE_CONTRACT: dict[str, dict[str, Any]] = {
    "gemini_embedding_document": {
        "stage": "ingestion_first_chunk_embed",
        "expect_wire_before_block": False,
        "allowed_prefix_ops": frozenset(),
    },
    "gemini_ingestion_judge": {
        "stage": "ingestion_first_suspect_judge",
        "expect_wire_before_block": True,
        "allowed_prefix_ops": frozenset({"gemini_embedding_document"}),
    },
    "gemini_embedding_query": {
        "stage": "retrieval_first_query_embed",
        "expect_wire_before_block": True,
        "allowed_prefix_ops": frozenset({"gemini_embedding_document", "gemini_ingestion_judge"}),
    },
    "deepseek_ragas_judge": {
        "stage": "calibration_first_ragas_judge",
        "expect_wire_before_block": True,
        "allowed_prefix_ops": frozenset(
            {"gemini_embedding_document", "gemini_ingestion_judge", "gemini_embedding_query"}
        ),
    },
}


def _select_cli06_operation_limit_scenario_requirements(limited_op: str) -> dict[str, Any]:
    contract = _CLI06_OPERATION_LIMIT_STAGE_CONTRACT[limited_op]
    return (
        _SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE
        if contract["expect_wire_before_block"]
        else _SCENARIO_REQ_SANDBOX_REFUSAL_BEFORE_WIRE
    )


def _parse_cli06_decimal(
    raw: Any,
    *,
    field_name: str,
    limited_op: str,
    allow_zero: bool = True,
) -> Decimal:
    """Converte valor monetário para Decimal finito não-negativo (ou positivo), com diagnóstico fixo."""
    if raw is None or isinstance(raw, bool):
        raise AssertionError(f"CLI-06[{limited_op}]: decimal_invalido:{field_name}")
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise AssertionError(f"CLI-06[{limited_op}]: decimal_invalido:{field_name}") from exc
    if not value.is_finite():
        raise AssertionError(f"CLI-06[{limited_op}]: decimal_nao_finito:{field_name}")
    if allow_zero:
        if value < Decimal("0"):
            raise AssertionError(f"CLI-06[{limited_op}]: decimal_negativo:{field_name}")
    else:
        if value <= Decimal("0"):
            raise AssertionError(f"CLI-06[{limited_op}]: decimal_nao_positivo:{field_name}")
    return value


def _assert_cli06_operation_limit_stage_contract(
    *,
    limited_op: str,
    stdout_json: Mapping[str, Any],
    manifest: Mapping[str, Any],
    ledger_events: Sequence[Mapping[str, Any]],
    wire_trace: Sequence[Mapping[str, Any]],
    boundary_trace: Sequence[Mapping[str, Any]],
    configured_max_calls: Mapping[str, int],
    budget_cap_usd: Decimal = CAP_USD,
) -> None:
    """Valida o contrato causal, de cotas, reservas, liquidações, saldo acumulado e envios em CLI-06."""
    assert limited_op in _CLI06_OPERATION_LIMIT_STAGE_CONTRACT, "CLI-06: operacao_limitada_desconhecida"
    contract = _CLI06_OPERATION_LIMIT_STAGE_CONTRACT[limited_op]
    expect_wire: bool = bool(contract["expect_wire_before_block"])
    allowed_prefix_ops: frozenset[str] = contract["allowed_prefix_ops"]
    expected_reason = f"operation_call_limit_exceeded_{limited_op}"

    assert stdout_json.get("status") == "Bloqueado", f"CLI-06[{limited_op}]: stdout_status_divergente"
    assert stdout_json.get("reason_code") == expected_reason, (
        f"CLI-06[{limited_op}]: stdout_reason_code_divergente"
    )
    assert manifest.get("status") == "Bloqueado", f"CLI-06[{limited_op}]: manifest_status_divergente"
    assert manifest.get("reason_code") == expected_reason, (
        f"CLI-06[{limited_op}]: manifest_reason_code_divergente"
    )
    assert manifest.get("authorization_id") == AUTHORIZATION_ID, (
        f"CLI-06[{limited_op}]: manifest_authorization_id_divergente"
    )
    assert manifest.get("unit") == "USD", f"CLI-06[{limited_op}]: manifest_unit_divergente"

    cap_usd = _parse_cli06_decimal(
        budget_cap_usd,
        field_name="budget_cap_usd",
        limited_op=limited_op,
        allow_zero=False,
    )
    assert cap_usd <= CAP_USD, f"CLI-06[{limited_op}]: budget_cap_excede_cap5_fixture"
    manifest_cap_usd = _parse_cli06_decimal(
        manifest.get("budget_cap_usd"),
        field_name="manifest.budget_cap_usd",
        limited_op=limited_op,
        allow_zero=False,
    )
    assert manifest_cap_usd == cap_usd, f"CLI-06[{limited_op}]: manifest_budget_cap_divergente"

    # Prova causal de chegada ao estágio exato: sandbox migrado + classificação da operação limitada.
    assert any(
        ev.get("stage") == "sandbox.migrate" and ev.get("outcome") == "ok"
        for ev in boundary_trace
    ), f"CLI-06[{limited_op}]: boundary_trace_sem_sandbox_migrate_ok"
    assert any(
        ev.get("stage") == "guard.classify_external_request"
        and ev.get("operation") == limited_op
        and ev.get("outcome") == "ok"
        for ev in boundary_trace
    ), f"CLI-06[{limited_op}]: boundary_trace_sem_classificacao_operacao_limitada"

    # Conciliação sequencial do ledger: abertura inicial, reservas duráveis, liquidações 1:1 e teto <= cap5.
    assert len(ledger_events) >= 1, f"CLI-06[{limited_op}]: ledger_vazio"
    opening = ledger_events[0]
    assert isinstance(opening, Mapping) and opening.get("event") == "opening", (
        f"CLI-06[{limited_op}]: ledger_sem_opening_inicial"
    )
    assert opening.get("authorization_id") == AUTHORIZATION_ID, (
        f"CLI-06[{limited_op}]: opening_authorization_id_divergente"
    )
    opening_actual = _parse_cli06_decimal(
        opening.get("cumulative_actual_usd"),
        field_name="opening.cumulative_actual_usd",
        limited_op=limited_op,
    )
    opening_retained = _parse_cli06_decimal(
        opening.get("cumulative_retained_usd"),
        field_name="opening.cumulative_retained_usd",
        limited_op=limited_op,
    )
    opening_charged = _parse_cli06_decimal(
        opening.get("cumulative_charged_usd"),
        field_name="opening.cumulative_charged_usd",
        limited_op=limited_op,
    )
    if "prior_charged_usd" in opening:
        prior_charged = _parse_cli06_decimal(
            opening.get("prior_charged_usd"),
            field_name="opening.prior_charged_usd",
            limited_op=limited_op,
        )
        assert opening_charged == prior_charged, (
            f"CLI-06[{limited_op}]: opening_prior_charged_divergente"
        )
    assert opening_charged == opening_actual + opening_retained, (
        f"CLI-06[{limited_op}]: opening_saldo_inconsistente"
    )
    assert opening_charged <= cap_usd, f"CLI-06[{limited_op}]: opening_saldo_excede_cap"

    running_actual = opening_actual
    running_retained = opening_retained
    running_charged = opening_charged
    open_reservations: dict[str, Decimal] = {}
    admitted_by_id: dict[str, Mapping[str, Any]] = {}
    admitted_reserved: dict[str, Decimal] = {}
    admitted_order: list[str] = []
    settled_by_id: dict[str, Mapping[str, Any]] = {}
    settled_actual: dict[str, Decimal] = {}
    settled_released: dict[str, Decimal] = {}
    settled_order: list[str] = []

    for ev in ledger_events[1:]:
        assert isinstance(ev, Mapping), f"CLI-06[{limited_op}]: evento_ledger_invalido"
        assert ev.get("authorization_id") == AUTHORIZATION_ID, (
            f"CLI-06[{limited_op}]: evento_ledger_authorization_id_divergente"
        )
        ev_type = ev.get("event")
        if ev_type == "opening":
            raise AssertionError(f"CLI-06[{limited_op}]: opening_duplicado_ou_fora_de_ordem")
        if ev_type in {"retained", "discrepancy", "pricing_discrepancy", "over_reservation"}:
            raise AssertionError(f"CLI-06[{limited_op}]: retencao_ou_discrepancia_inesperada_no_prefixo")
        if ev_type == "admitted":
            call_id = ev.get("call_id")
            assert isinstance(call_id, str) and call_id.strip(), (
                f"CLI-06[{limited_op}]: admitted_sem_call_id"
            )
            assert call_id not in admitted_by_id, (
                f"CLI-06[{limited_op}]: admitted_call_id_duplicado"
            )
            op = ev.get("operation")
            assert isinstance(op, str) and op.strip(), (
                f"CLI-06[{limited_op}]: admitted_sem_operation"
            )
            assert op != limited_op, f"CLI-06[{limited_op}]: operacao_limitada_admitida_no_ledger"
            assert op in allowed_prefix_ops, f"CLI-06[{limited_op}]: operacao_fora_do_prefixo_permitido"
            assert ev.get("unit") == "USD", f"CLI-06[{limited_op}]: admitted_unit_divergente"

            reserved_usd = _parse_cli06_decimal(
                ev.get("reserved_usd"),
                field_name="admitted.reserved_usd",
                limited_op=limited_op,
                allow_zero=False,
            )
            pre_send_charged = running_actual + running_retained + reserved_usd
            assert pre_send_charged <= cap_usd, (
                f"CLI-06[{limited_op}]: saldo_acumulado_antes_envio_excede_cap"
            )

            running_retained += reserved_usd
            running_charged = running_actual + running_retained
            assert running_charged == pre_send_charged, (
                f"CLI-06[{limited_op}]: saldo_admitted_inconsistente"
            )
            assert running_charged <= cap_usd, (
                f"CLI-06[{limited_op}]: saldo_acumulado_antes_envio_excede_cap"
            )

            rec_charged = _parse_cli06_decimal(
                ev.get("cumulative_charged_usd"),
                field_name="admitted.cumulative_charged_usd",
                limited_op=limited_op,
            )
            rec_actual = _parse_cli06_decimal(
                ev.get("cumulative_actual_usd"),
                field_name="admitted.cumulative_actual_usd",
                limited_op=limited_op,
            )
            rec_retained = _parse_cli06_decimal(
                ev.get("cumulative_retained_usd"),
                field_name="admitted.cumulative_retained_usd",
                limited_op=limited_op,
            )
            assert rec_charged == running_charged, (
                f"CLI-06[{limited_op}]: admitted_cumulative_charged_divergente"
            )
            assert rec_actual == running_actual, (
                f"CLI-06[{limited_op}]: admitted_cumulative_actual_divergente"
            )
            assert rec_retained == running_retained, (
                f"CLI-06[{limited_op}]: admitted_cumulative_retained_divergente"
            )

            open_reservations[call_id] = reserved_usd
            admitted_by_id[call_id] = ev
            admitted_reserved[call_id] = reserved_usd
            admitted_order.append(call_id)
        elif ev_type == "settled":
            call_id = ev.get("call_id")
            assert isinstance(call_id, str) and call_id.strip(), (
                f"CLI-06[{limited_op}]: settled_sem_call_id"
            )
            assert call_id in admitted_by_id, (
                f"CLI-06[{limited_op}]: settled_sem_admitted_anterior"
            )
            assert call_id not in settled_by_id, (
                f"CLI-06[{limited_op}]: settled_call_id_duplicado"
            )
            assert call_id in open_reservations, (
                f"CLI-06[{limited_op}]: settled_sem_reserva_aberta"
            )
            assert ev.get("operation") == admitted_by_id[call_id].get("operation"), (
                f"CLI-06[{limited_op}]: settled_operation_divergente"
            )
            assert ev.get("unit") == "USD", f"CLI-06[{limited_op}]: settled_unit_divergente"

            actual_usd = _parse_cli06_decimal(
                ev.get("actual_usd"),
                field_name="settled.actual_usd",
                limited_op=limited_op,
                allow_zero=True,
            )
            released_usd = _parse_cli06_decimal(
                ev.get("released_usd"),
                field_name="settled.released_usd",
                limited_op=limited_op,
                allow_zero=True,
            )
            reserved_usd = open_reservations.pop(call_id)
            assert actual_usd <= reserved_usd, (
                f"CLI-06[{limited_op}]: settled_actual_excede_reserva"
            )
            assert actual_usd + released_usd == reserved_usd, (
                f"CLI-06[{limited_op}]: settled_equacao_reserva_divergente"
            )

            running_actual += actual_usd
            running_retained -= reserved_usd
            running_charged = running_actual + running_retained
            assert running_retained >= Decimal("0"), (
                f"CLI-06[{limited_op}]: running_retained_negativo"
            )
            assert running_charged <= cap_usd, (
                f"CLI-06[{limited_op}]: saldo_apos_liquidacao_excede_cap"
            )

            rec_charged = _parse_cli06_decimal(
                ev.get("cumulative_charged_usd"),
                field_name="settled.cumulative_charged_usd",
                limited_op=limited_op,
            )
            rec_actual = _parse_cli06_decimal(
                ev.get("cumulative_actual_usd"),
                field_name="settled.cumulative_actual_usd",
                limited_op=limited_op,
            )
            rec_retained = _parse_cli06_decimal(
                ev.get("cumulative_retained_usd"),
                field_name="settled.cumulative_retained_usd",
                limited_op=limited_op,
            )
            assert rec_charged == running_charged, (
                f"CLI-06[{limited_op}]: settled_cumulative_charged_divergente"
            )
            assert rec_actual == running_actual, (
                f"CLI-06[{limited_op}]: settled_cumulative_actual_divergente"
            )
            assert rec_retained == running_retained, (
                f"CLI-06[{limited_op}]: settled_cumulative_retained_divergente"
            )

            settled_by_id[call_id] = ev
            settled_actual[call_id] = actual_usd
            settled_released[call_id] = released_usd
            settled_order.append(call_id)
        else:
            raise AssertionError(f"CLI-06[{limited_op}]: evento_ledger_desconhecido")

    assert open_reservations == {}, f"CLI-06[{limited_op}]: reservas_abertas_remanescentes_no_prefixo"
    assert admitted_order == settled_order, (
        f"CLI-06[{limited_op}]: ordem_ou_ids_admitted_settled_divergente"
    )
    assert len(admitted_order) == len(wire_trace), (
        f"CLI-06[{limited_op}]: divergencia_contagem_ledger_wire"
    )

    counts_by_op: dict[str, int] = {}
    for wire_pos, (call_id, wire) in enumerate(zip(admitted_order, wire_trace, strict=True), start=1):
        adm = admitted_by_id[call_id]
        op = str(adm["operation"])
        assert wire.get("last_admitted_operation") == op, (
            f"CLI-06[{limited_op}]: wire_operation_divergente"
        )
        assert wire.get("last_admitted_call_id") == call_id, (
            f"CLI-06[{limited_op}]: wire_call_id_divergente"
        )
        assert wire.get("admitted_count_before_response") == wire_pos, (
            f"CLI-06[{limited_op}]: reserva_duravel_nao_anterior_ao_wire"
        )
        wire_auths = wire.get("admitted_authorization_ids")
        assert (
            isinstance(wire_auths, Sequence)
            and not isinstance(wire_auths, str)
            and set(wire_auths) == {AUTHORIZATION_ID}
        ), f"CLI-06[{limited_op}]: wire_authorization_ids_divergente"
        counts_by_op[op] = counts_by_op.get(op, 0) + 1

    for op, count in counts_by_op.items():
        op_limit = configured_max_calls[op]
        assert 1 <= count <= op_limit, f"CLI-06[{limited_op}]: cota_prefixo_excedida"

    manifest_calls = manifest.get("calls_by_operation")
    assert isinstance(manifest_calls, Mapping), f"CLI-06[{limited_op}]: manifest_calls_by_operation_ausente"
    assert limited_op not in manifest_calls, f"CLI-06[{limited_op}]: operacao_limitada_em_manifest_calls"
    assert dict(manifest_calls) == counts_by_op, (
        f"CLI-06[{limited_op}]: manifest_calls_by_operation_divergente"
    )

    sum_reserved = sum(admitted_reserved.values(), Decimal("0"))
    sum_actual = sum(settled_actual.values(), Decimal("0"))
    sum_released = sum(settled_released.values(), Decimal("0"))
    assert sum_actual + sum_released == sum_reserved, (
        f"CLI-06[{limited_op}]: soma_prefixo_actual_plus_released_divergente"
    )

    expected_total_actual = opening_actual + sum_actual
    expected_total_retained = opening_retained
    expected_total_charged = expected_total_actual + expected_total_retained
    assert running_actual == expected_total_actual, (
        f"CLI-06[{limited_op}]: running_actual_divergente_das_somas"
    )
    assert running_retained == expected_total_retained == Decimal("0"), (
        f"CLI-06[{limited_op}]: retencao_nao_zero_no_prefixo"
    )
    assert running_charged == expected_total_charged <= cap_usd, (
        f"CLI-06[{limited_op}]: running_charged_divergente_ou_acima_cap"
    )

    manifest_actual = _parse_cli06_decimal(
        manifest.get("actual_usd"),
        field_name="manifest.actual_usd",
        limited_op=limited_op,
    )
    manifest_charged = _parse_cli06_decimal(
        manifest.get("charged_usd"),
        field_name="manifest.charged_usd",
        limited_op=limited_op,
    )
    manifest_retained = _parse_cli06_decimal(
        manifest.get("retained_usd"),
        field_name="manifest.retained_usd",
        limited_op=limited_op,
    )
    assert manifest_retained == Decimal("0") and manifest_retained == expected_total_retained, (
        f"CLI-06[{limited_op}]: manifest_retained_nao_zero"
    )
    assert manifest_actual == expected_total_actual, (
        f"CLI-06[{limited_op}]: manifest_actual_divergente_das_liquidacoes"
    )
    assert manifest_charged == expected_total_charged, (
        f"CLI-06[{limited_op}]: manifest_charged_divergente_das_liquidacoes"
    )
    assert manifest_charged == manifest_actual + manifest_retained, (
        f"CLI-06[{limited_op}]: manifest_charged_inconsistente"
    )
    assert manifest_charged <= cap_usd, f"CLI-06[{limited_op}]: manifest_charged_excede_cap"

    if not expect_wire:
        assert admitted_order == [], f"CLI-06[{limited_op}]: envios_inesperados_antes_bloqueio"
        assert wire_trace == [], f"CLI-06[{limited_op}]: wire_trace_inesperado_antes_bloqueio"
        assert sum_reserved == Decimal("0"), f"CLI-06[{limited_op}]: soma_reservas_nao_zero_antes_bloqueio"
        assert sum_actual == Decimal("0"), f"CLI-06[{limited_op}]: soma_actual_nao_zero_antes_bloqueio"
        assert manifest_actual == Decimal("0"), f"CLI-06[{limited_op}]: manifest_actual_nao_zero_antes_bloqueio"
        assert manifest_charged == Decimal("0"), f"CLI-06[{limited_op}]: manifest_charged_nao_zero_antes_bloqueio"
    else:
        assert len(admitted_order) > 0, f"CLI-06[{limited_op}]: prefixo_real_vazio_inesperado"
        assert sum_reserved > Decimal("0"), f"CLI-06[{limited_op}]: soma_reservas_nao_positiva"
        assert sum_actual > Decimal("0"), f"CLI-06[{limited_op}]: soma_actual_nao_positiva"
        assert manifest_actual > Decimal("0"), f"CLI-06[{limited_op}]: manifest_actual_nao_positiva"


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
        scenario_requirements=_select_cli06_operation_limit_scenario_requirements(limited_op),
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
            expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
            admin_container_id=private_postgres_admin.container_id,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        _assert_during_daemon_identity_verified(
            res, private_postgres_admin, context_label=f"CLI-06[limit:{limited_op}]"
        )
        assert res.network_violations == []
        assert res.returncode != 0
        assert res.stdout_json is not None
        manifest_path = ws["output_dir"] / "t053-manifest.json"
        assert manifest_path.is_file(), f"Manifesto ausente em {manifest_path}"
        manifest_payload = json.loads(manifest_path.read_text(encoding="utf-8"))
        configured_max_calls = {
            "deepseek_ragas_judge": int(base_sections["deepseek"]["max_calls"]),
            "gemini_ingestion_judge": int(base_sections["gemini_ingestion_judge"]["max_calls"]),
            "gemini_embedding_document": int(base_sections["gemini_embedding_document"]["max_calls"]),
            "gemini_embedding_query": int(base_sections["gemini_embedding_query"]["max_calls"]),
        }
        _assert_cli06_operation_limit_stage_contract(
            limited_op=limited_op,
            stdout_json=res.stdout_json,
            manifest=manifest_payload,
            ledger_events=_read_ledger_events(ws["history_root"]),
            wire_trace=res.wire_trace,
            boundary_trace=res.boundary_trace,
            configured_max_calls=configured_max_calls,
            budget_cap_usd=CAP_USD,
        )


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
        scenario_requirements=_SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE,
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
            expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
            admin_container_id=private_postgres_admin.container_id,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res)
        _assert_during_daemon_identity_verified(
            res, private_postgres_admin, context_label=f"CLI-06[retention:{failure_mode}]"
        )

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
        scenario_requirements=_SCENARIO_REQ_RECONCILE_WITH_LEDGER,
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
        scenario_requirements=_SCENARIO_REQ_RECONCILE_WITH_LEDGER,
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
    history_tree_before_second = _snapshot_history_tree(ws["history_root"])
    with evidence_export_scope(
        case_name="cli07_second_run",
        history_root=ws["history_root"],
        output_dir=second_out,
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
        _assert_boundary_trace_allowlist(second.boundary_trace)
        assert second.network_violations == []
        assert second.wire_trace == []
        assert second.returncode != 0
        combined = f"{second.stdout}\n{second.stderr}"
        if second.stdout_json is not None:
            assert second.stdout_json["status"] == "Bloqueado"
            assert second.stdout_json["reason_code"] == "second_run_forbidden_for_authorization"
        else:
            assert "second_run_forbidden_for_authorization" in combined
        assert any(
            ev.get("stage") == "launcher.uncaught_exception"
            and ev.get("exception_class") == "FinancialGuardBlockedError"
            and ev.get("sanitized_code") == "second_run_forbidden_for_authorization"
            for ev in second.boundary_trace
        ), "Fronteira causal da segunda corrida não registrada em boundary_trace (B08 r8)"
        assert list(second_out.glob("*manifest*.json")) == [], (
            "Segunda corrida bloqueada não pode gravar manifesto novo (B08 r8)"
        )
        assert _snapshot_history_tree(ws["history_root"]) == history_tree_before_second, (
            "Árvore histórica sob history_root foi alterada pela segunda corrida bloqueada (B08 r8)"
        )
        assert sha256(prior_ledger.read_bytes()).hexdigest() == ledger_hash_before

    rec2_out = ws["root"] / "rec_2"
    with evidence_export_scope(
        case_name="cli07_rec2",
        history_root=ws["history_root"],
        output_dir=rec2_out,
        scenario_requirements=_SCENARIO_REQ_RECONCILE_WITH_LEDGER,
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
                scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_UNCAUGHT_CHILD,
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
        scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_NO_MANIFEST_PARENT_ONLY,
    ) as scope:
        res = run_public_cli(
            tmp_path,
            build_cli_args(ws, mode=forbidden_mode, reconcile_only=False),
            history_root=ws["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
        )
        scope.set_run_result(res)
        _assert_process_isolation_invariants(res, expect_isolated_child=False)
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
        scenario_requirements=(
            _SCENARIO_REQ_SANDBOX_REFUSAL_WITH_WIRE
            if needs_sandbox
            else _SCENARIO_REQ_SESSION_OPEN_BOUNDARY_NO_ADMISSION
        ),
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
            expected_daemon_id=pg_admin.daemon_metadata.get("daemon_id") if pg_admin is not None else None,
            expected_daemon_version=pg_admin.daemon_metadata.get("server_version") if pg_admin is not None else None,
            admin_container_id=pg_admin.container_id if pg_admin is not None else None,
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
            # B05: exige também o motivo CLI real complementar além da fronteira EvalConfigError.
            assert res.stdout_json["reason_code"] == "calibration_execution_blocked", (
                f"Motivo CLI inesperado em divergent_endpoint_slug: {res.stdout_json.get('reason_code')!r}"
            )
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
            assert pg_admin is not None
            _assert_during_daemon_identity_verified(
                res, pg_admin, context_label="CLI-08[divergent_pricing_route]"
            )
            _assert_boundary_trace_allowlist(res.boundary_trace)
            assert res.stdout_json["reason_code"] == "divergent_route_deepseek_ragas_judge", (
                f"CLI-08[divergent_pricing_route] bloqueou por motivo alheio: "
                f"{res.stdout_json.get('reason_code')!r}"
            )
            _assert_gemini_prefix_exclusivity(
                res.wire_trace,
                admitted,
                forbidden_hosts=("openrouter.ai", rogue_host),
                context_label="CLI-08[divergent_pricing_route]",
            )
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
        scenario_requirements=_SCENARIO_REQ_OUTPUT_DIR_COLLISION_SEEDED_HISTORY,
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
            # B05: prova causal estruturada da fronteira pré-try via boundary_trace (não apenas substring).
            _assert_boundary_trace_allowlist(res.boundary_trace)
            uncaught_existing = [
                ev
                for ev in res.boundary_trace
                if ev.get("stage") == "launcher.uncaught_exception"
                and ev.get("outcome") == "exception"
                and ev.get("exception_class") == "FinancialGuardBlockedError"
                and ev.get("sanitized_code") == "output_dir_already_exists"
            ]
            assert uncaught_existing, (
                "Recusa pré-try de diretório existente não observada em `boundary_trace` "
                "com `FinancialGuardBlockedError` / `output_dir_already_exists` (B05)"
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
        scenario_requirements=_SCENARIO_REQ_FOCAL_DOUBLES,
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
        scenario_requirements=_SCENARIO_REQ_REAL_FAILURE_CLEANUP,
    ) as scope:
        scope.add_extra_secret(private_postgres_admin.password)
        scope.update_resource_inventory(
            private_postgres_admin=private_postgres_admin.sanitized_metadata()
        )
        fixture_cleanup: dict[str, Any] = {}
        try:
            with sentinel_resources_context(
                private_postgres_admin,
                cleanup_report_out=fixture_cleanup,
            ) as sentinels:
                scope.update_resource_inventory(sentinels=sentinels.sanitized_metadata())
                docker_before = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_before=docker_before)
                pg_dbs_before = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_before=pg_dbs_before)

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
                    expected_daemon_id=private_postgres_admin.daemon_metadata.get("daemon_id"),
            expected_daemon_version=private_postgres_admin.daemon_metadata.get("server_version"),
                    admin_container_id=private_postgres_admin.container_id,
                )
                scope.set_run_result(res)

                docker_after = capture_docker_container_inventory(
                    docker_env=private_postgres_admin.docker_env
                )
                scope.update_resource_inventory(docker_after=docker_after)
                pg_dbs_after = capture_postgres_database_inventory(private_postgres_admin)
                scope.update_resource_inventory(pg_dbs_after=pg_dbs_after)
        finally:
            if fixture_cleanup:
                scope.update_resource_inventory(
                    fixture_cleanup=fixture_cleanup,
                    docker_after_fixture=fixture_cleanup.get("docker_after_fixture", []),
                    pg_dbs_after_fixture=fixture_cleanup.get("pg_dbs_after_fixture", []),
                )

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
        assert injected_events[0].get("call_id") == admitted[0]["call_id"]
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
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Complemento A5 (B08/B09/B10): prova de ponta a ponta (unitária + caminho real da CLI) que:
    1. B09: enums/schemas estritos bloqueiam valores desconhecidos em formato de token em campos
       permitidos, caminhos livres de URL, nomes de manifestos e exceções Docker sem chain `argv`.
    2. B08: diretórios exclusivos por tentativa (`__<attempt_id>`), `Decimal` finito com expoente
       (`0E-7`) preservado, linhas inválidas do ledger e falha de cleanup sinalizadas fail-closed,
       e `evidence_export_scope` nunca mascara exceção original ativa no `finally`.
    3. B10: falha de preparação, escrita ou canal de erro no observador não altera `returncode`/
       `stdout_json` em caminhos de sucesso e recusa, é capturada inclusive via fallback `stderr`
       e faz `_assert_process_isolation_invariants` falhar (fail-closed).
    4. `_assert_no_secret_leakage` nunca ecoa o segredo na mensagem da `AssertionError`.
    """
    pg_secret = "T054-R10-UNIT-PG-SECRET-VALUE"
    unknown_token = "sk-or-v1-unknown-token-9876543210abcdef"
    unknown_google_token = "AIzaSyUnknownSecretToken1234567890"

    # 1) B09: campos fora da allowlist + segredos conhecidos + tokens DESCONHECIDOS (sem extra_secrets).
    dirty_event = {
        "stage": "sandbox.create_lineage_engine",
        "outcome": "exception",
        "exception_class": "ValueError",
        "sanitized_code": unknown_token,
        "operation": unknown_google_token,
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
    assert clean["sanitized_code"] in {"[REDACTED_SENSITIVE]", "[REDACTED_UNKNOWN_CODE]"}
    assert clean["operation"] in {"[REDACTED_SENSITIVE]", "[REDACTED_INVALID_ENUM]"}
    assert clean["container_name"] == "[REDACTED_SENSITIVE]"
    assert unknown_token not in json.dumps(clean)
    assert unknown_google_token not in json.dumps(clean)
    _assert_no_secret_leakage(json.dumps(clean), extra_secrets=(pg_secret,))

    # B09: enums em manifesto e ledger rejeitam valores livres desconhecidos.
    dirty_manifest = sanitize_manifest_payload(
        {
            "schema": "t053-sanitized-manifest-v1",
            "status": "Bloqueado",
            "reason_code": "arbitrary_unknown_secret_code",
            "pricing_table": {"source": "custom_unlisted_source_token", "currency": "USD"},
            "budget_cap_usd": "5.00",
            "retained_usd": "0E-7",
        }
    )
    assert dirty_manifest["reason_code"] == "[REDACTED_UNKNOWN_CODE]"
    assert dirty_manifest["pricing_table"]["source"] == "[REDACTED_UNKNOWN_SOURCE]"
    assert dirty_manifest["retained_usd"] == "0E-7"

    # B08/B09: Decimal finito com expoente `0E-7` e enums reais `discrepancy`/`actual_cost_exceeds_reservation` preservados.
    clean_ledger_exp = sanitize_ledger_event(
        {
            "event": "settled",
            "authorization_id": AUTHORIZATION_ID,
            "operation": "deepseek_ragas_judge",
            "provider": "openrouter",
            "released_usd": "0E-7",
            "actual_usd": "0.0001000",
        }
    )
    assert clean_ledger_exp["released_usd"] == "0E-7"
    assert clean_ledger_exp["actual_usd"] == "0.0001000"
    clean_ledger_disc = sanitize_ledger_event(
        {
            "event": "discrepancy",
            "authorization_id": AUTHORIZATION_ID,
            "operation": "deepseek_ragas_judge",
            "provider": "openrouter",
            "reason_code": "actual_cost_exceeds_reservation",
            "actual_usd": "0.0020",
        }
    )
    assert clean_ledger_disc["event"] == "discrepancy"
    assert clean_ledger_disc["reason_code"] == "actual_cost_exceeds_reservation"

    # 2) B09: URL sem userinfo/query/segredos, caminhos literais Gemini da fixture e coleção com ID fixo.
    dirty_url = f"https://admin:{pg_secret}@openrouter.ai/api/v1/chat/completions?key={SECRET_SENTINEL_OPENROUTER}#frag"
    clean_url = sanitize_url_no_secrets(dirty_url, extra_secrets=(pg_secret,))
    assert clean_url == "https://openrouter.ai/api/v1/chat/completions"
    _assert_no_secret_leakage(clean_url, extra_secrets=(pg_secret,))

    free_path_url = "https://openrouter.ai/v1/secret-segment-not-allowlisted/token123"
    assert sanitize_url_no_secrets(free_path_url) == "https://openrouter.ai/[REDACTED_UNRECOGNIZED_PATH]"
    assert (
        sanitize_url_no_secrets("https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent")
        == "https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent"
    )
    assert (
        sanitize_url_no_secrets("https://generativelanguage.googleapis.com/v1beta/models/arbitrary-secret-model:embedContent")
        == "https://generativelanguage.googleapis.com/[REDACTED_UNRECOGNIZED_PATH]"
    )
    assert (
        sanitize_url_no_secrets("http://127.0.0.1:6333/collections/arbitrary-secret-coll/points/search")
        == "http://127.0.0.1:6333/collections/[COLLECTION_ID]/points/search"
    )

    # B09: `_run_docker` TimeoutExpired não encadeia `argv` contendo senha sintética.
    from evals.tests import t054_postgres_support_r12 as pg_mod

    with monkeypatch.context() as mp_to:
        def _raise_timeout(*args: Any, **kwargs: Any) -> Any:
            raise subprocess.TimeoutExpired(
                cmd=["docker", "run", "-e", f"POSTGRES_PASSWORD={pg_secret}", "postgres:17.11-alpine"],
                timeout=5.0,
            )

        mp_to.setattr(pg_mod.subprocess, "run", _raise_timeout)
        with pytest.raises(BlockedInfrastructureError) as docker_to_exc:
            pg_mod._run_docker(["run", "-e", f"POSTGRES_PASSWORD={pg_secret}"], timeout=5.0)
        assert docker_to_exc.value.__cause__ is None
        assert docker_to_exc.value.__context__ is None
        assert pg_secret not in str(docker_to_exc.value)

    # 3) B08/B09: exportação por schema com nomes fixos de manifesto, diretório exclusivo por
    #    tentativa, `0E-7`, linha inválida no ledger e falha de cleanup sinalizada fail-closed.
    out_dir = tmp_path / "run_out"
    out_dir.mkdir(parents=True, exist_ok=True)
    # Nome de manifesto contendo texto livre é substituído por nome fixo `manifest_01_sanitized.json`.
    (out_dir / f"t053-manifest-{unknown_token}.json").write_text(
        json.dumps(
            {
                "schema": "t053-sanitized-manifest-v1",
                "status": "Bloqueado",
                "reason_code": "missing_pricing_table",
                "retained_usd": "0E-7",
                "pricing_table": {"source": "fixture://t053-offline-synthetic-pricing", "currency": "USD"},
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
                "event": "settled",
                "authorization_id": AUTHORIZATION_ID,
                "released_usd": "0E-7",
                "reason_code": f"bad_{SECRET_SENTINEL_OPENROUTER}",
                "raw_payload": PROMPT_SENTINEL,
            }
        )
        + "\n{}\n{corrupted-ledger-line\n",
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
                "path": f"/api/v1/chat/completions?key={SECRET_SENTINEL_OPENROUTER}",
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
                "present_libpq_env_keys": [],
                "present_docker_env_keys": [],
                "admin_postgres_env_presence": {k: False for k in ADMIN_POSTGRES_ENV_KEYS},
                "litellm_local_model_cost_map": "True",
                "litellm_mode": "PRODUCTION",
                "litellm_dev_env_hot_reload_present": False,
                "runner_imported": False,
                "cwd_has_dotenv": False,
            }
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[dirty_event],
    )
    durable_root = tmp_path / "durable_evidence"
    exported_dir_1 = export_sanitized_evidence_bundle(
        durable_root,
        case_name="a5_allowlist_self_check",
        run_result=synthetic_result,
        history_root=hist_dir,
        output_dir=out_dir,
        resource_inventory={
            "pg_dbs_before": ["postgres"],
            "pg_dbs_after": ["postgres"],
            "fixture_cleanup": {
                "sentinel_qdrant_container": "t054-r12-sentinel-qdrant-1",
                "sentinel_qdrant_absent_after_fixture": False,
                "sentinel_db": "t054_r12_sentinel_db_1",
                "sentinel_db_absent_after_fixture": True,
                "post_inventory_complete": True,
                "conclusive": False,
                "cleanup_errors": ["sentinel_qdrant:still_present_after_fixture"],
            },
            "leaked_field": pg_secret,
        },
        oracle_outcome="Passou",
        extra_secrets=(pg_secret,),
    )
    exported_dir_2 = export_sanitized_evidence_bundle(
        durable_root,
        case_name="a5_allowlist_self_check",
        run_result=synthetic_result,
        history_root=hist_dir,
        output_dir=out_dir,
        oracle_outcome="Bloqueado",
        extra_secrets=(pg_secret,),
    )
    assert exported_dir_1 != exported_dir_2, "Tentativas distintas devem usar diretórios exclusivos (B08)"
    for expected_file in (
        "process_trace.jsonl",
        "wire_trace.jsonl",
        "boundary_trace.jsonl",
        "network_violations.jsonl",
        "observer_errors.jsonl",
        "summary.json",
        "resource_inventory.json",
        "manifest_01_sanitized.json",
        "calibration_report_sanitized.json",
        "ledger.jsonl",
    ):
        assert (exported_dir_1 / expected_file).is_file(), f"Artefato ausente no bundle: {expected_file}"
    assert unknown_token not in " ".join(p.name for p in exported_dir_1.iterdir())

    exported_text = read_all_artifacts_text(exported_dir_1)
    assert unknown_token not in exported_text
    assert unknown_google_token not in exported_text
    _assert_no_secret_leakage(exported_text, extra_secrets=(pg_secret,))
    exported_summary = json.loads((exported_dir_1 / "summary.json").read_text(encoding="utf-8"))
    assert exported_summary["bundle_complete"] is False
    assert "invalid_ledger_lines" in exported_summary["incomplete_reasons"]
    assert "fixture_cleanup_incomplete" in exported_summary["incomplete_reasons"]
    assert exported_summary["effective_evidence_status"] == "Bloqueado"
    assert exported_summary["invalid_ledger_lines_count"] == 2  # B08: `{}` + `{corrupted-ledger-line`
    assert exported_summary["manifest_count"] == 1
    assert exported_summary["has_calibration_report"] is True
    assert exported_summary["has_resource_inventory"] is True

    # B09: nome do diretório de bundle usa nomes canônicos (nunca vaza texto livre nem token).
    secret_case_dir = export_sanitized_evidence_bundle(
        durable_root,
        case_name=f"case_{unknown_token}",
        run_result=synthetic_result,
        history_root=hist_dir,
        output_dir=out_dir,
        oracle_outcome="Bloqueado",
    )
    assert unknown_token not in secret_case_dir.name
    assert secret_case_dir.name.startswith("sanitized_case__")
    free_label_dir = export_sanitized_evidence_bundle(
        durable_root,
        case_name="private-label-12345",
        run_result=synthetic_result,
        history_root=hist_dir,
        output_dir=out_dir,
        oracle_outcome="Bloqueado",
    )
    assert "private-label-12345" not in free_label_dir.name
    assert free_label_dir.name.startswith("sanitized_case__")

    # B08: requisitos por cenário marcam artefato obrigatório ausente como incompleto e explicitam ausências pré-bootstrap.
    empty_out = tmp_path / "empty_out_req"
    empty_out.mkdir()
    empty_hist = tmp_path / "empty_hist_req"
    empty_hist.mkdir()
    req_dir = export_sanitized_evidence_bundle(
        durable_root,
        case_name="b08_scenario_reqs",
        run_result=synthetic_result,
        history_root=empty_hist,
        output_dir=empty_out,
        oracle_outcome="Passou",
        scenario_requirements={
            "require_manifest": True,
            "require_ledger": True,
            "expected_absent_artifacts": ["calibration_report"],
        },
    )
    req_summary = json.loads((req_dir / "summary.json").read_text(encoding="utf-8"))
    assert req_summary["bundle_complete"] is False
    assert "missing_required_manifest" in req_summary["incomplete_reasons"]
    assert "missing_required_ledger" in req_summary["incomplete_reasons"]
    assert req_summary["expected_absent_artifacts"] == ["calibration_report"]

    # 4) B08: `evidence_export_scope` falha fail-closed sem destino quando sem exceção ativa,
    #    protege `str(exc)` com erro, e preserva a exceção original POR IDENTIDADE.
    ws_real = setup_cli_workspace(tmp_path / "a5_real_cli")
    real_export_root = tmp_path / "durable_real_cli"
    with monkeypatch.context() as mp_nodest:
        mp_nodest.delenv("T054_R12_EVIDENCE_DIR", raising=False)
        with pytest.raises(AssertionError, match="destino durável obrigatório ausente"):
            with evidence_export_scope(
                case_name="b08_missing_dest_fail_closed",
                history_root=ws_real["history_root"],
                output_dir=ws_real["output_dir"],
                durable_evidence_dir=None,
                scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY,
            ):
                pass

    class _ExplodingStrError(RuntimeError):
        def __str__(self) -> str:
            raise RuntimeError("boom_in_str")

    exploding_exc = _ExplodingStrError("original")
    with pytest.raises(_ExplodingStrError) as caught_exploding:
        with evidence_export_scope(
            case_name="b08_exploding_str_exc",
            history_root=ws_real["history_root"],
            output_dir=ws_real["output_dir"],
            durable_evidence_dir=real_export_root,
            scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY,
        ):
            raise exploding_exc
    assert caught_exploding.value is exploding_exc, (
        "Exceção ativa cujo `__str__` falha deve ser preservada por identidade (B08)"
    )

    with pytest.raises(AssertionError, match="Bloqueado: falha simulada do oráculo"):
        with evidence_export_scope(
            case_name="a5_real_cli_fail_oracle",
            history_root=ws_real["history_root"],
            output_dir=ws_real["output_dir"],
            durable_evidence_dir=real_export_root,
            scenario_requirements={
                "require_parent_exit": True,
                "require_child_exit": True,
                "require_manifest": True,
                "require_resource_inventory": True,
                "required_inventory_phases": ["pg_dbs_before", "pg_dbs_after"],
                "expected_absent_artifacts": ["ledger", "calibration_report", "wire_trace", "boundary_trace"],
            },
        ) as scope:
            real_res = run_public_cli(
                tmp_path,
                build_cli_args(ws_real, reconcile_only=True),
                history_root=ws_real["history_root"],
                allow_loopback=False,
                install_synthetic_wire=False,
            )
            scope.set_run_result(real_res)
            scope.update_resource_inventory(pg_dbs_before=["postgres"], pg_dbs_after=["postgres"])
            assert real_res.returncode == 0
            raise AssertionError("Bloqueado: falha simulada do oráculo após CLI Passou")

    real_bundles = sorted(real_export_root.glob("a5_real_cli_fail_oracle__*"))
    assert len(real_bundles) == 1
    real_summary = json.loads((real_bundles[0] / "summary.json").read_text(encoding="utf-8"))
    assert real_summary["cli_returncode"] == 0
    assert real_summary["cli_status"] == "Passou"
    assert real_summary["oracle_outcome"] == "Bloqueado"
    assert real_summary["has_resource_inventory"] is True
    _assert_no_secret_leakage(read_all_artifacts_text(real_bundles[0]))

    # Falha de I/O dentro do exportador durante exceção ativa NÃO substitui a exceção original (por identidade).
    bad_export_target = tmp_path / "file_blocking_mkdir"
    bad_export_target.write_text("not-a-dir", encoding="utf-8")
    active_io_err = ValueError("original_active_error_must_survive")
    with pytest.raises(ValueError) as caught_io_err:
        with evidence_export_scope(
            case_name="a5_export_failure_must_not_mask",
            history_root=ws_real["history_root"],
            output_dir=ws_real["output_dir"],
            durable_evidence_dir=bad_export_target,
            scenario_requirements=_SCENARIO_REQ_PREBOOTSTRAP_MANIFEST_ONLY,
        ) as scope_mask:
            raise active_io_err
    assert caught_io_err.value is active_io_err
    assert scope_mask.export_error is not None

    # 5) B10: comparações INDEPENDENTES de preparação vs escrita (sem flags simultâneas bloqueando
    #    o ramo seguinte), contador em memória obrigatório no evento final `exit`, e comparação
    #    na fronteira (retorno/exceção original + wire externo).
    ws_ref_ok = setup_cli_workspace(tmp_path / "b10_refusal_clean", endpoint_slug="other-provider/fp8/eu")
    res_ref_clean = run_public_cli(
        tmp_path,
        build_cli_args(ws_ref_ok, reconcile_only=False),
        history_root=ws_ref_ok["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    # 5a) Recusa — somente preparação falhando em `judge_config.from_mapping`.
    ws_ref_prep = setup_cli_workspace(tmp_path / "b10_refusal_prep", endpoint_slug="other-provider/fp8/eu")
    res_ref_prep = run_public_cli(
        tmp_path,
        build_cli_args(ws_ref_prep, reconcile_only=False),
        history_root=ws_ref_prep["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        inject_observer_prep_failure=True,
        inject_observer_failure_stages=["judge_config.from_mapping"],
    )
    assert res_ref_prep.returncode == res_ref_clean.returncode != 0
    _assert_cli_json_stable_equivalence(
        res_ref_prep.stdout_json,
        res_ref_clean.stdout_json,
        actual_output_dir=ws_ref_prep["output_dir"],
        baseline_output_dir=ws_ref_ok["output_dir"],
    )
    assert any(e.get("stage") == "judge_config.from_mapping" and e.get("channel") == "file" for e in res_ref_prep.observer_errors)
    with pytest.raises(AssertionError, match="instrumentação do observador"):
        _assert_process_isolation_invariants(res_ref_prep)

    # 5b) Recusa — somente escrita falhando em `judge_config.from_mapping` (alcança efetivamente a escrita!).
    ws_ref_write = setup_cli_workspace(tmp_path / "b10_refusal_write", endpoint_slug="other-provider/fp8/eu")
    res_ref_write = run_public_cli(
        tmp_path,
        build_cli_args(ws_ref_write, reconcile_only=False),
        history_root=ws_ref_write["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        inject_observer_write_failure=True,
        inject_observer_error_channel_failure=True,
        inject_observer_failure_stages=["judge_config.from_mapping"],
    )
    assert res_ref_write.returncode == res_ref_clean.returncode != 0
    _assert_cli_json_stable_equivalence(
        res_ref_write.stdout_json,
        res_ref_clean.stdout_json,
        actual_output_dir=ws_ref_write["output_dir"],
        baseline_output_dir=ws_ref_ok["output_dir"],
    )
    assert any(
        e.get("stage") == "judge_config.from_mapping" and e.get("channel") == "stderr_fallback"
        for e in res_ref_write.observer_errors
    )
    with pytest.raises(AssertionError, match="instrumentação do observador"):
        _assert_process_isolation_invariants(res_ref_write)

    # 5c) Recusa — arquivo E stderr falhando simultaneamente: contador em memória no evento `exit` impede Passou!
    ws_ref_both = setup_cli_workspace(tmp_path / "b10_refusal_both_channels", endpoint_slug="other-provider/fp8/eu")
    res_ref_both = run_public_cli(
        tmp_path,
        build_cli_args(ws_ref_both, reconcile_only=False),
        history_root=ws_ref_both["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
        inject_observer_write_failure=True,
        inject_observer_error_channel_failure=True,
        inject_observer_stderr_failure=True,
        inject_observer_failure_stages=["judge_config.from_mapping"],
    )
    assert res_ref_both.returncode == res_ref_clean.returncode != 0
    _assert_cli_json_stable_equivalence(
        res_ref_both.stdout_json,
        res_ref_clean.stdout_json,
        actual_output_dir=ws_ref_both["output_dir"],
        baseline_output_dir=ws_ref_ok["output_dir"],
    )
    assert res_ref_both.observer_errors == []
    exit_recs_both = [r for r in res_ref_both.process_trace if r.get("phase") == "exit"]
    assert exit_recs_both and any(r.get("observer_failure_count", 0) > 0 for r in exit_recs_both)
    with pytest.raises(AssertionError, match="in_memory_observer_failures_present"):
        _assert_process_isolation_invariants(res_ref_both)

    # 5d) Ausência do evento final `exit` impede Passou em `_assert_process_isolation_invariants`.
    res_no_exit = CliRunResult(
        returncode=0,
        stdout='{"status": "Passou", "reason_code": "reconciled"}',
        stderr="",
        stdout_json={"status": "Passou", "reason_code": "reconciled"},
        wire_trace=[],
        process_trace=[
            {
                "phase": "startup",
                "pid": 123,
                "ppid": 122,
                "in_isolated_child": True,
                "present_sensitive_env_keys": [],
                "present_libpq_env_keys": [],
                "present_docker_env_keys": [],
                "admin_postgres_env_presence": {k: False for k in ADMIN_POSTGRES_ENV_KEYS},
                "litellm_local_model_cost_map": "True",
                "litellm_mode": "PRODUCTION",
                "litellm_dev_env_hot_reload_present": False,
                "runner_imported": False,
                "cwd_has_dotenv": False,
            }
        ],
        network_violations=[],
        sandbox_events=[],
        boundary_trace=[],
    )
    with pytest.raises(AssertionError, match="missing_process_exit_event"):
        _assert_process_isolation_invariants(res_no_exit)

    # 5e) Sucesso (`reconcile_only`): preparação vs escrita independentes.
    ws_suc_ok = setup_cli_workspace(tmp_path / "b10_success_clean")
    res_suc_clean = run_public_cli(
        tmp_path,
        build_cli_args(ws_suc_ok, reconcile_only=True),
        history_root=ws_suc_ok["history_root"],
        allow_loopback=False,
        install_synthetic_wire=False,
    )
    for mode_label, inject_kw in (
        ("prep", {"inject_observer_prep_failure": True, "inject_observer_failure_stages": ["process_state.startup"]}),
        ("write", {"inject_observer_write_failure": True, "inject_observer_failure_stages": ["process_state.startup"]}),
    ):
        ws_suc_fail = setup_cli_workspace(tmp_path / f"b10_success_{mode_label}")
        res_suc_fail = run_public_cli(
            tmp_path,
            build_cli_args(ws_suc_fail, reconcile_only=True),
            history_root=ws_suc_fail["history_root"],
            allow_loopback=False,
            install_synthetic_wire=False,
            **inject_kw,
        )
        assert res_suc_fail.returncode == res_suc_clean.returncode == 0
        _assert_cli_json_stable_equivalence(
            res_suc_fail.stdout_json,
            res_suc_clean.stdout_json,
            actual_output_dir=ws_suc_fail["output_dir"],
            baseline_output_dir=ws_suc_ok["output_dir"],
        )
        assert any(e.get("stage") == "process_state.startup" for e in res_suc_fail.observer_errors)
        with pytest.raises(AssertionError, match="instrumentação do observador"):
            _assert_process_isolation_invariants(res_suc_fail)

    # 5f) B09/B10-3: fronteira direta (`EvalJudgeConfig.from_mapping` + wire externo sintético
    #     `_t054_sync_send` em retorno HTTP e em `gemini_timeout`/`httpx.ReadTimeout`) usando literais
    #     da fixture congelada, lendo campos reais (`judge_model`/`provider_model`/`endpoint_slug`),
    #     comprovando criação única e MESMO OBJETO (`len(created) == 1 and obj is created[0]`),
    #     canais `file` e `stderr_fallback` separadamente para prep/I/O, e projeção pré-persistência.
    from evals.tests import t054_cli_support_r12 as cli_mod

    def _build_b10_probe_code(obs_err_path: Path) -> str:
        return (
            "import json, sys, httpx\n"
            "from pathlib import Path\n"
            "from evals.runner_ressalvas import EvalConfigError, EvalJudgeConfig\n"
            "from evals.tests.test_t054_cli_calibracao_r12 import _assert_single_created_identity\n"
            f"DEEPSEEK_MODEL = {DEEPSEEK_MODEL!r}\n"
            f"DEEPSEEK_ENDPOINT = {DEEPSEEK_ENDPOINT!r}\n"
            f"OBS_ERR_PATH = Path({str(obs_err_path)!r})\n"
            "_orig_stderr = sys.stderr\n"
            "_stderr_chunks = []\n"
            "class _TeeStderr:\n"
            "    def write(self, data):\n"
            "        _stderr_chunks.append(data)\n"
            "        return _orig_stderr.write(data)\n"
            "    def flush(self):\n"
            "        return _orig_stderr.flush()\n"
            "    def isatty(self):\n"
            "        return _orig_stderr.isatty()\n"
            "    def __getattr__(self, name):\n"
            "        return getattr(_orig_stderr, name)\n"
            "sys.stderr = _TeeStderr()\n"
            "def _read_obs_lines():\n"
            "    if not OBS_ERR_PATH.is_file():\n"
            "        return []\n"
            "    return [ln for ln in OBS_ERR_PATH.read_text(encoding='utf-8').splitlines() if ln.strip()]\n"
            "call_windows = []\n"
            "def _capture_window(call_id, fn):\n"
            "    before_file = _read_obs_lines()\n"
            "    before_stderr = len(_stderr_chunks)\n"
            "    res = fn()\n"
            "    after_file = _read_obs_lines()\n"
            "    after_stderr = ''.join(_stderr_chunks[before_stderr:])\n"
            "    assert after_file[:len(before_file)] == before_file, f'obs_err.jsonl mutado em {call_id}'\n"
            "    call_windows.append({'call_id': call_id, 'file_lines': after_file[len(before_file):], 'stderr_text': after_stderr})\n"
            "    return res\n"
            "created_cfgs = []\n"
            "orig_cfg_init = EvalJudgeConfig.__init__\n"
            "def _spy_cfg_init(self, *a, **kw):\n"
            "    orig_cfg_init(self, *a, **kw)\n"
            "    created_cfgs.append(self)\n"
            "EvalJudgeConfig.__init__ = _spy_cfg_init\n"
            "created_excs = []\n"
            "orig_exc_init = EvalConfigError.__init__\n"
            "def _spy_exc_init(self, *a, **kw):\n"
            "    orig_exc_init(self, *a, **kw)\n"
            "    created_excs.append(self)\n"
            "EvalConfigError.__init__ = _spy_exc_init\n"
            "created_resps = []\n"
            "orig_resp_init = httpx.Response.__init__\n"
            "def _spy_resp_init(self, *a, **kw):\n"
            "    orig_resp_init(self, *a, **kw)\n"
            "    created_resps.append(self)\n"
            "httpx.Response.__init__ = _spy_resp_init\n"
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
            "bad_env = dict(base_env, EVAL_JUDGE_ENDPOINT_SLUG='bad/slug')\n"
            "def _call_invalid_config():\n"
            "    created_excs.clear()\n"
            "    try:\n"
            "        EvalJudgeConfig.from_mapping(bad_env)\n"
            "    except EvalConfigError as exc:\n"
            "        _assert_single_created_identity(created_excs, exc, label='EvalConfigError')\n"
            "        return [type(exc).__name__, str(exc)]\n"
            "    else:\n"
            "        raise AssertionError('Configuração inválida não levantou EvalConfigError original (B10-3)')\n"
            "exc_info = _capture_window('invalid_config', _call_invalid_config)\n"
            "exc_same_first = True\n"
            "def _call_valid_config():\n"
            "    created_cfgs.clear()\n"
            "    out_cfg = EvalJudgeConfig.from_mapping(base_env)\n"
            "    _assert_single_created_identity(created_cfgs, out_cfg, label='EvalJudgeConfig')\n"
            "    return out_cfg\n"
            "cfg = _capture_window('valid_config', _call_valid_config)\n"
            "cfg_same_first = True\n"
            "with httpx.Client() as c:\n"
            "    def _call_http_gemini():\n"
            "        created_resps.clear()\n"
            "        r = c.post(\n"
            "            'https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-2:embedContent',\n"
            "            json={'taskType': 'FREE_SECRET_TASK_TYPE_TOKEN', 'content': {'parts': [{'text': 'title: T | text: B'}]}},\n"
            "        )\n"
            "        _assert_single_created_identity(created_resps, r, label='httpx.Response.gemini')\n"
            "        return r\n"
            "    resp = _capture_window('http_gemini', _call_http_gemini)\n"
            "    resp_same_first = True\n"
            "    def _call_http_openrouter():\n"
            "        created_resps.clear()\n"
            "        r = c.post(\n"
            "            'https://openrouter.ai/api/v1/chat/completions',\n"
            "            json={'model': 'private-model-label', 'provider': {'only': ['private-provider-label'], 'zdr': True}},\n"
            "        )\n"
            "        _assert_single_created_identity(created_resps, r, label='httpx.Response.openrouter')\n"
            "        return r\n"
            "    resp_or = _capture_window('http_openrouter', _call_http_openrouter)\n"
            "    resp_or_same_first = True\n"
            "print(json.dumps({\n"
            "    'exc': exc_info,\n"
            "    'exc_same_first': exc_same_first,\n"
            "    'cfg_same_first': cfg_same_first,\n"
            "    'resp_same_first': resp_same_first,\n"
            "    'resp_or_same_first': resp_or_same_first,\n"
            "    'judge_model': cfg.judge_model,\n"
            "    'provider_model': cfg.provider_model,\n"
            "    'endpoint_slug': cfg.endpoint_slug,\n"
            "    'wire_status': resp.status_code,\n"
            "    'wire_dim': len(resp.json()['embeddings'][0]['values']),\n"
            "    'or_status': resp_or.status_code,\n"
            "    'call_windows': call_windows,\n"
            "}))\n"
        )

    def _build_b10_timeout_probe_code(obs_err_path: Path) -> str:
        return (
            "import json, sys, httpx\n"
            "from pathlib import Path\n"
            "from evals.tests.test_t054_cli_calibracao_r12 import _assert_single_created_identity\n"
            f"OBS_ERR_PATH = Path({str(obs_err_path)!r})\n"
            "_orig_stderr = sys.stderr\n"
            "_stderr_chunks = []\n"
            "class _TeeStderr:\n"
            "    def write(self, data):\n"
            "        _stderr_chunks.append(data)\n"
            "        return _orig_stderr.write(data)\n"
            "    def flush(self):\n"
            "        return _orig_stderr.flush()\n"
            "    def isatty(self):\n"
            "        return _orig_stderr.isatty()\n"
            "    def __getattr__(self, name):\n"
            "        return getattr(_orig_stderr, name)\n"
            "sys.stderr = _TeeStderr()\n"
            "def _read_obs_lines():\n"
            "    if not OBS_ERR_PATH.is_file():\n"
            "        return []\n"
            "    return [ln for ln in OBS_ERR_PATH.read_text(encoding='utf-8').splitlines() if ln.strip()]\n"
            "call_windows = []\n"
            "def _capture_window(call_id, fn):\n"
            "    before_file = _read_obs_lines()\n"
            "    before_stderr = len(_stderr_chunks)\n"
            "    res = fn()\n"
            "    after_file = _read_obs_lines()\n"
            "    after_stderr = ''.join(_stderr_chunks[before_stderr:])\n"
            "    assert after_file[:len(before_file)] == before_file, f'obs_err.jsonl mutado em {call_id}'\n"
            "    call_windows.append({'call_id': call_id, 'file_lines': after_file[len(before_file):], 'stderr_text': after_stderr})\n"
            "    return res\n"
            "created_timeouts = []\n"
            "orig_to_init = httpx.ReadTimeout.__init__\n"
            "def _spy_to_init(self, *a, **kw):\n"
            "    orig_to_init(self, *a, **kw)\n"
            "    created_timeouts.append(self)\n"
            "httpx.ReadTimeout.__init__ = _spy_to_init\n"
            "with httpx.Client() as c:\n"
            "    def _call_timeout():\n"
            "        created_timeouts.clear()\n"
            "        try:\n"
            "            c.post(\n"
            "                'https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-flash-lite:generateContent',\n"
            "                json={'contents': [{'parts': [{'text': 'hello'}]}]},\n"
            "            )\n"
            "        except httpx.ReadTimeout as exc:\n"
            "            _assert_single_created_identity(created_timeouts, exc, label='httpx.ReadTimeout')\n"
            "            return type(exc).__name__\n"
            "        else:\n"
            "            raise AssertionError('gemini_timeout não levantou httpx.ReadTimeout original (B10-3)')\n"
            "    caught_class = _capture_window('http_gemini_timeout', _call_timeout)\n"
            "print(json.dumps({'caught_class': caught_class, 'to_same_first': True, 'call_windows': call_windows}))\n"
        )

    b10_expected_main_calls = (
        ("invalid_config", "judge_config.from_mapping"),
        ("valid_config", "judge_config.from_mapping"),
        ("http_gemini", "wire_trace"),
        ("http_openrouter", "wire_trace"),
    )
    b10_expected_timeout_calls = (("http_gemini_timeout", "wire_trace"),)
    b10_modes = (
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
    b10_results: dict[str, dict[str, Any]] = {}
    for label, extra_cfg, _expected_channel in b10_modes:
        pdir = tmp_path / f"b10_direct_{label}"
        sdir = pdir / "site"
        sdir.mkdir(parents=True)
        (sdir / "sitecustomize.py").write_text(cli_mod._SITECUSTOMIZE_SOURCE, encoding="utf-8")
        wpath = pdir / "wire.jsonl"
        epath = pdir / "obs_err.jsonl"
        ppath = pdir / "proc.jsonl"
        cpath = pdir / "cfg.json"
        cpath.write_text(
            json.dumps(
                {
                    "allow_loopback": False,
                    "install_synthetic_wire": True,
                    "wire_mode": "calibration_e2e",
                    "install_boundary_observer": True,
                    "wire_trace_path": str(wpath),
                    "observer_errors_path": str(epath),
                    "process_trace_path": str(ppath),
                    "boundary_trace_path": str(pdir / "boundary.jsonl"),
                    **extra_cfg,
                }
            ),
            encoding="utf-8",
        )
        penv = _build_clean_subprocess_env(site_dir=sdir, harness_config_path=cpath, private_home=pdir)
        pproc = subprocess.run(
            [sys.executable, "-c", _build_b10_probe_code(epath), "--_in-isolated-child"],
            cwd=str(pdir),
            env=penv,
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        assert pproc.returncode == 0, f"Sonda direta B10[{label}] falhou: {pproc.stderr}"
        parsed_out = json.loads(pproc.stdout.strip().splitlines()[-1])
        raw_windows = parsed_out.pop("call_windows")
        phys_file_records, bad_file_lines = read_jsonl_records_tolerant(epath)
        phys_stderr_records = _parse_stderr_observer_errors(pproc.stderr or "")
        _assert_exact_observer_error_channels(
            mode_label=label,
            expected_calls=b10_expected_main_calls,
            call_windows=_parse_probe_call_windows(raw_windows),
            physical_file_records=phys_file_records,
            physical_stderr_records=phys_stderr_records,
            bad_file_lines=bad_file_lines,
            label="b10_direct",
        )
        b10_results[label] = {
            "out": parsed_out,
            "wire_raw": wpath.read_text(encoding="utf-8") if wpath.is_file() else "",
        }

    for label in ("prep_file", "write_file", "write_stderr"):
        assert b10_results[label]["out"] == b10_results["clean"]["out"]
    assert b10_results["clean"]["out"]["exc"][0] == "EvalConfigError"
    assert b10_results["clean"]["out"]["exc_same_first"] is True
    assert b10_results["clean"]["out"]["cfg_same_first"] is True
    assert b10_results["clean"]["out"]["resp_same_first"] is True
    assert b10_results["clean"]["out"]["resp_or_same_first"] is True
    assert b10_results["clean"]["out"]["judge_model"] == DEEPSEEK_MODEL
    assert b10_results["clean"]["out"]["provider_model"] == DEEPSEEK_PROVIDER_MODEL
    assert b10_results["clean"]["out"]["endpoint_slug"] == DEEPSEEK_ENDPOINT
    assert b10_results["clean"]["out"]["wire_status"] == 200
    # B09: trace temporário do wire já projetou `taskType`, `model` e `provider` livres ANTES da persistência.
    assert "FREE_SECRET_TASK_TYPE_TOKEN" not in b10_results["clean"]["wire_raw"]
    assert "[UNKNOWN_TASK_TYPE]" in b10_results["clean"]["wire_raw"]
    assert "private-model-label" not in b10_results["clean"]["wire_raw"]
    assert "[DIVERGENT_OR_INVALID_MODEL]" in b10_results["clean"]["wire_raw"]
    assert "private-provider-label" not in b10_results["clean"]["wire_raw"]
    assert "[DIVERGENT_OR_INVALID_PROVIDER]" in b10_results["clean"]["wire_raw"]

    # Braço `gemini_timeout` (`httpx.ReadTimeout`): identidade única + canal exato por chamada.
    for label, extra_cfg, expected_channel in b10_modes:
        tdir = tmp_path / f"b10_timeout_{label}"
        tsdir = tdir / "site"
        tsdir.mkdir(parents=True)
        (tsdir / "sitecustomize.py").write_text(cli_mod._SITECUSTOMIZE_SOURCE, encoding="utf-8")
        twpath = tdir / "wire.jsonl"
        tepath = tdir / "obs_err.jsonl"
        tppath = tdir / "proc.jsonl"
        tcpath = tdir / "cfg.json"
        tcpath.write_text(
            json.dumps(
                {
                    "allow_loopback": False,
                    "install_synthetic_wire": True,
                    "wire_mode": "gemini_timeout",
                    "install_boundary_observer": True,
                    "wire_trace_path": str(twpath),
                    "observer_errors_path": str(tepath),
                    "process_trace_path": str(tppath),
                    "boundary_trace_path": str(tdir / "boundary.jsonl"),
                    **extra_cfg,
                }
            ),
            encoding="utf-8",
        )
        tenv = _build_clean_subprocess_env(site_dir=tsdir, harness_config_path=tcpath, private_home=tdir)
        tproc = subprocess.run(
            [sys.executable, "-c", _build_b10_timeout_probe_code(tepath), "--_in-isolated-child"],
            cwd=str(tdir),
            env=tenv,
            capture_output=True,
            text=True,
            timeout=30.0,
            check=False,
        )
        assert tproc.returncode == 0, f"Sonda ReadTimeout B10[{label}] falhou: {tproc.stderr}"
        tout = json.loads(tproc.stdout.strip().splitlines()[-1])
        assert tout["caught_class"] == "ReadTimeout"
        assert tout["to_same_first"] is True
        t_phys_file, t_bad_file = read_jsonl_records_tolerant(tepath)
        t_phys_stderr = _parse_stderr_observer_errors(tproc.stderr or "")
        _assert_exact_observer_error_channels(
            mode_label=label,
            expected_calls=b10_expected_timeout_calls,
            call_windows=_parse_probe_call_windows(tout["call_windows"]),
            physical_file_records=t_phys_file,
            physical_stderr_records=t_phys_stderr,
            bad_file_lines=t_bad_file,
            label="b10_timeout",
        )
        if expected_channel is None:
            assert twpath.is_file() and twpath.read_text(encoding="utf-8").strip()

    # 6) `_assert_no_secret_leakage` nunca ecoa o segredo na mensagem de AssertionError.
    with pytest.raises(AssertionError) as leak_exc:
        _assert_no_secret_leakage(f"texto com {pg_secret}", extra_secrets=(pg_secret,))
    assert pg_secret not in str(leak_exc.value)
