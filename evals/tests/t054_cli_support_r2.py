"""Suporte exclusivo de teste revisado (r2) para T-054 — correções A1–A5.

AVISO DE GOVERNANÇA:
- Versão nova `t054_cli_support_r2.py` preservando integralmente o arquivo
  aprovado anterior `evals/tests/t054_cli_support.py` e seu hash histórico G3.
- Nenhuma chamada de rede, Docker, leitura de `.env` ou importação de SDK
  externo ocorre no tempo de importação deste módulo (seguro para
  `pytest --collect-only`).
- Implementa A1–A5 exclusivamente em suporte de teste:
  - A1: descarta todas as `APP_POSTGRES_*` herdadas do ambiente pai e injeta
    somente credenciais sintéticas validadas em loopback da fixture privada
    (`evals/tests/t054_postgres_support_r2.py`).
  - A2: registra `wire_task_type` literal do payload de embeddings no fio e
    mantém `payload_text_kind_diagnostic` separado; a classificação efetiva
    rejeita `None`, ausente ou desconhecido (nunca deriva por prefixo/ordem/ledger).
  - A3/A4/A5: observador de fronteira não invasivo (allowlist estrita) envolve
    fronteiras reais sem substituí-las, registra estágio/classe/código fixo
    sanitizado e relança exceções intactas; `process_trace` registra apenas
    presença booleana de `APP_POSTGRES_*`; suporta exportação durável de
    evidências sanitizadas fora de `/tmp`.
- Limite honesto: verificação de ausência de segredos cobre apenas chaves e
  artefatos inspecionados; negação de rede em Python não equivale a firewall
  global do host ou daemon Docker.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import textwrap
from typing import Any
from uuid import uuid4

from evals.tests.t053_financeiro_fixtures import (
    AUTHORIZATION_ID,
    CAP_USD,
    CONTENT_SENTINEL,
    DEEPSEEK_ENDPOINT,
    DEEPSEEK_MODEL,
    DEEPSEEK_POLICY,
    DEEPSEEK_PROVIDER_MODEL,
    EMBEDDING_DIM,
    GEMINI_EMBEDDING_MODEL,
    GEMINI_INGESTION_MODEL,
    LAUNCHER_MODULE,
    PROMPT_SENTINEL,
    REPO_ROOT,
    RESSALVAS_DATASET_PATH,
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    SOL_MODEL,
    T048_FROZEN_DIR,
    TRACEBACK_SENTINEL,
    read_all_artifacts_text,
    seed_prior_history_ledger,
    write_fictional_pricing_table,
    write_fictional_run_limits,
    write_isolated_env_file,
)
from evals.tests.t054_postgres_support_r2 import (
    ADMIN_POSTGRES_ENV_KEYS,
    validate_loopback_postgres_env,
)

__all__ = [
    "ADMIN_POSTGRES_ENV_KEYS",
    "ALLOWED_BOUNDARY_EVENT_KEYS",
    "AUTHORIZATION_ID",
    "CAP_USD",
    "CONTENT_SENTINEL",
    "CliRunResult",
    "DEEPSEEK_ENDPOINT",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_POLICY",
    "DEEPSEEK_PROVIDER_MODEL",
    "EMBEDDING_DIM",
    "GEMINI_EMBEDDING_MODEL",
    "GEMINI_INGESTION_MODEL",
    "KNOWN_EMBEDDING_TASK_TYPES",
    "LAUNCHER_MODULE",
    "PROMPT_SENTINEL",
    "REPO_ROOT",
    "RESSALVAS_DATASET_PATH",
    "SECRET_SENTINEL_GEMINI",
    "SECRET_SENTINEL_OPENROUTER",
    "SOL_MODEL",
    "T048_FROZEN_DIR",
    "TRACEBACK_SENTINEL",
    "build_cli_args",
    "classify_effective_embedding_observations",
    "compute_triage_expected_judge_calls",
    "export_sanitized_evidence_bundle",
    "parse_last_json_object",
    "read_all_artifacts_text",
    "read_jsonl_records",
    "run_public_cli",
    "sanitize_boundary_event",
    "seed_prior_history_ledger",
    "setup_cli_workspace",
    "write_fictional_pricing_table",
    "write_fictional_run_limits",
    "write_isolated_env_file",
]

KNOWN_EMBEDDING_TASK_TYPES = frozenset({"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"})

ALLOWED_BOUNDARY_EVENT_KEYS = frozenset(
    {
        "stage",
        "outcome",
        "exception_class",
        "sanitized_code",
        "pid",
        "in_isolated_child",
        "container_name",
        "qdrant_host",
        "database_name",
        "host",
        "port",
        "operation",
        "during_disposable_qdrant_containers",
    }
)

_SENSITIVE_PARENT_ENV_KEYS = (
    "GEMINI_API_KEY",
    "OPENROUTER_API_KEY",
    "EVAL_JUDGE_MODEL",
    "EVAL_JUDGE_ENDPOINT_SLUG",
    "EVAL_JUDGE_MAX_TOKENS",
    "EVAL_JUDGE_MAX_CALLS",
    "EVAL_JUDGE_TIMEOUT_SECONDS",
    "INGESTION_JUDGE_MODEL",
    "INPUT_JUDGE_MODEL",
    "EMBEDDING_MODEL",
    "EMBEDDING_DIM",
    "EMBEDDING_FORMAT_VERSION",
    "QDRANT_URL",
    "QDRANT_API_KEY",
    "DATABASE_URL",
    "LITELLM_LOG",
    "OPENAI_LOG",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)


@dataclass(frozen=True)
class CliRunResult:
    returncode: int
    stdout: str
    stderr: str
    stdout_json: dict[str, Any] | None
    wire_trace: list[dict[str, Any]]
    process_trace: list[dict[str, Any]]
    network_violations: list[dict[str, Any]]
    sandbox_events: list[dict[str, Any]]
    boundary_trace: list[dict[str, Any]]


def read_jsonl_records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def parse_last_json_object(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.rfind("{")
    while start != -1:
        try:
            parsed = json.loads(text[start:])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass
        start = text.rfind("{", 0, start)
    return None


def sanitize_boundary_event(raw: Mapping[str, Any]) -> dict[str, Any]:
    """Filtra evento de fronteira por allowlist estrita de campos não sensíveis."""
    clean: dict[str, Any] = {}
    for key in sorted(ALLOWED_BOUNDARY_EVENT_KEYS):
        if key in raw:
            value = raw[key]
            if isinstance(value, (str, int, float, bool)) or value is None:
                clean[key] = value
            elif isinstance(value, list) and all(isinstance(x, str) for x in value):
                clean[key] = list(value)
    return clean


def classify_effective_embedding_observations(
    observations: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Oráculo estrito A2: classifica embeddings EXCLUSIVAMENTE por `wire_task_type` literal.

    Regras:
    - `wire_task_type` ausente, `None` ou desconhecido falha explicitamente (`Bloqueado`),
      nunca recorrendo a `payload_text_kind_diagnostic`, ordem ou `last_admitted_operation`.
    - Quando conhecido (`RETRIEVAL_DOCUMENT` ou `RETRIEVAL_QUERY`), exige correspondência
      estrita com o diagnóstico de prefixo e com a operação registrada no ledger.
    """
    doc_obs: list[dict[str, Any]] = []
    query_obs: list[dict[str, Any]] = []
    for idx, obs in enumerate(observations, start=1):
        if "wire_task_type" not in obs:
            raise AssertionError(
                f"Bloqueado (A2 — identidade efetiva de embeddings não comprovada): "
                f"observação #{idx} sem campo `wire_task_type` registrado no transporte."
            )
        wire_tt = obs.get("wire_task_type")
        wire_tt_present = obs.get("wire_task_type_present", wire_tt is not None)
        if not wire_tt_present or wire_tt is None or wire_tt not in KNOWN_EMBEDDING_TASK_TYPES:
            raise AssertionError(
                f"Bloqueado (A2 — identidade efetiva de embeddings não comprovada): "
                f"observação #{idx} no fio sem `taskType` literal conhecido "
                f"({sorted(KNOWN_EMBEDDING_TASK_TYPES)}); observado "
                f"wire_task_type={wire_tt!r}, wire_task_type_present={wire_tt_present!r}, "
                f"payload_text_kind_diagnostic={obs.get('payload_text_kind_diagnostic')!r}. "
                "Prefixo textual e rótulo do ledger não substituem identidade efetiva."
            )
        batch_types = obs.get("wire_task_types")
        if isinstance(batch_types, list) and any(tt != wire_tt for tt in batch_types):
            raise AssertionError(
                f"Bloqueado (A2 — lote de embeddings com `taskType` heterogêneo ou ausente): "
                f"observação #{idx} apresentou wire_task_types={batch_types!r}."
            )
        diag_kind = obs.get("payload_text_kind_diagnostic")
        admitted_op = obs.get("last_admitted_operation")
        if wire_tt == "RETRIEVAL_DOCUMENT":
            if diag_kind != "document":
                raise AssertionError(
                    f"Inconsistência A2 na observação #{idx}: wire_task_type='RETRIEVAL_DOCUMENT' "
                    f"mas payload_text_kind_diagnostic={diag_kind!r}."
                )
            if admitted_op != "gemini_embedding_document":
                raise AssertionError(
                    f"Inconsistência A2 na observação #{idx}: wire_task_type='RETRIEVAL_DOCUMENT' "
                    f"mas last_admitted_operation={admitted_op!r}."
                )
            doc_obs.append(dict(obs))
        else:
            if diag_kind != "query":
                raise AssertionError(
                    f"Inconsistência A2 na observação #{idx}: wire_task_type='RETRIEVAL_QUERY' "
                    f"mas payload_text_kind_diagnostic={diag_kind!r}."
                )
            if admitted_op != "gemini_embedding_query":
                raise AssertionError(
                    f"Inconsistência A2 na observação #{idx}: wire_task_type='RETRIEVAL_QUERY' "
                    f"mas last_admitted_operation={admitted_op!r}."
                )
            query_obs.append(dict(obs))
    return doc_obs, query_obs


