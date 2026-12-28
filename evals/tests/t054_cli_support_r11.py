"""Suporte exclusivo de teste revisado (r5) para T-054 — correções restritas B01–B10 (A1–A5).

AVISO DE GOVERNANÇA:
- Versão nova `t054_cli_support_r11.py` preservando integralmente os arquivos
  históricos r3 (`t054_cli_support_r3.py`), r2 (`t054_cli_support_r2.py`) e G3 v1
  (`t054_cli_support.py`).
- Imports próprios exclusivos de `t053_financeiro_fixtures` e `t054_postgres_support_r11`.
- Nenhuma chamada de rede, Docker, leitura de `.env` ou importação de SDK externo
  ocorre no tempo de importação deste módulo (seguro para `pytest --collect-only`).
- Correções restritas B01–B10:
  - B01 (A1): `LITELLM_MODE=PRODUCTION` (mecanismo real suportado em
    `litellm/_process_defaults.py`) e remoção de `LITELLM_DEV_ENV_HOT_RELOAD`
    para impedir `dotenv.load_dotenv()` em ancestrais sem monkeypatch.
  - B02 (A1): remoção de TODOS `DOCKER_*`, `APP_POSTGRES_*` e overrides libpq
    (`PG*` incluindo `PGHOSTADDR`); `DOCKER_CONFIG`/`HOME` isolados e confirmação
    do ID do daemon Docker local dentro do subprocesso CLI.
  - B04 (A2): `extract_embedding_wire_details` / `extract_embedding_wire_observation`
    validam payload bruto inteiro (`content.parts`, `text`, `requests`, `taskType`)
    sem `TypeError` e sem sintetizar identidade.
  - B05 (A3): observador não invasivo `sys.excepthook` captura classe e motivo
    sanitizado de recusas pré-`try` (ex.: `output_dir_already_exists`) sem traceback
    e exporta no bundle mesmo sem JSON em stdout.
  - B07 (A4): observação desde a tentativa real (`sandbox.docker_run_attempt`/
    `sandbox.docker_run_result` com ID imutável, `sandbox.create_database_attempt`);
    leitor JSONL tolerante a linhas truncadas; cleanup de timeout somente por ID
    imutável comprovado (nunca por prefixo/nome), relatando estado inconclusivo
    quando propriedade não for comprovável sem produto.
  - B08 (A5): captura incremental de inventário antes dos asserts; diretórios
    exclusivos por tentativa (`__<attempt_id>`); `Decimal` finito exato incluindo
    expoente (`0E-7`); sinalização de linhas inválidas no ledger e bundle fail-closed
    sem mascarar exceção original no `finally`.
  - B09 (A5): enums estritos por campo, allowlist de caminhos de URL, nomes fixos
    de manifestos sanitizados e detecção de tokens desconhecidos.
  - B10 (A5): proteção de preparação + escrita em todos os observadores sem alterar
    retorno/exceção real e captura obrigatória do canal de fallback em stderr.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
import hashlib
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
from evals.tests.t054_postgres_support_r11 import (
    ADMIN_POSTGRES_ENV_KEYS,
    BlockedInfrastructureError,
    DOCKER_DAEMON_ENV_KEYS,
    LIBPQ_ENV_KEYS,
    SENTINEL_QDRANT_IMAGE,
    capture_docker_container_inventory,
    extract_docker_env_overrides,
    is_loopback_host,
    sanitize_admin_teardown_report,
    validate_loopback_postgres_env,
    verify_docker_daemon_identity,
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
    "LIBPQ_ENV_KEYS",
    "LITERAL_GEMINI_EMBEDDING_PATHS",
    "LITERAL_GEMINI_INGESTION_PATHS",
    "LITERAL_OPENROUTER_CHAT_PATH",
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
    "extract_embedding_wire_details",
    "extract_embedding_wire_observation",
    "parse_last_json_object",
    "read_all_artifacts_text",
    "read_jsonl_records",
    "read_jsonl_records_tolerant",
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
        "container_id",
        "qdrant_host",
        "database_name",
        "host",
        "port",
        "operation",
        "call_id",
    }
)

# Enums estritos por campo (B09 — A5): valores desconhecidos são explicitamente redactados.
_ALLOWED_BOUNDARY_STAGES = frozenset(
    {
        "guard.classify_external_request",
        "sandbox.docker_run_daemon_verify",
        "sandbox.docker_run_attempt",
        "sandbox.docker_run_result",
        "sandbox.docker_rm_daemon_verify",
        "sandbox.start_qdrant",
        "sandbox.stop_qdrant",
        "sandbox.create_lineage_engine",
        "sandbox.create_database_daemon_verify",
        "sandbox.create_database_attempt",
        "sandbox.drop_database_daemon_verify",
        "sandbox.drop_database_attempt",
        "sandbox.migrate",
        "judge_config.from_mapping",
        "synthetic_wire.injected_failure",
        "launcher.uncaught_exception",
    }
)
_ALLOWED_BOUNDARY_OUTCOMES = frozenset({"ok", "exception", "injected", "attempt"})
_ALLOWED_EXCEPTION_CLASSES = frozenset(
    {
        "AssertionError",
        "BlockedInfrastructureError",
        "CalledProcessError",
        "EvalBlockedError",
        "EvalConfigError",
        "EvalError",
        "FileNotFoundError",
        "FinancialGuardBlockedError",
        "JSONDecodeError",
        "OSError",
        "PermissionError",
        "ReadTimeout",
        "RuntimeError",
        "TimeoutError",
        "TimeoutExpired",
        "TypeError",
        "ValueError",
    }
)
_ALLOWED_OPERATIONS = frozenset(
    {
        "gemini_ingestion_judge",
        "gemini_embedding_document",
        "gemini_embedding_query",
        "deepseek_ragas_judge",
    }
)
_ALLOWED_STATUSES = frozenset({"Passou", "Falhou", "Bloqueado", "Nao_avaliado"})
_ALLOWED_MODES = frozenset({"calibrate", "reconcile"})
_ALLOWED_UNITS = frozenset({"USD"})
_ALLOWED_CURRENCIES = frozenset({"USD"})
_ALLOWED_PROVIDERS = frozenset({"google", "gemini", "openrouter", "deepseek"})
_ALLOWED_LEDGER_EVENTS = frozenset(
    {
        "opening",
        "admitted",
        "settled",
        "retained",
        "blocked",
        "reconciled",
        "closed",
        "discrepancy",
    }
)
_ALLOWED_SCHEMAS = frozenset(
    {"t053-sanitized-manifest-v1", "t054-r11-evidence-summary-v1", "t054-r11-admin-teardown-v1"}
)
_ALLOWED_PRICING_SOURCES = frozenset(
    {
        "fixture://t053-offline-synthetic-pricing",
        "fixture_only",
        "t053_fictional_fixture",
        "t053_fictional_test_fixture",
    }
)
_ALLOWED_REASON_AND_SANITIZED_CODES = frozenset(
    {
        "ok",
        "reconciled",
        "calibration_execution_blocked",
        "calibration_controls_not_passed",
        "missing_pricing_table",
        "invalid_pricing_table_json",
        "expired_pricing_table",
        "missing_tariff_deepseek_ragas_judge",
        "missing_tariff_gemini_ingestion_judge",
        "missing_tariff_gemini_embedding_document",
        "missing_tariff_gemini_embedding_query",
        "non_binding_pricing_ceiling_deepseek_ragas_judge",
        "unknown_pricing_unit_deepseek_ragas_judge",
        "missing_run_limits",
        "invalid_run_limits_json",
        "run_limits_cap_exceeds_5_usd",
        "deepseek_retries_forbidden",
        "external_sandbox_backend_forbidden",
        "proxy_configuration_forbidden",
        "fixture_table_cannot_access_real_network",
        "unauthorized_external_host",
        "unauthorized_urllib_transport",
        "unauthorized_external_socket_or_dns",
        "deadline_exceeded",
        "budget_cap_exceeded",
        "operation_call_limit_exceeded_gemini_ingestion_judge",
        "operation_call_limit_exceeded_gemini_embedding_document",
        "operation_call_limit_exceeded_gemini_embedding_query",
        "operation_call_limit_exceeded_deepseek_ragas_judge",
        "provider_timeout",
        "provider_http_429",
        "provider_http_503",
        "provider_transport_error",
        "second_run_forbidden_for_authorization",
        "history_lock_contended",
        "unsupported_mode_only_calibrate_allowed",
        "non_candidate_judge_forbidden",
        "divergent_route_deepseek_ragas_judge",
        "output_dir_already_exists",
        "foreign_calibration_process_detected",
        "eval_judge_endpoint_slug_invalid",
        "eval_judge_max_tokens_invalid",
        "eval_judge_max_calls_invalid",
        "eval_judge_timeout_seconds_invalid",
        "embedding_key_incompatible",
        "eval_config_error",
        "admin_postgres_config_error",
        "admin_postgres_engine_error",
        "sandbox_migrate_failed",
        "qdrant_start_failed",
        "qdrant_stop_failed",
        "qdrant_docker_run_failed",
        "daemon_identity_mismatch",
        "classification_exception",
        "controlled_external_transport_failure",
        "uncaught_exception",
        "actual_cost_exceeds_reservation",
        "prior_pricing_discrepancy",
    }
)
_ALLOWED_DOCKER_STATES = frozenset(
    {"created", "restarting", "running", "removing", "paused", "exited", "dead"}
)
_ALLOWED_NETWORK_KINDS = frozenset(
    {
        "socket.connect",
        "socket.connect_ex",
        "socket.getaddrinfo",
        "socket.create_connection",
        "urllib.urlopen",
        "http.client.HTTPConnection",
        "http.client.HTTPSConnection",
    }
)
_ALLOWED_OBSERVER_ERROR_STAGES = frozenset(
    {
        "boundary",
        "wire_trace",
        "network_violation",
        "sandbox.during_inventory",
        "sandbox.docker_run_daemon_verify",
        "sandbox.docker_run_attempt",
        "sandbox.docker_run_result",
        "sandbox.docker_rm_daemon_verify",
        "sandbox.start_qdrant",
        "sandbox.stop_qdrant",
        "sandbox.create_lineage_engine",
        "sandbox.create_database_daemon_verify",
        "sandbox.create_database_attempt",
        "sandbox.drop_database_daemon_verify",
        "sandbox.drop_database_attempt",
        "sandbox.migrate",
        "guard.classify_external_request",
        "judge_config.from_mapping",
        "synthetic_wire.injected_failure",
        "launcher.uncaught_exception",
        "process_state.startup",
        "process_state.exit",
    }
)

# Regexes estritos por tipo de campo (sem regex genérica permissiva para tokens livres).
_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9._:\[\]-]{1,120}$")
_SAFE_ISO_UTC_RE = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9:.+-Z]+$")
_SAFE_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")
_SAFE_DOCKER_ID_RE = re.compile(r"^[0-9a-fA-F]{12,64}$")
_SAFE_CONTAINER_NAME_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{1,80}$")
_SAFE_DB_NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,62}$")
_SAFE_AUTH_ID_RE = re.compile(r"^T-[0-9]{3}$")
_SAFE_RUN_OR_CALL_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{1,64}$")
_SAFE_IMAGE_RE = re.compile(r"^[a-z0-9][a-z0-9._/-]{1,96}(:[a-zA-Z0-9._-]{1,48})?$")
_SAFE_VERSION_RE = re.compile(r"^[0-9]+\.[0-9]+(\.[0-9]+)?([a-zA-Z0-9._-]{0,32})?$")
_SAFE_CASE_NAME_RE = re.compile(r"^[a-zA-Z0-9._-]{1,120}$")
_SAFE_MODEL_RE = re.compile(r"^[a-zA-Z0-9._/-]{2,120}$")
_SAFE_SQL_OP_RE = re.compile(r'^(CREATE|DROP)\s+DATABASE\s+(?:IF\s+EXISTS\s+)?"?([a-zA-Z0-9_]+)"?')

# B09: literais fechados da fixture congelada T-053 para modelo e provedor OpenRouter (sem regex livre).
_ALLOWED_OPENROUTER_MODELS = frozenset(
    {
        DEEPSEEK_MODEL,
        DEEPSEEK_PROVIDER_MODEL,
        SOL_MODEL,
        SOL_MODEL.removeprefix("openrouter/"),
    }
)
_ALLOWED_OPENROUTER_PROVIDERS = frozenset({DEEPSEEK_ENDPOINT})
_ALLOWED_SENTINEL_DB_CLEANUP_STATUSES = frozenset(
    {
        "not_attempted",
        "dropped",
        "inconclusive_creation_uncertain",
        "skipped_daemon_mismatch",
        "error",
    }
)
_REAL_INVENTORY_PHASE_KEYS = (
    "docker_before",
    "docker_during",
    "docker_after",
    "docker_after_fixture",
    "pg_dbs_before",
    "pg_dbs_during",
    "pg_dbs_after",
    "pg_dbs_after_fixture",
)
# B09: conjunto fechado de nomes canônicos de cenários T-054 para prefixo de diretório de bundle.
_CANONICAL_CASE_NAMES = frozenset(
    {
        "cli01_dispatch_real",
        "cli02_reconcile_1",
        "cli02_reconcile_2",
        "cli03_probe_httpx_get",
        "cli03_probe_urllib_get",
        "cli03_probe_socket_dns",
        "cli03_parent_env_isolation",
        "cli04_missing_pricing_table",
        "cli04_invalid_pricing_json",
        "cli04_expired_pricing_table",
        "cli04_missing_operation_tariff",
        "cli04_non_binding_ceiling",
        "cli04_unknown_pricing_unit",
        "cli04_missing_run_limits",
        "cli04_invalid_run_limits_json",
        "cli04_budget_cap_exceeds_5_usd",
        "cli04_deepseek_retries_nonzero",
        "cli04_external_sandbox_qdrant_url",
        "cli04_proxy_in_env_file",
        "cli04_fixture_real_httpx",
        "cli05_full_positive",
        "cli06_deadline",
        "cli06_envelope",
        "cli06_limit_gemini_ingestion_judge",
        "cli06_limit_gemini_embedding_document",
        "cli06_limit_gemini_embedding_query",
        "cli06_limit_deepseek_ragas_judge",
        "cli06_gemini_timeout",
        "cli06_gemini_timeout_reconcile",
        "cli06_gemini_http_429",
        "cli06_gemini_http_429_reconcile",
        "cli06_gemini_http_503",
        "cli06_gemini_http_503_reconcile",
        "cli06_deepseek_timeout",
        "cli06_deepseek_timeout_reconcile",
        "cli06_deepseek_http_429",
        "cli06_deepseek_http_429_reconcile",
        "cli06_deepseek_http_503",
        "cli06_deepseek_http_503_reconcile",
        "cli07_rec1",
        "cli07_second_run",
        "cli07_rec2",
        "cli07_concurrent_1",
        "cli07_concurrent_2",
        "cli08_mode_baseline",
        "cli08_mode_diff",
        "cli08_mode_evaluate",
        "cli08_mode_execute",
        "cli08_mode_e10",
        "cli08_mode_promote",
        "cli08_sol_model",
        "cli08_divergent_endpoint_slug",
        "cli08_divergent_pricing_route",
        "cli08_existing_out",
        "cli08_focal_sanitization_doubles",
        "cli08_real_sandbox_failure_cleanup",
        "a5_allowlist_self_check",
        "b08_scenario_reqs",
        "b08_missing_dest_fail_closed",
        "b08_exploding_str_exc",
        "a5_real_cli_fail_oracle",
        "a5_export_failure_must_not_mask",
    }
)

# Allowlist explícita de caminhos de URL permitidos (B05/B09 — caminhos literais da fixture,
# nunca libera modelo/path livre arbitrário; coleção reduzida a marcador fixo `[COLLECTION_ID]`).
LITERAL_GEMINI_INGESTION_PATHS = frozenset(
    {
        "/v1alpha/models/gemini-3.1-flash-lite:generateContent",
        "/v1beta/models/gemini-3.1-flash-lite:generateContent",
    }
)
LITERAL_GEMINI_EMBEDDING_PATHS = frozenset(
    {
        "/v1beta/models/gemini-embedding-2:batchEmbedContents",
        "/v1beta/models/gemini-embedding-2:embedContent",
    }
)
LITERAL_OPENROUTER_CHAT_PATH = "/api/v1/chat/completions"

_ALLOWED_LITERAL_API_PATHS = frozenset(
    {
        LITERAL_OPENROUTER_CHAT_PATH,
        *LITERAL_GEMINI_INGESTION_PATHS,
        *LITERAL_GEMINI_EMBEDDING_PATHS,
        "/readyz",
        "/healthz",
        "/livez",
        "/collections",
        "/",
        "",
    }
)
_QDRANT_COLLECTION_PATH_RE = re.compile(
    r"^/collections/[^/?#]+(/(points|points/search|points/query|points/scroll))?$"
)
_PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)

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
    "sk-or-",
    "sk-proj-",
    "sk-ant-",
    "aizasy",
    "ghp_",
    "gho_",
    "xoxb-",
    "xoxp-",
)
_SECRET_TOKEN_SHAPE_RE = re.compile(
    r"(?i)(?:^|[^a-z0-9])(?:sk-[a-z0-9_-]{8,}|aiza[0-9a-z_-]{12,}|eyj[a-z0-9_-]{10,}\.eyj)"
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
    "LITELLM_DEV_ENV_HOT_RELOAD",
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)

_STDERR_OBSERVER_ERROR_RE = re.compile(
    r"\[T054_OBSERVER_ERROR\]\s+stage=([A-Za-z0-9._-]+)\s+class=([A-Za-z0-9_]+)"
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
    stderr_observer_error_count: int = 0
    malformed_trace_lines: dict[str, int] = field(default_factory=dict)
    timed_out: bool = False
    timeout_cleanup: dict[str, Any] | None = None
    private_cwd: Path | None = None


def read_jsonl_records_tolerant(path: Path) -> tuple[list[dict[str, Any]], int]:
    """Lê arquivo JSONL sem falhar em linha truncada/parcial (B07): retorna `(registros, linhas_invalidas)`."""
    if not path.is_file():
        return [], 0
    records: list[dict[str, Any]] = []
    malformed = 0
    try:
        raw_lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return [], 1
    for line in raw_lines:
        stripped = line.strip()
        if not stripped:
            continue
        try:
            parsed = json.loads(stripped)
        except json.JSONDecodeError:
            malformed += 1
            continue
        if isinstance(parsed, dict) and len(parsed) > 0:
            records.append(parsed)
        else:
            malformed += 1
    return records, malformed


def read_jsonl_records(path: Path) -> list[dict[str, Any]]:
    records, _ = read_jsonl_records_tolerant(path)
    return records


def read_json_object(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        parsed = json.loads(path.read_text(encoding="utf-8"))
        return parsed if isinstance(parsed, dict) else None
    except (json.JSONDecodeError, OSError):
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
    if _SECRET_TOKEN_SHAPE_RE.search(value):
        return True
    if "://" in value:
        parts = value.split("/", 3)
        if len(parts) >= 3 and "@" in parts[2]:
            return True
    return False


def _sanitize_str(
    value: Any,
    *,
    extra_secrets: Sequence[str] = (),
    allowed_values: frozenset[str] | None = None,
    pattern: re.Pattern[str] | None = None,
    max_len: int = 160,
    unknown_placeholder: str = "[REDACTED_INVALID_ENUM]",
) -> str | None:
    if not isinstance(value, str):
        return None
    trimmed = value.strip()
    if not trimmed:
        return None
    if _contains_sensitive_text(trimmed, extra_secrets):
        return "[REDACTED_SENSITIVE]"
    if allowed_values is not None and trimmed not in allowed_values:
        return unknown_placeholder
    if len(trimmed) > max_len:
        return "[REDACTED_LENGTH]"
    if pattern is not None and not pattern.fullmatch(trimmed):
        return "[REDACTED_FORMAT]"
    return trimmed


def _sanitize_decimal(
    value: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> str | None:
    """Valida Decimal finito exato, incluindo notação científica como `0E-7`, sem alterar o valor (B08)."""
    if value is None or isinstance(value, bool):
        return None
    raw = str(value).strip()
    if not raw or len(raw) > 80:
        return None
    if _contains_sensitive_text(raw, extra_secrets):
        return "[REDACTED_SENSITIVE]"
    try:
        dec = Decimal(raw)
    except InvalidOperation:
        return "[REDACTED_DECIMAL]"
    if not dec.is_finite():
        return "[REDACTED_DECIMAL]"
    return raw


def _sanitize_url_path(
    raw_path: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> str | None:
    """Permite exclusivamente caminhos literais de API da fixture; trechos variáveis de coleção
    são reduzidos ao identificador fixo `[COLLECTION_ID]` e caminhos livres são redactados (B09).
    Caminho vazio ou apenas espaços retorna `None` para nunca virar placeholder válido (B08 r8).
    """
    if not isinstance(raw_path, str) or not raw_path.strip():
        return None
    path_no_q = raw_path.split("?", 1)[0].split("#", 1)[0]
    if not path_no_q.strip():
        return None
    if _contains_sensitive_text(path_no_q, extra_secrets) or "%" in path_no_q:
        return "/[REDACTED_PATH]"
    if path_no_q in _ALLOWED_LITERAL_API_PATHS:
        return path_no_q
    coll_match = _QDRANT_COLLECTION_PATH_RE.fullmatch(path_no_q)
    if coll_match:
        suffix = coll_match.group(1) or ""
        return f"/collections/[COLLECTION_ID]{suffix}"
    return "/[REDACTED_UNRECOGNIZED_PATH]"


def sanitize_url_no_secrets(
    raw_url: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> str | None:
    """Normaliza URL removendo userinfo, query, params, fragment e caminhos livres não reconhecidos (B09)."""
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
    safe_path = _sanitize_url_path(parsed.path or "", extra_secrets=extra_secrets) or ""
    return f"{scheme}://{hostname}{f':{port}' if port else ''}{safe_path}"


_DISPOSABLE_QDRANT_NAME_RE = re.compile(r"^eval-disposable-qdrant-[a-zA-Z0-9_.-]+$")
_DISPOSABLE_EVAL_DB_NAME_RE = re.compile(r"^eval_ressalvas_[a-zA-Z0-9_]+$")


def is_valid_boundary_event_structure(clean_ev: Mapping[str, Any]) -> bool:
    """Helper puro (B07): valida estágio, outcome e campos estruturais obrigatórios por estágio
    após projeção/sanitização.
    """
    if not isinstance(clean_ev, Mapping):
        return False
    stage = clean_ev.get("stage")
    outcome = clean_ev.get("outcome")
    if stage not in _ALLOWED_BOUNDARY_STAGES or outcome not in _ALLOWED_BOUNDARY_OUTCOMES:
        return False

    cname = clean_ev.get("container_name")
    db_name = clean_ev.get("database_name")
    valid_cname = isinstance(cname, str) and _DISPOSABLE_QDRANT_NAME_RE.fullmatch(cname) is not None
    valid_db = isinstance(db_name, str) and _DISPOSABLE_EVAL_DB_NAME_RE.fullmatch(db_name) is not None

    if stage == "sandbox.docker_run_attempt":
        return outcome == "attempt" and valid_cname
    if stage == "sandbox.docker_run_result":
        return outcome in {"ok", "exception"} and valid_cname
    if stage == "sandbox.start_qdrant":
        if outcome == "ok":
            return valid_cname
        return outcome == "exception"
    if stage in {"sandbox.create_database_attempt", "sandbox.drop_database_attempt"}:
        return outcome == "attempt" and valid_db
    if stage == "sandbox.migrate":
        if outcome == "ok":
            return valid_db
        return outcome == "exception"
    return True


def evaluate_process_trace_integrity(
    process_trace: Sequence[Mapping[str, Any]],
    *,
    expect_parent: bool = True,
    expect_child: bool = True,
    forbid_child: bool = False,
) -> dict[str, Any]:
    """Helper puro compartilhado (B07/B10-1): valida integridade de `process_trace` no pai
    para fallback de timeout, exportação do bundle e oráculo de isolamento.
    """
    invalid_records = 0
    duplicate_startups: list[tuple[int, bool]] = []
    duplicate_exits: list[tuple[int, bool]] = []
    startup_identities: set[tuple[int, bool]] = set()
    exit_identities: set[tuple[int, bool]] = set()
    valid_exits: list[Mapping[str, Any]] = []
    invalid_exit_counter = False
    in_memory_observer_failure_count = 0

    for rec in process_trace:
        if not isinstance(rec, Mapping):
            invalid_records += 1
            continue
        phase = rec.get("phase")
        pid = rec.get("pid")
        in_child = rec.get("in_isolated_child")
        if (
            not isinstance(phase, str)
            or phase not in {"startup", "exit"}
            or not (isinstance(pid, int) and not isinstance(pid, bool) and pid > 0)
            or not isinstance(in_child, bool)
        ):
            invalid_records += 1
            continue
        ident = (pid, in_child)
        if phase == "startup":
            if ident in startup_identities:
                duplicate_startups.append(ident)
            startup_identities.add(ident)
        else:
            if ident in exit_identities:
                duplicate_exits.append(ident)
            exit_identities.add(ident)
            valid_exits.append(rec)
            cnt = rec.get("observer_failure_count")
            if isinstance(cnt, int) and not isinstance(cnt, bool) and cnt >= 0:
                in_memory_observer_failure_count += cnt
            else:
                invalid_exit_counter = True

    all_identities = startup_identities | exit_identities
    parent_pids = {pid for pid, is_c in all_identities if is_c is False}
    child_pids = {pid for pid, is_c in all_identities if is_c is True}
    reused_pids_across_roles = sorted(parent_pids & child_pids)

    unmatched_startups = sorted(startup_identities - exit_identities)
    orphan_exits = sorted(exit_identities - startup_identities)
    paired_identities = startup_identities & exit_identities
    paired_parent_pids = sorted(pid for pid, is_c in paired_identities if is_c is False)
    paired_child_pids = sorted(pid for pid, is_c in paired_identities if is_c is True)
    any_child_seen = any(is_c is True for _, is_c in all_identities)
    any_exit_present = len(valid_exits) > 0
    parent_paired = len(paired_parent_pids) > 0
    child_paired = len(paired_child_pids) > 0

    reasons: list[str] = []
    if not process_trace:
        reasons.append("missing_process_trace")
    else:
        if invalid_records > 0:
            reasons.append("invalid_process_trace_records")
        if duplicate_startups:
            reasons.append("duplicate_process_startup_identity")
        if duplicate_exits:
            reasons.append("duplicate_process_exit_identity")
        if reused_pids_across_roles:
            reasons.append("reused_pid_across_process_roles")
        if not any_exit_present:
            reasons.append("missing_process_exit_event")
        if expect_parent and not parent_paired:
            reasons.append("missing_parent_process_exit_event")
        if expect_child and not child_paired:
            reasons.append("missing_child_process_exit_event")
        if forbid_child and any_child_seen:
            reasons.append("unexpected_child_process_event")
        if unmatched_startups:
            reasons.append("unmatched_process_startup_identity")
        if orphan_exits:
            reasons.append("orphan_process_exit_identity")
        if invalid_exit_counter:
            reasons.append("invalid_process_exit_observer_counter")
        if in_memory_observer_failure_count > 0:
            reasons.append("in_memory_observer_failures_present")

    all_required_paired = bool(
        process_trace
        and invalid_records == 0
        and not duplicate_startups
        and not duplicate_exits
        and not reused_pids_across_roles
        and any_exit_present
        and (parent_paired if expect_parent else True)
        and (child_paired if expect_child else True)
        and (not any_child_seen if forbid_child else True)
        and not unmatched_startups
        and not orphan_exits
    )
    counter_valid = bool(any_exit_present and not invalid_exit_counter)

    return {
        "integrity_ok": len(reasons) == 0,
        "reasons": reasons,
        "invalid_process_records": invalid_records,
        "duplicate_startup_identities": duplicate_startups,
        "duplicate_exit_identities": duplicate_exits,
        "reused_pids_across_roles": reused_pids_across_roles,
        "any_exit_present": any_exit_present,
        "all_required_paired": all_required_paired,
        "parent_paired": parent_paired,
        "child_paired": child_paired,
        "paired_parent_pids": paired_parent_pids,
        "paired_child_pids": paired_child_pids,
        "any_child_seen": any_child_seen,
        "unmatched_startup_identities": unmatched_startups,
        "orphan_exit_identities": orphan_exits,
        "exit_counter_valid": counter_valid,
        "in_memory_observer_failure_count": in_memory_observer_failure_count,
    }


def infer_process_expectations_from_cli_args(cli_args: Sequence[str]) -> tuple[bool, bool, bool]:
    """Determina `(expect_parent, expect_child, forbid_child)` a partir dos argumentos CLI."""
    mode_val: str | None = None
    for idx, arg in enumerate(cli_args):
        if arg == "--mode" and idx + 1 < len(cli_args):
            mode_val = str(cli_args[idx + 1]).strip()
            break
        if arg.startswith("--mode="):
            mode_val = arg.split("=", 1)[1].strip()
            break
    if mode_val is not None and mode_val != "calibrate":
        return True, False, True
    return True, True, False


def derive_trace_integrity_from_files(
    *,
    boundary_trace_path: Path,
    process_trace_path: Path,
    wire_trace_path: Path | None = None,
    network_violations_path: Path | None = None,
    sandbox_events_path: Path | None = None,
    observer_errors_path: Path | None = None,
    stderr: str = "",
    expect_parent: bool = True,
    expect_child: bool = True,
    forbid_child: bool = False,
) -> dict[str, Any]:
    """Adaptador de I/O do pai compartilhado entre `run_public_cli` e o repro B07:
    lê JSONLs tolerando linhas truncadas e deriva os sinais de integridade usando os
    dois helpers puros (`is_valid_boundary_event_structure`, `evaluate_process_trace_integrity`).
    """
    raw_boundary, boundary_bad = read_jsonl_records_tolerant(boundary_trace_path)
    wire_trace, wire_bad = (
        read_jsonl_records_tolerant(wire_trace_path) if wire_trace_path is not None else ([], 0)
    )
    process_trace, proc_bad = read_jsonl_records_tolerant(process_trace_path)
    net_violations, net_bad = (
        read_jsonl_records_tolerant(network_violations_path)
        if network_violations_path is not None
        else ([], 0)
    )
    sandbox_events, sandbox_bad = (
        read_jsonl_records_tolerant(sandbox_events_path)
        if sandbox_events_path is not None
        else ([], 0)
    )
    file_obs_errors, obs_bad = (
        read_jsonl_records_tolerant(observer_errors_path)
        if observer_errors_path is not None
        else ([], 0)
    )

    stderr_obs_errors = _parse_stderr_observer_errors(stderr or "")
    combined_obs_errors = [*file_obs_errors, *stderr_obs_errors]

    malformed_lines = {
        k: v
        for k, v in {
            "boundary_trace": boundary_bad,
            "wire_trace": wire_bad,
            "process_trace": proc_bad,
            "network_violations": net_bad,
            "sandbox_events": sandbox_bad,
            "observer_errors": obs_bad,
        }.items()
        if v > 0
    }

    sanitized_boundary: list[dict[str, Any]] = []
    boundary_invalid_records = 0
    for ev in raw_boundary:
        clean_ev = sanitize_boundary_event(ev)
        if is_valid_boundary_event_structure(clean_ev):
            sanitized_boundary.append(clean_ev)
        else:
            boundary_invalid_records += 1
    if boundary_invalid_records > 0:
        malformed_lines["boundary_trace"] = (
            malformed_lines.get("boundary_trace", 0) + boundary_invalid_records
        )

    proc_eval = evaluate_process_trace_integrity(
        process_trace,
        expect_parent=expect_parent,
        expect_child=expect_child,
        forbid_child=forbid_child,
    )
    sandbox_absence_proven = bool(
        proc_eval["integrity_ok"]
        and boundary_invalid_records == 0
        and boundary_bad == 0
        and proc_bad == 0
        and len(combined_obs_errors) == 0
        and any(
            ev.get("stage") == "launcher.uncaught_exception"
            and ev.get("sanitized_code")
            in {"output_dir_already_exists", "unsupported_mode_only_calibrate_allowed"}
            for ev in sanitized_boundary
        )
    )
    trace_integrity = {
        "boundary_trace_exists": boundary_trace_path.is_file(),
        "boundary_malformed_lines": boundary_bad,
        "boundary_invalid_records": boundary_invalid_records,
        "total_malformed_lines": sum(malformed_lines.values()),
        "observer_error_count": len(combined_obs_errors),
        "stderr_observer_error_count": len(stderr_obs_errors),
        "process_trace_exists": process_trace_path.is_file(),
        "process_any_exit_present": proc_eval["any_exit_present"],
        "process_all_required_exits_paired": proc_eval["all_required_paired"],
        "process_exit_present": proc_eval["all_required_paired"],
        "process_exit_counter_valid": proc_eval["exit_counter_valid"],
        "process_exit_observer_failure_count": proc_eval["in_memory_observer_failure_count"],
        "process_integrity_ok": proc_eval["integrity_ok"],
        "process_integrity_reasons": list(proc_eval["reasons"]),
        "sandbox_absence_proven": sandbox_absence_proven,
    }
    return {
        "sanitized_boundary": sanitized_boundary,
        "wire_trace": wire_trace,
        "process_trace": process_trace,
        "network_violations": net_violations,
        "sandbox_events": sandbox_events,
        "combined_observer_errors": combined_obs_errors,
        "stderr_observer_errors": stderr_obs_errors,
        "malformed_lines": malformed_lines,
        "process_integrity": proc_eval,
        "trace_integrity": trace_integrity,
    }


def sanitize_boundary_event(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Filtra evento de fronteira por allowlist estrita de chaves E enums/schemas por campo (B09)."""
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
        elif key == "stage":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_BOUNDARY_STAGES
            )
        elif key == "outcome":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_BOUNDARY_OUTCOMES
            )
        elif key == "exception_class":
            clean[key] = _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_EXCEPTION_CLASSES,
                unknown_placeholder="[UNKNOWN_EXCEPTION_CLASS]",
            )
        elif key == "sanitized_code":
            clean[key] = _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_REASON_AND_SANITIZED_CODES,
                unknown_placeholder="[REDACTED_UNKNOWN_CODE]",
            )
        elif key == "operation":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_OPERATIONS
            )
        elif key in {"host", "qdrant_host"}:
            clean[key] = _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_HOST_RE)
        elif key == "container_name":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE
            )
        elif key == "container_id":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, pattern=_SAFE_DOCKER_ID_RE
            )
        elif key == "database_name":
            clean[key] = _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_DB_NAME_RE)
        elif key == "call_id":
            clean[key] = _sanitize_str(
                val, extra_secrets=extra_secrets, pattern=_SAFE_RUN_OR_CALL_ID_RE
            )
    return clean


