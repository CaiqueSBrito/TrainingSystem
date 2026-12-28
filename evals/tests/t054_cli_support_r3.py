"""Suporte exclusivo de teste revisado (r3) para T-054 — correções integrais A1–A5.

AVISO DE GOVERNANÇA:
- Versão nova `t054_cli_support_r3.py` preservando integralmente os arquivos
  históricos r2 (`t054_cli_support_r2.py`) e G3 v1 (`t054_cli_support.py`).
- Imports próprios exclusivos de `t053_financeiro_fixtures` e `t054_postgres_support_r3`.
- Nenhuma chamada de rede, Docker, leitura de `.env` ou importação de SDK externo
  ocorre no tempo de importação deste módulo (seguro para `pytest --collect-only`).
- Correções integrais A1–A5 exclusivamente em suporte de teste:
  - A1: `cwd` privado vazio sem `.env` real; precedência absoluta da injeção
    `APP_POSTGRES_*` validada em loopback após despoisoning; despoisoning e
    fixação uniforme do daemon Docker local verificado.
  - A2: extração e oráculo de `wire_task_type` com validação estrita de tipo,
    forma e cardinalidade (sem `TypeError` em lista/objeto JSON e sem aceitar
    presença/lote omitidos ou parciais).
  - A3: observador de fronteira envolve `EvalJudgeConfig.from_mapping` pré-bootstrap
    reconhecendo classe e motivo fixo literal sem inventar estágio nem registrar
    mensagem bruta.
  - A4: inventário `during` real de Docker (ID/nome/imagem/estado) e bancos PG
    capturado durante `sandbox.migrate`; sinal fixo de injeção de falha externa;
    encerramento do grupo de processos (pai e filhos) em timeout com captura de
    evidência parcial e limpeza somente do container próprio identificado.
  - A5: observador nunca altera resultado ou exceção original (falhas de escrita
    registradas separadamente em `observer_errors`, nunca convertendo ausência de
    prova em sucesso); exportação durável após teardown e oráculos (`T054_R3_EVIDENCE_DIR`)
    com schema e valores sanitizados por artefato, URL sem segredo/query/userinfo,
    sem copiar ledger/manifesto/relatório brutos e distinguindo status da CLI do
    status do oráculo pytest.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import textwrap
from typing import Any
from urllib.parse import urlparse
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
from evals.tests.t054_postgres_support_r3 import (
    ADMIN_POSTGRES_ENV_KEYS,
    BlockedInfrastructureError,
    DOCKER_DAEMON_ENV_KEYS,
    extract_docker_env_overrides,
    is_loopback_host,
    validate_loopback_postgres_env,
)

__all__ = [
    "ADMIN_POSTGRES_ENV_KEYS",
    "ALLOWED_BOUNDARY_EVENT_KEYS",
    "AUTHORIZATION_ID",
    "BlockedInfrastructureError",
    "CAP_USD",
    "CONTENT_SENTINEL",
    "CliRunResult",
    "DEEPSEEK_ENDPOINT",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_POLICY",
    "DEEPSEEK_PROVIDER_MODEL",
    "DOCKER_DAEMON_ENV_KEYS",
    "EMBEDDING_DIM",
    "EvidenceExportScope",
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
    "evidence_export_scope",
    "export_sanitized_evidence_bundle",
    "parse_last_json_object",
    "read_all_artifacts_text",
    "read_jsonl_records",
    "run_public_cli",
    "sanitize_boundary_event",
    "sanitize_calibration_report_payload",
    "sanitize_ledger_event",
    "sanitize_manifest_payload",
    "sanitize_network_violation",
    "sanitize_process_record",
    "sanitize_resource_inventory",
    "sanitize_sandbox_event",
    "sanitize_url_no_secrets",
    "sanitize_wire_record",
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
    }
)

_ALLOWED_BOUNDARY_OUTCOMES = frozenset({"ok", "exception", "injected"})
_SAFE_IDENT_RE = re.compile(r"^[A-Za-z0-9._:/-]{1,160}$")
_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9._:\[\]-]{1,160}$")
_SAFE_DECIMAL_RE = re.compile(r"^-?[0-9]+(\.[0-9]+)?$")
_SAFE_ISO_UTC_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.+-Z]+$")
_SAFE_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_SAFE_SQL_OP_RE = re.compile(r'^(CREATE|DROP)\s+DATABASE\s+(?:IF\s+EXISTS\s+)?"?([a-zA-Z0-9_]+)"?')

_SENSITIVE_MARKERS_LOWER = (
    "authorization:",
    "bearer ",
    "traceback (most recent call last)",
    "gemini_api_key=",
    "openrouter_api_key=",
    "app_postgres_password=",
    "pgpassword=",
    "postgresql://",
    "postgres://",
    "?key=",
    "&key=",
    "api_key=",
)

_STATIC_SECRET_SENTINELS = (
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    CONTENT_SENTINEL,
    PROMPT_SENTINEL,
    TRACEBACK_SENTINEL,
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
    during_inventory: dict[str, Any] | None = None
    observer_errors: list[dict[str, Any]] = field(default_factory=list)
    timed_out: bool = False
    timeout_cleanup: dict[str, Any] | None = None
    private_cwd: Path | None = None


def read_jsonl_records(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def read_json_object(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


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


def _contains_sensitive_text(value: str, extra_secrets: Sequence[str] = ()) -> bool:
    for sentinel in (*_STATIC_SECRET_SENTINELS, *extra_secrets):
        if sentinel and sentinel in value:
            return True
    lower = value.lower()
    if any(marker in lower for marker in _SENSITIVE_MARKERS_LOWER):
        return True
    if "://" in value and "@" in value.split("/", 3)[2] if len(value.split("/", 3)) >= 3 else False:
        return True
    return False


def _sanitize_str(
    value: Any,
    *,
    extra_secrets: Sequence[str] = (),
    allowed_values: frozenset[str] | None = None,
    pattern: re.Pattern[str] | None = None,
    max_len: int = 160,
) -> str | None:
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if _contains_sensitive_text(trimmed, extra_secrets):
        return "[REDACTED_SENSITIVE]"
    if allowed_values is not None and trimmed not in allowed_values:
        return "[REDACTED_INVALID_ENUM]"
    if len(trimmed) > max_len:
        return "[REDACTED_LENGTH]"
    if pattern is not None and not pattern.fullmatch(trimmed):
        return "[REDACTED_FORMAT]"
    return trimmed


def sanitize_url_no_secrets(
    raw_url: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> str | None:
    """Normaliza URL removendo userinfo, query, params e fragment; redacta se houver segredo."""
    if not isinstance(raw_url, str) or not raw_url.strip():
        return None
    parsed = urlparse(raw_url.strip())
    scheme = (parsed.scheme or "").lower()
    hostname = (parsed.hostname or "").strip()
    if scheme not in {"http", "https"} or not hostname:
        return "[REDACTED_URL]"
    if _contains_sensitive_text(hostname, extra_secrets) or not _SAFE_HOST_RE.fullmatch(hostname):
        return "[REDACTED_SENSITIVE]"
    try:
        port = parsed.port
    except ValueError:
        port = None
    path = parsed.path or ""
    if _contains_sensitive_text(path, extra_secrets):
        return f"{scheme}://{hostname}{f':{port}' if port else ''}/[REDACTED_PATH]"
    safe_path = path if len(path) <= 240 and not any(ch in path for ch in ("\n", "\r", " ", "?")) else "/[REDACTED_PATH]"
    return f"{scheme}://{hostname}{f':{port}' if port else ''}{safe_path}"


def sanitize_boundary_event(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Filtra evento de fronteira por allowlist estrita de chaves E valores (A5)."""
    clean: dict[str, Any] = {}
    if not isinstance(raw, Mapping):
        return clean

    for key in sorted(ALLOWED_BOUNDARY_EVENT_KEYS):
        if key not in raw:
            continue
        val = raw[key]
        if val is None:
            clean[key] = None
        elif key in {"pid", "port"}:
            if isinstance(val, int) and not isinstance(val, bool):
                clean[key] = val
        elif key == "in_isolated_child":
            if isinstance(val, bool):
                clean[key] = val
        elif key == "outcome":
            clean[key] = _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_BOUNDARY_OUTCOMES,
            )
        elif key in {"host", "qdrant_host"}:
            clean[key] = _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                pattern=_SAFE_HOST_RE,
            )
        else:
            clean[key] = _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            )
    return clean