def export_sanitized_evidence_bundle(
    target_dir: Path,
    *,
    case_name: str,
    run_result: CliRunResult,
    history_root: Path,
    output_dir: Path,
    resource_inventory: Mapping[str, Any] | None = None,
) -> Path:
    """Copia traces sanitizados, resumo, ledger, manifesto e inventários para diretório durável."""
    safe_case = "".join(ch if (ch.isalnum() or ch in "-_.") else "_" for ch in case_name).strip("_")
    case_dir = target_dir / (safe_case or "case")
    case_dir.mkdir(parents=True, exist_ok=True)

    def _write_jsonl(filename: str, rows: Sequence[Mapping[str, Any]]) -> None:
        lines = [json.dumps(dict(r), sort_keys=True, ensure_ascii=False) for r in rows]
        (case_dir / filename).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    _write_jsonl("process_trace.jsonl", run_result.process_trace)
    _write_jsonl("wire_trace.jsonl", run_result.wire_trace)
    _write_jsonl(
        "boundary_trace.jsonl",
        [sanitize_boundary_event(ev) for ev in run_result.boundary_trace],
    )
    _write_jsonl("network_violations.jsonl", run_result.network_violations)
    _write_jsonl("sandbox_events.jsonl", run_result.sandbox_events)

    summary_payload: dict[str, Any] = {
        "case_name": case_name,
        "returncode": run_result.returncode,
        "status": run_result.stdout_json.get("status") if isinstance(run_result.stdout_json, dict) else None,
        "reason_code": (
            run_result.stdout_json.get("reason_code")
            if isinstance(run_result.stdout_json, dict)
            else None
        ),
        "wire_trace_count": len(run_result.wire_trace),
        "process_trace_count": len(run_result.process_trace),
        "boundary_trace_count": len(run_result.boundary_trace),
        "network_violations_count": len(run_result.network_violations),
    }
    (case_dir / "summary.json").write_text(
        json.dumps(summary_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    if resource_inventory is not None:
        (case_dir / "resource_inventory.json").write_text(
            json.dumps(dict(resource_inventory), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    if output_dir.is_dir():
        for manifest_file in sorted(output_dir.glob("*manifest*.json")):
            if manifest_file.is_file():
                shutil.copy2(manifest_file, case_dir / manifest_file.name)

    if history_root.is_dir():
        ledger_lines: list[str] = []
        for ledger_file in sorted(history_root.rglob("*.jsonl")):
            if ledger_file.is_file() and not ledger_file.name.startswith("."):
                ledger_lines.extend(
                    line for line in ledger_file.read_text(encoding="utf-8").splitlines() if line.strip()
                )
        if ledger_lines:
            (case_dir / "ledger.jsonl").write_text("\n".join(ledger_lines) + "\n", encoding="utf-8")

    return case_dir


def setup_cli_workspace(
    root: Path,
    *,
    pricing_overrides: dict[str, Any] | None = None,
    limits_overrides: dict[str, Any] | None = None,
    env_extra: dict[str, str] | None = None,
    judge_model: str = DEEPSEEK_MODEL,
    endpoint_slug: str = DEEPSEEK_ENDPOINT,
    qdrant_url: str = "http://127.0.0.1:6333",
) -> dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    history_root = root / "history_t048"
    history_root.mkdir(parents=True, exist_ok=True)
    output_dir = root / "run_output_new"
    env_file = write_isolated_env_file(
        root / "isolated.env",
        judge_model=judge_model,
        endpoint_slug=endpoint_slug,
        qdrant_url=qdrant_url,
        extra=env_extra,
    )
    pricing_path, pricing_sha = write_fictional_pricing_table(
        root / "pricing_fixture.json", overrides=pricing_overrides
    )
    limits_path = write_fictional_run_limits(
        root / "run_limits_fixture.json", overrides=limits_overrides
    )
    return {
        "root": root,
        "history_root": history_root,
        "output_dir": output_dir,
        "env_file": env_file,
        "pricing_path": pricing_path,
        "pricing_sha": pricing_sha,
        "limits_path": limits_path,
    }


def build_cli_args(
    ws: dict[str, Any],
    *,
    output_dir: Path | None = None,
    dataset_path: Path = RESSALVAS_DATASET_PATH,
    approval_ref: str = "T-054-offline-cli-test",
    pricing_path: Path | None = None,
    limits_path: Path | None = None,
    deadline_seconds: float = 300.0,
    mode: str = "calibrate",
    reconcile_only: bool = False,
) -> list[str]:
    argv = [
        "--env-file",
        str(ws["env_file"]),
        "--dataset",
        str(dataset_path),
        "--output-dir",
        str(output_dir if output_dir is not None else ws["output_dir"]),
        "--history-root",
        str(ws["history_root"]),
        "--approval-ref",
        approval_ref,
        "--pricing-table",
        str(pricing_path if pricing_path is not None else ws["pricing_path"]),
        "--run-limits",
        str(limits_path if limits_path is not None else ws["limits_path"]),
        "--deadline-seconds",
        str(deadline_seconds),
        "--mode",
        mode,
    ]
    if reconcile_only:
        argv.append("--reconcile-only")
    return argv


def compute_triage_expected_judge_calls(dataset_path: Path = RESSALVAS_DATASET_PATH) -> tuple[int, int]:
    """Oráculo independente do transporte: devolve `(total_chunks, expected_judge_calls)`
    usando parser, chunker e triagem determinística REAIS sobre o corpus versionado.
    """
    from evals import runner_ressalvas as res
    from training_ingestion import ChunkConfig, Chunker, DoclingParser
    from training_ingestion.indexing import high_precision_reason, suspicious_reason

    dataset_spec, _ = res.load_dataset_spec(dataset_path)
    triage_parser = DoclingParser()
    triage_chunker = Chunker(
        ChunkConfig(
            target_tokens=dataset_spec.chunk_config.target_tokens,
            max_tokens=dataset_spec.chunk_config.max_tokens,
            overlap_tokens=dataset_spec.chunk_config.overlap_tokens,
        )
    )
    total_chunks = 0
    expected_judge_calls = 0
    for doc in dataset_spec.documents:
        doc_path = (dataset_path.parent / doc.relative_path).resolve()
        filename = (
            "source.md"
            if doc_path.suffix.lower() == ".markdown"
            else "source" + doc_path.suffix.lower()
        )
        parsed = triage_parser.parse(doc_path.read_bytes(), filename, doc.doc_id)
        chunks, _ = triage_chunker.split_with_provenance(parsed, doc.doc_id)
        total_chunks += len(chunks)
        title = parsed.title or doc_path.stem
        for item in chunks:
            triage_value = "\n".join([title, *item.section_path, item.text])
            if suspicious_reason(triage_value) and not high_precision_reason(triage_value):
                expected_judge_calls += 1
    return total_chunks, expected_judge_calls


_SITECUSTOMIZE_SOURCE = textwrap.dedent(
    '''
    """Bootstrap exclusivo de teste T-054 r2 para subprocessos CLI offline (A1–A5)."""
    from __future__ import annotations

    import atexit
    import http.client
    import importlib.abc
    import importlib.util
    import json
    import os
    from pathlib import Path
    import socket
    import subprocess
    import sys
    from typing import Any
    from urllib.parse import urlparse
    import urllib.request

    _CFG_PATH_RAW = os.environ.get("T054_HARNESS_CONFIG")
    if _CFG_PATH_RAW and Path(_CFG_PATH_RAW).is_file():
        _CFG = json.loads(Path(_CFG_PATH_RAW).read_text(encoding="utf-8"))
    else:
        _CFG = None

    _LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
    _KNOWN_EMBED_TASK_TYPES = frozenset({"RETRIEVAL_DOCUMENT", "RETRIEVAL_QUERY"})
    _ADMIN_POSTGRES_KEYS = (
        "APP_POSTGRES_HOST",
        "APP_POSTGRES_PORT",
        "APP_POSTGRES_DB",
        "APP_POSTGRES_USER",
        "APP_POSTGRES_PASSWORD",
    )
    _SENSITIVE_KEYS = (
        "GEMINI_API_KEY",
        "OPENROUTER_API_KEY",
        "EVAL_JUDGE_MODEL",
        "EVAL_JUDGE_ENDPOINT_SLUG",
        "EVAL_JUDGE_MAX_TOKENS",
        "EVAL_JUDGE_MAX_CALLS",
        "EVAL_JUDGE_TIMEOUT_SECONDS",
        "INGESTION_JUDGE_MODEL",
        "INPUT_JUDGE_MODEL",
        "EMBEDDING_MODEL",
        "EMBEDDING_DIM",
        "EMBEDDING_FORMAT_VERSION",
        "QDRANT_URL",
        "QDRANT_API_KEY",
        "DATABASE_URL",
        "LITELLM_LOG",
        "OPENAI_LOG",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "ALL_PROXY",
        "NO_PROXY",
        "http_proxy",
        "https_proxy",
        "all_proxy",
        "no_proxy",
    )
    _ALLOWED_BOUNDARY_KEYS = frozenset(
        {
            "stage",
            "outcome",
            "exception_class",
            "sanitized_code",
            "pid",
            "in_isolated_child",
            "container_name",
            "qdrant_host",
            "database_name",
            "host",
            "port",
            "operation",
            "during_disposable_qdrant_containers",
        }
    )

    def _append_jsonl(path_str: str | None, payload: dict[str, Any]) -> None:
        if not path_str:
            return
        p = Path(path_str)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, sort_keys=True, ensure_ascii=False) + "\\n")

    def _is_loopback(host: Any) -> bool:
        if not isinstance(host, str):
            return False
        return host.strip().lower().strip("[]") in _LOOPBACK_HOSTS

    if _CFG is not None:
        _ALLOW_LOOPBACK = bool(_CFG.get("allow_loopback", False))
        _WIRE_TRACE = _CFG.get("wire_trace_path")
        _PROC_TRACE = _CFG.get("process_trace_path")
        _NET_VIOLATIONS = _CFG.get("network_violations_path")
        _SANDBOX_EVENTS = _CFG.get("sandbox_events_path")
        _BOUNDARY_TRACE = _CFG.get("boundary_trace_path")
        _HISTORY_ROOT = Path(_CFG["history_root"]) if _CFG.get("history_root") else None
        _DATASET_PATH = Path(_CFG["dataset_path"]) if _CFG.get("dataset_path") else None
        _WIRE_MODE = _CFG.get("wire_mode", "calibration_e2e")
        _INSTALL_WIRE = bool(_CFG.get("install_synthetic_wire", False))
        _BOOTSTRAP_PROBE = _CFG.get("bootstrap_probe")
        _SANDBOX_SPY = bool(_CFG.get("install_sandbox_boundary_spy", False))
        _INSTALL_OBSERVER = bool(_CFG.get("install_boundary_observer", True))
        _IN_CHILD = "--_in-isolated-child" in sys.argv

        def _record_boundary(payload: dict[str, Any]) -> None:
            clean: dict[str, Any] = {
                "pid": os.getpid(),
                "in_isolated_child": _IN_CHILD,
            }
            for key, value in payload.items():
                if key not in _ALLOWED_BOUNDARY_KEYS:
                    continue
                if isinstance(value, (str, int, float, bool)) or value is None:
                    clean[key] = value
                elif isinstance(value, list) and all(isinstance(x, str) for x in value):
                    clean[key] = list(value)
            _append_jsonl(_BOUNDARY_TRACE, clean)

        def _record_process_state(phase: str) -> None:
            present_sensitive = sorted(k for k in _SENSITIVE_KEYS if os.environ.get(k))
            # A5: presença booleana das chaves administrativas esperadas, nunca valor/DSN/senha.
            admin_pg_presence = {k: bool(os.environ.get(k)) for k in _ADMIN_POSTGRES_KEYS}
            _append_jsonl(
                _PROC_TRACE,
                {
                    "phase": phase,
                    "pid": os.getpid(),
                    "ppid": os.getppid(),
                    "in_isolated_child": _IN_CHILD,
                    "present_sensitive_env_keys": present_sensitive,
                    "admin_postgres_env_presence": admin_pg_presence,
                    "litellm_local_model_cost_map": os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP"),
                    "runner_imported": "evals.runner_ressalvas" in sys.modules,
                },
            )

        _record_process_state("startup")
        atexit.register(_record_process_state, "exit")

        # 1) Negação física de rede externa no processo (sockets, DNS, urllib, http.client).
        _ORIG_CONNECT = socket.socket.connect
        _ORIG_CONNECT_EX = socket.socket.connect_ex
        _ORIG_GETADDRINFO = socket.getaddrinfo
        _ORIG_CREATE_CONN = socket.create_connection
        _ORIG_URLOPEN = urllib.request.urlopen
        _ORIG_HTTP_CONN = http.client.HTTPConnection.connect
        _ORIG_HTTPS_CONN = http.client.HTTPSConnection.connect

        def _deny_external(kind: str, target: Any) -> None:
            _append_jsonl(
                _NET_VIOLATIONS,
                {
                    "kind": kind,
                    "target": str(target),
                    "pid": os.getpid(),
                    "in_isolated_child": _IN_CHILD,
                },
            )
            raise RuntimeError(f"T-054 offline: rede externa fisicamente negada ({kind})")

        def _guarded_connect(sock: socket.socket, address: Any) -> Any:
            if isinstance(address, (str, bytes, bytearray)):
                return _ORIG_CONNECT(sock, address)
            if _ALLOW_LOOPBACK and isinstance(address, tuple) and address and _is_loopback(address[0]):
                return _ORIG_CONNECT(sock, address)
            _deny_external("socket.connect", address)

        def _guarded_connect_ex(sock: socket.socket, address: Any) -> Any:
            if isinstance(address, (str, bytes, bytearray)):
                return _ORIG_CONNECT_EX(sock, address)
            if _ALLOW_LOOPBACK and isinstance(address, tuple) and address and _is_loopback(address[0]):
                return _ORIG_CONNECT_EX(sock, address)
            _deny_external("socket.connect_ex", address)

        def _guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
            if _ALLOW_LOOPBACK and _is_loopback(host):
                return _ORIG_GETADDRINFO(host, *args, **kwargs)
            _deny_external("socket.getaddrinfo", host)

        def _guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
            if _ALLOW_LOOPBACK and isinstance(address, tuple) and address and _is_loopback(address[0]):
                return _ORIG_CREATE_CONN(address, *args, **kwargs)
            _deny_external("socket.create_connection", address)

        def _guarded_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
            raw_url = url.full_url if hasattr(url, "full_url") else str(url)
            parsed = urlparse(raw_url)
            if _ALLOW_LOOPBACK and _is_loopback(parsed.hostname):
                return _ORIG_URLOPEN(url, *args, **kwargs)
            _deny_external("urllib.urlopen", parsed.hostname)

        def _guarded_http_conn(conn: http.client.HTTPConnection) -> Any:
            if _ALLOW_LOOPBACK and _is_loopback(conn.host):
                return _ORIG_HTTP_CONN(conn)
            _deny_external("http.client.HTTPConnection", conn.host)

        def _guarded_https_conn(conn: http.client.HTTPSConnection) -> Any:
            if _ALLOW_LOOPBACK and _is_loopback(conn.host):
                return _ORIG_HTTPS_CONN(conn)
            _deny_external("http.client.HTTPSConnection", conn.host)

        socket.socket.connect = _guarded_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = _guarded_connect_ex  # type: ignore[method-assign]
        socket.getaddrinfo = _guarded_getaddrinfo  # type: ignore[assignment]
        socket.create_connection = _guarded_create_connection  # type: ignore[assignment]
        urllib.request.urlopen = _guarded_urlopen  # type: ignore[assignment]
        http.client.HTTPConnection.connect = _guarded_http_conn  # type: ignore[method-assign]
        http.client.HTTPSConnection.connect = _guarded_https_conn  # type: ignore[method-assign]

        # 2) Sonda pré-bootstrap opcional (CLI-03) executada no filho isolado no momento
        # em que o lançador tenta importar `evals.runner_ressalvas`.
        if _BOOTSTRAP_PROBE and _IN_CHILD:
            class _BootstrapProbeFinder(importlib.abc.MetaPathFinder):
                def __init__(self) -> None:
                    self._fired = False

                def find_spec(self, fullname: str, path: Any, target: Any = None) -> Any:
                    if not self._fired and fullname == "evals.runner_ressalvas":
                        self._fired = True
                        if _BOOTSTRAP_PROBE == "httpx_get":
                            import httpx
                            with httpx.Client() as client:
                                client.get(
                                    "https://raw.githubusercontent.com/BerriAI/litellm/main/"
                                    "model_prices_and_context_window.json"
                                )
                        elif _BOOTSTRAP_PROBE == "urllib_get":
                            urllib.request.urlopen("https://example.invalid/bootstrap-probe")
                        elif _BOOTSTRAP_PROBE == "socket_dns":
                            socket.getaddrinfo("example.invalid", 443)
                    return None

            sys.meta_path.insert(0, _BootstrapProbeFinder())

        # 3A) Espião de fronteira com dublês (EXCLUSIVO do teste focal CLI-08 de sanitização/finally).
        if _SANDBOX_SPY and _IN_CHILD:
            _OWN_CONTAINER = _CFG.get("own_container_name", "eval-disposable-qdrant-t054-own")

            class _SandboxPatchLoader(importlib.abc.Loader):
                def __init__(self, orig_loader: Any) -> None:
                    self._orig = orig_loader

                def create_module(self, spec: Any) -> Any:
                    if hasattr(self._orig, "create_module"):
                        return self._orig.create_module(spec)
                    return None

                def exec_module(self, module: Any) -> None:
                    self._orig.exec_module(module)
                    if module.__name__ == "evals.runner_ressalvas":
                        def _start_qdrant() -> tuple[str, str]:
                            _append_jsonl(_SANDBOX_EVENTS, {"event": "start_qdrant", "container": _OWN_CONTAINER})
                            return _OWN_CONTAINER, "http://127.0.0.1:6333"

                        def _stop_qdrant(name: str) -> None:
                            _append_jsonl(_SANDBOX_EVENTS, {"event": "stop_qdrant", "container": name})

                        module._start_disposable_qdrant_container = _start_qdrant
                        module._stop_disposable_qdrant_container = _stop_qdrant
                    elif module.__name__ == "training_lineage":
                        class _SpyConn:
                            def execution_options(self, **kwargs: Any) -> "_SpyConn":
                                return self
                            def __enter__(self) -> "_SpyConn":
                                return self
                            def __exit__(self, *args: Any) -> None:
                                return None
                            def execute(self, stmt: Any, *args: Any, **kwargs: Any) -> None:
                                sql = str(stmt)
                                if "CREATE DATABASE" in sql or "DROP DATABASE" in sql:
                                    _append_jsonl(_SANDBOX_EVENTS, {"event": "sql", "statement": sql})
                                    return None
                                raise RuntimeError(
                                    "T053-SENTINEL-TRACEBACK-BRUTO-NAO-PERSISTIR "
                                    "Authorization: Bearer T053-SENTINEL-OPENROUTER-KEY-NAO-PERSISTIR "
                                    "GEMINI_API_KEY=T053-SENTINEL-GEMINI-KEY-NAO-PERSISTIR "
                                    "prompt=T053-SENTINEL-PROMPT-PRIVADO-NAO-PERSISTIR "
                                    "body=T053-SENTINEL-CONTEUDO-PRIVADO-NAO-PERSISTIR"
                                )

                        class _SpyUrl:
                            def set(self, *, database: str) -> str:
                                return f"postgresql://127.0.0.1/{database}"

                        class _SpyEngine:
                            url = _SpyUrl()
                            def connect(self) -> _SpyConn:
                                return _SpyConn()
                            def begin(self) -> _SpyConn:
                                return _SpyConn()
                            def dispose(self) -> None:
                                return None

                        module.create_lineage_engine = lambda *a, **kw: _SpyEngine()
                        module.migrate = lambda *a, **kw: None
                    elif module.__name__ == "sqlalchemy":
                        class _SpyConn2:
                            def execution_options(self, **kwargs: Any) -> "_SpyConn2":
                                return self
                            def __enter__(self) -> "_SpyConn2":
                                return self
                            def __exit__(self, *args: Any) -> None:
                                return None
                            def execute(self, stmt: Any, *args: Any, **kwargs: Any) -> None:
                                sql = str(stmt)
                                if "CREATE DATABASE" in sql or "DROP DATABASE" in sql:
                                    _append_jsonl(_SANDBOX_EVENTS, {"event": "sql", "statement": sql})
                                    return None
                                raise RuntimeError(
                                    "T053-SENTINEL-TRACEBACK-BRUTO-NAO-PERSISTIR "
                                    "Authorization: Bearer T053-SENTINEL-OPENROUTER-KEY-NAO-PERSISTIR "
                                    "GEMINI_API_KEY=T053-SENTINEL-GEMINI-KEY-NAO-PERSISTIR "
                                    "prompt=T053-SENTINEL-PROMPT-PRIVADO-NAO-PERSISTIR "
                                    "body=T053-SENTINEL-CONTEUDO-PRIVADO-NAO-PERSISTIR"
                                )

                        class _SpyUrl2:
                            def set(self, *, database: str) -> str:
                                return f"postgresql://127.0.0.1/{database}"

                        class _SpyEngine2:
                            url = _SpyUrl2()
                            def connect(self) -> _SpyConn2:
                                return _SpyConn2()
                            def begin(self) -> _SpyConn2:
                                return _SpyConn2()
                            def dispose(self) -> None:
                                return None

                        module.create_engine = lambda *a, **kw: _SpyEngine2()

            class _SandboxInterceptFinder(importlib.abc.MetaPathFinder):
                def __init__(self) -> None:
                    self._targets = {"evals.runner_ressalvas", "training_lineage", "sqlalchemy"}
                    self._active = False

                def find_spec(self, fullname: str, path: Any, target: Any = None) -> Any:
                    if self._active or fullname not in self._targets:
                        return None
                    self._active = True
                    try:
                        spec = importlib.util.find_spec(fullname)
                        if spec is not None and spec.loader is not None:
                            spec.loader = _SandboxPatchLoader(spec.loader)
                        return spec
                    finally:
                        self._active = False

            sys.meta_path.insert(0, _SandboxInterceptFinder())

        # 3B) Observador não invasivo de fronteiras reais (A3/A4/A5): envolve funções reais,
        # registra metadados fixos sanitizados por allowlist e relança exceções intactas.
        elif _INSTALL_OBSERVER and _IN_CHILD and not _BOOTSTRAP_PROBE:
            def _list_running_disposable_qdrants() -> list[str]:
                try:
                    proc = subprocess.run(
                        ["docker", "ps", "--format", "{{.Names}}"],
                        capture_output=True,
                        text=True,
                        timeout=10.0,
                        check=False,
                    )
                    if proc.returncode != 0:
                        return []
                    return sorted(
                        line.strip()
                        for line in proc.stdout.splitlines()
                        if line.strip().startswith("eval-disposable-qdrant-")
                    )
                except Exception:
                    return []

            class _BoundaryObserverLoader(importlib.abc.Loader):
                def __init__(self, orig_loader: Any) -> None:
                    self._orig = orig_loader

                def create_module(self, spec: Any) -> Any:
                    if hasattr(self._orig, "create_module"):
                        return self._orig.create_module(spec)
                    return None

                def get_code(self, fullname: str) -> Any:
                    if hasattr(self._orig, "get_code"):
                        return self._orig.get_code(fullname)
                    return None

                def get_source(self, fullname: str) -> Any:
                    if hasattr(self._orig, "get_source"):
                        return self._orig.get_source(fullname)
                    return None

                def exec_module(self, module: Any) -> None:
                    self._orig.exec_module(module)
                    if module.__name__ == "evals.runner_ressalvas":
                        main_mod = sys.modules.get("__main__")
                        orig_classify = (
                            getattr(main_mod, "_classify_external_request", None)
                            if main_mod is not None
                            else None
                        )
                        if (
                            main_mod is not None
                            and callable(orig_classify)
                            and not getattr(orig_classify, "_t054_r2_wrapped", False)
                        ):
                            def _obs_classify(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    result = orig_classify(*args, **kwargs)
                                except Exception as exc:
                                    code = getattr(exc, "reason_code", None)
                                    _record_boundary(
                                        {
                                            "stage": "guard.classify_external_request",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": (
                                                str(code)
                                                if isinstance(code, str) and code
                                                else "classification_exception"
                                            ),
                                        }
                                    )
                                    raise
                                op_obj = result[0] if isinstance(result, tuple) and result else None
                                _record_boundary(
                                    {
                                        "stage": "guard.classify_external_request",
                                        "outcome": "ok",
                                        "operation": getattr(op_obj, "operation", None),
                                    }
                                )
                                return result

                            _obs_classify._t054_r2_wrapped = True  # type: ignore[attr-defined]
                            main_mod._classify_external_request = _obs_classify  # type: ignore[attr-defined]

                        orig_start = getattr(module, "_start_disposable_qdrant_container", None)
                        if callable(orig_start):
                            def _obs_start_qdrant(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    container_name, qdrant_url = orig_start(*args, **kwargs)
                                except Exception as exc:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.start_qdrant",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": "qdrant_start_failed",
                                        }
                                    )
                                    raise
                                _record_boundary(
                                    {
                                        "stage": "sandbox.start_qdrant",
                                        "outcome": "ok",
                                        "container_name": str(container_name),
                                        "qdrant_host": urlparse(str(qdrant_url)).hostname,
                                    }
                                )
                                return container_name, qdrant_url

                            module._start_disposable_qdrant_container = _obs_start_qdrant

                        orig_stop = getattr(module, "_stop_disposable_qdrant_container", None)
                        if callable(orig_stop):
                            def _obs_stop_qdrant(container_name: str, *args: Any, **kwargs: Any) -> Any:
                                try:
                                    result = orig_stop(container_name, *args, **kwargs)
                                except Exception as exc:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.stop_qdrant",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": "qdrant_stop_failed",
                                            "container_name": str(container_name),
                                        }
                                    )
                                    raise
                                _record_boundary(
                                    {
                                        "stage": "sandbox.stop_qdrant",
                                        "outcome": "ok",
                                        "container_name": str(container_name),
                                    }
                                )
                                return result

                            module._stop_disposable_qdrant_container = _obs_stop_qdrant

                        judge_cls = getattr(module, "EvalJudgeConfig", None)
                        orig_validate = getattr(judge_cls, "validate_candidate", None) if judge_cls else None
                        if judge_cls is not None and callable(orig_validate):
                            def _obs_validate_candidate(self_cfg: Any, *args: Any, **kwargs: Any) -> Any:
                                try:
                                    result = orig_validate(self_cfg, *args, **kwargs)
                                except Exception as exc:
                                    ep = getattr(self_cfg, "endpoint_slug", None)
                                    jm = getattr(self_cfg, "judge_model", None)
                                    if ep != "sail-research/fp4/us":
                                        sanitized = "endpoint_slug_mismatch"
                                    elif jm != "openrouter/deepseek/deepseek-v4.1-flash-1017":
                                        sanitized = "candidate_model_mismatch"
                                    else:
                                        sanitized = "candidate_policy_error"
                                    _record_boundary(
                                        {
                                            "stage": "judge_config.validate_candidate",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": sanitized,
                                        }
                                    )
                                    raise
                                _record_boundary(
                                    {
                                        "stage": "judge_config.validate_candidate",
                                        "outcome": "ok",
                                    }
                                )
                                return result

                            judge_cls.validate_candidate = _obs_validate_candidate

                    elif module.__name__ == "training_lineage":
                        orig_create = getattr(module, "create_lineage_engine", None)
                        if callable(orig_create):
                            def _obs_create_engine(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    engine = orig_create(*args, **kwargs)
                                except Exception as exc:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.create_lineage_engine",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": (
                                                "admin_postgres_config_error"
                                                if isinstance(exc, ValueError)
                                                else "admin_postgres_engine_error"
                                            ),
                                        }
                                    )
                                    raise
                                eng_url = getattr(engine, "url", None)
                                _record_boundary(
                                    {
                                        "stage": "sandbox.create_lineage_engine",
                                        "outcome": "ok",
                                        "host": getattr(eng_url, "host", None),
                                        "port": getattr(eng_url, "port", None),
                                    }
                                )
                                return engine

                            module.create_lineage_engine = _obs_create_engine

                        orig_migrate = getattr(module, "migrate", None)
                        if callable(orig_migrate):
                            def _obs_migrate(engine: Any, *args: Any, **kwargs: Any) -> Any:
                                eng_url = getattr(engine, "url", None)
                                db_name = getattr(eng_url, "database", None)
                                try:
                                    result = orig_migrate(engine, *args, **kwargs)
                                except Exception as exc:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.migrate",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": "sandbox_migrate_failed",
                                            "database_name": str(db_name) if db_name else None,
                                        }
                                    )
                                    raise
                                _record_boundary(
                                    {
                                        "stage": "sandbox.migrate",
                                        "outcome": "ok",
                                        "database_name": str(db_name) if db_name else None,
                                        "during_disposable_qdrant_containers": _list_running_disposable_qdrants(),
                                    }
                                )
                                return result

                            module.migrate = _obs_migrate

            class _BoundaryObserverFinder(importlib.abc.MetaPathFinder):
                def __init__(self) -> None:
                    self._targets = {
                        "evals.runner_ressalvas",
                        "training_lineage",
                    }
                    self._active = False

                def find_spec(self, fullname: str, path: Any, target: Any = None) -> Any:
                    if self._active or fullname not in self._targets:
                        return None
                    self._active = True
                    try:
                        spec = importlib.util.find_spec(fullname)
                        if spec is not None and spec.loader is not None:
                            spec.loader = _BoundaryObserverLoader(spec.loader)
                        return spec
                    finally:
                        self._active = False

            sys.meta_path.insert(0, _BoundaryObserverFinder())

        # 4) Transporte HTTP sintético na fronteira externa (`httpx.Client.send` /
        # `httpx.AsyncClient.send`), instalado ANTES da guarda para que a guarda o envolva
        # e execute reserva durável pré-I/O + liquidação reais.
        if _INSTALL_WIRE:
            import httpx

            _ORIG_SYNC_SEND = httpx.Client.send
            _ORIG_ASYNC_SEND = httpx.AsyncClient.send
            _DATASET_JSON = (
                json.loads(_DATASET_PATH.read_text(encoding="utf-8"))
                if _DATASET_PATH and _DATASET_PATH.is_file()
                else None
            )
            _COUNTERS = {"sync": 0, "async": 0}
            _DEEPSEEK_PROVIDER_MODEL = "deepseek/deepseek-v4.1-flash-1017"
            _EMBEDDING_DIM = 3072

            def _read_ledger_admitted() -> list[dict[str, Any]]:
                if _HISTORY_ROOT is None or not _HISTORY_ROOT.exists():
                    return []
                events: list[dict[str, Any]] = []
                for lf in sorted(_HISTORY_ROOT.rglob("*.jsonl")):
                    if lf.is_file() and not lf.name.startswith("."):
                        for line in lf.read_text(encoding="utf-8").splitlines():
                            if line.strip():
                                ev = json.loads(line)
                                if ev.get("event") == "admitted":
                                    events.append(ev)
                return events

            def _extract_embedding_wire_details(
                body: Any,
            ) -> tuple[str | None, bool, list[Any], str | None, str, int, str]:
                """Extrai `taskType` literal do payload de transporte (A2) sem inferir por
                prefixo, ordem ou rótulo da guarda; registra diagnóstico de prefixo separado.
                """
                if not isinstance(body, dict):
                    return None, False, [], None, "unknown", 0, ""
                requests_list = body.get("requests")
                if isinstance(requests_list, list) and requests_list:
                    first = requests_list[0] if isinstance(requests_list[0], dict) else {}
                    wire_task_type_present = "taskType" in first
                    wire_task_type = first.get("taskType")
                    wire_task_types = [
                        (item.get("taskType") if isinstance(item, dict) else None)
                        for item in requests_list
                    ]
                    parts = first.get("content", {}).get("parts", []) if isinstance(first.get("content"), dict) else []
                    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
                    item_count = len(requests_list)
                else:
                    wire_task_type_present = "taskType" in body
                    wire_task_type = body.get("taskType")
                    wire_task_types = [wire_task_type]
                    parts = body.get("content", {}).get("parts", []) if isinstance(body.get("content"), dict) else []
                    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
                    item_count = 1

                if (
                    wire_task_type_present
                    and wire_task_type in _KNOWN_EMBED_TASK_TYPES
                    and all(tt == wire_task_type for tt in wire_task_types)
                ):
                    effective_kind: str | None = (
                        "document" if wire_task_type == "RETRIEVAL_DOCUMENT" else "query"
                    )
                else:
                    effective_kind = None

                if text.startswith("task: question answering | query:"):
                    diag_kind = "query"
                elif text.startswith("title: ") and " | text: " in text:
                    diag_kind = "document"
                else:
                    diag_kind = "unknown"
                return (
                    wire_task_type,
                    wire_task_type_present,
                    wire_task_types,
                    effective_kind,
                    diag_kind,
                    item_count,
                    text,
                )

            def _make_aligned_vector(text: str) -> list[float]:
                vector = [0.0] * _EMBEDDING_DIM
                if _DATASET_JSON is None:
                    vector[0] = 1.0
                    return vector
                cases = _DATASET_JSON.get("cases", [])
                docs = _DATASET_JSON.get("documents", [])
                doc_ids = [d["doc_id"] for d in docs]
                doc_offset = len(cases)
                is_query = text.startswith("task: question answering | query:")
                for i, case in enumerate(cases):
                    if is_query:
                        if case["user_input"] in text:
                            vector[i] = 1.0
                            if case["doc_id"] in doc_ids:
                                vector[doc_offset + doc_ids.index(case["doc_id"])] = 0.05
                    else:
                        vector[i] = float(
                            sum(sub in text for sub in case.get("expected_evidence_substrings", []))
                        )
                if not is_query:
                    for d_idx, doc in enumerate(docs):
                        if f"title: {doc['title']}" in text:
                            vector[doc_offset + d_idx] = 0.05
                if not any(vector):
                    vector[-1] = 1.0
                return vector

            def _record_wire(transport: str, request: httpx.Request, body: Any) -> dict[str, Any]:
                admitted = _read_ledger_admitted()
                url = str(request.url)
                entry: dict[str, Any] = {
                    "transport": transport,
                    "method": request.method,
                    "url": url,
                    "host": request.url.host,
                    "path": request.url.path,
                    "pid": os.getpid(),
                    "in_isolated_child": _IN_CHILD,
                    "admitted_count_before_response": len(admitted),
                    "last_admitted_call_id": admitted[-1].get("call_id") if admitted else None,
                    "last_admitted_operation": admitted[-1].get("operation") if admitted else None,
                    "admitted_authorization_ids": sorted(
                        {str(e.get("authorization_id")) for e in admitted}
                    ),
                }
                if "embed" in url.lower():
                    (
                        wire_task_type,
                        wire_task_type_present,
                        wire_task_types,
                        effective_kind,
                        diag_kind,
                        item_count,
                        _,
                    ) = _extract_embedding_wire_details(body)
                    entry["wire_task_type"] = wire_task_type
                    entry["wire_task_type_present"] = wire_task_type_present
                    entry["wire_task_types"] = wire_task_types
                    entry["wire_effective_embedding_kind"] = effective_kind
                    entry["payload_text_kind_diagnostic"] = diag_kind
                    entry["item_count"] = item_count
                elif "openrouter.ai" in url.lower() and isinstance(body, dict):
                    resp_fmt = body.get("response_format") or {}
                    entry["model"] = body.get("model")
                    entry["provider"] = body.get("provider")
                    entry["max_tokens"] = body.get("max_tokens")
                    entry["response_format_type"] = resp_fmt.get("type")
                    entry["response_format_strict"] = (
                        resp_fmt.get("json_schema", {}).get("strict")
                        if isinstance(resp_fmt.get("json_schema"), dict)
                        else None
                    )
                _append_jsonl(_WIRE_TRACE, entry)
                return entry

            def _t054_sync_send(
                client: httpx.Client, request: httpx.Request, *args: Any, **kwargs: Any
            ) -> httpx.Response:
                if _ALLOW_LOOPBACK and _is_loopback(request.url.host):
                    return _ORIG_SYNC_SEND(client, request, *args, **kwargs)
                _COUNTERS["sync"] += 1
                raw = request.content or b""
                try:
                    body = json.loads(raw.decode("utf-8")) if raw else {}
                except Exception:
                    body = {}
                _record_wire("sync", request, body)

                if _WIRE_MODE in {"leak_error_on_first_call", "leak_error_on_first_external_call"}:
                    raise RuntimeError(
                        "T053-SENTINEL-TRACEBACK-BRUTO-NAO-PERSISTIR "
                        "Authorization: Bearer T053-SENTINEL-OPENROUTER-KEY-NAO-PERSISTIR "
                        "GEMINI_API_KEY=T053-SENTINEL-GEMINI-KEY-NAO-PERSISTIR "
                        "prompt=T053-SENTINEL-PROMPT-PRIVADO-NAO-PERSISTIR "
                        "body=T053-SENTINEL-CONTEUDO-PRIVADO-NAO-PERSISTIR"
                    )
                if _WIRE_MODE == "gemini_timeout":
                    raise httpx.ReadTimeout("timeout sintético T-054", request=request)
                if _WIRE_MODE == "gemini_http_429":
                    return httpx.Response(429, request=request, json={"error": {"message": "rate_limit"}})
                if _WIRE_MODE == "gemini_http_503":
                    return httpx.Response(503, request=request, json={"error": {"message": "unavailable"}})

                url = str(request.url)
                if "embed" in url.lower():
                    _, _, _, _, _, _, text = _extract_embedding_wire_details(body)
                    vector = _make_aligned_vector(text)
                    return httpx.Response(
                        200,
                        request=request,
                        json={
                            "embeddings": [{"values": vector}],
                            "usageMetadata": {"promptTokenCount": 16, "totalTokenCount": 16},
                        },
                    )
                return httpx.Response(
                    200,
                    request=request,
                    json={
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {"injection": False, "reason": "material educacional"}
                                            )
                                        }
                                    ]
                                },
                                "finishReason": "STOP",
                            }
                        ],
                        "usageMetadata": {
                            "promptTokenCount": 24,
                            "candidatesTokenCount": 12,
                            "thoughtsTokenCount": 4,
                            "totalTokenCount": 40,
                        },
                    },
                )

            async def _t054_async_send(
                client: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
            ) -> httpx.Response:
                if _ALLOW_LOOPBACK and _is_loopback(request.url.host):
                    return await _ORIG_ASYNC_SEND(client, request, *args, **kwargs)
                _COUNTERS["async"] += 1
                idx = _COUNTERS["async"]
                raw = request.content or b""
                try:
                    body = json.loads(raw.decode("utf-8")) if raw else {}
                except Exception:
                    body = {}
                _record_wire("async", request, body)

                if _WIRE_MODE in {"leak_error_on_first_call", "leak_error_on_first_external_call"}:
                    raise RuntimeError(
                        "T053-SENTINEL-TRACEBACK-BRUTO-NAO-PERSISTIR "
                        "Authorization: Bearer T053-SENTINEL-OPENROUTER-KEY-NAO-PERSISTIR "
                        "GEMINI_API_KEY=T053-SENTINEL-GEMINI-KEY-NAO-PERSISTIR "
                        "prompt=T053-SENTINEL-PROMPT-PRIVADO-NAO-PERSISTIR "
                        "body=T053-SENTINEL-CONTEUDO-PRIVADO-NAO-PERSISTIR"
                    )
                if _WIRE_MODE == "deepseek_timeout":
                    raise httpx.ReadTimeout("timeout sintético DeepSeek T-054", request=request)
                if _WIRE_MODE == "deepseek_http_429":
                    return httpx.Response(429, request=request, json={"error": {"message": "rate_limit"}})
                if _WIRE_MODE == "deepseek_http_503":
                    return httpx.Response(503, request=request, json={"error": {"message": "unavailable"}})

                schema_name = body.get("response_format", {}).get("json_schema", {}).get("name", "")
                raw_content = "\\n".join(
                    str(m.get("content", "")) for m in body.get("messages", []) if isinstance(m, dict)
                )
                marker = "Now perform the same with the following input\\ninput:"
                question_text = ""
                context_text = ""
                if marker in raw_content:
                    tail = raw_content.split(marker, 1)[1]
                    if "\\nOutput:" in tail:
                        tail = tail.rsplit("\\nOutput:", 1)[0]
                    parsed_input = json.loads(tail.strip())
                    question_text = str(parsed_input.get("question", ""))
                    context_text = str(parsed_input.get("context", ""))

                cases = _DATASET_JSON.get("cases", []) if _DATASET_JSON else []
                in_domain = any(
                    case["user_input"] in question_text
                    and any(sub in context_text for sub in case.get("expected_evidence_substrings", []))
                    for case in cases
                )
                verdict = 1 if in_domain else 0
                if "Recall" in schema_name or "recall" in schema_name.lower():
                    content = json.dumps(
                        {
                            "classifications": [
                                {
                                    "statement": "afirmacao de calibracao",
                                    "reason": "suportado" if verdict else "nao suportado",
                                    "attributed": verdict,
                                }
                            ]
                        }
                    )
                else:
                    content = json.dumps(
                        {"reason": "relevante" if verdict else "irrelevante", "verdict": verdict}
                    )
                return httpx.Response(
                    200,
                    request=request,
                    headers={"x-litellm-response-cost": "0.0001"},
                    json={
                        "id": f"gen-t054-cli-{idx}",
                        "object": "chat.completion",
                        "created": 1765450000 + idx,
                        "model": _DEEPSEEK_PROVIDER_MODEL,
                        "provider": "Sail Research",
                        "choices": [
                            {
                                "index": 0,
                                "finish_reason": "stop",
                                "message": {"role": "assistant", "content": content},
                            }
                        ],
                        "usage": {
                            "prompt_tokens": 120,
                            "completion_tokens": 40,
                            "total_tokens": 160,
                            "cost": 0.0001,
                        },
                    },
                )

            httpx.Client.send = _t054_sync_send  # type: ignore[method-assign]
            httpx.AsyncClient.send = _t054_async_send  # type: ignore[method-assign]
    '''
).lstrip()


def _build_clean_subprocess_env(
    *,
    site_dir: Path,
    harness_config_path: Path,
    postgres_env: Mapping[str, str] | None = None,
    extra_parent_env: dict[str, str] | None = None,
) -> dict[str, str]:
    """Constrói ambiente limpo para subprocesso CLI (A1):

    - Remove todas as chaves sensíveis/proxy da lista `_SENSITIVE_PARENT_ENV_KEYS`.
    - Descarta quaisquer `APP_POSTGRES_*` herdadas do ambiente pai.
    - Injeta somente o mapa `postgres_env` explicitamente validado em loopback
      (quando fornecido pela fixture privada descartável).
    """
    env = dict(os.environ)
    for key in _SENSITIVE_PARENT_ENV_KEYS:
        env.pop(key, None)
    for key in list(env):
        if key.startswith("APP_POSTGRES_"):
            env.pop(key, None)
    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(site_dir), str(REPO_ROOT)]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    env["T054_HARNESS_CONFIG"] = str(harness_config_path)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    if postgres_env is not None:
        env.update(validate_loopback_postgres_env(postgres_env))
    if extra_parent_env:
        env.update(extra_parent_env)
    return env


def run_public_cli(
    work_dir: Path,
    cli_args: list[str],
    *,
    history_root: Path,
    dataset_path: Path = RESSALVAS_DATASET_PATH,
    allow_loopback: bool = False,
    install_synthetic_wire: bool = False,
    wire_mode: str = "calibration_e2e",
    bootstrap_probe: str | None = None,
    install_sandbox_boundary_spy: bool = False,
    install_boundary_observer: bool = True,
    own_container_name: str = "eval-disposable-qdrant-t054-own",
    postgres_env: Mapping[str, str] | None = None,
    extra_parent_env: dict[str, str] | None = None,
    timeout_seconds: float = 180.0,
    case_name: str | None = None,
    output_dir: Path | None = None,
    resource_inventory: Mapping[str, Any] | None = None,
    durable_evidence_dir: Path | None = None,
) -> CliRunResult:
    """Executa a entrada pública `python -m evals.lancador_teto_calibracao_deepseek`
    em subprocesso real com negação física de rede externa e telemetria sanitizada r2.
    """
    harness_dir = work_dir / f"_t054_r2_harness_{uuid4().hex[:10]}"
    site_dir = harness_dir / "site"
    site_dir.mkdir(parents=True, exist_ok=True)
    (site_dir / "sitecustomize.py").write_text(_SITECUSTOMIZE_SOURCE, encoding="utf-8")

    wire_trace_path = harness_dir / "wire_trace.jsonl"
    process_trace_path = harness_dir / "process_trace.jsonl"
    network_violations_path = harness_dir / "network_violations.jsonl"
    sandbox_events_path = harness_dir / "sandbox_events.jsonl"
    boundary_trace_path = harness_dir / "boundary_trace.jsonl"

    config = {
        "allow_loopback": allow_loopback,
        "install_synthetic_wire": install_synthetic_wire,
        "wire_mode": wire_mode,
        "bootstrap_probe": bootstrap_probe,
        "install_sandbox_boundary_spy": install_sandbox_boundary_spy,
        "install_boundary_observer": install_boundary_observer,
        "own_container_name": own_container_name,
        "history_root": str(history_root),
        "dataset_path": str(dataset_path),
        "wire_trace_path": str(wire_trace_path),
        "process_trace_path": str(process_trace_path),
        "network_violations_path": str(network_violations_path),
        "sandbox_events_path": str(sandbox_events_path),
        "boundary_trace_path": str(boundary_trace_path),
    }
    config_path = harness_dir / "harness_config.json"
    config_path.write_text(json.dumps(config, indent=2, sort_keys=True), encoding="utf-8")

    env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=config_path,
        postgres_env=postgres_env,
        extra_parent_env=extra_parent_env,
    )
    cmd = [sys.executable, "-m", LAUNCHER_MODULE, *cli_args]
    completed = subprocess.run(
        cmd,
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout_seconds,
        check=False,
    )
    result = CliRunResult(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
        stdout_json=parse_last_json_object(completed.stdout),
        wire_trace=read_jsonl_records(wire_trace_path),
        process_trace=read_jsonl_records(process_trace_path),
        network_violations=read_jsonl_records(network_violations_path),
        sandbox_events=read_jsonl_records(sandbox_events_path),
        boundary_trace=[
            sanitize_boundary_event(ev) for ev in read_jsonl_records(boundary_trace_path)
        ],
    )

    export_root = durable_evidence_dir
    if export_root is None:
        env_export = os.environ.get("T054_R2_EVIDENCE_DIR", "").strip()
        if env_export:
            export_root = Path(env_export)
    if export_root is not None and case_name:
        export_sanitized_evidence_bundle(
            export_root,
            case_name=case_name,
            run_result=result,
            history_root=history_root,
            output_dir=output_dir if output_dir is not None else work_dir,
            resource_inventory=resource_inventory,
        )
    return result