def sanitize_wire_record(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta registro de transporte HTTP por schema estrito sem query/userinfo/path livre (B09)."""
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
            allowed_values=frozenset(
                {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD", "[UNKNOWN_HTTP_METHOD]"}
            ),
            unknown_placeholder="[UNKNOWN_HTTP_METHOD]",
        )
    if "url" in raw:
        clean["url"] = sanitize_url_no_secrets(raw.get("url"), extra_secrets=extra_secrets)
    if "host" in raw:
        clean["host"] = _sanitize_str(
            raw.get("host"), extra_secrets=extra_secrets, pattern=_SAFE_HOST_RE
        )
    if "path" in raw:
        clean["path"] = _sanitize_url_path(raw.get("path"), extra_secrets=extra_secrets)
    for int_key in ("pid", "admitted_count_before_response", "item_count", "max_tokens"):
        if int_key in raw:
            val = raw.get(int_key)
            if isinstance(val, int) and not isinstance(val, bool):
                clean[int_key] = val
            elif val is None and int_key == "max_tokens":
                clean[int_key] = None
    for bool_key in (
        "in_isolated_child",
        "wire_task_type_present",
        "wire_payload_malformed",
        "response_format_strict",
    ):
        if bool_key in raw:
            val = raw.get(bool_key)
            if isinstance(val, bool):
                clean[bool_key] = val
            elif val is None:
                clean[bool_key] = None
    if "last_admitted_call_id" in raw:
        val = raw.get("last_admitted_call_id")
        clean["last_admitted_call_id"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_RUN_OR_CALL_ID_RE)
        )
    if "last_admitted_operation" in raw:
        val = raw.get("last_admitted_operation")
        clean["last_admitted_operation"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_OPERATIONS)
        )
    if "wire_effective_embedding_kind" in raw:
        val = raw.get("wire_effective_embedding_kind")
        clean["wire_effective_embedding_kind"] = (
            None
            if val is None
            else _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=frozenset({"document", "query"})
            )
        )
    if "payload_text_kind_diagnostic" in raw:
        val = raw.get("payload_text_kind_diagnostic")
        clean["payload_text_kind_diagnostic"] = (
            None
            if val is None
            else _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=frozenset({"document", "query", "unknown"}),
            )
        )
    if "model" in raw:
        val = raw.get("model")
        clean["model"] = (
            None
            if val is None
            else _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_OPENROUTER_MODELS | frozenset({"[DIVERGENT_OR_INVALID_MODEL]"}),
                unknown_placeholder="[DIVERGENT_OR_INVALID_MODEL]",
            )
        )
    if "response_format_type" in raw:
        val = raw.get("response_format_type")
        clean["response_format_type"] = (
            None
            if val is None
            else _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=frozenset({"json_schema", "json_object", "text"}),
            )
        )
    if "admitted_authorization_ids" in raw and isinstance(raw.get("admitted_authorization_ids"), list):
        clean["admitted_authorization_ids"] = [
            s
            for item in raw["admitted_authorization_ids"]
            if (s := _sanitize_str(item, extra_secrets=extra_secrets, pattern=_SAFE_AUTH_ID_RE)) is not None
        ]
    if "wire_task_type" in raw:
        wtt = raw.get("wire_task_type")
        if wtt is None:
            clean["wire_task_type"] = None
        elif isinstance(wtt, str):
            clean["wire_task_type"] = _sanitize_str(
                wtt,
                extra_secrets=extra_secrets,
                allowed_values=KNOWN_EMBEDDING_TASK_TYPES,
                unknown_placeholder="[UNKNOWN_TASK_TYPE]",
            )
        else:
            clean["wire_task_type"] = f"[NON_STRING:{type(wtt).__name__}]"
    if "wire_task_types" in raw and isinstance(raw.get("wire_task_types"), list):
        sanitized_list: list[Any] = []
        for item in raw["wire_task_types"]:
            if item is None:
                sanitized_list.append(None)
            elif isinstance(item, str):
                sanitized_list.append(
                    _sanitize_str(
                        item,
                        extra_secrets=extra_secrets,
                        allowed_values=KNOWN_EMBEDDING_TASK_TYPES,
                        unknown_placeholder="[UNKNOWN_TASK_TYPE]",
                    )
                )
            else:
                sanitized_list.append(f"[NON_STRING:{type(item).__name__}]")
        clean["wire_task_types"] = sanitized_list
    if "provider" in raw and isinstance(raw.get("provider"), Mapping):
        prov = raw["provider"]
        clean_prov: dict[str, Any] = {}
        _closed_non_str_types = frozenset({"NoneType", "bool", "int", "float", "list", "dict"})
        _allowed_dc_markers = frozenset(
            {"deny", "allow", "[REDACTED_INVALID_ENUM]"}
            | {f"[NON_STRING:{t}]" for t in (_closed_non_str_types | {"other"})}
        )
        _allowed_prov_values = _ALLOWED_OPENROUTER_PROVIDERS | frozenset(
            {"[DIVERGENT_OR_INVALID_PROVIDER]"}
        )
        for list_k in ("only", "order"):
            if list_k in prov:
                val_list = prov[list_k]
                if isinstance(val_list, list):
                    clean_prov[list_k] = [
                        (
                            elem.strip()
                            if (
                                isinstance(elem, str)
                                and elem.strip() in _allowed_prov_values
                                and not _contains_sensitive_text(elem.strip(), extra_secrets)
                            )
                            else "[DIVERGENT_OR_INVALID_PROVIDER]"
                        )
                        for elem in val_list
                    ]
                else:
                    clean_prov[list_k] = "[INVALID_PROVIDER_LIST_FORMAT]"
        for bool_k in ("allow_fallbacks", "zdr", "require_parameters"):
            if bool_k in prov and isinstance(prov[bool_k], bool):
                clean_prov[bool_k] = prov[bool_k]
        if "data_collection" in prov:
            dc = prov.get("data_collection")
            if isinstance(dc, str):
                if dc in _allowed_dc_markers and not _contains_sensitive_text(dc, extra_secrets):
                    clean_prov["data_collection"] = dc
                else:
                    clean_prov["data_collection"] = "[REDACTED_INVALID_ENUM]"
            else:
                tname = type(dc).__name__ if type(dc).__name__ in _closed_non_str_types else "other"
                clean_prov["data_collection"] = f"[NON_STRING:{tname}]"
        clean["provider"] = clean_prov
    return clean


def sanitize_process_record(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta registro de processo com presença booleana de PG, libpq, Docker e LITELLM_MODE."""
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
    for bool_k in (
        "in_isolated_child",
        "runner_imported",
        "cwd_has_dotenv",
        "litellm_dev_env_hot_reload_present",
    ):
        val = raw.get(bool_k)
        if isinstance(val, bool):
            clean[bool_k] = val
    if isinstance(raw.get("present_sensitive_env_keys"), list):
        clean["present_sensitive_env_keys"] = [
            k
            for k in raw["present_sensitive_env_keys"]
            if isinstance(k, str) and k in _SENSITIVE_PARENT_ENV_KEYS
        ]
    if isinstance(raw.get("present_libpq_env_keys"), list):
        clean["present_libpq_env_keys"] = [
            k
            for k in raw["present_libpq_env_keys"]
            if isinstance(k, str) and k.startswith("PG") and len(k) <= 40 and k.replace("_", "").isalnum()
        ]
    if isinstance(raw.get("present_docker_env_keys"), list):
        clean["present_docker_env_keys"] = [
            k
            for k in raw["present_docker_env_keys"]
            if isinstance(k, str) and k.startswith("DOCKER_") and len(k) <= 40 and k.replace("_", "").isalnum()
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
            else _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=frozenset({"True", "False", "1", "0"})
            )
        )
    if "litellm_mode" in raw:
        val = raw.get("litellm_mode")
        clean["litellm_mode"] = (
            None
            if val is None
            else _sanitize_str(
                val, extra_secrets=extra_secrets, allowed_values=frozenset({"PRODUCTION", "DEV"})
            )
        )
    if "observer_failure_count" in raw:
        val = raw.get("observer_failure_count")
        if isinstance(val, int) and not isinstance(val, bool) and val >= 0:
            clean["observer_failure_count"] = val
    if isinstance(raw.get("observer_failure_stages"), list):
        clean["observer_failure_stages"] = [
            s
            for st in raw["observer_failure_stages"]
            if (
                s := _sanitize_str(
                    st,
                    extra_secrets=extra_secrets,
                    allowed_values=_ALLOWED_OBSERVER_ERROR_STAGES,
                    unknown_placeholder="[UNKNOWN_STAGE]",
                )
            )
            is not None
        ]
    return clean