def sanitize_wire_record(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta registro de transporte HTTP por schema estrito sem query/userinfo/payload livre."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "transport" in raw:
        clean["transport"] = _sanitize_str(
            raw.get("transport"),
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"sync", "async"}),
        )
    if "method" in raw:
        clean["method"] = _sanitize_str(
            raw.get("method"),
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD"}),
        )
    if "url" in raw:
        clean["url"] = sanitize_url_no_secrets(raw.get("url"), extra_secrets=extra_secrets)
    if "host" in raw:
        clean["host"] = _sanitize_str(
            raw.get("host"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_HOST_RE,
        )
    if "path" in raw:
        raw_path = raw.get("path")
        if isinstance(raw_path, str):
            path_no_q = raw_path.split("?", 1)[0].split("#", 1)[0]
            clean["path"] = (
                "[REDACTED_SENSITIVE]"
                if _contains_sensitive_text(path_no_q, extra_secrets)
                else path_no_q[:240]
            )
    for int_key in ("pid", "admitted_count_before_response", "item_count", "max_tokens"):
        if int_key in raw:
            val = raw.get(int_key)
            if isinstance(val, int) and not isinstance(val, bool):
                clean[int_key] = val
    for bool_key in ("in_isolated_child", "wire_task_type_present", "response_format_strict"):
        if bool_key in raw:
            val = raw.get(bool_key)
            if isinstance(val, bool):
                clean[bool_key] = val
            elif val is None:
                clean[bool_key] = None
    for ident_key in (
        "last_admitted_call_id",
        "last_admitted_operation",
        "wire_effective_embedding_kind",
        "payload_text_kind_diagnostic",
        "model",
        "response_format_type",
    ):
        if ident_key in raw:
            val = raw.get(ident_key)
            clean[ident_key] = (
                None
                if val is None
                else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
            )
    if "admitted_authorization_ids" in raw and isinstance(raw.get("admitted_authorization_ids"), list):
        clean["admitted_authorization_ids"] = [
            s
            for item in raw["admitted_authorization_ids"]
            if (s := _sanitize_str(item, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)) is not None
        ]
    if "wire_task_type" in raw:
        wtt = raw.get("wire_task_type")
        if wtt is None:
            clean["wire_task_type"] = None
        elif isinstance(wtt, str):
            clean["wire_task_type"] = _sanitize_str(wtt, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
        else:
            clean["wire_task_type"] = f"[NON_STRING:{type(wtt).__name__}]"
    if "wire_task_types" in raw and isinstance(raw.get("wire_task_types"), list):
        sanitized_list: list[Any] = []
        for item in raw["wire_task_types"]:
            if item is None:
                sanitized_list.append(None)
            elif isinstance(item, str):
                sanitized_list.append(_sanitize_str(item, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE))
            else:
                sanitized_list.append(f"[NON_STRING:{type(item).__name__}]")
        clean["wire_task_types"] = sanitized_list
    if "provider" in raw and isinstance(raw.get("provider"), Mapping):
        prov = raw["provider"]
        clean_prov: dict[str, Any] = {}
        for list_k in ("only", "order"):
            if list_k in prov and isinstance(prov[list_k], list):
                clean_prov[list_k] = [
                    s
                    for elem in prov[list_k]
                    if (s := _sanitize_str(elem, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)) is not None
                ]
        for bool_k in ("allow_fallbacks", "zdr", "require_parameters"):
            if bool_k in prov and isinstance(prov[bool_k], bool):
                clean_prov[bool_k] = prov[bool_k]
        if "data_collection" in prov:
            clean_prov["data_collection"] = _sanitize_str(
                prov.get("data_collection"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            )
        clean["provider"] = clean_prov
    return clean


def sanitize_process_record(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta registro de processo com presença booleana de PG e chaves enumeradas apenas."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "phase" in raw:
        clean["phase"] = _sanitize_str(
            raw.get("phase"),
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"startup", "exit"}),
        )
    for int_k in ("pid", "ppid"):
        val = raw.get(int_k)
        if isinstance(val, int) and not isinstance(val, bool):
            clean[int_k] = val
    for bool_k in ("in_isolated_child", "runner_imported", "cwd_has_dotenv"):
        val = raw.get(bool_k)
        if isinstance(val, bool):
            clean[bool_k] = val
    if isinstance(raw.get("present_sensitive_env_keys"), list):
        clean["present_sensitive_env_keys"] = [
            k
            for k in raw["present_sensitive_env_keys"]
            if isinstance(k, str) and k in _SENSITIVE_PARENT_ENV_KEYS
        ]
    if isinstance(raw.get("admin_postgres_env_presence"), Mapping):
        clean["admin_postgres_env_presence"] = {
            k: bool(raw["admin_postgres_env_presence"].get(k))
            for k in ADMIN_POSTGRES_ENV_KEYS
        }
    if "litellm_local_model_cost_map" in raw:
        val = raw.get("litellm_local_model_cost_map")
        clean["litellm_local_model_cost_map"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=frozenset({"True", "False", "1", "0"}))
        )
    return clean


def sanitize_network_violation(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta violação de rede física garantindo `target` sem query/userinfo/segredos."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "kind" in raw:
        clean["kind"] = _sanitize_str(
            raw.get("kind"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_IDENT_RE,
        )
    if "target" in raw:
        clean["target"] = _sanitize_str(
            raw.get("target"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_HOST_RE,
        )
    if isinstance(raw.get("pid"), int) and not isinstance(raw.get("pid"), bool):
        clean["pid"] = raw["pid"]
    if isinstance(raw.get("in_isolated_child"), bool):
        clean["in_isolated_child"] = raw["in_isolated_child"]
    return clean


def sanitize_sandbox_event(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta eventos do espião focal de sandbox sem copiar SQL arbitrário ou segredos."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "event" in raw:
        clean["event"] = _sanitize_str(
            raw.get("event"),
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"start_qdrant", "stop_qdrant", "sql"}),
        )
    if "container" in raw:
        clean["container"] = _sanitize_str(
            raw.get("container"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_IDENT_RE,
        )
    if "statement" in raw and isinstance(raw.get("statement"), str):
        match = _SAFE_SQL_OP_RE.match(raw["statement"].strip())
        if match and not _contains_sensitive_text(raw["statement"], extra_secrets):
            clean["statement_kind"] = f"{match.group(1)} DATABASE {match.group(2)}"
        else:
            clean["statement_kind"] = "[REDACTED_SQL]"
    return clean


def sanitize_manifest_payload(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta manifesto `t053-sanitized-manifest-v1` por schema fixo (nunca cópia bruta)."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    for ident_k in ("schema", "authorization_id", "run_id", "mode", "status", "reason_code", "unit"):
        if ident_k in raw:
            val = raw.get(ident_k)
            clean[ident_k] = (
                None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
            )
    for dec_k in ("budget_cap_usd", "charged_usd", "actual_usd", "retained_usd"):
        if dec_k in raw:
            val = raw.get(dec_k)
            clean[dec_k] = (
                None if val is None else _sanitize_str(str(val), extra_secrets=extra_secrets, pattern=_SAFE_DECIMAL_RE)
            )
    if "timestamp_utc" in raw:
        clean["timestamp_utc"] = _sanitize_str(
            raw.get("timestamp_utc"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_ISO_UTC_RE,
        )
    if isinstance(raw.get("pricing_table"), Mapping):
        pt = raw["pricing_table"]
        clean["pricing_table"] = {
            "source": _sanitize_str(pt.get("source"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "captured_at_utc": _sanitize_str(pt.get("captured_at_utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE),
            "valid_until_utc": _sanitize_str(pt.get("valid_until_utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE),
            "sha256": _sanitize_str(pt.get("sha256"), extra_secrets=extra_secrets, pattern=_SAFE_SHA256_RE),
            "currency": _sanitize_str(pt.get("currency"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
        }
    if isinstance(raw.get("calls_by_operation"), Mapping):
        clean["calls_by_operation"] = {
            k: v
            for k, v in sorted(raw["calls_by_operation"].items())
            if isinstance(k, str)
            and _SAFE_IDENT_RE.fullmatch(k)
            and not _contains_sensitive_text(k, extra_secrets)
            and isinstance(v, int)
            and not isinstance(v, bool)
        }
    return clean


def sanitize_calibration_report_payload(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta resumo sanitizado de `calibration-report.json` (sem prompts/respostas/segredos)."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    for ident_k in ("status", "protocol_version"):
        if ident_k in raw:
            clean[ident_k] = _sanitize_str(raw.get(ident_k), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
    if "dataset_sha256" in raw:
        clean["dataset_sha256"] = _sanitize_str(
            raw.get("dataset_sha256"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_SHA256_RE,
        )
    for bool_k in ("positive_controls_passed", "negative_controls_passed"):
        if bool_k in raw and isinstance(raw.get(bool_k), bool):
            clean[bool_k] = raw[bool_k]
    for list_k, count_k in (
        ("positive_controls", "positive_controls_count"),
        ("negative_controls", "negative_controls_count"),
        ("cases", "cases_count"),
    ):
        if isinstance(raw.get(list_k), list):
            clean[count_k] = len(raw[list_k])
    return clean


def sanitize_ledger_event(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta evento de ledger por schema estrito (nunca cópia bruta)."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    for ident_k in (
        "event",
        "authorization_id",
        "run_id",
        "call_id",
        "operation",
        "provider",
        "unit",
        "reason_code",
    ):
        if ident_k in raw:
            val = raw.get(ident_k)
            clean[ident_k] = (
                None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
            )
    for dec_k in (
        "reserved_usd",
        "actual_usd",
        "released_usd",
        "retained_usd",
        "charged_usd",
        "cumulative_charged_usd",
        "cumulative_actual_usd",
        "cumulative_retained_usd",
    ):
        if dec_k in raw:
            val = raw.get(dec_k)
            clean[dec_k] = (
                None if val is None else _sanitize_str(str(val), extra_secrets=extra_secrets, pattern=_SAFE_DECIMAL_RE)
            )
    if "pricing_hypothesis_invalidated" in raw and isinstance(raw.get("pricing_hypothesis_invalidated"), bool):
        clean["pricing_hypothesis_invalidated"] = raw["pricing_hypothesis_invalidated"]
    if "utc" in raw:
        clean["utc"] = _sanitize_str(raw.get("utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE)
    return clean


def _sanitize_docker_list(
    items: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> list[dict[str, str]]:
    if not isinstance(items, list):
        return []
    out: list[dict[str, str]] = []
    for item in items:
        if not isinstance(item, Mapping):
            continue
        out.append(
            {
                "id": _sanitize_str(item.get("id"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE) or "",
                "name": _sanitize_str(item.get("name"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE) or "",
                "image": _sanitize_str(item.get("image"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE) or "",
                "state": _sanitize_str(item.get("state"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE) or "",
            }
        )
    return out


def _sanitize_str_list(items: Any, *, extra_secrets: Sequence[str] = ()) -> list[str]:
    if not isinstance(items, list):
        return []
    return [
        s
        for item in items
        if (s := _sanitize_str(item, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)) is not None
    ]


def sanitize_resource_inventory(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta inventário de recursos antes/durante/depois/pós-fixture sem credenciais/valores livres."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if isinstance(raw.get("private_postgres_admin"), Mapping):
        pg = raw["private_postgres_admin"]
        pg_clean: dict[str, Any] = {
            "container_name": _sanitize_str(pg.get("container_name"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "container_id": _sanitize_str(pg.get("container_id"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "image": _sanitize_str(pg.get("image"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "host": _sanitize_str(pg.get("host"), extra_secrets=extra_secrets, pattern=_SAFE_HOST_RE),
            "database": _sanitize_str(pg.get("database"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
        }
        if isinstance(pg.get("port"), int) and not isinstance(pg.get("port"), bool):
            pg_clean["port"] = pg["port"]
        if isinstance(pg.get("daemon"), Mapping):
            pg_clean["daemon"] = {
                k: _sanitize_str(v, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
                for k, v in sorted(pg["daemon"].items())
                if k in {"daemon_id_prefix", "server_version", "docker_host_scheme", "docker_host_is_local"}
            }
        clean["private_postgres_admin"] = pg_clean

    if isinstance(raw.get("sentinels"), Mapping):
        sent = raw["sentinels"]
        sent_clean: dict[str, Any] = {
            "sentinel_db": _sanitize_str(sent.get("sentinel_db"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "sentinel_qdrant_container": _sanitize_str(sent.get("sentinel_qdrant_container"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            "sentinel_qdrant_id": _sanitize_str(sent.get("sentinel_qdrant_id"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
        }
        if isinstance(sent.get("sentinel_qdrant_port"), int) and not isinstance(sent.get("sentinel_qdrant_port"), bool):
            sent_clean["sentinel_qdrant_port"] = sent["sentinel_qdrant_port"]
        clean["sentinels"] = sent_clean

    if isinstance(raw.get("observed_sandbox"), Mapping):
        obs = raw["observed_sandbox"]
        clean["observed_sandbox"] = {
            "qdrant_container_created_and_removed": _sanitize_str(
                obs.get("qdrant_container_created_and_removed"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            ),
            "qdrant_container_id_during": _sanitize_str(
                obs.get("qdrant_container_id_during"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            ),
            "postgres_db_created_and_removed": _sanitize_str(
                obs.get("postgres_db_created_and_removed"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            ),
            "sentinel_qdrant_present_during": bool(obs.get("sentinel_qdrant_present_during")),
            "sentinel_db_present_during": bool(obs.get("sentinel_db_present_during")),
        }

    for key in ("docker_before", "docker_during", "docker_after", "docker_after_fixture"):
        if key in raw:
            clean[key] = _sanitize_docker_list(raw.get(key), extra_secrets=extra_secrets)

    for key in ("pg_dbs_before", "pg_dbs_during", "pg_dbs_after", "pg_dbs_after_fixture"):
        if key in raw:
            clean[key] = _sanitize_str_list(raw.get(key), extra_secrets=extra_secrets)

    if isinstance(raw.get("fixture_cleanup"), Mapping):
        fc = raw["fixture_cleanup"]
        clean["fixture_cleanup"] = {
            "sentinel_qdrant_container": _sanitize_str(
                fc.get("sentinel_qdrant_container"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            ),
            "sentinel_qdrant_absent_after_fixture": bool(fc.get("sentinel_qdrant_absent_after_fixture")),
            "sentinel_db": _sanitize_str(
                fc.get("sentinel_db"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_IDENT_RE,
            ),
            "sentinel_db_absent_after_fixture": bool(fc.get("sentinel_db_absent_after_fixture")),
            "cleanup_errors": _sanitize_str_list(fc.get("cleanup_errors"), extra_secrets=extra_secrets),
        }
    return clean


def classify_effective_embedding_observations(
    observations: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Oráculo estrito A2: classifica embeddings EXCLUSIVAMENTE por `wire_task_type` literal,
    validando tipo, presença explícita e cardinalidade do lote de ponta a ponta.

    Regras:
    - Nunca levanta `TypeError` para JSON malformado (lista/objeto/bool/int): falha
      explicitamente com `AssertionError("Bloqueado (A2 ...")`.
    - Exige `wire_task_type_present` explicitamente presente e `True` (booleano).
    - Exige `item_count` inteiro >= 1 e `wire_task_types` lista com `len == item_count`,
      todos iguais ao `wire_task_type` literal conhecido (`RETRIEVAL_DOCUMENT` ou `RETRIEVAL_QUERY`).
    - Exige correspondência estrita com `payload_text_kind_diagnostic` e `last_admitted_operation`.
    """
    doc_obs: list[dict[str, Any]] = []
    query_obs: list[dict[str, Any]] = []
    for idx, obs in enumerate(observations, start=1):
        if not isinstance(obs, Mapping):
            raise AssertionError(
                f"Bloqueado (A2 — observação de embedding malformada): "
                f"observação #{idx} não é mapeamento (tipo={type(obs).__name__})."
            )
        if obs.get("wire_payload_malformed") is True:
            raise AssertionError(
                f"Bloqueado (A2 — payload de embedding malformado no transporte): "
                f"observação #{idx} marcada como malformada."
            )
        if "wire_task_type" not in obs or "wire_task_type_present" not in obs:
            raise AssertionError(
                f"Bloqueado (A2 — identidade efetiva de embeddings não comprovada): "
                f"observação #{idx} sem campos obrigatórios `wire_task_type` e `wire_task_type_present`."
            )
        wire_tt_present = obs.get("wire_task_type_present")
        if not isinstance(wire_tt_present, bool) or not wire_tt_present:
            raise AssertionError(
                f"Bloqueado (A2 — identidade efetiva de embeddings não comprovada): "
                f"observação #{idx} com wire_task_type_present inválido/falso ({type(wire_tt_present).__name__})."
            )
        wire_tt = obs.get("wire_task_type")
        if not isinstance(wire_tt, str) or wire_tt not in KNOWN_EMBEDDING_TASK_TYPES:
            raise AssertionError(
                f"Bloqueado (A2 — identidade efetiva de embeddings não comprovada): "
                f"observação #{idx} no fio sem `taskType` literal conhecido "
                f"({sorted(KNOWN_EMBEDDING_TASK_TYPES)}); tipo_observado={type(wire_tt).__name__}, "
                f"payload_text_kind_diagnostic={obs.get('payload_text_kind_diagnostic')!r}. "
                "Prefixo textual e rótulo do ledger não substituem identidade efetiva."
            )
        item_count = obs.get("item_count")
        if not isinstance(item_count, int) or isinstance(item_count, bool) or item_count < 1:
            raise AssertionError(
                f"Bloqueado (A2 — cardinalidade de embedding inválida): "
                f"observação #{idx} com item_count inválido ({type(item_count).__name__})."
            )
        if "wire_task_types" not in obs or not isinstance(obs.get("wire_task_types"), list):
            raise AssertionError(
                f"Bloqueado (A2 — lote de embeddings sem `wire_task_types` explícito): "
                f"observação #{idx} omitiu lista `wire_task_types`."
            )
        batch_types = obs["wire_task_types"]
        if len(batch_types) != item_count:
            raise AssertionError(
                f"Bloqueado (A2 — cardinalidade divergente no lote de embeddings): "
                f"observação #{idx} apresentou len(wire_task_types)={len(batch_types)} != item_count={item_count}."
            )
        if any(not isinstance(tt, str) or tt != wire_tt for tt in batch_types):
            raise AssertionError(
                f"Bloqueado (A2 — lote de embeddings parcial, malformado ou heterogêneo): "
                f"observação #{idx} contém item sem `taskType` literal homogêneo."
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
    run_result: CliRunResult | None,
    history_root: Path,
    output_dir: Path,
    resource_inventory: Mapping[str, Any] | None = None,
    oracle_outcome: str = "Nao_avaliado",
    oracle_failure_class: str | None = None,
    extra_secrets: Sequence[str] = (),
) -> Path:
    """Exporta evidências sanitizadas por schema fixo por artefato (nunca cópia bruta)."""
    safe_case = "".join(ch if (ch.isalnum() or ch in "-_.") else "_" for ch in case_name).strip("_")
    case_dir = target_dir / (safe_case or "case")
    case_dir.mkdir(parents=True, exist_ok=True)

    def _write_jsonl(filename: str, rows: Sequence[Mapping[str, Any]]) -> None:
        lines = [json.dumps(dict(r), sort_keys=True, ensure_ascii=False) for r in rows]
        (case_dir / filename).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    proc_rows = (
        [sanitize_process_record(r, extra_secrets=extra_secrets) for r in run_result.process_trace]
        if run_result is not None
        else []
    )
    wire_rows = (
        [sanitize_wire_record(r, extra_secrets=extra_secrets) for r in run_result.wire_trace]
        if run_result is not None
        else []
    )
    boundary_rows = (
        [sanitize_boundary_event(r, extra_secrets=extra_secrets) for r in run_result.boundary_trace]
        if run_result is not None
        else []
    )
    net_rows = (
        [sanitize_network_violation(r, extra_secrets=extra_secrets) for r in run_result.network_violations]
        if run_result is not None
        else []
    )
    sandbox_rows = (
        [sanitize_sandbox_event(r, extra_secrets=extra_secrets) for r in run_result.sandbox_events]
        if run_result is not None
        else []
    )
    obs_err_rows = (
        [
            {
                "stage": _sanitize_str(e.get("stage"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
                "error_class": _sanitize_str(e.get("error_class"), extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE),
            }
            for e in run_result.observer_errors
            if isinstance(e, Mapping)
        ]
        if run_result is not None
        else []
    )

    _write_jsonl("process_trace.jsonl", proc_rows)
    _write_jsonl("wire_trace.jsonl", wire_rows)
    _write_jsonl("boundary_trace.jsonl", boundary_rows)
    _write_jsonl("network_violations.jsonl", net_rows)
    _write_jsonl("sandbox_events.jsonl", sandbox_rows)
    _write_jsonl("observer_errors.jsonl", obs_err_rows)

    has_calibration_report = False
    if output_dir.is_dir():
        for manifest_file in sorted(output_dir.glob("*manifest*.json")):
            if manifest_file.is_file():
                parsed_manifest = read_json_object(manifest_file)
                if parsed_manifest is not None:
                    sanitized_manifest = sanitize_manifest_payload(
                        parsed_manifest, extra_secrets=extra_secrets
                    )
                    (case_dir / manifest_file.name).write_text(
                        json.dumps(sanitized_manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                    )
        calib_file = output_dir / "calibration-report.json"
        if calib_file.is_file():
            parsed_calib = read_json_object(calib_file)
            if parsed_calib is not None:
                has_calibration_report = True
                sanitized_calib = sanitize_calibration_report_payload(
                    parsed_calib, extra_secrets=extra_secrets
                )
                (case_dir / "calibration_report_sanitized.json").write_text(
                    json.dumps(sanitized_calib, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                    encoding="utf-8",
                )

    sanitized_ledger_rows: list[dict[str, Any]] = []
    if history_root.is_dir():
        for ledger_file in sorted(history_root.rglob("*.jsonl")):
            if ledger_file.is_file() and not ledger_file.name.startswith("."):
                for line in ledger_file.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        try:
                            raw_ev = json.loads(line)
                        except json.JSONDecodeError:
                            continue
                        if isinstance(raw_ev, Mapping):
                            sanitized_ledger_rows.append(
                                sanitize_ledger_event(raw_ev, extra_secrets=extra_secrets)
                            )
    if sanitized_ledger_rows:
        _write_jsonl("ledger.jsonl", sanitized_ledger_rows)

    if resource_inventory is not None:
        sanitized_inv = sanitize_resource_inventory(
            resource_inventory, extra_secrets=extra_secrets
        )
        (case_dir / "resource_inventory.json").write_text(
            json.dumps(sanitized_inv, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    cli_status = (
        _sanitize_str(
            run_result.stdout_json.get("status"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_IDENT_RE,
        )
        if run_result is not None and isinstance(run_result.stdout_json, Mapping)
        else None
    )
    cli_reason = (
        _sanitize_str(
            run_result.stdout_json.get("reason_code"),
            extra_secrets=extra_secrets,
            pattern=_SAFE_IDENT_RE,
        )
        if run_result is not None and isinstance(run_result.stdout_json, Mapping)
        else None
    )
    summary_payload: dict[str, Any] = {
        "schema": "t054-r3-evidence-summary-v1",
        "case_name": _sanitize_str(case_name, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE) or "case",
        "cli_returncode": run_result.returncode if run_result is not None else None,
        "cli_status": cli_status,
        "cli_reason_code": cli_reason,
        "timed_out": run_result.timed_out if run_result is not None else False,
        "oracle_outcome": _sanitize_str(
            oracle_outcome,
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"Passou", "Falhou", "Bloqueado", "Nao_avaliado"}),
        ),
        "oracle_failure_class": (
            _sanitize_str(oracle_failure_class, extra_secrets=extra_secrets, pattern=_SAFE_IDENT_RE)
            if oracle_failure_class
            else None
        ),
        "wire_trace_count": len(wire_rows),
        "process_trace_count": len(proc_rows),
        "boundary_trace_count": len(boundary_rows),
        "network_violations_count": len(net_rows),
        "observer_errors_count": len(obs_err_rows),
        "ledger_events_count": len(sanitized_ledger_rows),
        "has_resource_inventory": resource_inventory is not None,
        "has_calibration_report": has_calibration_report,
    }
    (case_dir / "summary.json").write_text(
        json.dumps(summary_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return case_dir


class EvidenceExportScope:
    """Coleta resultado CLI, inventário pós-teardown e resultado real do oráculo pytest
    para exportar evidências duráveis no `finally` (sucesso ou falha) antes da remoção de `tmp_path`.
    """

    def __init__(
        self,
        *,
        case_name: str,
        history_root: Path,
        output_dir: Path,
        durable_evidence_dir: Path | None = None,
    ) -> None:
        self.case_name = case_name
        self.history_root = history_root
        self.output_dir = output_dir
        self.durable_evidence_dir = durable_evidence_dir
        self.run_result: CliRunResult | None = None
        self.resource_inventory: dict[str, Any] | None = None
        self.extra_secrets: list[str] = []
        self.exported_dir: Path | None = None

    def set_run_result(self, result: CliRunResult) -> None:
        self.run_result = result

    def set_resource_inventory(self, inventory: Mapping[str, Any]) -> None:
        self.resource_inventory = dict(inventory)

    def add_extra_secret(self, secret: str) -> None:
        if secret:
            self.extra_secrets.append(secret)

    def _resolve_target_dir(self) -> Path | None:
        if self.durable_evidence_dir is not None:
            return self.durable_evidence_dir
        env_export = os.environ.get("T054_R3_EVIDENCE_DIR", "").strip()
        return Path(env_export) if env_export else None

    def finalize(
        self,
        *,
        oracle_outcome: str,
        oracle_failure_class: str | None = None,
    ) -> Path | None:
        target = self._resolve_target_dir()
        if target is None:
            return None
        self.exported_dir = export_sanitized_evidence_bundle(
            target,
            case_name=self.case_name,
            run_result=self.run_result,
            history_root=self.history_root,
            output_dir=self.output_dir,
            resource_inventory=self.resource_inventory,
            oracle_outcome=oracle_outcome,
            oracle_failure_class=oracle_failure_class,
            extra_secrets=self.extra_secrets,
        )
        return self.exported_dir


@contextmanager
def evidence_export_scope(
    *,
    case_name: str,
    history_root: Path,
    output_dir: Path,
    durable_evidence_dir: Path | None = None,
) -> Iterator[EvidenceExportScope]:
    """Context manager que garante exportação durável APÓS teardown e oráculos (sucesso ou falha)."""
    scope = EvidenceExportScope(
        case_name=case_name,
        history_root=history_root,
        output_dir=output_dir,
        durable_evidence_dir=durable_evidence_dir,
    )
    oracle_outcome = "Passou"
    oracle_failure_class: str | None = None
    try:
        yield scope
    except BaseException as exc:
        oracle_failure_class = type(exc).__name__
        if isinstance(exc, BlockedInfrastructureError) or "Bloqueado" in str(exc):
            oracle_outcome = "Bloqueado"
        else:
            oracle_outcome = "Falhou"
        raise
    finally:
        scope.finalize(
            oracle_outcome=oracle_outcome,
            oracle_failure_class=oracle_failure_class,
        )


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
    root = root.resolve()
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
        str(Path(ws["env_file"]).resolve()),
        "--dataset",
        str(Path(dataset_path).resolve()),
        "--output-dir",
        str((output_dir if output_dir is not None else Path(ws["output_dir"])).resolve()),
        "--history-root",
        str(Path(ws["history_root"]).resolve()),
        "--approval-ref",
        approval_ref,
        "--pricing-table",
        str((pricing_path if pricing_path is not None else Path(ws["pricing_path"])).resolve()),
        "--run-limits",
        str((limits_path if limits_path is not None else Path(ws["limits_path"])).resolve()),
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
    """Bootstrap exclusivo de teste T-054 r3 para subprocessos CLI offline (A1–A5)."""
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

    def _sanitize_url_local(raw_url: str) -> str:
        parsed = urlparse(raw_url)
        scheme = (parsed.scheme or "").lower()
        hostname = parsed.hostname or ""
        try:
            port = parsed.port
        except ValueError:
            port = None
        path = parsed.path or ""
        if scheme in {"http", "https"} and hostname:
            return f"{scheme}://{hostname}{f':{port}' if port else ''}{path}"
        return "[REDACTED_URL]"

    def _sanitize_target_local(target: Any) -> str:
        if isinstance(target, tuple) and target:
            host = str(target[0]).strip()
            port = target[1] if len(target) > 1 and isinstance(target[1], int) else None
            return f"{host}:{port}" if port is not None else host
        if isinstance(target, str):
            raw = target.strip()
            if "://" in raw:
                parsed = urlparse(raw)
                return parsed.hostname or "[REDACTED_TARGET]"
            return raw.split("?", 1)[0].split("#", 1)[0][:120]
        return type(target).__name__

    if _CFG is not None:
        _ALLOW_LOOPBACK = bool(_CFG.get("allow_loopback", False))
        _WIRE_TRACE = _CFG.get("wire_trace_path")
        _PROC_TRACE = _CFG.get("process_trace_path")
        _NET_VIOLATIONS = _CFG.get("network_violations_path")
        _SANDBOX_EVENTS = _CFG.get("sandbox_events_path")
        _BOUNDARY_TRACE = _CFG.get("boundary_trace_path")
        _DURING_INVENTORY_PATH = _CFG.get("during_inventory_path")
        _OBSERVER_ERRORS_PATH = _CFG.get("observer_errors_path")
        _INJECT_OBSERVER_WRITE_FAILURE = bool(_CFG.get("inject_observer_write_failure", False))
        _HISTORY_ROOT = Path(_CFG["history_root"]) if _CFG.get("history_root") else None
        _DATASET_PATH = Path(_CFG["dataset_path"]) if _CFG.get("dataset_path") else None
        _WIRE_MODE = _CFG.get("wire_mode", "calibration_e2e")
        _INSTALL_WIRE = bool(_CFG.get("install_synthetic_wire", False))
        _BOOTSTRAP_PROBE = _CFG.get("bootstrap_probe")
        _SANDBOX_SPY = bool(_CFG.get("install_sandbox_boundary_spy", False))
        _INSTALL_OBSERVER = bool(_CFG.get("install_boundary_observer", True))
        _IN_CHILD = "--_in-isolated-child" in sys.argv

        def _record_observer_error(stage: str, exc: BaseException) -> None:
            try:
                _append_jsonl(
                    _OBSERVER_ERRORS_PATH,
                    {
                        "stage": stage,
                        "error_class": type(exc).__name__,
                        "pid": os.getpid(),
                        "in_isolated_child": _IN_CHILD,
                    },
                )
            except Exception:
                try:
                    sys.stderr.write(f"[T054_OBSERVER_ERROR] stage={stage} class={type(exc).__name__}\\n")
                except Exception:
                    pass

        def _record_boundary(payload: dict[str, Any]) -> None:
            """Observador não invasivo (A5): nunca substitui exceção nem falha retorno real."""
            try:
                if _INJECT_OBSERVER_WRITE_FAILURE:
                    raise OSError("injected_observer_write_failure")
                clean: dict[str, Any] = {
                    "pid": os.getpid(),
                    "in_isolated_child": _IN_CHILD,
                }
                for key, value in payload.items():
                    if key not in _ALLOWED_BOUNDARY_KEYS:
                        continue
                    if isinstance(value, (str, int, float, bool)) or value is None:
                        clean[key] = value
                _append_jsonl(_BOUNDARY_TRACE, clean)
            except Exception as obs_exc:
                _record_observer_error(str(payload.get("stage", "boundary")), obs_exc)

        def _record_process_state(phase: str) -> None:
            try:
                present_sensitive = sorted(k for k in _SENSITIVE_KEYS if os.environ.get(k))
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
                        "cwd_has_dotenv": (Path.cwd() / ".env").exists(),
                    },
                )
            except Exception as obs_exc:
                _record_observer_error(f"process_state.{phase}", obs_exc)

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
            try:
                _append_jsonl(
                    _NET_VIOLATIONS,
                    {
                        "kind": kind,
                        "target": _sanitize_target_local(target),
                        "pid": os.getpid(),
                        "in_isolated_child": _IN_CHILD,
                    },
                )
            except Exception as obs_exc:
                _record_observer_error("network_violation", obs_exc)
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
            def _capture_during_inventory_safe(engine: Any) -> None:
                """Captura inventário real DURANTE o bootstrap (Docker ID/estado + bancos PG)
                usando o mesmo daemon Docker local herdado do ambiente verificado e o próprio engine.
                """
                if not _DURING_INVENTORY_PATH:
                    return
                try:
                    docker_items: list[dict[str, str]] = []
                    proc = subprocess.run(
                        ["docker", "ps", "-a", "--format", "{{.ID}}\\t{{.Names}}\\t{{.Image}}\\t{{.State}}"],
                        capture_output=True,
                        text=True,
                        timeout=15.0,
                        check=False,
                    )
                    if proc.returncode == 0:
                        for line in proc.stdout.splitlines():
                            if not line.strip():
                                continue
                            parts = line.split("\\t")
                            if len(parts) == 4:
                                docker_items.append(
                                    {
                                        "id": parts[0].strip(),
                                        "name": parts[1].strip(),
                                        "image": parts[2].strip(),
                                        "state": parts[3].strip(),
                                    }
                                )
                        docker_items.sort(key=lambda item: (item["name"], item["id"]))

                    pg_dbs: list[str] = []
                    from sqlalchemy import text as sql_text
                    with engine.connect() as conn:
                        rows = conn.execute(
                            sql_text("SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY datname")
                        ).fetchall()
                        pg_dbs = sorted(str(r[0]).strip() for r in rows if r and r[0])

                    inv_path = Path(_DURING_INVENTORY_PATH)
                    inv_path.parent.mkdir(parents=True, exist_ok=True)
                    inv_path.write_text(
                        json.dumps(
                            {
                                "docker_during": docker_items,
                                "pg_dbs_during": pg_dbs,
                            },
                            indent=2,
                            sort_keys=True,
                            ensure_ascii=False,
                        )
                        + "\\n",
                        encoding="utf-8",
                    )
                except Exception as obs_exc:
                    _record_observer_error("sandbox.during_inventory", obs_exc)

            _FIXED_FROM_MAPPING_MESSAGES = {
                "EVAL_JUDGE_ENDPOINT_SLUG ausente ou inválido para DeepSeek": "eval_judge_endpoint_slug_invalid",
                "EVAL_JUDGE_MAX_TOKENS ausente ou inválido para DeepSeek": "eval_judge_max_tokens_invalid",
                "EVAL_JUDGE_MAX_CALLS ausente ou inválido para DeepSeek": "eval_judge_max_calls_invalid",
                "EVAL_JUDGE_TIMEOUT_SECONDS ausente ou inválido para DeepSeek": "eval_judge_timeout_seconds_invalid",
                "Chave de embedding incompatível com ADR-0002": "embedding_key_incompatible",
            }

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
                            and not getattr(orig_classify, "_t054_r3_wrapped", False)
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

                            _obs_classify._t054_r3_wrapped = True  # type: ignore[attr-defined]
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

                        # A3: envolve `EvalJudgeConfig.from_mapping` (fronteira real pré-bootstrap
                        # chamada por `EvalJudgeConfig.from_env`), reconhecendo somente classe e
                        # motivo fixo literal, sem registrar mensagem bruta nem inventar estágio.
                        judge_cls = getattr(module, "EvalJudgeConfig", None)
                        orig_from_mapping = (
                            getattr(judge_cls, "from_mapping", None) if judge_cls is not None else None
                        )
                        if judge_cls is not None and callable(orig_from_mapping):
                            raw_func = orig_from_mapping.__func__ if hasattr(orig_from_mapping, "__func__") else orig_from_mapping

                            @classmethod
                            def _obs_from_mapping(cls_arg: Any, env_map: Any, *args: Any, **kwargs: Any) -> Any:
                                try:
                                    cfg = raw_func(cls_arg, env_map, *args, **kwargs)
                                except Exception as exc:
                                    fixed_code = _FIXED_FROM_MAPPING_MESSAGES.get(
                                        str(exc), "eval_config_error"
                                    )
                                    _record_boundary(
                                        {
                                            "stage": "judge_config.from_mapping",
                                            "outcome": "exception",
                                            "exception_class": type(exc).__name__,
                                            "sanitized_code": fixed_code,
                                        }
                                    )
                                    raise
                                _record_boundary(
                                    {
                                        "stage": "judge_config.from_mapping",
                                        "outcome": "ok",
                                    }
                                )
                                return cfg

                            judge_cls.from_mapping = _obs_from_mapping  # type: ignore[assignment]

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
                                _capture_during_inventory_safe(engine)
                                _record_boundary(
                                    {
                                        "stage": "sandbox.migrate",
                                        "outcome": "ok",
                                        "database_name": str(db_name) if db_name else None,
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
            ) -> tuple[Any, bool, list[Any], str | None, str, int, str, bool]:
                """Extrai `taskType` literal do payload de transporte (A2) validando tipo,
                forma e cardinalidade sem nunca inferir por prefixo, ordem ou rótulo da guarda.
                """
                if not isinstance(body, dict):
                    return None, False, [], None, "unknown", 0, "", True
                if "requests" in body:
                    requests_list = body.get("requests")
                    if not isinstance(requests_list, list) or not requests_list or any(
                        not isinstance(item, dict) for item in requests_list
                    ):
                        return None, False, [], None, "unknown", 0, "", True
                    first = requests_list[0]
                    present_flags = ["taskType" in item for item in requests_list]
                    wire_task_type_present = all(present_flags)
                    wire_task_type = first.get("taskType")
                    wire_task_types = [item.get("taskType") for item in requests_list]
                    parts = (
                        first.get("content", {}).get("parts", [])
                        if isinstance(first.get("content"), dict)
                        else []
                    )
                    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
                    item_count = len(requests_list)
                else:
                    wire_task_type_present = "taskType" in body
                    wire_task_type = body.get("taskType")
                    wire_task_types = [wire_task_type]
                    parts = (
                        body.get("content", {}).get("parts", [])
                        if isinstance(body.get("content"), dict)
                        else []
                    )
                    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
                    item_count = 1

                if (
                    wire_task_type_present
                    and item_count >= 1
                    and isinstance(wire_task_type, str)
                    and wire_task_type in _KNOWN_EMBED_TASK_TYPES
                    and len(wire_task_types) == item_count
                    and all(isinstance(tt, str) and tt == wire_task_type for tt in wire_task_types)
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
                    False,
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
                safe_url = _sanitize_url_local(str(request.url))
                entry: dict[str, Any] = {
                    "transport": transport,
                    "method": request.method,
                    "url": safe_url,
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
                if "embed" in safe_url.lower():
                    (
                        wire_task_type,
                        wire_task_type_present,
                        wire_task_types,
                        effective_kind,
                        diag_kind,
                        item_count,
                        _,
                        malformed,
                    ) = _extract_embedding_wire_details(body)
                    entry["wire_task_type"] = wire_task_type
                    entry["wire_task_type_present"] = wire_task_type_present
                    entry["wire_task_types"] = wire_task_types
                    entry["wire_effective_embedding_kind"] = effective_kind
                    entry["payload_text_kind_diagnostic"] = diag_kind
                    entry["item_count"] = item_count
                    entry["wire_payload_malformed"] = malformed
                elif "openrouter.ai" in safe_url.lower() and isinstance(body, dict):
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
                try:
                    _append_jsonl(_WIRE_TRACE, entry)
                except Exception as obs_exc:
                    _record_observer_error("wire_trace", obs_exc)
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
                entry = _record_wire("sync", request, body)

                if _WIRE_MODE in {"leak_error_on_first_call", "leak_error_on_first_external_call"}:
                    _record_boundary(
                        {
                            "stage": "synthetic_wire.injected_failure",
                            "outcome": "injected",
                            "sanitized_code": "controlled_external_transport_failure",
                            "operation": entry.get("last_admitted_operation"),
                        }
                    )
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

                safe_url = _sanitize_url_local(str(request.url))
                if "embed" in safe_url.lower():
                    _, _, _, _, _, _, text, _ = _extract_embedding_wire_details(body)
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
                entry = _record_wire("async", request, body)

                if _WIRE_MODE in {"leak_error_on_first_call", "leak_error_on_first_external_call"}:
                    _record_boundary(
                        {
                            "stage": "synthetic_wire.injected_failure",
                            "outcome": "injected",
                            "sanitized_code": "controlled_external_transport_failure",
                            "operation": entry.get("last_admitted_operation"),
                        }
                    )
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
    docker_env: Mapping[str, str] | None = None,
    extra_parent_env: dict[str, str] | None = None,
) -> dict[str, str]:
    """Constrói ambiente limpo para subprocesso CLI (A1):

    - Remove chaves sensíveis/proxy herdadas de `os.environ`.
    - Aplica `extra_parent_env` (para testes de isolamento do lançador em CLI-03).
    - Descarta INCONDICIONALMENTE quaisquer `APP_POSTGRES_*` e `DOCKER_*` (herdadas ou
      vindas de `extra_parent_env`), garantindo que nada sobrescreva o sandbox privado.
    - Injeta com precedência absoluta somente `postgres_env` validado em loopback e
      `DOCKER_HOST` local verificado (quando fornecidos pela fixture privada).
    """
    env = dict(os.environ)
    for key in _SENSITIVE_PARENT_ENV_KEYS:
        env.pop(key, None)
    if extra_parent_env:
        env.update(extra_parent_env)
    for key in list(env):
        if key.startswith("APP_POSTGRES_"):
            env.pop(key, None)
    for key in DOCKER_DAEMON_ENV_KEYS:
        env.pop(key, None)

    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(site_dir.resolve()), str(REPO_ROOT.resolve())]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    env["T054_HARNESS_CONFIG"] = str(harness_config_path.resolve())
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    if postgres_env is not None:
        env.update(validate_loopback_postgres_env(postgres_env))
    if docker_env is not None:
        env.update(extract_docker_env_overrides(docker_env))
    return env


def _cleanup_timed_out_owned_qdrants(
    boundary_trace: Sequence[Mapping[str, Any]],
    *,
    docker_env: Mapping[str, str] | None,
) -> dict[str, Any]:
    """Em caso de timeout da CLI, remove SOMENTE containers `eval-disposable-qdrant-*`
    explicitamente registrados como iniciados por esta execução no `boundary_trace`.
    """
    started = sorted(
        {
            str(ev["container_name"])
            for ev in boundary_trace
            if ev.get("stage") == "sandbox.start_qdrant"
            and ev.get("outcome") == "ok"
            and isinstance(ev.get("container_name"), str)
            and str(ev["container_name"]).startswith("eval-disposable-qdrant-")
        }
    )
    if not started or docker_env is None:
        return {"identified_containers": started, "removed": [], "errors": []}
    removed: list[str] = []
    errors: list[str] = []
    for cname in started:
        try:
            rm = subprocess.run(
                ["docker", "rm", "-f", cname],
                capture_output=True,
                text=True,
                timeout=20.0,
                check=False,
                env=dict(docker_env),
            )
            if rm.returncode == 0:
                removed.append(cname)
            else:
                errors.append(f"{cname}:rc={rm.returncode}")
        except Exception as exc:
            errors.append(f"{cname}:{type(exc).__name__}")
    return {"identified_containers": started, "removed": removed, "errors": errors}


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
    inject_observer_write_failure: bool = False,
    own_container_name: str = "eval-disposable-qdrant-t054-own",
    postgres_env: Mapping[str, str] | None = None,
    docker_env: Mapping[str, str] | None = None,
    extra_parent_env: dict[str, str] | None = None,
    timeout_seconds: float = 180.0,
) -> CliRunResult:
    """Executa a entrada pública `python -m evals.lancador_teto_calibracao_deepseek`
    em subprocesso real com `cwd` privado vazio (sem `.env`), grupo de processos isolado
    (encerrando pai e filhos em timeout), negação física de rede externa e telemetria r3.
    """
    harness_dir = (work_dir / f"_t054_r3_harness_{uuid4().hex[:10]}").resolve()
    site_dir = harness_dir / "site"
    private_cwd = harness_dir / "cwd"
    site_dir.mkdir(parents=True, exist_ok=True)
    private_cwd.mkdir(parents=True, exist_ok=True)
    assert not (private_cwd / ".env").exists(), "cwd privado não pode conter arquivo .env"
    (site_dir / "sitecustomize.py").write_text(_SITECUSTOMIZE_SOURCE, encoding="utf-8")

    wire_trace_path = harness_dir / "wire_trace.jsonl"
    process_trace_path = harness_dir / "process_trace.jsonl"
    network_violations_path = harness_dir / "network_violations.jsonl"
    sandbox_events_path = harness_dir / "sandbox_events.jsonl"
    boundary_trace_path = harness_dir / "boundary_trace.jsonl"
    during_inventory_path = harness_dir / "during_inventory.json"
    observer_errors_path = harness_dir / "observer_errors.jsonl"

    config = {
        "allow_loopback": allow_loopback,
        "install_synthetic_wire": install_synthetic_wire,
        "wire_mode": wire_mode,
        "bootstrap_probe": bootstrap_probe,
        "install_sandbox_boundary_spy": install_sandbox_boundary_spy,
        "install_boundary_observer": install_boundary_observer,
        "inject_observer_write_failure": inject_observer_write_failure,
        "own_container_name": own_container_name,
        "history_root": str(history_root.resolve()),
        "dataset_path": str(dataset_path.resolve()),
        "wire_trace_path": str(wire_trace_path),
        "process_trace_path": str(process_trace_path),
        "network_violations_path": str(network_violations_path),
        "sandbox_events_path": str(sandbox_events_path),
        "boundary_trace_path": str(boundary_trace_path),
        "during_inventory_path": str(during_inventory_path),
        "observer_errors_path": str(observer_errors_path),
    }
    config_path = harness_dir / "harness_config.json"
    config_path.write_text(json.dumps(config, indent=2, sort_keys=True), encoding="utf-8")

    env = _build_clean_subprocess_env(
        site_dir=site_dir,
        harness_config_path=config_path,
        postgres_env=postgres_env,
        docker_env=docker_env,
        extra_parent_env=extra_parent_env,
    )
    cmd = [sys.executable, "-m", LAUNCHER_MODULE, *cli_args]
    proc = subprocess.Popen(
        cmd,
        cwd=str(private_cwd),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    timed_out = False
    try:
        stdout, stderr = proc.communicate(timeout=timeout_seconds)
        returncode = proc.returncode
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        try:
            stdout, stderr = proc.communicate(timeout=5.0)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            stdout, stderr = proc.communicate()
        returncode = proc.returncode if proc.returncode not in (None, 0) else -signal.SIGKILL

    raw_boundary = read_jsonl_records(boundary_trace_path)
    sanitized_boundary = [sanitize_boundary_event(ev) for ev in raw_boundary]
    timeout_cleanup = (
        _cleanup_timed_out_owned_qdrants(sanitized_boundary, docker_env=docker_env)
        if timed_out
        else None
    )

    return CliRunResult(
        returncode=returncode,
        stdout=stdout or "",
        stderr=stderr or "",
        stdout_json=parse_last_json_object(stdout or ""),
        wire_trace=read_jsonl_records(wire_trace_path),
        process_trace=read_jsonl_records(process_trace_path),
        network_violations=read_jsonl_records(network_violations_path),
        sandbox_events=read_jsonl_records(sandbox_events_path),
        boundary_trace=sanitized_boundary,
        during_inventory=read_json_object(during_inventory_path),
        observer_errors=read_jsonl_records(observer_errors_path),
        timed_out=timed_out,
        timeout_cleanup=timeout_cleanup,
        private_cwd=private_cwd,
    )