def sanitize_network_violation(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    """Projeta violação de rede física garantindo `kind` enumerado e `target` sanitizado."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "kind" in raw:
        clean["kind"] = _sanitize_str(
            raw.get("kind"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_NETWORK_KINDS
        )
    if "target" in raw:
        clean["target"] = _sanitize_str(
            raw.get("target"), extra_secrets=extra_secrets, pattern=_SAFE_HOST_RE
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
            raw.get("container"), extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE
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
    """Projeta manifesto `t053-sanitized-manifest-v1` por enums e Decimal finito exato (B08/B09)."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "schema" in raw:
        clean["schema"] = _sanitize_str(
            raw.get("schema"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_SCHEMAS
        )
    if "authorization_id" in raw:
        val = raw.get("authorization_id")
        clean["authorization_id"] = (
            None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_AUTH_ID_RE)
        )
    if "run_id" in raw:
        val = raw.get("run_id")
        clean["run_id"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_RUN_OR_CALL_ID_RE)
        )
    if "mode" in raw:
        val = raw.get("mode")
        clean["mode"] = (
            None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_MODES)
        )
    if "status" in raw:
        val = raw.get("status")
        clean["status"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_STATUSES)
        )
    if "reason_code" in raw:
        val = raw.get("reason_code")
        clean["reason_code"] = (
            None
            if val is None
            else _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_REASON_AND_SANITIZED_CODES,
                unknown_placeholder="[REDACTED_UNKNOWN_CODE]",
            )
        )
    if "unit" in raw:
        val = raw.get("unit")
        clean["unit"] = (
            None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_UNITS)
        )
    for dec_k in ("budget_cap_usd", "charged_usd", "actual_usd", "retained_usd"):
        if dec_k in raw:
            clean[dec_k] = _sanitize_decimal(raw.get(dec_k), extra_secrets=extra_secrets)
    if "timestamp_utc" in raw:
        clean["timestamp_utc"] = _sanitize_str(
            raw.get("timestamp_utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE
        )
    if isinstance(raw.get("pricing_table"), Mapping):
        pt = raw["pricing_table"]
        clean["pricing_table"] = {
            "source": _sanitize_str(
                pt.get("source"),
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_PRICING_SOURCES,
                unknown_placeholder="[REDACTED_UNKNOWN_SOURCE]",
            ),
            "captured_at_utc": _sanitize_str(
                pt.get("captured_at_utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE
            ),
            "valid_until_utc": _sanitize_str(
                pt.get("valid_until_utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE
            ),
            "sha256": _sanitize_str(
                pt.get("sha256"), extra_secrets=extra_secrets, pattern=_SAFE_SHA256_RE
            ),
            "currency": _sanitize_str(
                pt.get("currency"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_CURRENCIES
            ),
        }
    if isinstance(raw.get("calls_by_operation"), Mapping):
        clean["calls_by_operation"] = {
            k: v
            for k, v in sorted(raw["calls_by_operation"].items())
            if isinstance(k, str)
            and k in _ALLOWED_OPERATIONS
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
    if "status" in raw:
        clean["status"] = _sanitize_str(
            raw.get("status"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_STATUSES
        )
    if "protocol_version" in raw:
        clean["protocol_version"] = _sanitize_str(
            raw.get("protocol_version"), extra_secrets=extra_secrets, pattern=_SAFE_RUN_OR_CALL_ID_RE
        )
    if "dataset_sha256" in raw:
        clean["dataset_sha256"] = _sanitize_str(
            raw.get("dataset_sha256"), extra_secrets=extra_secrets, pattern=_SAFE_SHA256_RE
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
    """Projeta evento de ledger por enums estritos e Decimal finito exato incluindo expoente (B08/B09)."""
    if not isinstance(raw, Mapping):
        return {}
    clean: dict[str, Any] = {}
    if "event" in raw:
        clean["event"] = _sanitize_str(
            raw.get("event"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_LEDGER_EVENTS
        )
    if "authorization_id" in raw:
        val = raw.get("authorization_id")
        clean["authorization_id"] = (
            None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_AUTH_ID_RE)
        )
    for id_k in ("run_id", "call_id"):
        if id_k in raw:
            val = raw.get(id_k)
            clean[id_k] = (
                None
                if val is None
                else _sanitize_str(val, extra_secrets=extra_secrets, pattern=_SAFE_RUN_OR_CALL_ID_RE)
            )
    if "operation" in raw:
        val = raw.get("operation")
        clean["operation"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_OPERATIONS)
        )
    if "provider" in raw:
        val = raw.get("provider")
        clean["provider"] = (
            None
            if val is None
            else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_PROVIDERS)
        )
    if "unit" in raw:
        val = raw.get("unit")
        clean["unit"] = (
            None if val is None else _sanitize_str(val, extra_secrets=extra_secrets, allowed_values=_ALLOWED_UNITS)
        )
    if "reason_code" in raw:
        val = raw.get("reason_code")
        clean["reason_code"] = (
            None
            if val is None
            else _sanitize_str(
                val,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_REASON_AND_SANITIZED_CODES,
                unknown_placeholder="[REDACTED_UNKNOWN_CODE]",
            )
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
            clean[dec_k] = _sanitize_decimal(raw.get(dec_k), extra_secrets=extra_secrets)
    if "pricing_hypothesis_invalidated" in raw and isinstance(
        raw.get("pricing_hypothesis_invalidated"), bool
    ):
        clean["pricing_hypothesis_invalidated"] = raw["pricing_hypothesis_invalidated"]
    if "utc" in raw:
        clean["utc"] = _sanitize_str(
            raw.get("utc"), extra_secrets=extra_secrets, pattern=_SAFE_ISO_UTC_RE
        )
    return clean


def is_valid_raw_wire_record_structure(raw_row: Any) -> bool:
    """Helper puro (B08 r8): valida estrutura mínima bruta ANTES da projeção segura,
    rejeitando `path=""` / apenas espaços, `method`/`host` vazios ou não-string e
    `transport` fora de `{"sync", "async"}`.
    """
    if not isinstance(raw_row, Mapping):
        return False
    transport = raw_row.get("transport")
    if not isinstance(transport, str) or transport.strip() not in {"sync", "async"}:
        return False
    for key in ("method", "host", "path"):
        val = raw_row.get(key)
        if not isinstance(val, str) or not val.strip():
            return False
    return True


def is_valid_wire_record_structure(clean_row: Mapping[str, Any]) -> bool:
    """Helper puro (B08): exige estrutura mínima de registro de wire projetado
    (`transport` sync/async e `method`/`host`/`path` não vazios), preservando
    marcadores estruturados como `[UNKNOWN_HTTP_METHOD]` para o oráculo causal B05.
    """
    if not isinstance(clean_row, Mapping):
        return False
    if clean_row.get("transport") not in {"sync", "async"}:
        return False
    for key in ("method", "host", "path"):
        val = clean_row.get(key)
        if not isinstance(val, str) or not val.strip():
            return False
    return True


def _sanitize_docker_list_with_status(
    items: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> tuple[list[dict[str, str]], bool, bool]:
    """Retorna `(itens_projetados, tipo_valido_lista, houve_descarte_ou_campo_invalido)` (B08)."""
    if not isinstance(items, list):
        return [], False, False
    out: list[dict[str, str]] = []
    had_filtered = False
    for item in items:
        if not isinstance(item, Mapping):
            had_filtered = True
            continue
        cid = _sanitize_str(item.get("id"), extra_secrets=extra_secrets, pattern=_SAFE_DOCKER_ID_RE)
        cname = _sanitize_str(
            item.get("name"), extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE
        )
        cimg = _sanitize_str(item.get("image"), extra_secrets=extra_secrets, pattern=_SAFE_IMAGE_RE)
        cstate = _sanitize_str(
            item.get("state"), extra_secrets=extra_secrets, allowed_values=_ALLOWED_DOCKER_STATES
        )
        if (
            not cid
            or cid.startswith("[REDACTED_")
            or not cname
            or cname.startswith("[REDACTED_")
            or not cimg
            or cimg.startswith("[REDACTED_")
            or not cstate
            or cstate.startswith("[REDACTED_")
        ):
            had_filtered = True
            continue
        out.append(
            {
                "id": cid,
                "name": cname,
                "image": cimg,
                "state": cstate,
            }
        )
    return out, True, had_filtered


def _sanitize_docker_list(
    items: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> list[dict[str, str]]:
    out, _, _ = _sanitize_docker_list_with_status(items, extra_secrets=extra_secrets)
    return out


def _sanitize_db_list_with_status(
    items: Any,
    *,
    extra_secrets: Sequence[str] = (),
) -> tuple[list[str], bool, bool]:
    """Retorna `(dbs_projetados, tipo_valido_lista, houve_descarte)` (B08)."""
    if not isinstance(items, list):
        return [], False, False
    out: list[str] = []
    had_filtered = False
    for item in items:
        s = _sanitize_str(item, extra_secrets=extra_secrets, pattern=_SAFE_DB_NAME_RE)
        if s is None or s.startswith("[REDACTED_"):
            had_filtered = True
        else:
            out.append(s)
    return out, True, had_filtered


def _sanitize_db_list(items: Any, *, extra_secrets: Sequence[str] = ()) -> list[str]:
    out, _, _ = _sanitize_db_list_with_status(items, extra_secrets=extra_secrets)
    return out


def _sanitize_error_tags(items: Any, *, extra_secrets: Sequence[str] = ()) -> list[str]:
    if not isinstance(items, list):
        return []
    tag_re = re.compile(r"^[a-zA-Z0-9_.:=-]{1,96}$")
    return [
        s
        for item in items
        if (s := _sanitize_str(item, extra_secrets=extra_secrets, pattern=tag_re)) is not None
    ]


def sanitize_resource_inventory(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
    phase_diagnostics_out: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    """Projeta inventário de recursos (inclusive parciais) por schema estrito (B08/B09)."""
    invalid_phases: list[str] = []
    filtered_phases: list[str] = []
    complete_phases: list[str] = []
    if not isinstance(raw, Mapping):
        if phase_diagnostics_out is not None:
            phase_diagnostics_out["invalid_phases"] = invalid_phases
            phase_diagnostics_out["filtered_phases"] = filtered_phases
            phase_diagnostics_out["complete_phases"] = complete_phases
        return {}
    clean: dict[str, Any] = {}
    if isinstance(raw.get("private_postgres_admin"), Mapping):
        pg = raw["private_postgres_admin"]
        pg_clean: dict[str, Any] = {
            "container_name": _sanitize_str(pg.get("container_name"), extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE),
            "container_id": _sanitize_str(pg.get("container_id"), extra_secrets=extra_secrets, pattern=_SAFE_DOCKER_ID_RE),
            "image": _sanitize_str(pg.get("image"), extra_secrets=extra_secrets, pattern=_SAFE_IMAGE_RE),
            "host": _sanitize_str(pg.get("host"), extra_secrets=extra_secrets, pattern=_SAFE_HOST_RE),
            "database": _sanitize_str(pg.get("database"), extra_secrets=extra_secrets, pattern=_SAFE_DB_NAME_RE),
        }
        if isinstance(pg.get("port"), int) and not isinstance(pg.get("port"), bool):
            pg_clean["port"] = pg["port"]
        if isinstance(pg.get("daemon"), Mapping):
            d = pg["daemon"]
            _inv_daemon_tokens = frozenset({"", "unknown", "none", "n/a", "<no value>", "null"})
            raw_digest = d.get("daemon_id_sha256_prefix")
            raw_daemon_id = d.get("daemon_id")
            if (
                isinstance(raw_digest, str)
                and re.fullmatch(r"[0-9a-fA-F]{12}", raw_digest.strip()) is not None
                and not _contains_sensitive_text(raw_digest, extra_secrets)
            ):
                daemon_digest = raw_digest.strip().lower()
            elif (
                isinstance(raw_daemon_id, str)
                and raw_daemon_id.strip().lower() not in _inv_daemon_tokens
            ):
                daemon_digest = hashlib.sha256(
                    raw_daemon_id.strip().encode("utf-8")
                ).hexdigest()[:12]
            else:
                daemon_digest = "[REDACTED_DAEMON_DIGEST]"
            pg_clean["daemon"] = {
                "daemon_id_sha256_prefix": daemon_digest,
                "server_version": _sanitize_str(d.get("server_version"), extra_secrets=extra_secrets, pattern=_SAFE_VERSION_RE),
                "docker_host_scheme": _sanitize_str(d.get("docker_host_scheme"), extra_secrets=extra_secrets, allowed_values=frozenset({"unix", "tcp"})),
                "docker_host_is_local": _sanitize_str(d.get("docker_host_is_local"), extra_secrets=extra_secrets, allowed_values=frozenset({"true", "false"})),
                "docker_config_isolated": _sanitize_str(d.get("docker_config_isolated"), extra_secrets=extra_secrets, allowed_values=frozenset({"true", "false"})),
            }
        clean["private_postgres_admin"] = pg_clean

    if isinstance(raw.get("sentinels"), Mapping):
        sent = raw["sentinels"]
        sent_clean: dict[str, Any] = {
            "sentinel_db": _sanitize_str(sent.get("sentinel_db"), extra_secrets=extra_secrets, pattern=_SAFE_DB_NAME_RE),
            "sentinel_qdrant_container": _sanitize_str(sent.get("sentinel_qdrant_container"), extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE),
            "sentinel_qdrant_id": _sanitize_str(sent.get("sentinel_qdrant_id"), extra_secrets=extra_secrets, pattern=_SAFE_DOCKER_ID_RE),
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
                pattern=_SAFE_CONTAINER_NAME_RE,
            ),
            "qdrant_container_id_during": _sanitize_str(
                obs.get("qdrant_container_id_during"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_DOCKER_ID_RE,
            ),
            "postgres_db_created_and_removed": _sanitize_str(
                obs.get("postgres_db_created_and_removed"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_DB_NAME_RE,
            ),
            "sentinel_qdrant_present_during": bool(obs.get("sentinel_qdrant_present_during")),
            "sentinel_db_present_during": bool(obs.get("sentinel_db_present_during")),
            "daemon_id_matches_fixture": (
                obs.get("daemon_id_matches_fixture")
                if isinstance(obs.get("daemon_id_matches_fixture"), bool)
                else None
            ),
        }

    for key in ("docker_before", "docker_during", "docker_after", "docker_after_fixture"):
        if key in raw:
            proj_docker, valid_type, had_filtered = _sanitize_docker_list_with_status(
                raw.get(key), extra_secrets=extra_secrets
            )
            if not valid_type:
                invalid_phases.append(key)
            else:
                clean[key] = proj_docker
                if had_filtered:
                    filtered_phases.append(key)
                else:
                    complete_phases.append(key)

    for key in ("pg_dbs_before", "pg_dbs_during", "pg_dbs_after", "pg_dbs_after_fixture"):
        if key in raw:
            proj_dbs, valid_type, had_filtered = _sanitize_db_list_with_status(
                raw.get(key), extra_secrets=extra_secrets
            )
            if not valid_type:
                invalid_phases.append(key)
            else:
                clean[key] = proj_dbs
                if had_filtered:
                    filtered_phases.append(key)
                else:
                    complete_phases.append(key)

    if phase_diagnostics_out is not None:
        phase_diagnostics_out["invalid_phases"] = sorted(invalid_phases)
        phase_diagnostics_out["filtered_phases"] = sorted(filtered_phases)
        phase_diagnostics_out["complete_phases"] = sorted(complete_phases)

    if isinstance(raw.get("fixture_cleanup"), Mapping):
        fc = raw["fixture_cleanup"]
        raw_db_cleanup = fc.get("sentinel_db_cleanup")
        clean["fixture_cleanup"] = {
            "sentinel_qdrant_container": _sanitize_str(
                fc.get("sentinel_qdrant_container"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_CONTAINER_NAME_RE,
            ),
            "sentinel_qdrant_id": _sanitize_str(
                fc.get("sentinel_qdrant_id"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_DOCKER_ID_RE,
            ),
            "sentinel_qdrant_absent_after_fixture": bool(fc.get("sentinel_qdrant_absent_after_fixture")),
            "sentinel_db": _sanitize_str(
                fc.get("sentinel_db"),
                extra_secrets=extra_secrets,
                pattern=_SAFE_DB_NAME_RE,
            ),
            "sentinel_db_creation_uncertain": (
                fc.get("sentinel_db_creation_uncertain")
                if isinstance(fc.get("sentinel_db_creation_uncertain"), bool)
                else None
            ),
            "sentinel_db_cleanup": (
                _sanitize_str(
                    raw_db_cleanup,
                    extra_secrets=extra_secrets,
                    allowed_values=_ALLOWED_SENTINEL_DB_CLEANUP_STATUSES,
                )
                if raw_db_cleanup is not None
                else None
            ),
            "sentinel_db_absent_after_fixture": bool(fc.get("sentinel_db_absent_after_fixture")),
            "post_inventory_complete": bool(fc.get("post_inventory_complete")),
            "conclusive": bool(fc.get("conclusive")),
            "cleanup_errors": _sanitize_error_tags(fc.get("cleanup_errors"), extra_secrets=extra_secrets),
        }

    if isinstance(raw.get("during_daemon"), Mapping):
        dd = raw["during_daemon"]
        clean["during_daemon"] = {
            "daemon_id_sha256_prefix": _sanitize_str(
                dd.get("daemon_id_sha256_prefix"),
                extra_secrets=extra_secrets,
                pattern=re.compile(r"^[0-9a-f]{12}$"),
            ),
            "server_version": _sanitize_str(dd.get("server_version"), extra_secrets=extra_secrets, pattern=_SAFE_VERSION_RE),
            "daemon_identity_valid": (
                dd.get("daemon_identity_valid")
                if isinstance(dd.get("daemon_identity_valid"), bool)
                else None
            ),
            "matches_fixture": (
                dd.get("matches_fixture") if isinstance(dd.get("matches_fixture"), bool) else None
            ),
            "matches_version": (
                dd.get("matches_version") if isinstance(dd.get("matches_version"), bool) else None
            ),
        }

    return clean


def _classify_text_prefix_diagnostic(text: str) -> str:
    if text.startswith("task: question answering | query:"):
        return "query"
    if text.startswith("title: ") and " | text: " in text:
        return "document"
    return "unknown"


def extract_embedding_wire_details(
    body: Any,
) -> tuple[Any, bool, list[Any], str | None, str, int, str, bool]:
    """Extrai `taskType` literal do payload bruto de embeddings (B04/A2), validando
    toda a estrutura (`requests`, `content`, `content.parts`, `text`, `taskType`)
    em TODOS os itens do lote sem nunca levantar `TypeError` nem sintetizar identidade.

    - Omissão de `content`, `parts`, `parts` vazio ou `text` em qualquer item marca
      `wire_payload_malformed=True` e `effective_kind=None`.
    - Payload estruturalmente válido com `taskType` ausente mantém `wire_payload_malformed=False`,
      `wire_task_type_present=False`, `wire_task_type=None`, `effective_kind=None`.
    """
    if not isinstance(body, dict):
        return None, False, [], None, "unknown", 0, "", True

    def _extract_item_text(item: Mapping[str, Any]) -> tuple[str, bool]:
        if "content" not in item:
            return "", True
        content = item.get("content")
        if not isinstance(content, dict):
            return "", True
        if "parts" not in content:
            return "", True
        parts = content.get("parts")
        if not isinstance(parts, list) or not parts:
            return "", True
        texts: list[str] = []
        for part in parts:
            if not isinstance(part, dict):
                return "", True
            if "text" not in part:
                return "", True
            text_val = part.get("text")
            if not isinstance(text_val, str):
                return "", True
            texts.append(text_val)
        return " ".join(texts), False

    malformed = False
    if "requests" in body:
        requests_list = body.get("requests")
        if (
            not isinstance(requests_list, list)
            or not requests_list
            or any(not isinstance(item, dict) for item in requests_list)
        ):
            return None, False, [], None, "unknown", 0, "", True
        first = requests_list[0]
        present_flags = ["taskType" in item for item in requests_list]
        wire_task_type_present = all(present_flags)
        wire_task_type = first.get("taskType")
        wire_task_types = [item.get("taskType") for item in requests_list]
        item_texts: list[str] = []
        for item in requests_list:
            item_text, item_bad = _extract_item_text(item)
            if item_bad:
                malformed = True
            item_texts.append(item_text)
        text = "" if malformed else item_texts[0]
        item_count = len(requests_list)
        item_diag_kinds = [_classify_text_prefix_diagnostic(t) for t in item_texts]
    else:
        wire_task_type_present = "taskType" in body
        wire_task_type = body.get("taskType")
        wire_task_types = [wire_task_type]
        text, malformed = _extract_item_text(body)
        if malformed:
            text = ""
        item_count = 1
        item_diag_kinds = [_classify_text_prefix_diagnostic(text)]

    if (
        not malformed
        and wire_task_type_present
        and item_count >= 1
        and isinstance(wire_task_type, str)
        and wire_task_type in KNOWN_EMBEDDING_TASK_TYPES
        and len(wire_task_types) == item_count
        and all(isinstance(tt, str) and tt == wire_task_type for tt in wire_task_types)
    ):
        effective_kind: str | None = (
            "document" if wire_task_type == "RETRIEVAL_DOCUMENT" else "query"
        )
    else:
        effective_kind = None

    if malformed:
        diag_kind = "unknown"
    elif item_diag_kinds and len(set(item_diag_kinds)) == 1:
        diag_kind = item_diag_kinds[0]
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
        malformed,
    )


def extract_embedding_wire_observation(
    body: Any,
    *,
    last_admitted_operation: str | None = None,
) -> dict[str, Any]:
    """Produz dicionário de observação de embedding a partir do payload bruto (B04/A2)."""
    (
        wire_task_type,
        wire_task_type_present,
        wire_task_types,
        effective_kind,
        diag_kind,
        item_count,
        _,
        malformed,
    ) = extract_embedding_wire_details(body)
    obs: dict[str, Any] = {
        "wire_task_type": wire_task_type,
        "wire_task_type_present": wire_task_type_present,
        "wire_task_types": wire_task_types,
        "wire_effective_embedding_kind": effective_kind,
        "payload_text_kind_diagnostic": diag_kind,
        "item_count": item_count,
        "wire_payload_malformed": malformed,
    }
    if last_admitted_operation is not None:
        obs["last_admitted_operation"] = last_admitted_operation
    return obs


def classify_effective_embedding_observations(
    observations: Sequence[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Oráculo estrito A2: classifica embeddings EXCLUSIVAMENTE por `wire_task_type` literal,
    validando tipo, forma, presença explícita e cardinalidade do lote de ponta a ponta.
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


def _sanitize_timeout_cleanup_payload(
    raw: Mapping[str, Any],
    *,
    extra_secrets: Sequence[str] = (),
) -> dict[str, Any]:
    return {
        "status": _sanitize_str(
            raw.get("status"),
            extra_secrets=extra_secrets,
            allowed_values=frozenset({"clean", "inconclusive", "error", "not_applicable"}),
        ),
        "conclusive": bool(raw.get("conclusive")),
        "identified_containers": [
            {
                "container_name": _sanitize_str(
                    c.get("container_name"), extra_secrets=extra_secrets, pattern=_SAFE_CONTAINER_NAME_RE
                ),
                "container_id": _sanitize_str(
                    c.get("container_id"), extra_secrets=extra_secrets, pattern=_SAFE_DOCKER_ID_RE
                ),
                "status": _sanitize_str(
                    c.get("status"),
                    extra_secrets=extra_secrets,
                    allowed_values=frozenset(
                        {
                            "removed_by_id",
                            "absent_by_id",
                            "inconclusive_missing_container_id",
                            "inconclusive_identity_mismatch",
                            "inconclusive_remove_failed",
                            "inconclusive_no_docker_env",
                            "inconclusive_daemon_unverified",
                        }
                    ),
                ),
            }
            for c in (raw.get("identified_containers") or [])
            if isinstance(c, Mapping)
        ],
        "identified_databases": [
            {
                "database_name": _sanitize_str(
                    d.get("database_name"), extra_secrets=extra_secrets, pattern=_SAFE_DB_NAME_RE
                ),
                "status": _sanitize_str(
                    d.get("status"),
                    extra_secrets=extra_secrets,
                    allowed_values=frozenset(
                        {
                            "dropped",
                            "absent",
                            "inconclusive_no_admin",
                            "inconclusive_error",
                            "inconclusive_db_creation_uncertain",
                            "inconclusive_daemon_unverified",
                        }
                    ),
                ),
            }
            for d in (raw.get("identified_databases") or [])
            if isinstance(d, Mapping)
        ],
        "errors": _sanitize_error_tags(raw.get("errors"), extra_secrets=extra_secrets),
    }


def _sanitize_bundle_dir_prefix(
    case_name: str,
    *,
    extra_secrets: Sequence[str] = (),
) -> str:
    """Usa exclusivamente nomes canônicos de cenários T-054 para o prefixo do diretório
    do bundle (B09), nunca texto livre validado apenas por regex.
    """
    if not isinstance(case_name, str):
        return "sanitized_case"
    trimmed = case_name.strip()
    if not trimmed or _contains_sensitive_text(trimmed, extra_secrets):
        return "sanitized_case"
    if trimmed in _CANONICAL_CASE_NAMES:
        return trimmed
    return "sanitized_case"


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
    scenario_requirements: Mapping[str, Any] | None = None,
) -> Path:
    """Exporta evidências sanitizadas em diretório exclusivo por tentativa (B08/B09):
    - Nome de diretório sanitizado ANTES da criação (`<sanitized_case>__<attempt_id>`).
    - Nomes fixos para manifestos (`manifest_01_sanitized.json`, ...).
    - Preserva evidência parcial (`during_inventory`, `timeout_cleanup`, fases já capturadas).
    - Valida `Decimal` finito exato incluindo expoente (`0E-7`) e sinaliza linhas inválidas
      ou sem esquema obrigatório (inclusive `{}`).
    - Aplica requisitos de artefatos por cenário (`scenario_requirements`) e explicita
      ausências esperadas pré-bootstrap.
    - Marca `bundle_complete` e `incomplete_reasons` fail-closed.
    """
    safe_case_dir = _sanitize_bundle_dir_prefix(case_name, extra_secrets=extra_secrets)
    attempt_id = uuid4().hex[:10]
    case_dir = target_dir / f"{safe_case_dir}__{attempt_id}"
    case_dir.mkdir(parents=True, exist_ok=False)

    def _write_jsonl(filename: str, rows: Sequence[Mapping[str, Any]]) -> None:
        lines = [json.dumps(dict(r), sort_keys=True, ensure_ascii=False) for r in rows]
        (case_dir / filename).write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    incomplete_reasons: list[str] = []
    if run_result is None:
        incomplete_reasons.append("missing_run_result")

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
                "stage": _sanitize_str(
                    e.get("stage"),
                    extra_secrets=extra_secrets,
                    allowed_values=_ALLOWED_OBSERVER_ERROR_STAGES,
                    unknown_placeholder="[UNKNOWN_STAGE]",
                ),
                "error_class": _sanitize_str(
                    e.get("error_class"),
                    extra_secrets=extra_secrets,
                    allowed_values=_ALLOWED_EXCEPTION_CLASSES,
                    unknown_placeholder="[UNKNOWN_EXCEPTION_CLASS]",
                ),
                "channel": _sanitize_str(
                    e.get("channel", "file"),
                    extra_secrets=extra_secrets,
                    allowed_values=frozenset({"file", "stderr_fallback"}),
                ),
            }
            for e in run_result.observer_errors
            if isinstance(e, Mapping)
        ]
        if run_result is not None
        else []
    )
    if obs_err_rows:
        incomplete_reasons.append("observer_errors_present")
    if run_result is not None and any(v > 0 for v in run_result.malformed_trace_lines.values()):
        incomplete_reasons.append("malformed_trace_lines")
    if run_result is not None and run_result.timed_out:
        incomplete_reasons.append("cli_timed_out")

    # B07/B10-1: validação unificada de processo via helper puro compartilhado.
    req_parent_exit = (
        bool(scenario_requirements.get("require_parent_exit", True))
        if isinstance(scenario_requirements, Mapping)
        else True
    )
    req_forbid_child = (
        bool(scenario_requirements.get("forbid_child_process", False))
        if isinstance(scenario_requirements, Mapping)
        else False
    )
    if isinstance(scenario_requirements, Mapping) and "require_child_exit" in scenario_requirements:
        req_child_exit = bool(scenario_requirements.get("require_child_exit"))
    else:
        req_child_exit = not req_forbid_child

    # B07/B10-1 (r8): avalia a MESMA entrada bruta (`run_result.process_trace`) usada pelo
    # adaptador JSONL/fallback e pelo oráculo de isolamento; `proc_rows` projeta separadamente
    # apenas para persistência segura em disco.
    raw_process_trace = run_result.process_trace if run_result is not None else []
    proc_eval = evaluate_process_trace_integrity(
        raw_process_trace,
        expect_parent=req_parent_exit,
        expect_child=req_child_exit,
        forbid_child=req_forbid_child,
    )
    has_process_exit_event = bool(proc_eval["any_exit_present"])
    in_memory_obs_failures = int(proc_eval["in_memory_observer_failure_count"])
    if run_result is not None:
        for proc_reason in proc_eval["reasons"]:
            if proc_reason not in incomplete_reasons:
                incomplete_reasons.append(proc_reason)

    _write_jsonl("process_trace.jsonl", proc_rows)
    _write_jsonl("wire_trace.jsonl", wire_rows)
    _write_jsonl("boundary_trace.jsonl", boundary_rows)
    _write_jsonl("network_violations.jsonl", net_rows)
    _write_jsonl("sandbox_events.jsonl", sandbox_rows)
    _write_jsonl("observer_errors.jsonl", obs_err_rows)

    has_calibration_report = False
    invalid_calibration_report = False
    manifest_count = 0
    invalid_manifest_count = 0
    canonical_manifest_present = False
    manifest_run_id: str | None = None
    manifest_auth_id: str | None = None
    if output_dir.is_dir():
        for idx, manifest_file in enumerate(sorted(output_dir.glob("*manifest*.json")), start=1):
            if manifest_file.is_file():
                parsed_manifest = read_json_object(manifest_file)
                if parsed_manifest is not None:
                    manifest_count += 1
                    sanitized_manifest = sanitize_manifest_payload(
                        parsed_manifest, extra_secrets=extra_secrets
                    )
                    if manifest_file.name == "t053-manifest.json" and not manifest_file.is_symlink():
                        canonical_manifest_present = True
                        raw_m_run_id = sanitized_manifest.get("run_id")
                        if isinstance(raw_m_run_id, str) and raw_m_run_id.strip():
                            manifest_run_id = raw_m_run_id
                        raw_m_auth_id = sanitized_manifest.get("authorization_id")
                        if isinstance(raw_m_auth_id, str) and raw_m_auth_id.strip():
                            manifest_auth_id = raw_m_auth_id
                    (case_dir / f"manifest_{idx:02d}_sanitized.json").write_text(
                        json.dumps(sanitized_manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                        encoding="utf-8",
                    )
                else:
                    invalid_manifest_count += 1
                    incomplete_reasons.append("invalid_manifest_json")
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
            else:
                invalid_calibration_report = True
                incomplete_reasons.append("invalid_calibration_report_json")

    sanitized_ledger_rows: list[dict[str, Any]] = []
    valid_ledger_entries: list[tuple[Path, dict[str, Any]]] = []
    invalid_ledger_lines = 0
    ledger_source_present = False
    if history_root.is_dir():
        for ledger_file in sorted(history_root.rglob("*.jsonl")):
            if ledger_file.is_file() and not ledger_file.name.startswith("."):
                for line_no, line in enumerate(
                    ledger_file.read_text(encoding="utf-8", errors="replace").splitlines(),
                    start=1,
                ):
                    if line.strip():
                        ledger_source_present = True
                        try:
                            raw_ev = json.loads(line)
                        except json.JSONDecodeError:
                            invalid_ledger_lines += 1
                            sanitized_ledger_rows.append(
                                {"event": "[INVALID_LEDGER_LINE]", "line_number": line_no}
                            )
                            continue
                        # B08: objeto sem campo `event` válido (ex.: `{}`) é linha inválida de ledger.
                        if (
                            isinstance(raw_ev, Mapping)
                            and isinstance(raw_ev.get("event"), str)
                            and raw_ev.get("event") in _ALLOWED_LEDGER_EVENTS
                        ):
                            clean_led = sanitize_ledger_event(raw_ev, extra_secrets=extra_secrets)
                            sanitized_ledger_rows.append(clean_led)
                            valid_ledger_entries.append((ledger_file, clean_led))
                        else:
                            invalid_ledger_lines += 1
                            sanitized_ledger_rows.append(
                                {"event": "[INVALID_LEDGER_LINE]", "line_number": line_no}
                            )
    if invalid_ledger_lines > 0:
        incomplete_reasons.append("invalid_ledger_lines")
    if sanitized_ledger_rows:
        _write_jsonl("ledger.jsonl", sanitized_ledger_rows)

    # Mescla evidência parcial `during_inventory` mesmo quando inventário completo não foi fechado (B08).
    merged_inventory: dict[str, Any] = dict(resource_inventory) if resource_inventory is not None else {}
    if run_result is not None and isinstance(run_result.during_inventory, Mapping):
        if "docker_during" not in merged_inventory and "docker_during" in run_result.during_inventory:
            merged_inventory["docker_during"] = run_result.during_inventory["docker_during"]
        if "pg_dbs_during" not in merged_inventory and "pg_dbs_during" in run_result.during_inventory:
            merged_inventory["pg_dbs_during"] = run_result.during_inventory["pg_dbs_during"]
        if "during_daemon" not in merged_inventory and "daemon" in run_result.during_inventory:
            merged_inventory["during_daemon"] = run_result.during_inventory["daemon"]

    phase_diag: dict[str, list[str]] = {
        "invalid_phases": [],
        "filtered_phases": [],
        "complete_phases": [],
    }
    sanitized_inv: dict[str, Any] = (
        sanitize_resource_inventory(
            merged_inventory, extra_secrets=extra_secrets, phase_diagnostics_out=phase_diag
        )
        if merged_inventory
        else {}
    )
    # B08: distinguir lista vazia válida (`[]`) de fase não-lista (`invalid_inventory_phase:*`)
    # e de lista com descarte/campo inválido (`filtered_inventory_phase:*`).
    for bad_phase in phase_diag["invalid_phases"]:
        incomplete_reasons.append(f"invalid_inventory_phase:{bad_phase}")
    for filt_phase in phase_diag["filtered_phases"]:
        incomplete_reasons.append(f"filtered_inventory_phase:{filt_phase}")
    present_inventory_phases = sorted(phase_diag["complete_phases"])
    has_resource_inventory = len(present_inventory_phases) > 0
    if sanitized_inv:
        fc = sanitized_inv.get("fixture_cleanup")
        if isinstance(fc, Mapping) and (
            fc.get("cleanup_errors")
            or fc.get("conclusive") is False
            or fc.get("post_inventory_complete") is False
        ):
            incomplete_reasons.append("fixture_cleanup_incomplete")
        (case_dir / "resource_inventory.json").write_text(
            json.dumps(sanitized_inv, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    has_timeout_cleanup = False
    timeout_cleanup_conclusive: bool | None = None
    if run_result is not None and isinstance(run_result.timeout_cleanup, Mapping):
        has_timeout_cleanup = True
        sanitized_tc = _sanitize_timeout_cleanup_payload(
            run_result.timeout_cleanup, extra_secrets=extra_secrets
        )
        timeout_cleanup_conclusive = bool(sanitized_tc.get("conclusive"))
        if not timeout_cleanup_conclusive:
            incomplete_reasons.append("timeout_cleanup_inconclusive")
        (case_dir / "timeout_cleanup.json").write_text(
            json.dumps(sanitized_tc, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )

    # B08 (r8): validação estrutural mínima bruta ANTES da projeção + projeção segura
    # (preservando `[UNKNOWN_HTTP_METHOD]` do B05) + contagem de linhas malformadas de wire.
    raw_wire_trace = run_result.wire_trace if run_result is not None else []
    valid_wire_count = sum(
        1
        for raw_row, clean_row in zip(raw_wire_trace, wire_rows)
        if is_valid_raw_wire_record_structure(raw_row) and is_valid_wire_record_structure(clean_row)
    )
    malformed_wire_lines = (
        int(run_result.malformed_trace_lines.get("wire_trace", 0))
        if run_result is not None
        else 0
    )
    invalid_wire_count = (len(wire_rows) - valid_wire_count) + malformed_wire_lines
    if invalid_wire_count > 0:
        incomplete_reasons.append("invalid_wire_trace_records")

    # B08: presença real de origem (distinta de validade; JSONL vazio gravado pelo exportador != presente).
    source_presence: dict[str, bool] = {
        "ledger": ledger_source_present,
        "manifest": (manifest_count > 0 or invalid_manifest_count > 0),
        "calibration_report": (has_calibration_report or invalid_calibration_report),
        "resource_inventory": bool(merged_inventory),
        "wire_trace": bool(
            len(wire_rows) > 0
            or (run_result is not None and run_result.malformed_trace_lines.get("wire_trace", 0) > 0)
        ),
        "boundary_trace": bool(
            len(boundary_rows) > 0
            or (run_result is not None and run_result.malformed_trace_lines.get("boundary_trace", 0) > 0)
        ),
    }

    # B08: requisitos explícitos por cenário (com contradição ativa em expected_absent_artifacts
    # e vínculo da abertura `opening` ao run_id da própria tentativa e autorização).
    expected_absent: list[str] = []
    if isinstance(scenario_requirements, Mapping):
        raw_exp_abs = scenario_requirements.get("expected_absent_artifacts")
        if isinstance(raw_exp_abs, Sequence) and not isinstance(raw_exp_abs, (str, bytes)):
            expected_absent = sorted(
                s
                for item in raw_exp_abs
                if (
                    s := _sanitize_str(
                        item,
                        extra_secrets=extra_secrets,
                        allowed_values=frozenset(
                            {
                                "ledger",
                                "manifest",
                                "calibration_report",
                                "resource_inventory",
                                "wire_trace",
                                "boundary_trace",
                            }
                        ),
                    )
                )
                is not None
            )
        for absent_art in expected_absent:
            if source_presence.get(absent_art, False):
                incomplete_reasons.append(f"unexpected_present_artifact:{absent_art}")
        if scenario_requirements.get("require_ledger") and len(valid_ledger_entries) == 0:
            incomplete_reasons.append("missing_required_ledger")
        if scenario_requirements.get("require_manifest") or scenario_requirements.get("require_ledger_opening"):
            expected_auth_id = str(
                scenario_requirements.get("expected_authorization_id") or AUTHORIZATION_ID
            )
            stdout_run_id: str | None = None
            stdout_auth_id: str | None = None
            if run_result is not None and isinstance(run_result.stdout_json, Mapping):
                raw_s_run_id = run_result.stdout_json.get("run_id")
                if isinstance(raw_s_run_id, str) and raw_s_run_id.strip():
                    stdout_run_id = raw_s_run_id
                raw_s_auth_id = run_result.stdout_json.get("authorization_id")
                if isinstance(raw_s_auth_id, str) and raw_s_auth_id.strip():
                    stdout_auth_id = raw_s_auth_id
            expected_req_run_id = (
                str(scenario_requirements["expected_run_id"])
                if isinstance(scenario_requirements.get("expected_run_id"), str)
                and scenario_requirements["expected_run_id"].strip()
                else None
            )
            # B08 (r10): exigir manifesto CANÔNICO próprio (`output_dir / "t053-manifest.json"`)
            # sem fallback por outro JSON que case com `*manifest*.json`, e exigir `run_id` +
            # `authorization_id` presentes em stdout E no manifesto canônico, com igualdade e
            # autorização T-048 esperada.
            if not canonical_manifest_present:
                incomplete_reasons.append("missing_required_canonical_manifest")
                if manifest_count == 0:
                    incomplete_reasons.append("missing_required_manifest")
            else:
                if manifest_run_id is None:
                    incomplete_reasons.append("missing_canonical_manifest_run_id")
                if manifest_auth_id is None:
                    incomplete_reasons.append("missing_canonical_manifest_authorization_id")
                elif manifest_auth_id != expected_auth_id:
                    incomplete_reasons.append("mismatched_canonical_manifest_authorization_id")
            if stdout_run_id is None:
                incomplete_reasons.append("missing_stdout_run_id")
            if stdout_auth_id is None:
                incomplete_reasons.append("missing_stdout_authorization_id")
            elif stdout_auth_id != expected_auth_id:
                incomplete_reasons.append("mismatched_stdout_authorization_id")
            if stdout_run_id is not None and manifest_run_id is not None and stdout_run_id != manifest_run_id:
                incomplete_reasons.append("mismatched_stdout_manifest_run_id")
            if expected_req_run_id is not None and (
                stdout_run_id != expected_req_run_id or manifest_run_id != expected_req_run_id
            ):
                incomplete_reasons.append("mismatched_expected_run_id")

            if scenario_requirements.get("require_ledger_opening"):
                attempt_run_id = (
                    stdout_run_id
                    if (
                        canonical_manifest_present
                        and stdout_run_id is not None
                        and manifest_run_id is not None
                        and stdout_run_id == manifest_run_id
                        and (expected_req_run_id is None or expected_req_run_id == stdout_run_id)
                    )
                    else None
                )
                auth_coherent = bool(
                    canonical_manifest_present
                    and stdout_auth_id == expected_auth_id
                    and manifest_auth_id == expected_auth_id
                )
                expected_ledger_path = (
                    (history_root.resolve() / f"run-{attempt_run_id}" / "ledger.jsonl")
                    if attempt_run_id
                    else None
                )
                # Se existir manifesto da tentativa sob history_root/run-<id>/manifest.json, exige coerência.
                run_dir_manifest_coherent = True
                if attempt_run_id:
                    run_dir_manifest_path = history_root.resolve() / f"run-{attempt_run_id}" / "manifest.json"
                    if run_dir_manifest_path.is_file():
                        run_dir_manifest_obj = read_json_object(run_dir_manifest_path)
                        if (
                            not isinstance(run_dir_manifest_obj, Mapping)
                            or run_dir_manifest_obj.get("run_id") != attempt_run_id
                            or run_dir_manifest_obj.get("authorization_id") != expected_auth_id
                        ):
                            run_dir_manifest_coherent = False
                has_bound_opening = bool(
                    attempt_run_id
                    and auth_coherent
                    and run_dir_manifest_coherent
                    and expected_ledger_path is not None
                    and _SAFE_RUN_OR_CALL_ID_RE.fullmatch(attempt_run_id)
                    and any(
                        l_path.resolve() == expected_ledger_path
                        and l_ev.get("event") == "opening"
                        and l_ev.get("authorization_id") == expected_auth_id
                        and (l_ev.get("run_id") is None or l_ev.get("run_id") == attempt_run_id)
                        for l_path, l_ev in valid_ledger_entries
                    )
                )
                if not has_bound_opening:
                    incomplete_reasons.append("missing_required_ledger_opening")
        if scenario_requirements.get("forbid_ledger_admitted"):
            if any(l_ev.get("event") == "admitted" for _, l_ev in valid_ledger_entries):
                incomplete_reasons.append("unexpected_ledger_admitted")
        if scenario_requirements.get("require_calibration_report") and not has_calibration_report:
            incomplete_reasons.append("missing_required_calibration_report")
        if scenario_requirements.get("require_resource_inventory") and not has_resource_inventory:
            incomplete_reasons.append("missing_required_resource_inventory")
        req_inv_phases = scenario_requirements.get("required_inventory_phases")
        if isinstance(req_inv_phases, Sequence) and not isinstance(req_inv_phases, (str, bytes)):
            for phase_key in req_inv_phases:
                if phase_key not in present_inventory_phases:
                    incomplete_reasons.append(f"missing_required_inventory_phase:{phase_key}")
        if scenario_requirements.get("require_wire_trace") and valid_wire_count == 0:
            incomplete_reasons.append("missing_required_wire_trace")
        if scenario_requirements.get("require_boundary_trace") and len(boundary_rows) == 0:
            incomplete_reasons.append("missing_required_boundary_trace")

    cli_status: str | None = None
    cli_reason: str | None = None
    cli_exception_class: str | None = None
    if run_result is not None and isinstance(run_result.stdout_json, Mapping):
        cli_status = _sanitize_str(
            run_result.stdout_json.get("status"),
            extra_secrets=extra_secrets,
            allowed_values=_ALLOWED_STATUSES,
        )
        cli_reason = _sanitize_str(
            run_result.stdout_json.get("reason_code"),
            extra_secrets=extra_secrets,
            allowed_values=_ALLOWED_REASON_AND_SANITIZED_CODES,
            unknown_placeholder="[REDACTED_UNKNOWN_CODE]",
        )
    elif boundary_rows:
        # B05: caminho sem JSON em stdout (ex.: output_dir_already_exists pré-try).
        uncaught = [
            ev for ev in boundary_rows if ev.get("stage") == "launcher.uncaught_exception"
        ]
        if uncaught:
            last_uncaught = uncaught[-1]
            cli_exception_class = last_uncaught.get("exception_class")
            cli_reason = last_uncaught.get("sanitized_code")
            if cli_exception_class == "FinancialGuardBlockedError":
                cli_status = "Bloqueado"

    sanitized_oracle_outcome = (
        _sanitize_str(
            oracle_outcome,
            extra_secrets=extra_secrets,
            allowed_values=_ALLOWED_STATUSES,
        )
        or "Nao_avaliado"
    )
    bundle_complete = len(incomplete_reasons) == 0
    effective_evidence_status = (
        "Bloqueado"
        if (not bundle_complete and sanitized_oracle_outcome == "Passou")
        else sanitized_oracle_outcome
    )

    summary_payload: dict[str, Any] = {
        "schema": "t054-r11-evidence-summary-v1",
        "attempt_id": attempt_id,
        "case_name": safe_case_dir,
        "cli_returncode": run_result.returncode if run_result is not None else None,
        "cli_status": cli_status,
        "cli_reason_code": cli_reason,
        "cli_exception_class": cli_exception_class,
        "timed_out": run_result.timed_out if run_result is not None else False,
        "oracle_outcome": sanitized_oracle_outcome,
        "oracle_failure_class": (
            _sanitize_str(
                oracle_failure_class,
                extra_secrets=extra_secrets,
                allowed_values=_ALLOWED_EXCEPTION_CLASSES,
                unknown_placeholder="[UNKNOWN_EXCEPTION_CLASS]",
            )
            if oracle_failure_class
            else None
        ),
        "bundle_complete": bundle_complete,
        "incomplete_reasons": sorted(set(incomplete_reasons)),
        "expected_absent_artifacts": expected_absent,
        "effective_evidence_status": effective_evidence_status,
        "wire_trace_count": len(wire_rows),
        "valid_wire_trace_count": valid_wire_count,
        "invalid_wire_trace_count": invalid_wire_count,
        "process_trace_count": len(proc_rows),
        "has_process_exit_event": has_process_exit_event,
        "has_parent_process_exit_event": bool(proc_eval["parent_paired"]),
        "has_child_process_exit_event": bool(proc_eval["child_paired"]),
        "invalid_process_exit_counter": not bool(proc_eval["exit_counter_valid"]),
        "in_memory_observer_failure_count": in_memory_obs_failures,
        "present_inventory_phases": present_inventory_phases,
        "invalid_inventory_phases": list(phase_diag["invalid_phases"]),
        "filtered_inventory_phases": list(phase_diag["filtered_phases"]),
        "boundary_trace_count": len(boundary_rows),
        "network_violations_count": len(net_rows),
        "observer_errors_count": len(obs_err_rows),
        "stderr_observer_error_count": run_result.stderr_observer_error_count if run_result is not None else 0,
        "malformed_trace_lines": dict(run_result.malformed_trace_lines) if run_result is not None else {},
        "ledger_events_count": len(sanitized_ledger_rows),
        "invalid_ledger_lines_count": invalid_ledger_lines,
        "manifest_count": manifest_count,
        "has_resource_inventory": has_resource_inventory,
        "has_calibration_report": has_calibration_report,
        "has_timeout_cleanup": has_timeout_cleanup,
        "timeout_cleanup_conclusive": timeout_cleanup_conclusive,
    }
    (case_dir / "summary.json").write_text(
        json.dumps(summary_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return case_dir


class EvidenceExportScope:
    """Coleta resultado CLI, inventário incremental por fase e resultado real do oráculo pytest
    para exportar evidências duráveis fail-closed no `finally` sem mascarar exceção ativa (B08).
    """

    def __init__(
        self,
        *,
        case_name: str,
        history_root: Path,
        output_dir: Path,
        durable_evidence_dir: Path | None = None,
        fail_closed_on_incomplete: bool = True,
        require_destination: bool = True,
        scenario_requirements: Mapping[str, Any] | None = None,
    ) -> None:
        self.case_name = case_name
        self.history_root = history_root
        self.output_dir = output_dir
        self.durable_evidence_dir = durable_evidence_dir
        self.fail_closed_on_incomplete = fail_closed_on_incomplete
        self.require_destination = require_destination
        self.scenario_requirements = dict(scenario_requirements) if scenario_requirements is not None else None
        self.run_result: CliRunResult | None = None
        self.resource_inventory: dict[str, Any] = {}
        self.extra_secrets: list[str] = []
        self.exported_dir: Path | None = None
        self.export_error: str | None = None

    def set_run_result(self, result: CliRunResult) -> None:
        self.run_result = result

    def set_resource_inventory(self, inventory: Mapping[str, Any]) -> None:
        self.resource_inventory = dict(inventory)

    def update_resource_inventory(self, **phases: Any) -> None:
        """Registra incrementalmente fases de inventário antes dos asserts (B08)."""
        for key, value in phases.items():
            if value is not None:
                self.resource_inventory[key] = value

    def add_extra_secret(self, secret: str) -> None:
        if secret:
            self.extra_secrets.append(secret)

    def _resolve_target_dir(self) -> Path | None:
        if self.durable_evidence_dir is not None:
            return self.durable_evidence_dir
        env_export = os.environ.get("T054_R11_EVIDENCE_DIR", "").strip()
        return Path(env_export) if env_export else None

    def finalize(
        self,
        *,
        oracle_outcome: str,
        oracle_failure_class: str | None = None,
        has_active_exception: bool = False,
    ) -> Path | None:
        target = self._resolve_target_dir()
        if target is None:
            if self.require_destination:
                self.export_error = "MissingEvidenceDestination"
                if not has_active_exception:
                    raise AssertionError(
                        "Bloqueado (A5 — destino durável obrigatório ausente para exportação de "
                        "evidências; defina `T054_R11_EVIDENCE_DIR` ou `durable_evidence_dir`)."
                    )
            return None
        self.exported_dir = export_sanitized_evidence_bundle(
            target,
            case_name=self.case_name,
            run_result=self.run_result,
            history_root=self.history_root,
            output_dir=self.output_dir,
            resource_inventory=self.resource_inventory or None,
            oracle_outcome=oracle_outcome,
            oracle_failure_class=oracle_failure_class,
            extra_secrets=self.extra_secrets,
            scenario_requirements=self.scenario_requirements,
        )
        if self.fail_closed_on_incomplete and not has_active_exception:
            summary = read_json_object(self.exported_dir / "summary.json")
            if summary is None or summary.get("bundle_complete") is not True:
                reasons = summary.get("incomplete_reasons") if isinstance(summary, dict) else ["unreadable_summary"]
                raise AssertionError(
                    f"Bloqueado (A5 — bundle de evidência incompleto impede Passou): {reasons}"
                )
        return self.exported_dir


@contextmanager
def evidence_export_scope(
    *,
    case_name: str,
    history_root: Path,
    output_dir: Path,
    durable_evidence_dir: Path | None = None,
    fail_closed_on_incomplete: bool = True,
    require_destination: bool = True,
    scenario_requirements: Mapping[str, Any] | None = None,
) -> Iterator[EvidenceExportScope]:
    """Context manager que garante exportação durável APÓS teardown e oráculos (sucesso ou falha),
    fail-closed inclusive sem destino (B08), classifica `str(exc)` protegidamente e NUNCA mascara
    a exceção original ativa por identidade.
    """
    scope = EvidenceExportScope(
        case_name=case_name,
        history_root=history_root,
        output_dir=output_dir,
        durable_evidence_dir=durable_evidence_dir,
        fail_closed_on_incomplete=fail_closed_on_incomplete,
        require_destination=require_destination,
        scenario_requirements=scenario_requirements,
    )
    oracle_outcome = "Passou"
    oracle_failure_class: str | None = None
    active_exc: BaseException | None = None
    try:
        yield scope
    except BaseException as exc:
        active_exc = exc
        oracle_failure_class = type(exc).__name__
        try:
            exc_text = str(exc)
        except Exception:
            exc_text = ""
        if isinstance(exc, BlockedInfrastructureError) or "Bloqueado" in exc_text:
            oracle_outcome = "Bloqueado"
        else:
            oracle_outcome = "Falhou"
        raise
    finally:
        if active_exc is not None:
            # B08: nunca mascarar exceção original se a exportação falhar no finally.
            try:
                scope.finalize(
                    oracle_outcome=oracle_outcome,
                    oracle_failure_class=oracle_failure_class,
                    has_active_exception=True,
                )
            except Exception as export_exc:
                scope.export_error = type(export_exc).__name__
        else:
            scope.finalize(
                oracle_outcome=oracle_outcome,
                oracle_failure_class=oracle_failure_class,
                has_active_exception=False,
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
    """Bootstrap exclusivo de teste T-054 r5 para subprocessos CLI offline (B01–B10)."""
    from __future__ import annotations

    import atexit
    import hashlib
    import http.client
    import importlib.abc
    import importlib.util
    import json
    import os
    from pathlib import Path
    import re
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
    _DOCKER_ID_RE = re.compile(r"^[0-9a-fA-F]{12,64}$")
    _CREATE_EVAL_DB_RE = re.compile(r'CREATE\\s+DATABASE\\s+"?(eval_ressalvas_[a-zA-Z0-9_]+)"?', re.IGNORECASE)
    _DROP_EVAL_DB_RE = re.compile(
        r'DROP\\s+DATABASE\\s+(?:IF\\s+EXISTS\\s+)?"?(eval_ressalvas_[a-zA-Z0-9_]+)"?',
        re.IGNORECASE,
    )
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
        "LITELLM_DEV_ENV_HOT_RELOAD",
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
            "container_id",
            "qdrant_host",
            "database_name",
            "host",
            "port",
            "operation",
            "call_id",
        }
    )
    _KNOWN_UNCAUGHT_REASON_CODES = frozenset(
        {
            "output_dir_already_exists",
            "unsupported_mode_only_calibrate_allowed",
            "second_run_forbidden_for_authorization",
            "history_lock_contended",
            "non_candidate_judge_forbidden",
        }
    )

    def _append_jsonl(path_str: str | None, payload: dict[str, Any], *, fsync: bool = False) -> None:
        if not path_str:
            return
        p = Path(path_str)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(payload, sort_keys=True, ensure_ascii=False) + "\\n")
            stream.flush()
            if fsync:
                os.fsync(stream.fileno())

    def _is_loopback(host: Any) -> bool:
        if not isinstance(host, str):
            return False
        return host.strip().lower().strip("[]") in _LOOPBACK_HOSTS

    _LITERAL_ALLOWED_PATHS = frozenset(
        {
            "/api/v1/chat/completions",
            "/v1alpha/models/gemini-3.1-flash-lite:generateContent",
            "/v1beta/models/gemini-3.1-flash-lite:generateContent",
            "/v1beta/models/gemini-embedding-2:batchEmbedContents",
            "/v1beta/models/gemini-embedding-2:embedContent",
            "/readyz",
            "/healthz",
            "/livez",
            "/collections",
            "/",
            "",
        }
    )
    _LOCAL_QDRANT_COLL_RE = re.compile(
        r"^/collections/[^/?#]+(/(points|points/search|points/query|points/scroll))?$"
    )
    _LOCAL_SAFE_HOST_RE = re.compile(r"^[A-Za-z0-9._:\\[\\]-]{1,120}$")
    _LOCAL_SECRET_SHAPE_RE = re.compile(
        r"(?:sk-(?:or-v1-|proj-|live-|test-)?[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{12,}|gh[pousr]_[A-Za-z0-9]{12,}|eyJ[A-Za-z0-9_-]{10,}\\.[A-Za-z0-9_-]{10,})"
    )
    _LOCAL_INVALID_DAEMON_TOKENS = frozenset({"", "unknown", "none", "n/a", "<no value>", "null"})
    # B09: literais fechados da fixture congelada T-053 para modelo e provedor OpenRouter no wire temporário.
    _LOCAL_ALLOWED_OPENROUTER_MODELS = frozenset(
        {
            "openrouter/deepseek/deepseek-v4.1-flash-1017",
            "deepseek/deepseek-v4.1-flash-1017",
            "openrouter/openai/gpt-6.1-sol",
            "openai/gpt-6.1-sol",
        }
    )
    _LOCAL_ALLOWED_OPENROUTER_PROVIDERS = frozenset({"sail-research/fp4/us"})

    def _sanitize_url_path_local(raw_path: Any) -> str:
        if not isinstance(raw_path, str):
            return "/[REDACTED_PATH]"
        path_no_q = raw_path.split("?", 1)[0].split("#", 1)[0]
        if "%" in path_no_q or _LOCAL_SECRET_SHAPE_RE.search(path_no_q):
            return "/[REDACTED_PATH]"
        if path_no_q in _LITERAL_ALLOWED_PATHS:
            return path_no_q
        m = _LOCAL_QDRANT_COLL_RE.fullmatch(path_no_q)
        if m:
            return f"/collections/[COLLECTION_ID]{m.group(1) or ''}"
        return "/[REDACTED_UNRECOGNIZED_PATH]"

    def _sanitize_url_local(raw_url: str) -> str:
        parsed = urlparse(raw_url)
        scheme = (parsed.scheme or "").lower()
        hostname = parsed.hostname or ""
        try:
            port = parsed.port
        except ValueError:
            port = None
        if (
            scheme in {"http", "https"}
            and hostname
            and _LOCAL_SAFE_HOST_RE.fullmatch(hostname)
            and not _LOCAL_SECRET_SHAPE_RE.search(hostname)
        ):
            safe_path = _sanitize_url_path_local(parsed.path or "")
            return f"{scheme}://{hostname}{f':{port}' if port else ''}{safe_path}"
        return "[REDACTED_URL]"

    def _project_wire_task_type_local(val: Any) -> Any:
        if val is None:
            return None
        if isinstance(val, str):
            return val if val in _KNOWN_EMBED_TASK_TYPES else "[UNKNOWN_TASK_TYPE]"
        return f"[NON_STRING:{type(val).__name__}]"

    def _project_provider_policy_local(prov: Any) -> dict[str, Any] | None:
        if not isinstance(prov, dict):
            return None
        clean_prov: dict[str, Any] = {}
        _closed_non_str_types = frozenset({"NoneType", "bool", "int", "float", "list", "dict"})
        for list_k in ("only", "order"):
            if list_k in prov:
                val_list = prov[list_k]
                if isinstance(val_list, list):
                    clean_prov[list_k] = [
                        (
                            elem.strip()
                            if (isinstance(elem, str) and elem.strip() in _LOCAL_ALLOWED_OPENROUTER_PROVIDERS)
                            else "[DIVERGENT_OR_INVALID_PROVIDER]"
                        )
                        for elem in val_list
                    ]
                else:
                    clean_prov[list_k] = "[INVALID_PROVIDER_LIST_FORMAT]"
        for bool_k in ("allow_fallbacks", "zdr", "require_parameters"):
            if bool_k in prov and isinstance(prov[bool_k], bool):
                clean_prov[bool_k] = prov[bool_k]
        if "data_collection" in prov:
            dc = prov.get("data_collection")
            if isinstance(dc, str):
                clean_prov["data_collection"] = (
                    dc if dc in {"deny", "allow"} else "[REDACTED_INVALID_ENUM]"
                )
            else:
                tname = type(dc).__name__ if type(dc).__name__ in _closed_non_str_types else "other"
                clean_prov["data_collection"] = f"[NON_STRING:{tname}]"
        return clean_prov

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
        _EXPECTED_DAEMON_ID = _CFG.get("expected_daemon_id")
        _EXPECTED_DAEMON_VERSION = _CFG.get("expected_daemon_version")
        _INJECT_OBSERVER_WRITE_FAILURE = bool(_CFG.get("inject_observer_write_failure", False))
        _INJECT_OBSERVER_PREP_FAILURE = bool(_CFG.get("inject_observer_prep_failure", False))
        _INJECT_OBSERVER_ERR_CHANNEL_FAILURE = bool(_CFG.get("inject_observer_error_channel_failure", False))
        _INJECT_OBSERVER_STDERR_FAILURE = bool(_CFG.get("inject_observer_stderr_failure", False))
        _RAW_INJECT_STAGES = _CFG.get("inject_observer_failure_stages")
        _INJECT_OBSERVER_FAILURE_STAGES = (
            frozenset(str(s) for s in _RAW_INJECT_STAGES)
            if isinstance(_RAW_INJECT_STAGES, list)
            else None
        )
        _OBSERVER_FAILURE_COUNTER: dict[str, Any] = {"count": 0, "stages": []}
        _HISTORY_ROOT = Path(_CFG["history_root"]) if _CFG.get("history_root") else None
        _DATASET_PATH = Path(_CFG["dataset_path"]) if _CFG.get("dataset_path") else None
        _WIRE_MODE = _CFG.get("wire_mode", "calibration_e2e")
        _INSTALL_WIRE = bool(_CFG.get("install_synthetic_wire", False))
        _BOOTSTRAP_PROBE = _CFG.get("bootstrap_probe")
        _SANDBOX_SPY = bool(_CFG.get("install_sandbox_boundary_spy", False))
        _INSTALL_OBSERVER = bool(_CFG.get("install_boundary_observer", True))
        _IN_CHILD = "--_in-isolated-child" in sys.argv

        def _stage_inject_enabled(stage: str) -> bool:
            if _INJECT_OBSERVER_FAILURE_STAGES is None:
                return True
            return stage in _INJECT_OBSERVER_FAILURE_STAGES

        def _record_observer_error(stage: str, exc: BaseException) -> None:
            # B10: contador em memória SEMPRE incrementado antes dos canais de arquivo e stderr.
            _OBSERVER_FAILURE_COUNTER["count"] = int(_OBSERVER_FAILURE_COUNTER["count"]) + 1
            _OBSERVER_FAILURE_COUNTER["stages"].append(str(stage))
            try:
                if _INJECT_OBSERVER_ERR_CHANNEL_FAILURE:
                    raise OSError("injected_observer_error_channel_failure")
                _append_jsonl(
                    _OBSERVER_ERRORS_PATH,
                    {
                        "stage": stage,
                        "error_class": type(exc).__name__,
                        "channel": "file",
                        "pid": os.getpid(),
                        "in_isolated_child": _IN_CHILD,
                    },
                )
            except Exception:
                try:
                    if _INJECT_OBSERVER_STDERR_FAILURE:
                        raise OSError("injected_observer_stderr_failure")
                    sys.stderr.write(
                        f"[T054_OBSERVER_ERROR] stage={stage} class={type(exc).__name__}\\n"
                    )
                    sys.stderr.flush()
                except Exception:
                    pass

        def _record_boundary(payload: dict[str, Any], *, fsync: bool = False) -> None:
            """Observador não invasivo (B10/A5): protege preparação e escrita sem alterar retorno/exceção."""
            stage_name = str(payload.get("stage", "boundary"))
            try:
                if _INJECT_OBSERVER_WRITE_FAILURE and _stage_inject_enabled(stage_name):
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
                _append_jsonl(_BOUNDARY_TRACE, clean, fsync=fsync)
            except Exception as obs_exc:
                _record_observer_error(stage_name, obs_exc)

        def _record_process_state(phase: str) -> None:
            stage_name = f"process_state.{phase}"
            try:
                if _INJECT_OBSERVER_PREP_FAILURE and _stage_inject_enabled(stage_name):
                    raise RuntimeError("injected_observer_prep_failure")
                present_sensitive = sorted(k for k in _SENSITIVE_KEYS if os.environ.get(k))
                present_libpq = sorted(k for k in os.environ if k.startswith("PG"))
                present_docker = sorted(k for k in os.environ if k.startswith("DOCKER_"))
                admin_pg_presence = {k: bool(os.environ.get(k)) for k in _ADMIN_POSTGRES_KEYS}
                row: dict[str, Any] = {
                    "phase": phase,
                    "pid": os.getpid(),
                    "ppid": os.getppid(),
                    "in_isolated_child": _IN_CHILD,
                    "present_sensitive_env_keys": present_sensitive,
                    "present_libpq_env_keys": present_libpq,
                    "present_docker_env_keys": present_docker,
                    "admin_postgres_env_presence": admin_pg_presence,
                    "litellm_local_model_cost_map": os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP"),
                    "litellm_mode": os.environ.get("LITELLM_MODE"),
                    "litellm_dev_env_hot_reload_present": bool(
                        os.environ.get("LITELLM_DEV_ENV_HOT_RELOAD")
                    ),
                    "runner_imported": "evals.runner_ressalvas" in sys.modules,
                    "cwd_has_dotenv": (Path.cwd() / ".env").exists(),
                }
                if phase == "exit":
                    row["observer_failure_count"] = int(_OBSERVER_FAILURE_COUNTER["count"])
                    row["observer_failure_stages"] = sorted(
                        set(str(s) for s in _OBSERVER_FAILURE_COUNTER["stages"])
                    )
                if _INJECT_OBSERVER_WRITE_FAILURE and _stage_inject_enabled(stage_name):
                    raise OSError("injected_observer_write_failure")
                _append_jsonl(_PROC_TRACE, row, fsync=(phase == "exit"))
            except Exception as obs_exc:
                _record_observer_error(stage_name, obs_exc)

        _record_process_state("startup")
        atexit.register(_record_process_state, "exit")

        # B05: observador não invasivo de exceções não capturadas pré-try (ex.: output_dir_already_exists).
        if _INSTALL_OBSERVER and _IN_CHILD:
            _ORIG_EXCEPTHOOK = sys.excepthook

            def _t054_excepthook(exc_type: Any, exc_value: Any, exc_tb: Any) -> None:
                try:
                    if _INJECT_OBSERVER_PREP_FAILURE:
                        raise RuntimeError("injected_observer_prep_failure")
                    raw_code = getattr(exc_value, "reason_code", None)
                    fixed_code = (
                        raw_code
                        if isinstance(raw_code, str) and raw_code in _KNOWN_UNCAUGHT_REASON_CODES
                        else "uncaught_exception"
                    )
                    _record_boundary(
                        {
                            "stage": "launcher.uncaught_exception",
                            "outcome": "exception",
                            "exception_class": getattr(exc_type, "__name__", "Exception"),
                            "sanitized_code": fixed_code,
                        },
                        fsync=True,
                    )
                except Exception as obs_exc:
                    _record_observer_error("launcher.uncaught_exception", obs_exc)
                _ORIG_EXCEPTHOOK(exc_type, exc_value, exc_tb)

            sys.excepthook = _t054_excepthook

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

        # 2) Sonda pré-bootstrap opcional (CLI-03).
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

        # 3B) Observador não invasivo de fronteiras reais (B02/B05/B07/B10): protege
        # preparação + escrita, retorna resultado real e relança exceção original intacta.
        elif _INSTALL_OBSERVER and _IN_CHILD and not _BOOTSTRAP_PROBE:
            def _run_child_docker_info() -> Any:
                return subprocess.run(
                    ["docker", "info", "--format", "{{.ID}}\\t{{.ServerVersion}}"],
                    capture_output=True,
                    text=True,
                    timeout=10.0,
                    check=False,
                )

            def _verify_child_daemon_identity_or_raise(stage_label: str) -> dict[str, Any]:
                """B02: pré-condição de isolamento no filho; confirma par daemon ID+versão
                antes de qualquer operação mutável (`docker run`, `docker rm`, `CREATE DATABASE`,
                `DROP DATABASE`). Falha de gravação do evento nunca altera a decisão do isolador.
                """
                exp_id = _EXPECTED_DAEMON_ID.strip() if isinstance(_EXPECTED_DAEMON_ID, str) else ""
                exp_ver = (
                    _EXPECTED_DAEMON_VERSION.strip()
                    if isinstance(_EXPECTED_DAEMON_VERSION, str)
                    else ""
                )
                if (
                    exp_id.lower() in _LOCAL_INVALID_DAEMON_TOKENS
                    or exp_ver.lower() in _LOCAL_INVALID_DAEMON_TOKENS
                ):
                    _record_boundary(
                        {
                            "stage": stage_label,
                            "outcome": "exception",
                            "exception_class": "RuntimeError",
                            "sanitized_code": "daemon_identity_mismatch",
                        },
                        fsync=True,
                    )
                    raise RuntimeError(
                        "Bloqueado: par daemon ID+versão obrigatório ausente ou inválido no filho."
                    )
                try:
                    info_proc = _run_child_docker_info()
                except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
                    _record_boundary(
                        {
                            "stage": stage_label,
                            "outcome": "exception",
                            "exception_class": "RuntimeError",
                            "sanitized_code": "daemon_identity_mismatch",
                        },
                        fsync=True,
                    )
                    raise RuntimeError(
                        "Bloqueado: falha ao consultar identidade do daemon Docker no filho."
                    ) from None
                stdout_text = getattr(info_proc, "stdout", "")
                if isinstance(stdout_text, bytes):
                    stdout_text = stdout_text.decode("utf-8", errors="replace")
                if getattr(info_proc, "returncode", 1) != 0 or not str(stdout_text or "").strip():
                    _record_boundary(
                        {
                            "stage": stage_label,
                            "outcome": "exception",
                            "exception_class": "RuntimeError",
                            "sanitized_code": "daemon_identity_mismatch",
                        },
                        fsync=True,
                    )
                    raise RuntimeError(
                        "Bloqueado: falha ao verificar identidade do daemon Docker no filho."
                    )
                non_empty_info_lines = [ln for ln in str(stdout_text).splitlines() if ln.strip()]
                d_parts = non_empty_info_lines[0].split("\\t") if len(non_empty_info_lines) == 1 else []
                cli_daemon_id = d_parts[0].strip() if len(d_parts) == 2 else ""
                cli_server_ver = d_parts[1].strip() if len(d_parts) == 2 else ""
                if (
                    len(non_empty_info_lines) != 1
                    or len(d_parts) != 2
                    or cli_daemon_id.lower() in _LOCAL_INVALID_DAEMON_TOKENS
                    or cli_server_ver.lower() in _LOCAL_INVALID_DAEMON_TOKENS
                    or cli_daemon_id != exp_id
                    or cli_server_ver != exp_ver
                ):
                    _record_boundary(
                        {
                            "stage": stage_label,
                            "outcome": "exception",
                            "exception_class": "RuntimeError",
                            "sanitized_code": "daemon_identity_mismatch",
                        },
                        fsync=True,
                    )
                    raise RuntimeError(
                        "Bloqueado: divergência de daemon ID+versão no filho antes de operação mutável."
                    )
                return {
                    "daemon_id_sha256_prefix": hashlib.sha256(cli_daemon_id.encode("utf-8")).hexdigest()[:12],
                    "server_version": cli_server_ver,
                }

            def _capture_during_inventory_safe(engine: Any) -> None:
                """B08: persiste incrementalmente `docker_during` e `daemon` ANTES da consulta PG
                para nunca perder o parcial caso a consulta PG falhe.
                """
                if not _DURING_INVENTORY_PATH:
                    return
                inv_path = Path(_DURING_INVENTORY_PATH)
                inv_payload: dict[str, Any] = {}

                def _flush_during_partial() -> None:
                    inv_path.parent.mkdir(parents=True, exist_ok=True)
                    inv_path.write_text(
                        json.dumps(inv_payload, indent=2, sort_keys=True, ensure_ascii=False) + "\\n",
                        encoding="utf-8",
                    )

                try:
                    docker_items: list[dict[str, str]] = []
                    proc = subprocess.run(
                        ["docker", "ps", "-a", "--format", "{{.ID}}\\t{{.Names}}\\t{{.Image}}\\t{{.State}}"],
                        capture_output=True,
                        text=True,
                        timeout=15.0,
                        check=False,
                    )
                    if proc.returncode != 0:
                        raise RuntimeError(f"docker_ps_failed_rc_{proc.returncode}")
                    for line in proc.stdout.splitlines():
                        if not line.strip():
                            continue
                        parts = line.split("\\t")
                        if len(parts) != 4:
                            raise RuntimeError("docker_ps_malformed_line")
                        cid_v, name_v, img_v, st_v = (p.strip() for p in parts)
                        if not _DOCKER_ID_RE.fullmatch(cid_v) or not name_v or not img_v or not st_v:
                            raise RuntimeError("docker_ps_malformed_fields")
                        docker_items.append(
                            {
                                "id": cid_v,
                                "name": name_v,
                                "image": img_v,
                                "state": st_v,
                            }
                        )
                    docker_items.sort(key=lambda item: (item["name"], item["id"]))
                    inv_payload["docker_during"] = docker_items
                    _flush_during_partial()
                except Exception as obs_exc:
                    _record_observer_error("sandbox.during_inventory", obs_exc)

                try:
                    # B02/B09: confirma identidade do daemon Docker local (ID + versão válidos)
                    # e grava digest SHA-256 (sem texto livre/prefixo bruto).
                    daemon_info: dict[str, Any] = {
                        "daemon_id_sha256_prefix": "",
                        "server_version": "",
                        "daemon_identity_valid": False,
                        "matches_fixture": False if _EXPECTED_DAEMON_ID else None,
                        "matches_version": False if _EXPECTED_DAEMON_VERSION else None,
                    }
                    info_proc = subprocess.run(
                        ["docker", "info", "--format", "{{.ID}}\\t{{.ServerVersion}}"],
                        capture_output=True,
                        text=True,
                        timeout=10.0,
                        check=False,
                    )
                    if info_proc.returncode == 0 and info_proc.stdout.strip():
                        d_lines = [ln for ln in info_proc.stdout.splitlines() if ln.strip()]
                        d_parts = d_lines[0].split("\\t") if len(d_lines) == 1 else []
                        cli_daemon_id = d_parts[0].strip() if len(d_parts) == 2 else ""
                        cli_server_ver = d_parts[1].strip() if len(d_parts) == 2 else ""
                        id_valid = (
                            len(d_lines) == 1
                            and len(d_parts) == 2
                            and cli_daemon_id.lower() not in _LOCAL_INVALID_DAEMON_TOKENS
                            and cli_server_ver.lower() not in _LOCAL_INVALID_DAEMON_TOKENS
                        )
                        matches_id = (
                            bool(id_valid and _EXPECTED_DAEMON_ID and cli_daemon_id == _EXPECTED_DAEMON_ID)
                            if _EXPECTED_DAEMON_ID
                            else None
                        )
                        matches_ver = (
                            bool(id_valid and _EXPECTED_DAEMON_VERSION and cli_server_ver == _EXPECTED_DAEMON_VERSION)
                            if _EXPECTED_DAEMON_VERSION
                            else None
                        )
                        matches_both = (
                            bool(matches_id and (matches_ver if _EXPECTED_DAEMON_VERSION else True))
                            if _EXPECTED_DAEMON_ID
                            else None
                        )
                        daemon_info = {
                            "daemon_id_sha256_prefix": (
                                hashlib.sha256(cli_daemon_id.encode("utf-8")).hexdigest()[:12]
                                if id_valid
                                else ""
                            ),
                            "server_version": cli_server_ver if id_valid else "",
                            "daemon_identity_valid": id_valid,
                            "matches_fixture": matches_both,
                            "matches_version": matches_ver,
                        }
                    inv_payload["daemon"] = daemon_info
                    _flush_during_partial()
                except Exception as obs_exc:
                    _record_observer_error("sandbox.during_inventory", obs_exc)

                try:
                    pg_dbs: list[str] = []
                    from sqlalchemy import text as sql_text
                    with engine.connect() as conn:
                        rows = conn.execute(
                            sql_text("SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY datname")
                        ).fetchall()
                        pg_dbs = sorted(str(r[0]).strip() for r in rows if r and r[0])
                    inv_payload["pg_dbs_during"] = pg_dbs
                    _flush_during_partial()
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
                            and not getattr(orig_classify, "_t054_r11_wrapped", False)
                        ):
                            def _obs_classify(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    result = orig_classify(*args, **kwargs)
                                except Exception as exc:
                                    try:
                                        if _INJECT_OBSERVER_PREP_FAILURE:
                                            raise RuntimeError("injected_observer_prep_failure")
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
                                    except Exception as obs_exc:
                                        _record_observer_error("guard.classify_external_request", obs_exc)
                                    raise
                                try:
                                    if _INJECT_OBSERVER_PREP_FAILURE:
                                        raise RuntimeError("injected_observer_prep_failure")
                                    op_obj = result[0] if isinstance(result, tuple) and result else None
                                    _record_boundary(
                                        {
                                            "stage": "guard.classify_external_request",
                                            "outcome": "ok",
                                            "operation": getattr(op_obj, "operation", None),
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("guard.classify_external_request", obs_exc)
                                return result

                            _obs_classify._t054_r11_wrapped = True  # type: ignore[attr-defined]
                            main_mod._classify_external_request = _obs_classify  # type: ignore[attr-defined]

                        # B07: observa tentativa real de `docker run` dentro de `runner_ressalvas`
                        # ANTES da espera por `/readyz`, capturando nome na tentativa e ID imutável no retorno.
                        orig_mod_subprocess = getattr(module, "subprocess", None)
                        if orig_mod_subprocess is not None and callable(getattr(orig_mod_subprocess, "run", None)):
                            _orig_sub_run = orig_mod_subprocess.run

                            class _SubprocessObserverProxy:
                                def __getattr__(self, name: str) -> Any:
                                    return getattr(orig_mod_subprocess, name)

                                def run(self, cmd: Any, *args: Any, **kwargs: Any) -> Any:
                                    # B02: antes de delegar `docker rm` ou `docker run` do runner real,
                                    # exigir par daemon ID+versão (pré-condição de isolamento).
                                    if (
                                        isinstance(cmd, (list, tuple))
                                        and len(cmd) >= 2
                                        and str(cmd[0]) == "docker"
                                        and str(cmd[1]) == "rm"
                                    ):
                                        _verify_child_daemon_identity_or_raise("sandbox.docker_rm_daemon_verify")
                                    elif (
                                        isinstance(cmd, (list, tuple))
                                        and len(cmd) >= 2
                                        and str(cmd[0]) == "docker"
                                        and str(cmd[1]) == "run"
                                    ):
                                        _verify_child_daemon_identity_or_raise("sandbox.docker_run_daemon_verify")
                                    observed_cname: str | None = None
                                    try:
                                        if (
                                            isinstance(cmd, (list, tuple))
                                            and len(cmd) >= 3
                                            and str(cmd[0]) == "docker"
                                            and str(cmd[1]) == "run"
                                            and "--name" in cmd
                                        ):
                                            idx_name = list(cmd).index("--name")
                                            if idx_name + 1 < len(cmd):
                                                cand = str(cmd[idx_name + 1])
                                                if cand.startswith("eval-disposable-qdrant-"):
                                                    observed_cname = cand
                                                    _record_boundary(
                                                        {
                                                            "stage": "sandbox.docker_run_attempt",
                                                            "outcome": "attempt",
                                                            "container_name": observed_cname,
                                                        },
                                                        fsync=True,
                                                    )
                                    except Exception as obs_exc:
                                        _record_observer_error("sandbox.docker_run_attempt", obs_exc)

                                    try:
                                        res = _orig_sub_run(cmd, *args, **kwargs)
                                    except Exception as exc:
                                        if observed_cname is not None:
                                            try:
                                                _record_boundary(
                                                    {
                                                        "stage": "sandbox.docker_run_result",
                                                        "outcome": "exception",
                                                        "container_name": observed_cname,
                                                        "exception_class": type(exc).__name__,
                                                        "sanitized_code": "qdrant_docker_run_failed",
                                                    },
                                                    fsync=True,
                                                )
                                            except Exception as obs_exc:
                                                _record_observer_error("sandbox.docker_run_result", obs_exc)
                                        raise

                                    if observed_cname is not None:
                                        try:
                                            raw_out = getattr(res, "stdout", "")
                                            if isinstance(raw_out, bytes):
                                                raw_out = raw_out.decode("utf-8", errors="replace")
                                            cid_cand = (
                                                str(raw_out).strip().splitlines()[0].strip()
                                                if str(raw_out).strip()
                                                else ""
                                            )
                                            cid_val = cid_cand if _DOCKER_ID_RE.fullmatch(cid_cand) else None
                                            _record_boundary(
                                                {
                                                    "stage": "sandbox.docker_run_result",
                                                    "outcome": "ok" if getattr(res, "returncode", 1) == 0 else "exception",
                                                    "container_name": observed_cname,
                                                    "container_id": cid_val,
                                                },
                                                fsync=True,
                                            )
                                        except Exception as obs_exc:
                                            _record_observer_error("sandbox.docker_run_result", obs_exc)
                                    return res

                            module.subprocess = _SubprocessObserverProxy()  # type: ignore[assignment]

                        orig_start = getattr(module, "_start_disposable_qdrant_container", None)
                        if callable(orig_start):
                            def _obs_start_qdrant(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    container_name, qdrant_url = orig_start(*args, **kwargs)
                                except Exception as exc:
                                    try:
                                        _record_boundary(
                                            {
                                                "stage": "sandbox.start_qdrant",
                                                "outcome": "exception",
                                                "exception_class": type(exc).__name__,
                                                "sanitized_code": "qdrant_start_failed",
                                            }
                                        )
                                    except Exception as obs_exc:
                                        _record_observer_error("sandbox.start_qdrant", obs_exc)
                                    raise
                                try:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.start_qdrant",
                                            "outcome": "ok",
                                            "container_name": str(container_name),
                                            "qdrant_host": urlparse(str(qdrant_url)).hostname,
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("sandbox.start_qdrant", obs_exc)
                                return container_name, qdrant_url

                            module._start_disposable_qdrant_container = _obs_start_qdrant

                        orig_stop = getattr(module, "_stop_disposable_qdrant_container", None)
                        if callable(orig_stop):
                            def _obs_stop_qdrant(container_name: str, *args: Any, **kwargs: Any) -> Any:
                                # B02: confirma par daemon ID+versão antes de delegar remoção real do runner.
                                _verify_child_daemon_identity_or_raise("sandbox.docker_rm_daemon_verify")
                                try:
                                    result = orig_stop(container_name, *args, **kwargs)
                                except Exception as exc:
                                    try:
                                        _record_boundary(
                                            {
                                                "stage": "sandbox.stop_qdrant",
                                                "outcome": "exception",
                                                "exception_class": type(exc).__name__,
                                                "sanitized_code": "qdrant_stop_failed",
                                                "container_name": str(container_name),
                                            }
                                        )
                                    except Exception as obs_exc:
                                        _record_observer_error("sandbox.stop_qdrant", obs_exc)
                                    raise
                                try:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.stop_qdrant",
                                            "outcome": "ok",
                                            "container_name": str(container_name),
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("sandbox.stop_qdrant", obs_exc)
                                return result

                            module._stop_disposable_qdrant_container = _obs_stop_qdrant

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
                                    try:
                                        if _INJECT_OBSERVER_PREP_FAILURE and _stage_inject_enabled("judge_config.from_mapping"):
                                            raise RuntimeError("injected_observer_prep_failure")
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
                                    except Exception as obs_exc:
                                        _record_observer_error("judge_config.from_mapping", obs_exc)
                                    raise
                                try:
                                    if _INJECT_OBSERVER_PREP_FAILURE and _stage_inject_enabled("judge_config.from_mapping"):
                                        raise RuntimeError("injected_observer_prep_failure")
                                    _record_boundary(
                                        {
                                            "stage": "judge_config.from_mapping",
                                            "outcome": "ok",
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("judge_config.from_mapping", obs_exc)
                                return cfg

                            judge_cls.from_mapping = _obs_from_mapping  # type: ignore[assignment]

                    elif module.__name__ == "training_lineage":
                        orig_create = getattr(module, "create_lineage_engine", None)
                        if callable(orig_create):
                            def _obs_create_engine(*args: Any, **kwargs: Any) -> Any:
                                try:
                                    engine = orig_create(*args, **kwargs)
                                except Exception as exc:
                                    try:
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
                                    except Exception as obs_exc:
                                        _record_observer_error("sandbox.create_lineage_engine", obs_exc)
                                    raise
                                try:
                                    eng_url = getattr(engine, "url", None)
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.create_lineage_engine",
                                            "outcome": "ok",
                                            "host": getattr(eng_url, "host", None),
                                            "port": getattr(eng_url, "port", None),
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("sandbox.create_lineage_engine", obs_exc)

                                # B02/B07: listener obrigatório de isolamento SQLAlchemy FORA do
                                # tratamento de telemetria. Se a instalação falhar, recusa o engine
                                # para nunca devolver engine admin desprotegido.
                                def _before_cursor_execute(
                                    conn: Any,
                                    cursor: Any,
                                    statement: Any,
                                    parameters: Any,
                                    context: Any,
                                    executemany: Any,
                                ) -> None:
                                    stmt_text = str(statement or "")
                                    m_create = _CREATE_EVAL_DB_RE.search(stmt_text)
                                    if m_create:
                                        _verify_child_daemon_identity_or_raise(
                                            "sandbox.create_database_daemon_verify"
                                        )
                                        try:
                                            _record_boundary(
                                                {
                                                    "stage": "sandbox.create_database_attempt",
                                                    "outcome": "attempt",
                                                    "database_name": m_create.group(1),
                                                },
                                                fsync=True,
                                            )
                                        except Exception as obs_exc:
                                            _record_observer_error("sandbox.create_database_attempt", obs_exc)
                                        return
                                    m_drop = _DROP_EVAL_DB_RE.search(stmt_text)
                                    if m_drop:
                                        _verify_child_daemon_identity_or_raise(
                                            "sandbox.drop_database_daemon_verify"
                                        )
                                        try:
                                            _record_boundary(
                                                {
                                                    "stage": "sandbox.drop_database_attempt",
                                                    "outcome": "attempt",
                                                    "database_name": m_drop.group(1),
                                                },
                                                fsync=True,
                                            )
                                        except Exception as obs_exc:
                                            _record_observer_error("sandbox.drop_database_attempt", obs_exc)

                                try:
                                    from sqlalchemy import event as sa_event

                                    sa_event.listen(engine, "before_cursor_execute", _before_cursor_execute)
                                except Exception:
                                    try:
                                        dispose_fn = getattr(engine, "dispose", None)
                                        if callable(dispose_fn):
                                            dispose_fn()
                                    except Exception:
                                        pass
                                    raise RuntimeError(
                                        "Bloqueado: falha ao instalar listener obrigatório de isolamento no engine admin."
                                    ) from None
                                return engine

                            module.create_lineage_engine = _obs_create_engine

                        orig_migrate = getattr(module, "migrate", None)
                        if callable(orig_migrate):
                            def _obs_migrate(engine: Any, *args: Any, **kwargs: Any) -> Any:
                                db_name: Any = None
                                try:
                                    eng_url = getattr(engine, "url", None)
                                    db_name = getattr(eng_url, "database", None)
                                except Exception as obs_exc:
                                    _record_observer_error("sandbox.migrate", obs_exc)
                                try:
                                    result = orig_migrate(engine, *args, **kwargs)
                                except Exception as exc:
                                    try:
                                        _record_boundary(
                                            {
                                                "stage": "sandbox.migrate",
                                                "outcome": "exception",
                                                "exception_class": type(exc).__name__,
                                                "sanitized_code": "sandbox_migrate_failed",
                                                "database_name": str(db_name) if db_name else None,
                                            }
                                        )
                                    except Exception as obs_exc:
                                        _record_observer_error("sandbox.migrate", obs_exc)
                                    raise
                                _capture_during_inventory_safe(engine)
                                try:
                                    _record_boundary(
                                        {
                                            "stage": "sandbox.migrate",
                                            "outcome": "ok",
                                            "database_name": str(db_name) if db_name else None,
                                        }
                                    )
                                except Exception as obs_exc:
                                    _record_observer_error("sandbox.migrate", obs_exc)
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

        # 4) Transporte HTTP sintético na fronteira externa (`httpx.Client.send` / `httpx.AsyncClient.send`).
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
                                if isinstance(ev, dict) and ev.get("event") == "admitted":
                                    events.append(ev)
                return events

            def _classify_text_prefix_local(text: str) -> str:
                if text.startswith("task: question answering | query:"):
                    return "query"
                if text.startswith("title: ") and " | text: " in text:
                    return "document"
                return "unknown"

            def _extract_embedding_wire_details(
                body: Any,
            ) -> tuple[Any, bool, list[Any], str | None, str, int, str, bool]:
                """Valida payload bruto inteiro (`requests`, `content`, `content.parts`, `text`, `taskType`)
                em TODOS os itens do lote sem nunca levantar `TypeError` (B04/A2).
                """
                if not isinstance(body, dict):
                    return None, False, [], None, "unknown", 0, "", True

                def _extract_item_text(item: dict[str, Any]) -> tuple[str, bool]:
                    if "content" not in item:
                        return "", True
                    content = item.get("content")
                    if not isinstance(content, dict):
                        return "", True
                    if "parts" not in content:
                        return "", True
                    parts = content.get("parts")
                    if not isinstance(parts, list) or not parts:
                        return "", True
                    texts: list[str] = []
                    for part in parts:
                        if not isinstance(part, dict):
                            return "", True
                        if "text" not in part:
                            return "", True
                        tval = part.get("text")
                        if not isinstance(tval, str):
                            return "", True
                        texts.append(tval)
                    return " ".join(texts), False

                malformed = False
                if "requests" in body:
                    requests_list = body.get("requests")
                    if (
                        not isinstance(requests_list, list)
                        or not requests_list
                        or any(not isinstance(item, dict) for item in requests_list)
                    ):
                        return None, False, [], None, "unknown", 0, "", True
                    first = requests_list[0]
                    present_flags = ["taskType" in item for item in requests_list]
                    wire_task_type_present = all(present_flags)
                    wire_task_type = first.get("taskType")
                    wire_task_types = [item.get("taskType") for item in requests_list]
                    item_texts: list[str] = []
                    for item in requests_list:
                        itxt, ibad = _extract_item_text(item)
                        if ibad:
                            malformed = True
                        item_texts.append(itxt)
                    text = "" if malformed else item_texts[0]
                    item_count = len(requests_list)
                    item_diag_kinds = [_classify_text_prefix_local(t) for t in item_texts]
                else:
                    wire_task_type_present = "taskType" in body
                    wire_task_type = body.get("taskType")
                    wire_task_types = [wire_task_type]
                    text, malformed = _extract_item_text(body)
                    if malformed:
                        text = ""
                    item_count = 1
                    item_diag_kinds = [_classify_text_prefix_local(text)]

                if (
                    not malformed
                    and wire_task_type_present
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

                if malformed:
                    diag_kind = "unknown"
                elif item_diag_kinds and len(set(item_diag_kinds)) == 1:
                    diag_kind = item_diag_kinds[0]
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
                    malformed,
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
                """B09/B10: projeta e sanitiza TODOS os metadados ANTES de persistir no trace
                temporário (inclusive path, taskType, model e política) e protege preparação+escrita.
                """
                try:
                    if _INJECT_OBSERVER_PREP_FAILURE and _stage_inject_enabled("wire_trace"):
                        raise RuntimeError("injected_observer_prep_failure")
                    admitted = _read_ledger_admitted()
                    safe_url = _sanitize_url_local(str(request.url))
                    safe_path = _sanitize_url_path_local(request.url.path)
                    raw_host = str(request.url.host or "")
                    safe_host = (
                        raw_host
                        if (_LOCAL_SAFE_HOST_RE.fullmatch(raw_host) and not _LOCAL_SECRET_SHAPE_RE.search(raw_host))
                        else "[REDACTED_HOST]"
                    )
                    raw_method = str(request.method or "").strip().upper()
                    safe_method = (
                        raw_method
                        if raw_method in {"GET", "POST", "PUT", "DELETE", "PATCH", "HEAD"}
                        else "[UNKNOWN_HTTP_METHOD]"
                    )
                    entry: dict[str, Any] = {
                        "transport": transport if transport in {"sync", "async"} else "sync",
                        "method": safe_method,
                        "url": safe_url,
                        "host": safe_host,
                        "path": safe_path,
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
                        # B09: projetar taskType antes de persistir no trace temporário.
                        entry["wire_task_type"] = _project_wire_task_type_local(wire_task_type)
                        entry["wire_task_type_present"] = wire_task_type_present
                        entry["wire_task_types"] = [
                            _project_wire_task_type_local(t) for t in wire_task_types
                        ]
                        entry["wire_effective_embedding_kind"] = effective_kind
                        entry["payload_text_kind_diagnostic"] = diag_kind
                        entry["item_count"] = item_count
                        entry["wire_payload_malformed"] = malformed
                    elif "openrouter.ai" in safe_url.lower() and isinstance(body, dict):
                        resp_fmt = body.get("response_format") or {}
                        raw_model = body.get("model")
                        if raw_model is None:
                            entry["model"] = None
                        elif isinstance(raw_model, str) and raw_model in _LOCAL_ALLOWED_OPENROUTER_MODELS:
                            entry["model"] = raw_model
                        else:
                            entry["model"] = "[DIVERGENT_OR_INVALID_MODEL]"
                        entry["provider"] = _project_provider_policy_local(body.get("provider"))
                        raw_mt = body.get("max_tokens")
                        entry["max_tokens"] = raw_mt if (isinstance(raw_mt, int) and not isinstance(raw_mt, bool)) else None
                        raw_rft = resp_fmt.get("type") if isinstance(resp_fmt, dict) else None
                        entry["response_format_type"] = (
                            raw_rft
                            if raw_rft in {"json_schema", "json_object", "text"}
                            else (None if raw_rft is None else "[REDACTED_INVALID_ENUM]")
                        )
                        raw_strict = (
                            resp_fmt.get("json_schema", {}).get("strict")
                            if isinstance(resp_fmt, dict) and isinstance(resp_fmt.get("json_schema"), dict)
                            else None
                        )
                        entry["response_format_strict"] = raw_strict if isinstance(raw_strict, bool) else None
                    if _INJECT_OBSERVER_WRITE_FAILURE and _stage_inject_enabled("wire_trace"):
                        raise OSError("injected_observer_write_failure")
                    _append_jsonl(_WIRE_TRACE, entry)
                    return entry
                except Exception as obs_exc:
                    _record_observer_error("wire_trace", obs_exc)
                    return {}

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
                            "call_id": entry.get("last_admitted_call_id"),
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
                            "call_id": entry.get("last_admitted_call_id"),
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
    private_home: Path | None = None,
) -> dict[str, str]:
    """Constrói ambiente limpo para subprocesso CLI (B01/B02 — A1):

    - Remove chaves sensíveis/proxy herdadas de `os.environ`.
    - Aplica `extra_parent_env` (para testes de isolamento do lançador em CLI-03).
    - Descarta INCONDICIONALMENTE quaisquer `APP_POSTGRES_*`, `DOCKER_*`, `PG*` (libpq,
      incluindo `PGHOSTADDR`, `PGHOST`, `PGPASSFILE`, `PGSERVICE`, etc.) e
      `LITELLM_DEV_ENV_HOT_RELOAD` herdadas ou vindas de `extra_parent_env`.
    - Fixa `LITELLM_MODE=PRODUCTION` (mecanismo oficial suportado em
      `litellm/_process_defaults.py` para desabilitar `dotenv.load_dotenv()` em ancestrais).
    - Isola `HOME` e `DOCKER_CONFIG` uniformemente; injeta com precedência absoluta somente
      `postgres_env` validado em loopback e `extract_docker_env_overrides(docker_env)`.
    """
    env = dict(os.environ)
    for key in _SENSITIVE_PARENT_ENV_KEYS:
        env.pop(key, None)
    if extra_parent_env:
        env.update(extra_parent_env)
    for key in list(env):
        if key.startswith("APP_POSTGRES_") or key.startswith("DOCKER_") or key.startswith("PG"):
            env.pop(key, None)
    env.pop("LITELLM_DEV_ENV_HOT_RELOAD", None)

    existing_pp = env.get("PYTHONPATH", "")
    pp_parts = [str(site_dir.resolve()), str(REPO_ROOT.resolve())]
    if existing_pp:
        pp_parts.append(existing_pp)
    env["PYTHONPATH"] = os.pathsep.join(pp_parts)
    env["T054_HARNESS_CONFIG"] = str(harness_config_path.resolve())
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    env["LITELLM_MODE"] = "PRODUCTION"
    if private_home is not None:
        env["HOME"] = str(private_home.resolve())
    if postgres_env is not None:
        env.update(validate_loopback_postgres_env(postgres_env))
    if docker_env is not None:
        # B02: reaplica limpeza de proxies após extra_parent_env ao compor o ambiente Docker da CLI.
        for pkey in _PROXY_ENV_KEYS:
            env.pop(pkey, None)
        env.update(extract_docker_env_overrides(docker_env))
    return env


def _cleanup_timed_out_sandbox_resources(
    boundary_trace: Sequence[Mapping[str, Any]],
    *,
    docker_env: Mapping[str, str] | None,
    admin_container_id: str | None = None,
    postgres_env: Mapping[str, str] | None = None,
    trace_integrity: Mapping[str, Any] | None = None,
    expected_daemon_id: str | None = None,
    expected_daemon_version: str | None = None,
) -> dict[str, Any]:
    """Cleanup fail-closed de recursos após timeout da CLI (B07/A4):
    - Recebe integridade dos traces (ausência, linhas parciais, `observer_errors`, prova
      de bootstrap) e impede status `clean` conclusivo quando o trace está incompleto ou
      o bootstrap não foi comprovado.
    - Confirma identidade do daemon (ID + versão) antes de qualquer comando destrutivo.
    - NUNCA remove container por nome ou prefixo (`eval-disposable-qdrant-*`).
    - Remove container Qdrant EXCLUSIVAMENTE pelo ID imutável verificado, confirmando
      ausência por inventário válido do daemon (`capture_docker_container_inventory`),
      nunca tratando erro de comunicação como ausência.
    - Para PG, executa `DROP DATABASE IF EXISTS` seguido de consulta exata a `pg_database`;
      quando houve `create_database_attempt` sem prova de finalização (`sandbox.migrate`),
      mantém estado inconclusivo (`conclusive=False`, Bloqueado).
    """
    attempts_by_name: dict[str, str | None] = {}
    for ev in boundary_trace:
        stage = ev.get("stage")
        cname = ev.get("container_name")
        if not isinstance(cname, str) or _DISPOSABLE_QDRANT_NAME_RE.fullmatch(cname) is None:
            continue
        if stage == "sandbox.docker_run_attempt" and ev.get("outcome") == "attempt":
            attempts_by_name.setdefault(cname, None)
        elif stage == "sandbox.docker_run_result" and ev.get("outcome") in {"ok", "exception"}:
            cid = ev.get("container_id")
            if ev.get("outcome") == "ok" and isinstance(cid, str) and _SAFE_DOCKER_ID_RE.fullmatch(cid):
                attempts_by_name[cname] = cid
            else:
                attempts_by_name.setdefault(cname, None)
        elif stage == "sandbox.start_qdrant" and ev.get("outcome") == "ok":
            attempts_by_name.setdefault(cname, None)

    db_attempted_set = {
        str(ev["database_name"])
        for ev in boundary_trace
        if ev.get("stage") == "sandbox.create_database_attempt"
        and ev.get("outcome") == "attempt"
        and isinstance(ev.get("database_name"), str)
        and _DISPOSABLE_EVAL_DB_NAME_RE.fullmatch(str(ev["database_name"])) is not None
    }
    db_migrated_set = {
        str(ev["database_name"])
        for ev in boundary_trace
        if ev.get("stage") == "sandbox.migrate"
        and ev.get("outcome") == "ok"
        and isinstance(ev.get("database_name"), str)
        and _DISPOSABLE_EVAL_DB_NAME_RE.fullmatch(str(ev["database_name"])) is not None
    }
    db_migrate_exc_set = {
        str(ev["database_name"])
        for ev in boundary_trace
        if ev.get("stage") == "sandbox.migrate"
        and ev.get("outcome") == "exception"
        and isinstance(ev.get("database_name"), str)
        and _DISPOSABLE_EVAL_DB_NAME_RE.fullmatch(str(ev["database_name"])) is not None
    }
    db_names = sorted(db_attempted_set | db_migrated_set | db_migrate_exc_set)

    container_reports: list[dict[str, Any]] = []
    db_reports: list[dict[str, Any]] = []
    errors: list[str] = []
    conclusive = True

    # B07: integridade obrigatória dos traces (process_trace, exit+contador, boundary válido)
    # entra no cálculo do cleanup; inconclusivo preserva tentativas seguras só em IDs próprios.
    if trace_integrity is None:
        conclusive = False
        errors.append("trace_integrity_missing")
    else:
        if not trace_integrity.get("boundary_trace_exists", False):
            conclusive = False
            errors.append("trace_missing:boundary_trace")
        if not trace_integrity.get("process_trace_exists", False):
            conclusive = False
            errors.append("trace_missing:process_trace")
        if "process_integrity_ok" in trace_integrity and not trace_integrity.get("process_integrity_ok", False):
            conclusive = False
            for r_code in trace_integrity.get("process_integrity_reasons", ()):
                tag = f"trace_process:{r_code}"
                if tag not in errors:
                    errors.append(tag)
            if not any(e.startswith("trace_process:") for e in errors):
                errors.append("trace_process:incomplete")
        if not trace_integrity.get("process_exit_present", False):
            conclusive = False
            errors.append("trace_missing:process_exit")
        if not trace_integrity.get("process_exit_counter_valid", False):
            conclusive = False
            errors.append("trace_invalid:process_exit_counter")
        if int(trace_integrity.get("process_exit_observer_failure_count", 0)) > 0:
            conclusive = False
            errors.append("trace_observer_failures_in_exit")
        if (
            int(trace_integrity.get("boundary_malformed_lines", 0)) > 0
            or int(trace_integrity.get("boundary_invalid_records", 0)) > 0
        ):
            conclusive = False
            errors.append("trace_malformed:boundary_trace")
        if int(trace_integrity.get("total_malformed_lines", 0)) > 0:
            conclusive = False
            errors.append("trace_malformed:any")
        if (
            int(trace_integrity.get("observer_error_count", 0)) > 0
            or int(trace_integrity.get("stderr_observer_error_count", 0)) > 0
        ):
            conclusive = False
            errors.append("trace_observer_errors_present")
        if (
            not attempts_by_name
            and not db_names
            and not trace_integrity.get("sandbox_absence_proven", False)
        ):
            conclusive = False
            errors.append("bootstrap_unproven_empty_trace")

    # B02: fallback NUNCA inicia com daemon_ok=True sem par (ID + versão) verificado.
    daemon_ok = False
    if attempts_by_name or db_names:
        if (
            docker_env is None
            or not expected_daemon_id
            or not expected_daemon_version
        ):
            conclusive = False
            errors.append("daemon_identity_pair_missing")
        else:
            try:
                verify_docker_daemon_identity(
                    docker_env,
                    expected_daemon_id=expected_daemon_id,
                    expected_server_version=expected_daemon_version,
                )
                daemon_ok = True
            except Exception as exc:
                daemon_ok = False
                conclusive = False
                errors.append(f"daemon_verify_failed:{type(exc).__name__}")

    for cname, cid in sorted(attempts_by_name.items()):
        if not cid:
            conclusive = False
            errors.append(f"container_missing_id:{cname}")
            container_reports.append(
                {
                    "container_name": cname,
                    "container_id": None,
                    "status": "inconclusive_missing_container_id",
                }
            )
            continue
        if docker_env is None:
            conclusive = False
            errors.append(f"container_no_docker_env:{cname}")
            container_reports.append(
                {
                    "container_name": cname,
                    "container_id": cid[:12],
                    "status": "inconclusive_no_docker_env",
                }
            )
            continue
        if not daemon_ok:
            conclusive = False
            container_reports.append(
                {
                    "container_name": cname,
                    "container_id": cid[:12],
                    "status": "inconclusive_daemon_unverified",
                }
            )
            continue
        try:
            insp = subprocess.run(
                ["docker", "inspect", "--format", "{{.Id}}\t{{.Name}}\t{{.Config.Image}}", cid],
                capture_output=True,
                text=True,
                timeout=10.0,
                check=False,
                env=dict(docker_env),
            )
            if insp.returncode != 0:
                post_inv = capture_docker_container_inventory(docker_env=docker_env)
                cid_prefix = cid[:12]
                still_in_inv = any(
                    c["id"].startswith(cid_prefix) or c["name"] == cname
                    for c in post_inv
                )
                if not still_in_inv:
                    container_reports.append(
                        {
                            "container_name": cname,
                            "container_id": cid_prefix,
                            "status": "absent_by_id",
                        }
                    )
                else:
                    conclusive = False
                    errors.append(f"container_inspect_failed:{cid_prefix}")
                    container_reports.append(
                        {
                            "container_name": cname,
                            "container_id": cid_prefix,
                            "status": "inconclusive_remove_failed",
                        }
                    )
                continue

            parts = insp.stdout.strip().splitlines()[0].split("\t") if insp.stdout.strip() else []
            insp_id = parts[0].strip() if len(parts) > 0 else ""
            insp_name = parts[1].strip().lstrip("/") if len(parts) > 1 else ""
            insp_image = parts[2].strip() if len(parts) > 2 else ""
            if insp_id != cid or insp_name != cname or insp_image != SENTINEL_QDRANT_IMAGE:
                conclusive = False
                errors.append(f"container_identity_mismatch:{cid[:12]}")
                container_reports.append(
                    {
                        "container_name": cname,
                        "container_id": cid[:12],
                        "status": "inconclusive_identity_mismatch",
                    }
                )
                continue

            rm = subprocess.run(
                ["docker", "rm", "-f", cid],
                capture_output=True,
                text=True,
                timeout=20.0,
                check=False,
                env=dict(docker_env),
            )
            # B07: após rm, confirmar ausência por inventário válido do daemon (nunca erro de inspect).
            post_inv = capture_docker_container_inventory(docker_env=docker_env)
            cid_prefix = cid[:12]
            still_present = any(
                c["id"].startswith(cid_prefix) or c["name"] == cname
                for c in post_inv
            )
            if rm.returncode == 0 and not still_present:
                container_reports.append(
                    {
                        "container_name": cname,
                        "container_id": cid_prefix,
                        "status": "removed_by_id",
                    }
                )
            else:
                conclusive = False
                errors.append(f"container_remove_failed:{cid_prefix}")
                container_reports.append(
                    {
                        "container_name": cname,
                        "container_id": cid_prefix,
                        "status": "inconclusive_remove_failed",
                    }
                )
        except Exception as exc:
            conclusive = False
            errors.append(f"container_cleanup_exc:{type(exc).__name__}")
            container_reports.append(
                {
                    "container_name": cname,
                    "container_id": cid[:12],
                    "status": "inconclusive_remove_failed",
                }
            )

    for db_name in db_names:
        if not _SAFE_DB_NAME_RE.fullmatch(db_name):
            conclusive = False
            errors.append("db_invalid_name")
            continue
        if docker_env is None or not admin_container_id or postgres_env is None:
            conclusive = False
            errors.append(f"db_no_admin:{db_name}")
            db_reports.append({"database_name": db_name, "status": "inconclusive_no_admin"})
            continue
        if not daemon_ok:
            conclusive = False
            db_reports.append({"database_name": db_name, "status": "inconclusive_daemon_unverified"})
            continue
        db_creation_uncertain = db_name in db_attempted_set and db_name not in db_migrated_set
        try:
            drop = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-e",
                    f"PGPASSWORD={postgres_env['APP_POSTGRES_PASSWORD']}",
                    admin_container_id,
                    "psql",
                    "-h",
                    "127.0.0.1",
                    "-p",
                    "5432",
                    "-U",
                    postgres_env["APP_POSTGRES_USER"],
                    "-d",
                    postgres_env["APP_POSTGRES_DB"],
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-tAc",
                    f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)',
                ],
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
                env=dict(docker_env),
            )
            # B07: após DROP, confirmar estado por consulta PG exata em pg_database.
            check_pg = subprocess.run(
                [
                    "docker",
                    "exec",
                    "-e",
                    f"PGPASSWORD={postgres_env['APP_POSTGRES_PASSWORD']}",
                    admin_container_id,
                    "psql",
                    "-h",
                    "127.0.0.1",
                    "-p",
                    "5432",
                    "-U",
                    postgres_env["APP_POSTGRES_USER"],
                    "-d",
                    postgres_env["APP_POSTGRES_DB"],
                    "-v",
                    "ON_ERROR_STOP=1",
                    "-tAc",
                    f"SELECT datname FROM pg_database WHERE datname = '{db_name}'",
                ],
                capture_output=True,
                text=True,
                timeout=15.0,
                check=False,
                env=dict(docker_env),
            )
            pg_lines = [line.strip() for line in check_pg.stdout.splitlines() if line.strip()]
            pg_confirmed_absent = check_pg.returncode == 0 and pg_lines == []
            if drop.returncode == 0 and pg_confirmed_absent:
                if db_creation_uncertain:
                    conclusive = False
                    errors.append(f"db_creation_uncertain:{db_name}")
                    db_reports.append(
                        {"database_name": db_name, "status": "inconclusive_db_creation_uncertain"}
                    )
                else:
                    db_reports.append({"database_name": db_name, "status": "dropped"})
            else:
                conclusive = False
                errors.append(f"db_drop_or_verify_failed:{db_name}")
                db_reports.append({"database_name": db_name, "status": "inconclusive_error"})
        except Exception as exc:
            conclusive = False
            errors.append(f"db_cleanup_exc:{type(exc).__name__}")
            db_reports.append({"database_name": db_name, "status": "inconclusive_error"})

    status = "clean" if (conclusive and not errors) else "inconclusive"
    return {
        "status": status,
        "conclusive": conclusive,
        "identified_containers": container_reports,
        "identified_databases": db_reports,
        "errors": errors,
    }


def _parse_stderr_observer_errors(stderr: str) -> list[dict[str, Any]]:
    """Extrai erros de instrumentação emitidos no canal de fallback em stderr (B10)."""
    parsed: list[dict[str, Any]] = []
    for match in _STDERR_OBSERVER_ERROR_RE.finditer(stderr or ""):
        parsed.append(
            {
                "stage": match.group(1),
                "error_class": match.group(2),
                "channel": "stderr_fallback",
            }
        )
    return parsed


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
    inject_observer_prep_failure: bool = False,
    inject_observer_error_channel_failure: bool = False,
    inject_observer_stderr_failure: bool = False,
    inject_observer_failure_stages: Sequence[str] | None = None,
    own_container_name: str = "eval-disposable-qdrant-t054-own",
    postgres_env: Mapping[str, str] | None = None,
    docker_env: Mapping[str, str] | None = None,
    expected_daemon_id: str | None = None,
    expected_daemon_version: str | None = None,
    admin_container_id: str | None = None,
    extra_parent_env: dict[str, str] | None = None,
    timeout_seconds: float = 180.0,
) -> CliRunResult:
    """Executa a entrada pública `python -m evals.lancador_teto_calibracao_deepseek`
    em subprocesso real com `cwd` e `HOME` privados vazios (sem `.env`), `LITELLM_MODE=PRODUCTION`,
    remoção de todos `DOCKER_*`/`PG*`/`APP_POSTGRES_*` (e proxies ao compor ambiente Docker),
    validação da identidade do daemon (ID + versão) antes do uso/cleanup (B02), grupo de processos
    isolado, negação física de rede externa, leitor tolerante a JSONL parcial e cleanup fail-closed (r5).
    """
    if docker_env is not None:
        if not expected_daemon_id or not expected_daemon_version:
            raise BlockedInfrastructureError(
                "Bloqueado: par daemon ID+versão obrigatório para execução CLI com `docker_env` (B02)."
            )
        verify_docker_daemon_identity(
            docker_env,
            expected_daemon_id=expected_daemon_id,
            expected_server_version=expected_daemon_version,
        )

    harness_dir = (work_dir / f"_t054_r11_harness_{uuid4().hex[:10]}").resolve()
    site_dir = harness_dir / "site"
    private_cwd = harness_dir / "cwd"
    private_home = harness_dir / "home"
    site_dir.mkdir(parents=True, exist_ok=True)
    private_cwd.mkdir(parents=True, exist_ok=True)
    private_home.mkdir(parents=True, exist_ok=True)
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
        "inject_observer_prep_failure": inject_observer_prep_failure,
        "inject_observer_error_channel_failure": inject_observer_error_channel_failure,
        "inject_observer_stderr_failure": inject_observer_stderr_failure,
        "inject_observer_failure_stages": (
            list(inject_observer_failure_stages) if inject_observer_failure_stages is not None else None
        ),
        "own_container_name": own_container_name,
        "expected_daemon_id": expected_daemon_id,
        "expected_daemon_version": expected_daemon_version,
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
        private_home=private_home,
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

    # B07/B10-1: derivação compartilhada a partir dos JSONL efetivos usando os helpers puros.
    exp_parent, exp_child, forbid_child = infer_process_expectations_from_cli_args(cli_args)
    derived = derive_trace_integrity_from_files(
        boundary_trace_path=boundary_trace_path,
        process_trace_path=process_trace_path,
        wire_trace_path=wire_trace_path,
        network_violations_path=network_violations_path,
        sandbox_events_path=sandbox_events_path,
        observer_errors_path=observer_errors_path,
        stderr=stderr or "",
        expect_parent=exp_parent,
        expect_child=exp_child,
        forbid_child=forbid_child,
    )
    sanitized_boundary = derived["sanitized_boundary"]
    wire_trace = derived["wire_trace"]
    process_trace = derived["process_trace"]
    net_violations = derived["network_violations"]
    sandbox_events = derived["sandbox_events"]
    combined_obs_errors = derived["combined_observer_errors"]
    stderr_obs_errors = derived["stderr_observer_errors"]
    malformed_lines = derived["malformed_lines"]
    trace_integrity = derived["trace_integrity"]
    timeout_cleanup = (
        _cleanup_timed_out_sandbox_resources(
            sanitized_boundary,
            docker_env=docker_env,
            admin_container_id=admin_container_id,
            postgres_env=postgres_env,
            trace_integrity=trace_integrity,
            expected_daemon_id=expected_daemon_id,
            expected_daemon_version=expected_daemon_version,
        )
        if timed_out
        else None
    )

    return CliRunResult(
        returncode=returncode,
        stdout=stdout or "",
        stderr=stderr or "",
        stdout_json=parse_last_json_object(stdout or ""),
        wire_trace=wire_trace,
        process_trace=process_trace,
        network_violations=net_violations,
        sandbox_events=sandbox_events,
        boundary_trace=sanitized_boundary,
        during_inventory=read_json_object(during_inventory_path),
        observer_errors=combined_obs_errors,
        stderr_observer_error_count=len(stderr_obs_errors),
        malformed_trace_lines=malformed_lines,
        timed_out=timed_out,
        timeout_cleanup=timeout_cleanup,
        private_cwd=private_cwd,
    )
