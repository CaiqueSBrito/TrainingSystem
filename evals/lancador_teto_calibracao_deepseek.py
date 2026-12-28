"""Lançador financeiro isolado para a única calibração T-048 (T-053 / EVAL-FIN-001–009).

Garantias implementadas:
- Ativação da guarda de transporte síncrona (`httpx.Client.send`) e assíncrona
  (`httpx.AsyncClient.send`), bloqueio de DNS/sockets/transportes alternativos externos,
  proxies e redirects antes do bootstrap/inicialização dos SDKs (`EVAL-FIN-001`, `EVAL-FIN-008`).
- Conta compartilhada única em `Decimal` USD com teto de US$ 5,00 para todas as operações
  (Gemini ingestão/reconciliação, Gemini embeddings documento/consulta e DeepSeek RAGAS),
  com persistência durável (`flush` + `os.fsync`) anterior ao I/O (`EVAL-FIN-002`, `EVAL-FIN-007`).
- Classificação pela requisição efetiva e recusa fechada quando a tarifa, validade, unidade,
  teto de entrada/saída/raciocínio/adicionais ou rota não puderem ser demonstrados (`EVAL-FIN-003`).
- Identidade própria por tentativa física sem deduplicação por corpo; bloqueio de retries
  inesperados, redirects, fallbacks e fases subsequentes após falha/esgotamento (`EVAL-FIN-004`).
- Retenção integral sob incerteza (timeout, 429/503, resposta inconclusiva, cancelamento
  assíncrono ou queda `SIGKILL`) e liquidação comprovada idempotente com detecção de
  discrepância acima da reserva (`EVAL-FIN-005`, `EVAL-FIN-006`).
- Exclusividade real entre processos (`fcntl.flock`), verificação de integridade/anti-reset do
  histórico e reconciliação idempotente sem autorizar segunda corrida (`EVAL-FIN-007`).
- Isolamento de backend local, prazo total, detecção de calibração concorrente fora da guarda,
  diretório de saída novo sem sobrescrita, artefatos sanitizados e teardown exclusivo do
  sandbox próprio (`EVAL-FIN-008`).
- Restrição estrita à única calibração `T-048` (`mode="calibrate"`), preservando runners
  legados, dataset, baselines e protocolo Sol (`EVAL-FIN-009`).
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import fcntl
from hashlib import sha256
import http.client
import json
import math
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import threading
import time
from typing import Any, Iterator
from urllib.parse import urlparse
import urllib.request
from uuid import uuid4

import httpx

AUTHORIZATION_ID = "T-048"
CAP_USD = Decimal("5.00")
MILLION = Decimal("1000000")

DEEPSEEK_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEEPSEEK_PROVIDER_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEEPSEEK_ENDPOINT = "sail-research/fp4/us"
DEEPSEEK_EXPECTED_POLICY: dict[str, Any] = {
    "only": [DEEPSEEK_ENDPOINT],
    "require_parameters": True,
    "allow_fallbacks": False,
    "zdr": True,
    "data_collection": "deny",
}

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_AUTHORIZED_EXTERNAL_HOSTS = frozenset({"generativelanguage.googleapis.com", "openrouter.ai"})
_SYNTHETIC_CHATCMPL_RE = re.compile(
    r"chatcmpl-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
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
_SENSITIVE_ENV_KEYS = (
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
) + _PROXY_ENV_KEYS

_REQUIRED_OPERATIONS = frozenset(
    {
        "gemini_ingestion_judge",
        "gemini_embedding_document",
        "gemini_embedding_query",
        "deepseek_ragas_judge",
    }
)

_ACTIVE_ADMITTED_HOST: ContextVar[str | None] = ContextVar("t053_active_admitted_host", default=None)


class FinancialGuardBlockedError(RuntimeError):
    """Recusa fechada da guarda financeira com motivo fixo sanitizado."""

    def __init__(self, reason_code: str, message: str | None = None) -> None:
        self.reason_code = reason_code
        super().__init__(message or f"Bloqueado ({reason_code})")


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _utc_now_iso() -> str:
    return _utc_now().isoformat()


def _parse_decimal(raw: Any, *, field_name: str, allow_zero: bool = True) -> Decimal:
    if raw is None or isinstance(raw, bool):
        raise FinancialGuardBlockedError(f"invalid_decimal_{field_name}")
    if isinstance(raw, float) and not math.isfinite(raw):
        raise FinancialGuardBlockedError(f"non_finite_decimal_{field_name}")
    try:
        value = Decimal(str(raw))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise FinancialGuardBlockedError(f"invalid_decimal_{field_name}") from exc
    if not value.is_finite():
        raise FinancialGuardBlockedError(f"non_finite_decimal_{field_name}")
    if allow_zero:
        if value < Decimal("0"):
            raise FinancialGuardBlockedError(f"negative_decimal_{field_name}")
    else:
        if value <= Decimal("0"):
            raise FinancialGuardBlockedError(f"non_positive_decimal_{field_name}")
    return value


def _parse_non_negative_int(raw: Any, *, field_name: str) -> int:
    if type(raw) is not int or raw < 0:
        raise FinancialGuardBlockedError(f"invalid_int_{field_name}")
    return raw


def _parse_iso_utc(raw: Any, *, field_name: str) -> datetime:
    if not isinstance(raw, str) or not raw.strip():
        raise FinancialGuardBlockedError(f"invalid_timestamp_{field_name}")
    text = raw.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError as exc:
        raise FinancialGuardBlockedError(f"invalid_timestamp_{field_name}") from exc
    if dt.tzinfo is None:
        raise FinancialGuardBlockedError(f"naive_timestamp_{field_name}")
    return dt.astimezone(timezone.utc)


def _parse_env_file(env_file: Path) -> dict[str, str]:
    path = Path(env_file)
    if not path.is_file():
        raise FinancialGuardBlockedError("missing_env_file")
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {"'", '"'}:
            value = value[1:-1]
        values[key] = value
    return values


def _is_loopback_host(host: Any) -> bool:
    if not isinstance(host, str):
        return False
    normalized = host.strip().lower().strip("[]")
    return normalized in _LOOPBACK_HOSTS


def _fmt_decimal(value: Decimal) -> str:
    if value == 0:
        return "0"
    return format(value, "f")


def _validate_local_sandbox_env(env_values: dict[str, str]) -> None:
    for key in ("QDRANT_URL", "DATABASE_URL"):
        raw = env_values.get(key, "").strip()
        if not raw:
            continue
        parsed = urlparse(raw)
        if not parsed.hostname or not _is_loopback_host(parsed.hostname):
            raise FinancialGuardBlockedError("external_sandbox_backend_forbidden")
    pg_host = env_values.get("APP_POSTGRES_HOST", "").strip() or os.environ.get("APP_POSTGRES_HOST", "").strip()
    if pg_host and not _is_loopback_host(pg_host):
        raise FinancialGuardBlockedError("external_sandbox_backend_forbidden")
    for proxy_key in _PROXY_ENV_KEYS:
        if env_values.get(proxy_key, "").strip():
            raise FinancialGuardBlockedError("proxy_configuration_forbidden")


def _detect_foreign_calibration_process() -> bool:
    """Inspeciona `/proc` em busca de outro processo rodando `executar-avaliacao-ressalvas --calibrate`."""
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return False
    my_pid = os.getpid()
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == my_pid:
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        if not raw:
            continue
        args = [part.decode("utf-8", errors="ignore") for part in raw.split(b"\x00") if part]
        joined = " ".join(args)
        has_runner = (
            "executar-avaliacao-ressalvas" in joined
            or "runner_ressalvas" in joined
        )
        has_calibrate = "--calibrate" in args
        if has_runner and has_calibrate:
            return True
    return False


@dataclass(frozen=True)
class OperationPricing:
    operation: str
    provider: str
    upstream_provider: str | None
    host: str
    model: str
    endpoint_slug: str | None
    allowed_paths: frozenset[str]
    unit: str
    input_usd_per_1m: Decimal
    output_usd_per_1m: Decimal
    reasoning_usd_per_1m: Decimal
    cached_input_usd_per_1m: Decimal
    addon_max_usd: Decimal
    max_input_tokens: int
    max_output_tokens: int
    max_reasoning_tokens: int
    binding_ceiling: bool


@dataclass(frozen=True)
class PricingTable:
    source: str
    captured_at_utc: str
    valid_until_utc: str
    sha256_hex: str
    currency: str
    fixture_only: bool
    operations: dict[str, OperationPricing]


def _load_and_validate_pricing_table(path: Path | None) -> PricingTable:
    if path is None:
        raise FinancialGuardBlockedError("missing_pricing_table")
    p = Path(path)
    if not p.is_file():
        raise FinancialGuardBlockedError("missing_pricing_table")
    raw_bytes = p.read_bytes()
    digest = sha256(raw_bytes).hexdigest()
    try:
        data = json.loads(raw_bytes.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FinancialGuardBlockedError("invalid_pricing_table_json") from exc
    if not isinstance(data, dict):
        raise FinancialGuardBlockedError("invalid_pricing_table_schema")

    source = data.get("source")
    if not isinstance(source, str) or not source.strip():
        raise FinancialGuardBlockedError("missing_pricing_source")
    if data.get("currency") != "USD":
        raise FinancialGuardBlockedError("unsupported_pricing_currency")

    captured_dt = _parse_iso_utc(data.get("captured_at_utc"), field_name="captured_at_utc")
    valid_until_dt = _parse_iso_utc(data.get("valid_until_utc"), field_name="valid_until_utc")
    now = _utc_now()
    if valid_until_dt <= now or valid_until_dt < captured_dt:
        raise FinancialGuardBlockedError("expired_pricing_table")

    fixture_only = bool(
        data.get("fixture_only")
        or data.get("not_authorized_tariff_or_default")
        or source.strip().startswith("fixture://")
    )

    raw_ops = data.get("operations")
    if not isinstance(raw_ops, dict):
        raise FinancialGuardBlockedError("missing_pricing_operations")

    operations: dict[str, OperationPricing] = {}
    for op_name, op_data in raw_ops.items():
        if not isinstance(op_name, str) or not isinstance(op_data, dict):
            continue
        provider = op_data.get("provider")
        host = op_data.get("host")
        model = op_data.get("model")
        allowed_paths = op_data.get("allowed_paths")
        unit = op_data.get("unit")
        if (
            not isinstance(provider, str)
            or not provider.strip()
            or not isinstance(host, str)
            or not host.strip()
            or not isinstance(model, str)
            or not model.strip()
            or not isinstance(allowed_paths, list)
            or not allowed_paths
            or not all(isinstance(ap, str) and ap.startswith("/") for ap in allowed_paths)
        ):
            raise FinancialGuardBlockedError(f"invalid_pricing_route_{op_name}")
        if unit != "tokens":
            raise FinancialGuardBlockedError(f"unknown_pricing_unit_{op_name}")
        if op_data.get("binding_ceiling") is not True:
            raise FinancialGuardBlockedError(f"non_binding_pricing_ceiling_{op_name}")

        input_rate = _parse_decimal(op_data.get("input_usd_per_1m_tokens"), field_name=f"{op_name}_input_rate")
        output_rate = _parse_decimal(op_data.get("output_usd_per_1m_tokens"), field_name=f"{op_name}_output_rate")
        reasoning_rate = _parse_decimal(
            op_data.get("reasoning_usd_per_1m_tokens"), field_name=f"{op_name}_reasoning_rate"
        )
        cached_raw = op_data.get("cached_input_usd_per_1m_tokens")
        cached_rate = (
            input_rate
            if cached_raw is None
            else _parse_decimal(cached_raw, field_name=f"{op_name}_cached_rate")
        )
        addon_max = _parse_decimal(op_data.get("addon_max_usd_per_request"), field_name=f"{op_name}_addon")
        max_in = _parse_non_negative_int(
            op_data.get("documented_provider_max_input_tokens"), field_name=f"{op_name}_max_input"
        )
        max_out = _parse_non_negative_int(
            op_data.get("documented_provider_max_output_tokens"), field_name=f"{op_name}_max_output"
        )
        max_reason = _parse_non_negative_int(
            op_data.get("documented_provider_max_reasoning_tokens"), field_name=f"{op_name}_max_reasoning"
        )

        operations[op_name] = OperationPricing(
            operation=op_name,
            provider=provider.strip(),
            upstream_provider=(
                op_data.get("upstream_provider").strip()
                if isinstance(op_data.get("upstream_provider"), str)
                else None
            ),
            host=host.strip(),
            model=model.strip(),
            endpoint_slug=(
                op_data.get("endpoint_slug").strip()
                if isinstance(op_data.get("endpoint_slug"), str)
                else None
            ),
            allowed_paths=frozenset(allowed_paths),
            unit=unit,
            input_usd_per_1m=input_rate,
            output_usd_per_1m=output_rate,
            reasoning_usd_per_1m=reasoning_rate,
            cached_input_usd_per_1m=cached_rate,
            addon_max_usd=addon_max,
            max_input_tokens=max_in,
            max_output_tokens=max_out,
            max_reasoning_tokens=max_reason,
            binding_ceiling=True,
        )

    return PricingTable(
        source=source.strip(),
        captured_at_utc=str(data["captured_at_utc"]),
        valid_until_utc=str(data["valid_until_utc"]),
        sha256_hex=digest,
        currency="USD",
        fixture_only=fixture_only,
        operations=operations,
    )


@dataclass(frozen=True)
class RunLimits:
    authorization_id: str
    budget_cap_usd: Decimal
    total_deadline_seconds: float
    max_calls_by_operation: dict[str, int]
    deepseek_max_retries: int
    fixture_only: bool


def _load_and_validate_run_limits(path: Path | None) -> RunLimits:
    if path is None:
        raise FinancialGuardBlockedError("missing_run_limits")
    p = Path(path)
    if not p.is_file():
        raise FinancialGuardBlockedError("missing_run_limits")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FinancialGuardBlockedError("invalid_run_limits_json") from exc
    if not isinstance(data, dict):
        raise FinancialGuardBlockedError("invalid_run_limits_schema")

    auth_id = data.get("authorization_id")
    if auth_id != AUTHORIZATION_ID:
        raise FinancialGuardBlockedError("run_limits_authorization_mismatch")

    cap = _parse_decimal(data.get("budget_cap_usd"), field_name="run_limits_budget_cap", allow_zero=False)
    if cap > CAP_USD:
        raise FinancialGuardBlockedError("run_limits_cap_exceeds_5_usd")

    raw_deadline = data.get("total_deadline_seconds")
    if isinstance(raw_deadline, bool) or not isinstance(raw_deadline, (int, float)) or not math.isfinite(raw_deadline) or raw_deadline <= 0:
        raise FinancialGuardBlockedError("invalid_run_limits_deadline")

    deepseek = data.get("deepseek")
    g_judge = data.get("gemini_ingestion_judge")
    g_doc = data.get("gemini_embedding_document")
    g_query = data.get("gemini_embedding_query")
    if not all(isinstance(section, dict) for section in (deepseek, g_judge, g_doc, g_query)):
        raise FinancialGuardBlockedError("incomplete_run_limits_operations")

    ds_retries = _parse_non_negative_int(deepseek.get("max_retries", 0), field_name="deepseek_max_retries")
    if ds_retries != 0:
        raise FinancialGuardBlockedError("deepseek_retries_forbidden")

    max_calls = {
        "deepseek_ragas_judge": _parse_non_negative_int(deepseek.get("max_calls"), field_name="deepseek_max_calls"),
        "gemini_ingestion_judge": _parse_non_negative_int(g_judge.get("max_calls"), field_name="gemini_judge_max_calls"),
        "gemini_embedding_document": _parse_non_negative_int(g_doc.get("max_calls"), field_name="gemini_doc_max_calls"),
        "gemini_embedding_query": _parse_non_negative_int(g_query.get("max_calls"), field_name="gemini_query_max_calls"),
    }

    fixture_only = bool(data.get("fixture_only") or data.get("not_authorized_tariff_or_default"))
    return RunLimits(
        authorization_id=auth_id,
        budget_cap_usd=cap,
        total_deadline_seconds=float(raw_deadline),
        max_calls_by_operation=max_calls,
        deepseek_max_retries=ds_retries,
        fixture_only=fixture_only,
    )


@dataclass
class HistoryState:
    actual_usd: Decimal
    retained_usd: Decimal
    charged_usd: Decimal
    admitted_calls: dict[str, Decimal]
    settled_calls: set[str]
    has_prior_runs: bool
    has_discrepancy: bool
    ledger_files: list[Path]


def _scan_and_validate_history(history_root: Path, *, authorization_id: str, budget_cap_usd: Decimal) -> HistoryState:
    if not history_root.exists():
        return HistoryState(
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            charged_usd=Decimal("0"),
            admitted_calls={},
            settled_calls=set(),
            has_prior_runs=False,
            has_discrepancy=False,
            ledger_files=[],
        )

    # Anti-reset: qualquer subdiretório com manifesto deve possuir seu ledger esperado.
    has_prior_runs = False
    for entry in sorted(history_root.iterdir()):
        if entry.name.startswith("."):
            continue
        if entry.is_dir():
            manifest_candidates = sorted(entry.glob("*manifest*.json"))
            for manifest_path in manifest_candidates:
                has_prior_runs = True
                try:
                    mdata = json.loads(manifest_path.read_text(encoding="utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                    raise FinancialGuardBlockedError("corrupt_prior_manifest") from exc
                if not isinstance(mdata, dict):
                    raise FinancialGuardBlockedError("corrupt_prior_manifest")
                expected_ledger_name = mdata.get("ledger_file")
                if isinstance(expected_ledger_name, str) and expected_ledger_name.strip():
                    expected_path = entry / expected_ledger_name
                    if not expected_path.is_file():
                        raise FinancialGuardBlockedError("missing_expected_history")
                elif not any(entry.glob("*.jsonl")):
                    raise FinancialGuardBlockedError("missing_expected_history")

    ledger_files = sorted(p for p in history_root.rglob("*.jsonl") if p.is_file() and not p.name.startswith("."))
    if ledger_files:
        has_prior_runs = True

    global_admitted: dict[str, Decimal] = {}
    global_settled: dict[str, Decimal] = {}
    global_discrepancy_extra: Decimal = Decimal("0")
    has_discrepancy = False

    for ledger_path in ledger_files:
        raw_bytes = ledger_path.read_bytes()
        if not raw_bytes.strip():
            raise FinancialGuardBlockedError("truncated_ledger")
        try:
            raw_text = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise FinancialGuardBlockedError("truncated_ledger") from exc

        lines = [ln for ln in raw_text.splitlines() if ln.strip()]
        if not lines:
            raise FinancialGuardBlockedError("truncated_ledger")

        ledger_charged: Decimal | None = None
        ledger_actual: Decimal | None = None
        ledger_retained: Decimal | None = None
        local_admitted: dict[str, Decimal] = {}

        for idx, line in enumerate(lines):
            try:
                ev = json.loads(line)
            except json.JSONDecodeError as exc:
                raise FinancialGuardBlockedError("truncated_ledger") from exc
            if not isinstance(ev, dict):
                raise FinancialGuardBlockedError("tampered_ledger")

            if ev.get("authorization_id") != authorization_id:
                raise FinancialGuardBlockedError("tampered_ledger_authorization")

            ev_type = ev.get("event")
            if ev_type == "opening":
                if idx != 0:
                    raise FinancialGuardBlockedError("tampered_ledger_opening")
                prior_c = _parse_decimal(ev.get("prior_charged_usd", "0"), field_name="prior_charged_usd")
                cum_c = _parse_decimal(ev.get("cumulative_charged_usd", str(prior_c)), field_name="cumulative_charged_usd")
                if cum_c != prior_c:
                    raise FinancialGuardBlockedError("tampered_ledger")
                ledger_charged = cum_c
                ledger_actual = _parse_decimal(ev.get("cumulative_actual_usd", "0"), field_name="cumulative_actual_usd")
                ledger_retained = _parse_decimal(ev.get("cumulative_retained_usd", "0"), field_name="cumulative_retained_usd")
            elif ev_type == "admitted":
                if ledger_charged is None:
                    ledger_charged = Decimal("0")
                    ledger_actual = Decimal("0")
                    ledger_retained = Decimal("0")
                call_id = ev.get("call_id")
                if not isinstance(call_id, str) or not call_id.strip():
                    raise FinancialGuardBlockedError("tampered_ledger_call_id")
                if call_id in global_admitted:
                    raise FinancialGuardBlockedError("ambiguous_duplicate_call")
                reserved = _parse_decimal(ev.get("reserved_usd"), field_name="reserved_usd", allow_zero=False)
                global_admitted[call_id] = reserved
                local_admitted[call_id] = reserved
                ledger_charged += reserved
                assert ledger_retained is not None
                ledger_retained += reserved
                if "cumulative_charged_usd" in ev:
                    recorded = _parse_decimal(ev["cumulative_charged_usd"], field_name="cumulative_charged_usd")
                    if recorded != ledger_charged:
                        raise FinancialGuardBlockedError("tampered_ledger")
            elif ev_type == "settled":
                if ledger_charged is None:
                    raise FinancialGuardBlockedError("tampered_ledger")
                call_id = ev.get("call_id")
                if not isinstance(call_id, str) or call_id not in global_admitted:
                    raise FinancialGuardBlockedError("tampered_ledger_unknown_settlement")
                if call_id in global_settled:
                    raise FinancialGuardBlockedError("ambiguous_duplicate_settlement")
                actual = _parse_decimal(ev.get("actual_usd"), field_name="actual_usd")
                released = _parse_decimal(ev.get("released_usd"), field_name="released_usd")
                reserved = global_admitted[call_id]
                if actual + released != reserved:
                    raise FinancialGuardBlockedError("tampered_ledger_settlement_math")
                global_settled[call_id] = actual
                ledger_charged -= released
                assert ledger_actual is not None and ledger_retained is not None
                ledger_actual += actual
                ledger_retained -= reserved
                if "cumulative_charged_usd" in ev:
                    recorded = _parse_decimal(ev["cumulative_charged_usd"], field_name="cumulative_charged_usd")
                    if recorded != ledger_charged:
                        raise FinancialGuardBlockedError("tampered_ledger")
            elif ev_type in {"discrepancy", "pricing_discrepancy", "over_reservation"}:
                has_discrepancy = True
                call_id = ev.get("call_id")
                if isinstance(call_id, str) and call_id in global_admitted and "actual_usd" in ev:
                    actual = _parse_decimal(ev["actual_usd"], field_name="discrepancy_actual_usd")
                    reserved = global_admitted[call_id]
                    if actual > reserved:
                        extra = actual - reserved
                        global_discrepancy_extra += extra
                        if ledger_charged is not None:
                            ledger_charged += extra
            else:
                raise FinancialGuardBlockedError("tampered_ledger_unknown_event")

    total_actual = sum(global_settled.values(), Decimal("0"))
    total_retained = sum(
        (res for cid, res in global_admitted.items() if cid not in global_settled),
        Decimal("0"),
    )
    total_charged = total_actual + total_retained + global_discrepancy_extra
    if total_charged > budget_cap_usd:
        raise FinancialGuardBlockedError("overcap_history")

    return HistoryState(
        actual_usd=total_actual,
        retained_usd=total_retained,
        charged_usd=total_charged,
        admitted_calls=global_admitted,
        settled_calls=set(global_settled.keys()),
        has_prior_runs=has_prior_runs,
        has_discrepancy=has_discrepancy,
        ledger_files=ledger_files,
    )


def _extract_embedding_request_items(body: dict[str, Any]) -> tuple[int, str]:
    requests = body.get("requests")
    if requests is not None:
        if not isinstance(requests, list) or not requests or not all(isinstance(r, dict) for r in requests):
            raise FinancialGuardBlockedError("invalid_embedding_batch_payload")
        first = requests[0]
        parts = first.get("content", {}).get("parts", []) if isinstance(first.get("content"), dict) else []
        text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
        return len(requests), text
    content = body.get("content")
    if not isinstance(content, dict):
        raise FinancialGuardBlockedError("invalid_embedding_payload")
    parts = content.get("parts", [])
    text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict))
    return 1, text


def _classify_external_request(
    request: httpx.Request,
    pricing_table: PricingTable,
) -> tuple[OperationPricing, int, int | None]:
    """Classifica requisição externa efetiva e retorna (op_pricing, item_count, payload_max_output_tokens)."""
    if request.url.scheme != "https":
        raise FinancialGuardBlockedError("non_https_external_request_forbidden")
    if request.method.upper() != "POST":
        raise FinancialGuardBlockedError("non_post_external_request_forbidden")

    host = (request.url.host or "").lower()
    path = request.url.path
    if host not in _AUTHORIZED_EXTERNAL_HOSTS:
        raise FinancialGuardBlockedError("unauthorized_external_host")

    raw_content = request.content or b""
    try:
        body = json.loads(raw_content.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise FinancialGuardBlockedError("invalid_request_json") from exc
    if not isinstance(body, dict):
        raise FinancialGuardBlockedError("invalid_request_json")

    if host == "generativelanguage.googleapis.com":
        if "countTokens" in path:
            raise FinancialGuardBlockedError("remote_count_tokens_forbidden")
        if path.endswith(":generateContent"):
            op_name = "gemini_ingestion_judge"
            item_count = 1
            gen_cfg = body.get("generationConfig")
            payload_max_out: int | None = None
            if isinstance(gen_cfg, dict) and "maxOutputTokens" in gen_cfg:
                payload_max_out = _parse_non_negative_int(
                    gen_cfg["maxOutputTokens"], field_name="payload_max_output_tokens"
                )
        elif path.endswith(":batchEmbedContents") or path.endswith(":embedContent"):
            item_count, sample_text = _extract_embedding_request_items(body)
            is_query = sample_text.startswith("task: question answering | query:")
            op_name = "gemini_embedding_query" if is_query else "gemini_embedding_document"
            payload_max_out = 0
        else:
            raise FinancialGuardBlockedError("unauthorized_gemini_path")
    elif host == "openrouter.ai":
        if path != "/api/v1/chat/completions":
            raise FinancialGuardBlockedError("unauthorized_openrouter_path")
        if body.get("model") != DEEPSEEK_PROVIDER_MODEL:
            raise FinancialGuardBlockedError("unauthorized_openrouter_model")
        if "route" in body or "fallbacks" in body or "models" in body:
            raise FinancialGuardBlockedError("openrouter_fallback_forbidden")
        provider_policy = body.get("provider")
        if provider_policy != DEEPSEEK_EXPECTED_POLICY:
            raise FinancialGuardBlockedError("openrouter_zdr_policy_violation")
        resp_fmt = body.get("response_format")
        if (
            not isinstance(resp_fmt, dict)
            or resp_fmt.get("type") != "json_schema"
            or not isinstance(resp_fmt.get("json_schema"), dict)
            or resp_fmt["json_schema"].get("strict") is not True
        ):
            raise FinancialGuardBlockedError("openrouter_strict_schema_required")
        payload_max_out = _parse_non_negative_int(
            body.get("max_tokens"), field_name="deepseek_payload_max_tokens"
        )
        op_name = "deepseek_ragas_judge"
        item_count = 1
    else:
        raise FinancialGuardBlockedError("unauthorized_external_host")

    op_pricing = pricing_table.operations.get(op_name)
    if op_pricing is None:
        raise FinancialGuardBlockedError(f"missing_tariff_{op_name}")
    if op_pricing.host.lower() != host or path not in op_pricing.allowed_paths:
        raise FinancialGuardBlockedError(f"divergent_route_{op_name}")
    if op_pricing.unit != "tokens" or not op_pricing.binding_ceiling:
        raise FinancialGuardBlockedError(f"unprovable_tariff_{op_name}")

    return op_pricing, item_count, payload_max_out


def _compute_worst_case_cost_usd(
    op_pricing: OperationPricing,
    *,
    item_count: int,
    payload_max_output_tokens: int | None,
) -> Decimal:
    if payload_max_output_tokens is None:
        effective_max_out = op_pricing.max_output_tokens
    else:
        effective_max_out = min(payload_max_output_tokens, op_pricing.max_output_tokens)

    in_cost = (Decimal(op_pricing.max_input_tokens) * op_pricing.input_usd_per_1m) / MILLION
    out_cost = (Decimal(effective_max_out) * op_pricing.output_usd_per_1m) / MILLION
    reason_cost = (Decimal(op_pricing.max_reasoning_tokens) * op_pricing.reasoning_usd_per_1m) / MILLION
    per_item = in_cost + out_cost + reason_cost + op_pricing.addon_max_usd
    total = per_item * Decimal(item_count)
    if total <= Decimal("0"):
        raise FinancialGuardBlockedError("non_positive_worst_case_cost")
    return total


def _verify_and_compute_actual_cost_usd(
    op_pricing: OperationPricing,
    response: httpx.Response,
    *,
    item_count: int,
) -> tuple[Decimal | None, str | None]:
    """Verifica resposta do provedor e calcula custo real comprovado.

    Retorna `(actual_usd, None)` quando conclusivo, ou `(None, reason_code)` sob incerteza.
    """
    if 300 <= response.status_code < 400:
        return None, "http_redirect_forbidden"
    if response.status_code == 429:
        return None, "provider_http_429"
    if response.status_code == 503:
        return None, "provider_http_503"
    if response.status_code != 200:
        return None, f"provider_http_{response.status_code}"

    try:
        payload = response.json()
    except Exception:
        return None, "inconclusive_non_json_response"
    if not isinstance(payload, dict):
        return None, "inconclusive_non_dict_response"

    if op_pricing.provider == "openrouter":
        resp_id = payload.get("id")
        if not isinstance(resp_id, str) or not resp_id.strip() or _SYNTHETIC_CHATCMPL_RE.fullmatch(resp_id):
            return None, "inconclusive_response_id"
        model = payload.get("model")
        if model not in {DEEPSEEK_MODEL, DEEPSEEK_PROVIDER_MODEL}:
            return None, "inconclusive_response_model"
        upstream = payload.get("provider")
        if op_pricing.upstream_provider and upstream != op_pricing.upstream_provider:
            return None, "inconclusive_upstream_provider"

        usage = payload.get("usage")
        if not isinstance(usage, dict):
            return None, "inconclusive_missing_usage"
        prompt_tokens = usage.get("prompt_tokens")
        completion_tokens = usage.get("completion_tokens")
        if type(prompt_tokens) is not int or prompt_tokens < 0 or type(completion_tokens) is not int or completion_tokens < 0:
            return None, "inconclusive_invalid_usage_tokens"

        raw_cost = usage.get("cost")
        if raw_cost is None:
            return None, "inconclusive_missing_openrouter_cost"
        try:
            reported_cost = _parse_decimal(raw_cost, field_name="openrouter_usage_cost")
        except FinancialGuardBlockedError:
            return None, "inconclusive_invalid_openrouter_cost"

        prompt_details = usage.get("prompt_tokens_details") or {}
        comp_details = usage.get("completion_tokens_details") or {}
        cached_tokens = prompt_details.get("cached_tokens", 0) if isinstance(prompt_details, dict) else 0
        reasoning_tokens = comp_details.get("reasoning_tokens", 0) if isinstance(comp_details, dict) else 0
        if type(cached_tokens) is not int or cached_tokens < 0 or type(reasoning_tokens) is not int or reasoning_tokens < 0:
            return None, "inconclusive_invalid_usage_details"

        uncached_prompt = max(0, prompt_tokens - cached_tokens)
        token_cost = (
            (Decimal(uncached_prompt) * op_pricing.input_usd_per_1m) / MILLION
            + (Decimal(cached_tokens) * op_pricing.cached_input_usd_per_1m) / MILLION
            + (Decimal(completion_tokens) * op_pricing.output_usd_per_1m) / MILLION
            + (Decimal(reasoning_tokens) * op_pricing.reasoning_usd_per_1m) / MILLION
            + op_pricing.addon_max_usd * Decimal(item_count)
        )
        return max(reported_cost, token_cost), None

    if op_pricing.provider == "google":
        usage = payload.get("usageMetadata")
        if not isinstance(usage, dict):
            return None, "inconclusive_missing_gemini_usage"
        prompt_tokens = usage.get("promptTokenCount")
        if type(prompt_tokens) is not int or prompt_tokens < 0:
            return None, "inconclusive_invalid_gemini_prompt_tokens"
        candidates_tokens = usage.get("candidatesTokenCount", 0)
        thoughts_tokens = usage.get("thoughtsTokenCount", 0)
        cached_tokens = usage.get("cachedContentTokenCount", 0)
        for val in (candidates_tokens, thoughts_tokens, cached_tokens):
            if type(val) is not int or val < 0:
                return None, "inconclusive_invalid_gemini_token_counts"
        uncached_prompt = max(0, prompt_tokens - cached_tokens)
        token_cost = (
            (Decimal(uncached_prompt) * op_pricing.input_usd_per_1m) / MILLION
            + (Decimal(cached_tokens) * op_pricing.cached_input_usd_per_1m) / MILLION
            + (Decimal(candidates_tokens) * op_pricing.output_usd_per_1m) / MILLION
            + (Decimal(thoughts_tokens) * op_pricing.reasoning_usd_per_1m) / MILLION
            + op_pricing.addon_max_usd * Decimal(item_count)
        )
        return token_cost, None

    return None, "inconclusive_unknown_provider"


class GuardSession:
    """Sessão ativa de guarda financeira com ledger durável e exclusividade entre processos."""

    def __init__(
        self,
        *,
        authorization_id: str,
        history_root: Path,
        output_dir: Path,
        budget_cap_usd: Decimal,
        pricing_table: PricingTable,
        run_limits: RunLimits,
        deadline_seconds: float,
        reconcile_only: bool = False,
        forbid_prior_runs: bool = False,
        run_id: str | None = None,
    ) -> None:
        self.authorization_id = authorization_id
        self.history_root = Path(history_root)
        self.output_dir = Path(output_dir)
        self.budget_cap_usd = budget_cap_usd
        self.pricing_table = pricing_table
        self.run_limits = run_limits
        self.reconcile_only = reconcile_only
        self.forbid_prior_runs = forbid_prior_runs
        self.run_id = run_id or f"t053-{uuid4().hex[:12]}"
        self._deadline_monotonic = time.monotonic() + min(
            float(deadline_seconds), float(run_limits.total_deadline_seconds)
        )

        self._lock_fd: int | None = None
        self._mem_lock = threading.Lock()
        self._blocked_reason: str | None = None
        self._calls_by_op: dict[str, int] = {}
        self._admitted_reserved: dict[str, Decimal] = {}
        self._settled_actual: dict[str, Decimal] = {}

        self._actual_usd = Decimal("0")
        self._retained_usd = Decimal("0")
        self._charged_usd = Decimal("0")
        self._ledger_stream: Any = None
        self.ledger_path: Path = self.history_root / f"run-{self.run_id}" / "ledger.jsonl"
        self.has_prior_runs: bool = False

        self._orig_sync_send: Any = None
        self._orig_async_send: Any = None
        self._orig_socket_connect: Any = None
        self._orig_socket_connect_ex: Any = None
        self._orig_socket_getaddrinfo: Any = None
        self._orig_socket_create_connection: Any = None
        self._orig_urlopen: Any = None
        self._orig_http_connect: Any = None
        self._orig_https_connect: Any = None
        self._saved_env: dict[str, str | None] = {}
        self._installed = False

    def summary(self) -> dict[str, Any]:
        with self._mem_lock:
            return {
                "authorization_id": self.authorization_id,
                "run_id": self.run_id,
                "budget_cap_usd": _fmt_decimal(self.budget_cap_usd),
                "actual_usd": _fmt_decimal(self._actual_usd),
                "retained_usd": _fmt_decimal(self._retained_usd),
                "charged_usd": _fmt_decimal(self._charged_usd),
                "unit": "USD",
                "blocked_reason": self._blocked_reason,
                "calls_by_operation": dict(self._calls_by_op),
            }

    def _trip_locked(self, reason_code: str) -> None:
        if self._blocked_reason is None:
            self._blocked_reason = reason_code

    def _append_ledger_locked(self, event: dict[str, Any]) -> None:
        if self._ledger_stream is None:
            raise FinancialGuardBlockedError("ledger_not_open")
        line = json.dumps(event, sort_keys=True, ensure_ascii=False) + "\n"
        try:
            self._ledger_stream.write(line)
            self._ledger_stream.flush()
            os.fsync(self._ledger_stream.fileno())
        except OSError as exc:
            self._trip_locked("durable_persistence_failed")
            raise FinancialGuardBlockedError("durable_persistence_failed") from exc

    def _acquire_lock(self) -> None:
        self.history_root.mkdir(parents=True, exist_ok=True)
        lock_path = self.history_root / ".t048.lock"
        fd = os.open(str(lock_path), os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(fd)
            raise FinancialGuardBlockedError("history_lock_contended") from exc
        except OSError as exc:
            os.close(fd)
            raise FinancialGuardBlockedError("history_lock_error") from exc
        self._lock_fd = fd

    def _release_lock(self) -> None:
        if self._lock_fd is not None:
            try:
                fcntl.flock(self._lock_fd, fcntl.LOCK_UN)
            finally:
                os.close(self._lock_fd)
                self._lock_fd = None

    def _check_real_network_with_fixture(self, underlying_send: Any) -> None:
        if self.pricing_table.fixture_only or self.run_limits.fixture_only:
            mod = getattr(underlying_send, "__module__", "")
            if mod.startswith("httpx"):
                self._trip_locked("fixture_table_cannot_access_real_network")
                raise FinancialGuardBlockedError("fixture_table_cannot_access_real_network")

    def _admit_request(
        self, request: httpx.Request, underlying_send: Any
    ) -> tuple[str, OperationPricing, Decimal, int]:
        with self._mem_lock:
            if self.reconcile_only:
                self._trip_locked("send_forbidden_in_reconcile_only")
                raise FinancialGuardBlockedError("send_forbidden_in_reconcile_only")
            if self._blocked_reason is not None:
                raise FinancialGuardBlockedError(self._blocked_reason)
            if time.monotonic() >= self._deadline_monotonic:
                self._trip_locked("deadline_exceeded")
                raise FinancialGuardBlockedError("deadline_exceeded")

            self._check_real_network_with_fixture(underlying_send)

            try:
                op_pricing, item_count, payload_max_out = _classify_external_request(
                    request, self.pricing_table
                )
            except FinancialGuardBlockedError as exc:
                self._trip_locked(exc.reason_code)
                raise

            op_name = op_pricing.operation
            current_op_calls = self._calls_by_op.get(op_name, 0)
            op_limit = self.run_limits.max_calls_by_operation.get(op_name, 0)
            if current_op_calls + 1 > op_limit:
                self._trip_locked(f"operation_call_limit_exceeded_{op_name}")
                raise FinancialGuardBlockedError(f"operation_call_limit_exceeded_{op_name}")

            try:
                reserved_usd = _compute_worst_case_cost_usd(
                    op_pricing,
                    item_count=item_count,
                    payload_max_output_tokens=payload_max_out,
                )
            except FinancialGuardBlockedError as exc:
                self._trip_locked(exc.reason_code)
                raise

            if self._charged_usd + reserved_usd > self.budget_cap_usd:
                self._trip_locked("budget_cap_exceeded")
                raise FinancialGuardBlockedError("budget_cap_exceeded")

            call_id = f"call-{uuid4().hex}"
            new_charged = self._charged_usd + reserved_usd
            new_retained = self._retained_usd + reserved_usd
            event = {
                "event": "admitted",
                "authorization_id": self.authorization_id,
                "call_id": call_id,
                "operation": op_name,
                "provider": op_pricing.provider,
                "reserved_usd": str(reserved_usd),
                "unit": "USD",
                "cumulative_charged_usd": str(new_charged),
                "cumulative_actual_usd": str(self._actual_usd),
                "cumulative_retained_usd": str(new_retained),
                "utc": _utc_now_iso(),
            }
            self._append_ledger_locked(event)

            self._charged_usd = new_charged
            self._retained_usd = new_retained
            self._admitted_reserved[call_id] = reserved_usd
            self._calls_by_op[op_name] = current_op_calls + 1
            return call_id, op_pricing, reserved_usd, item_count

    def _finalize_response(
        self,
        *,
        call_id: str,
        op_pricing: OperationPricing,
        reserved_usd: Decimal,
        item_count: int,
        response: httpx.Response,
    ) -> None:
        actual_usd, uncertainty_reason = _verify_and_compute_actual_cost_usd(
            op_pricing, response, item_count=item_count
        )
        with self._mem_lock:
            if uncertainty_reason is not None or actual_usd is None:
                reason = uncertainty_reason or "inconclusive_response"
                self._trip_locked(reason)
                raise FinancialGuardBlockedError(reason)

            if actual_usd > reserved_usd:
                extra = actual_usd - reserved_usd
                self._charged_usd += extra
                discrepancy_event = {
                    "event": "discrepancy",
                    "authorization_id": self.authorization_id,
                    "call_id": call_id,
                    "operation": op_pricing.operation,
                    "provider": op_pricing.provider,
                    "reserved_usd": str(reserved_usd),
                    "actual_usd": str(actual_usd),
                    "unit": "USD",
                    "reason_code": "actual_cost_exceeds_reservation",
                    "pricing_hypothesis_invalidated": True,
                    "cumulative_charged_usd": str(self._charged_usd),
                    "utc": _utc_now_iso(),
                }
                self._append_ledger_locked(discrepancy_event)
                self._trip_locked("actual_cost_exceeds_reservation")
                raise FinancialGuardBlockedError("actual_cost_exceeds_reservation")

            released_usd = reserved_usd - actual_usd
            new_charged = self._charged_usd - released_usd
            new_actual = self._actual_usd + actual_usd
            new_retained = self._retained_usd - reserved_usd
            settled_event = {
                "event": "settled",
                "authorization_id": self.authorization_id,
                "call_id": call_id,
                "operation": op_pricing.operation,
                "provider": op_pricing.provider,
                "actual_usd": str(actual_usd),
                "released_usd": str(released_usd),
                "unit": "USD",
                "cumulative_charged_usd": str(new_charged),
                "cumulative_actual_usd": str(new_actual),
                "cumulative_retained_usd": str(new_retained),
                "utc": _utc_now_iso(),
            }
            self._append_ledger_locked(settled_event)
            self._charged_usd = new_charged
            self._actual_usd = new_actual
            self._retained_usd = new_retained
            self._settled_actual[call_id] = actual_usd

    def _on_transport_exception(self, op_pricing: OperationPricing, exc: BaseException) -> None:
        with self._mem_lock:
            if isinstance(exc, (httpx.TimeoutException, TimeoutError)):
                self._trip_locked("provider_timeout")
            elif isinstance(exc, BaseException) and not isinstance(exc, Exception):
                self._trip_locked("async_cancelled")
            else:
                self._trip_locked("provider_transport_error")

    def _install_guards(self) -> None:
        for key in _PROXY_ENV_KEYS:
            self._saved_env[key] = os.environ.get(key)
            os.environ.pop(key, None)
        self._saved_env["LITELLM_LOCAL_MODEL_COST_MAP"] = os.environ.get("LITELLM_LOCAL_MODEL_COST_MAP")
        os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"

        self._orig_sync_send = httpx.Client.send
        self._orig_async_send = httpx.AsyncClient.send
        self._orig_socket_connect = socket.socket.connect
        self._orig_socket_connect_ex = socket.socket.connect_ex
        self._orig_socket_getaddrinfo = socket.getaddrinfo
        self._orig_socket_create_connection = socket.create_connection
        self._orig_urlopen = urllib.request.urlopen
        self._orig_http_connect = http.client.HTTPConnection.connect
        self._orig_https_connect = http.client.HTTPSConnection.connect

        session = self

        def _guarded_sync_send(
            client: httpx.Client, request: httpx.Request, *args: Any, **kwargs: Any
        ) -> httpx.Response:
            if _is_loopback_host(request.url.host):
                return session._orig_sync_send(client, request, *args, **kwargs)
            call_id, op_pricing, reserved_usd, item_count = session._admit_request(
                request, session._orig_sync_send
            )
            send_kwargs = dict(kwargs)
            send_kwargs["follow_redirects"] = False
            token = _ACTIVE_ADMITTED_HOST.set((request.url.host or "").lower())
            try:
                response = session._orig_sync_send(client, request, *args, **send_kwargs)
            except BaseException as exc:
                session._on_transport_exception(op_pricing, exc)
                raise
            finally:
                _ACTIVE_ADMITTED_HOST.reset(token)
            session._finalize_response(
                call_id=call_id,
                op_pricing=op_pricing,
                reserved_usd=reserved_usd,
                item_count=item_count,
                response=response,
            )
            return response

        async def _guarded_async_send(
            client: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
        ) -> httpx.Response:
            if _is_loopback_host(request.url.host):
                return await session._orig_async_send(client, request, *args, **kwargs)
            call_id, op_pricing, reserved_usd, item_count = session._admit_request(
                request, session._orig_async_send
            )
            send_kwargs = dict(kwargs)
            send_kwargs["follow_redirects"] = False
            token = _ACTIVE_ADMITTED_HOST.set((request.url.host or "").lower())
            try:
                response = await session._orig_async_send(client, request, *args, **send_kwargs)
            except BaseException as exc:
                session._on_transport_exception(op_pricing, exc)
                raise
            finally:
                _ACTIVE_ADMITTED_HOST.reset(token)
            session._finalize_response(
                call_id=call_id,
                op_pricing=op_pricing,
                reserved_usd=reserved_usd,
                item_count=item_count,
                response=response,
            )
            return response

        def _check_socket_host(host: Any) -> None:
            if isinstance(host, (bytes, bytearray)):
                return
            if _is_loopback_host(host):
                return
            admitted_host = _ACTIVE_ADMITTED_HOST.get()
            if admitted_host and isinstance(host, str) and host.lower() == admitted_host:
                return
            raise FinancialGuardBlockedError("unauthorized_external_socket_or_dns")

        def _guarded_connect(sock: socket.socket, address: Any) -> Any:
            if isinstance(address, (str, bytes, bytearray)):
                return session._orig_socket_connect(sock, address)
            if isinstance(address, tuple) and address:
                _check_socket_host(address[0])
            else:
                raise FinancialGuardBlockedError("unauthorized_external_socket_or_dns")
            return session._orig_socket_connect(sock, address)

        def _guarded_connect_ex(sock: socket.socket, address: Any) -> Any:
            if isinstance(address, (str, bytes, bytearray)):
                return session._orig_socket_connect_ex(sock, address)
            if isinstance(address, tuple) and address:
                _check_socket_host(address[0])
            else:
                raise FinancialGuardBlockedError("unauthorized_external_socket_or_dns")
            return session._orig_socket_connect_ex(sock, address)

        def _guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
            _check_socket_host(host)
            return session._orig_socket_getaddrinfo(host, *args, **kwargs)

        def _guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
            if isinstance(address, tuple) and address:
                _check_socket_host(address[0])
            else:
                raise FinancialGuardBlockedError("unauthorized_external_socket_or_dns")
            return session._orig_socket_create_connection(address, *args, **kwargs)

        def _guarded_urlopen(url: Any, *args: Any, **kwargs: Any) -> Any:
            raw_url = url.full_url if hasattr(url, "full_url") else str(url)
            parsed = urlparse(raw_url)
            if not _is_loopback_host(parsed.hostname):
                raise FinancialGuardBlockedError("unauthorized_urllib_transport")
            return session._orig_urlopen(url, *args, **kwargs)

        def _guarded_http_connect(conn: http.client.HTTPConnection) -> Any:
            if not _is_loopback_host(conn.host):
                raise FinancialGuardBlockedError("unauthorized_http_client_transport")
            return session._orig_http_connect(conn)

        def _guarded_https_connect(conn: http.client.HTTPSConnection) -> Any:
            if not _is_loopback_host(conn.host):
                raise FinancialGuardBlockedError("unauthorized_https_client_transport")
            return session._orig_https_connect(conn)

        httpx.Client.send = _guarded_sync_send  # type: ignore[method-assign]
        httpx.AsyncClient.send = _guarded_async_send  # type: ignore[method-assign]
        socket.socket.connect = _guarded_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = _guarded_connect_ex  # type: ignore[method-assign]
        socket.getaddrinfo = _guarded_getaddrinfo  # type: ignore[assignment]
        socket.create_connection = _guarded_create_connection  # type: ignore[assignment]
        urllib.request.urlopen = _guarded_urlopen  # type: ignore[assignment]
        http.client.HTTPConnection.connect = _guarded_http_connect  # type: ignore[method-assign]
        http.client.HTTPSConnection.connect = _guarded_https_connect  # type: ignore[method-assign]
        self._installed = True

    def _uninstall_guards(self) -> None:
        if not self._installed:
            return
        httpx.Client.send = self._orig_sync_send  # type: ignore[method-assign]
        httpx.AsyncClient.send = self._orig_async_send  # type: ignore[method-assign]
        socket.socket.connect = self._orig_socket_connect  # type: ignore[method-assign]
        socket.socket.connect_ex = self._orig_socket_connect_ex  # type: ignore[method-assign]
        socket.getaddrinfo = self._orig_socket_getaddrinfo  # type: ignore[assignment]
        socket.create_connection = self._orig_socket_create_connection  # type: ignore[assignment]
        urllib.request.urlopen = self._orig_urlopen  # type: ignore[assignment]
        http.client.HTTPConnection.connect = self._orig_http_connect  # type: ignore[method-assign]
        http.client.HTTPSConnection.connect = self._orig_https_connect  # type: ignore[method-assign]
        for key, prev in self._saved_env.items():
            if prev is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = prev
        self._installed = False

    def __enter__(self) -> GuardSession:
        self._acquire_lock()
        try:
            history = _scan_and_validate_history(
                self.history_root,
                authorization_id=self.authorization_id,
                budget_cap_usd=self.budget_cap_usd,
            )
            self._actual_usd = history.actual_usd
            self._retained_usd = history.retained_usd
            self._charged_usd = history.charged_usd
            self.has_prior_runs = history.has_prior_runs
            if self.forbid_prior_runs and history.has_prior_runs:
                raise FinancialGuardBlockedError("second_run_forbidden_for_authorization")
            if history.has_discrepancy and not self.reconcile_only:
                raise FinancialGuardBlockedError("prior_pricing_discrepancy")

            if not self.reconcile_only:
                run_dir = self.history_root / f"run-{self.run_id}"
                run_dir.mkdir(parents=True, exist_ok=False)
                self.ledger_path = run_dir / "ledger.jsonl"
                self._ledger_stream = self.ledger_path.open("a", encoding="utf-8")
                opening_event = {
                    "event": "opening",
                    "authorization_id": self.authorization_id,
                    "prior_charged_usd": str(self._charged_usd),
                    "cumulative_charged_usd": str(self._charged_usd),
                    "cumulative_actual_usd": str(self._actual_usd),
                    "cumulative_retained_usd": str(self._retained_usd),
                    "utc": _utc_now_iso(),
                }
                self._append_ledger_locked(opening_event)
                run_manifest = {
                    "authorization_id": self.authorization_id,
                    "run_id": self.run_id,
                    "ledger_file": "ledger.jsonl",
                    "status": "EmAndamento",
                }
                (run_dir / "manifest.json").write_text(
                    json.dumps(run_manifest, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8",
                )
            elif history.ledger_files:
                self.ledger_path = history.ledger_files[-1]

            self._install_guards()
            return self
        except BaseException:
            self._uninstall_guards()
            if self._ledger_stream is not None:
                try:
                    self._ledger_stream.close()
                finally:
                    self._ledger_stream = None
            self._release_lock()
            raise

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        try:
            self._uninstall_guards()
        finally:
            if self._ledger_stream is not None:
                try:
                    self._ledger_stream.close()
                finally:
                    self._ledger_stream = None
            self._release_lock()


@contextmanager
def open_guard_session(
    *,
    authorization_id: str,
    history_root: str | Path,
    output_dir: str | Path,
    budget_cap_usd: Decimal | str,
    pricing_table_path: str | Path,
    run_limits_path: str | Path,
    deadline_seconds: float,
    env_file: str | Path,
    reconcile_only: bool = False,
) -> Iterator[GuardSession]:
    """Abre sessão de guarda financeira exclusiva e durável para a autorização T-048."""
    if authorization_id != AUTHORIZATION_ID:
        raise FinancialGuardBlockedError("unauthorized_authorization_id")
    cap = _parse_decimal(budget_cap_usd, field_name="budget_cap_usd", allow_zero=False)
    if cap > CAP_USD:
        raise FinancialGuardBlockedError("budget_cap_exceeds_5_usd")
    if isinstance(deadline_seconds, bool) or not isinstance(deadline_seconds, (int, float)) or not math.isfinite(deadline_seconds) or deadline_seconds <= 0:
        raise FinancialGuardBlockedError("deadline_exceeded")

    env_values = _parse_env_file(Path(env_file))
    _validate_local_sandbox_env(env_values)

    pricing_table = _load_and_validate_pricing_table(Path(pricing_table_path))
    run_limits = _load_and_validate_run_limits(Path(run_limits_path))
    effective_cap = min(cap, run_limits.budget_cap_usd, CAP_USD)

    session = GuardSession(
        authorization_id=authorization_id,
        history_root=Path(history_root),
        output_dir=Path(output_dir),
        budget_cap_usd=effective_cap,
        pricing_table=pricing_table,
        run_limits=run_limits,
        deadline_seconds=float(deadline_seconds),
        reconcile_only=reconcile_only,
    )
    with session as active:
        yield active


def _write_sanitized_manifest(
    output_dir: Path,
    *,
    status: str,
    reason_code: str,
    budget_cap_usd: Decimal,
    charged_usd: Decimal,
    actual_usd: Decimal,
    retained_usd: Decimal,
    pricing_table: PricingTable | None,
    mode: str,
    run_id: str,
    calls_by_operation: dict[str, int] | None = None,
) -> Path:
    output_dir.mkdir(parents=True, exist_ok=True)
    pricing_meta: dict[str, Any]
    if pricing_table is not None:
        pricing_meta = {
            "source": pricing_table.source,
            "captured_at_utc": pricing_table.captured_at_utc,
            "valid_until_utc": pricing_table.valid_until_utc,
            "sha256": pricing_table.sha256_hex,
            "currency": pricing_table.currency,
        }
    else:
        pricing_meta = {
            "source": None,
            "captured_at_utc": None,
            "valid_until_utc": None,
            "sha256": None,
            "currency": "USD",
        }

    manifest = {
        "schema": "t053-sanitized-manifest-v1",
        "authorization_id": AUTHORIZATION_ID,
        "run_id": run_id,
        "mode": mode,
        "status": status,
        "reason_code": reason_code,
        "budget_cap_usd": str(budget_cap_usd),
        "charged_usd": str(charged_usd),
        "actual_usd": str(actual_usd),
        "retained_usd": str(retained_usd),
        "unit": "USD",
        "pricing_table": pricing_meta,
        "calls_by_operation": dict(calls_by_operation or {}),
        "timestamp_utc": _utc_now_iso(),
    }
    manifest_path = output_dir / "t053-manifest.json"
    with manifest_path.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=False) + "\n")
    return manifest_path


def _blocked_result(
    *,
    output_dir: Path,
    reason_code: str,
    budget_cap_usd: Decimal,
    charged_usd: Decimal,
    actual_usd: Decimal,
    retained_usd: Decimal,
    pricing_table: PricingTable | None,
    mode: str,
    run_id: str,
    calls_by_operation: dict[str, int] | None = None,
) -> dict[str, Any]:
    manifest_path = _write_sanitized_manifest(
        output_dir,
        status="Bloqueado",
        reason_code=reason_code,
        budget_cap_usd=budget_cap_usd,
        charged_usd=charged_usd,
        actual_usd=actual_usd,
        retained_usd=retained_usd,
        pricing_table=pricing_table,
        mode=mode,
        run_id=run_id,
        calls_by_operation=calls_by_operation,
    )
    return {
        "authorization_id": AUTHORIZATION_ID,
        "run_id": run_id,
        "status": "Bloqueado",
        "reason_code": reason_code,
        "budget_cap_usd": str(budget_cap_usd),
        "charged_usd": str(charged_usd),
        "actual_usd": str(actual_usd),
        "retained_usd": str(retained_usd),
        "unit": "USD",
        "manifest_path": str(manifest_path),
    }


def run_guarded_calibration(
    *,
    env_file: str | Path,
    dataset_path: str | Path,
    output_dir: str | Path,
    history_root: str | Path,
    approval_ref: str,
    pricing_table_path: str | Path | None,
    run_limits_path: str | Path | None,
    deadline_seconds: float,
    mode: str = "calibrate",
    reconcile_only: bool = False,
) -> dict[str, Any]:
    """Orquestra a única calibração isolada `executar-avaliacao-ressalvas --calibrate` da T-048
    (ou reconciliação idempotente quando `reconcile_only=True`).
    """
    if mode != "calibrate":
        raise FinancialGuardBlockedError("unsupported_mode_only_calibrate_allowed")

    out_path = Path(output_dir)
    if out_path.exists():
        raise FinancialGuardBlockedError("output_dir_already_exists")

    hist_path = Path(history_root)
    run_id = f"t053-{uuid4().hex[:12]}"
    pricing_table: PricingTable | None = None
    run_limits: RunLimits | None = None

    # Carrega tabela tarifária (se válida) para constar no manifesto sanitizado mesmo em bloqueio.
    try:
        pricing_table = _load_and_validate_pricing_table(
            Path(pricing_table_path) if pricing_table_path is not None else None
        )
    except FinancialGuardBlockedError as exc:
        return _blocked_result(
            output_dir=out_path,
            reason_code=exc.reason_code,
            budget_cap_usd=CAP_USD,
            charged_usd=Decimal("0"),
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            pricing_table=None,
            mode="reconcile" if reconcile_only else "calibrate",
            run_id=run_id,
        )

    # Verifica prazo antes de qualquer preparo.
    if (
        isinstance(deadline_seconds, bool)
        or not isinstance(deadline_seconds, (int, float))
        or not math.isfinite(deadline_seconds)
        or deadline_seconds <= 0
    ):
        return _blocked_result(
            output_dir=out_path,
            reason_code="deadline_exceeded",
            budget_cap_usd=CAP_USD,
            charged_usd=Decimal("0"),
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            pricing_table=pricing_table,
            mode="reconcile" if reconcile_only else "calibrate",
            run_id=run_id,
        )

    # Verifica limites numéricos da corrida registrados.
    try:
        run_limits = _load_and_validate_run_limits(
            Path(run_limits_path) if run_limits_path is not None else None
        )
    except FinancialGuardBlockedError as exc:
        return _blocked_result(
            output_dir=out_path,
            reason_code=exc.reason_code,
            budget_cap_usd=CAP_USD,
            charged_usd=Decimal("0"),
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            pricing_table=pricing_table,
            mode="reconcile" if reconcile_only else "calibrate",
            run_id=run_id,
        )

    # Verifica env_file e isolamento do backend local.
    try:
        env_values = _parse_env_file(Path(env_file))
        _validate_local_sandbox_env(env_values)
    except FinancialGuardBlockedError as exc:
        return _blocked_result(
            output_dir=out_path,
            reason_code=exc.reason_code,
            budget_cap_usd=min(CAP_USD, run_limits.budget_cap_usd),
            charged_usd=Decimal("0"),
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            pricing_table=pricing_table,
            mode="reconcile" if reconcile_only else "calibrate",
            run_id=run_id,
        )

    if not reconcile_only and _detect_foreign_calibration_process():
        return _blocked_result(
            output_dir=out_path,
            reason_code="foreign_calibration_process_detected",
            budget_cap_usd=min(CAP_USD, run_limits.budget_cap_usd),
            charged_usd=Decimal("0"),
            actual_usd=Decimal("0"),
            retained_usd=Decimal("0"),
            pricing_table=pricing_table,
            mode="calibrate",
            run_id=run_id,
        )

    effective_cap = min(CAP_USD, run_limits.budget_cap_usd)

    if reconcile_only:
        session = GuardSession(
            authorization_id=AUTHORIZATION_ID,
            history_root=hist_path,
            output_dir=out_path,
            budget_cap_usd=effective_cap,
            pricing_table=pricing_table,
            run_limits=run_limits,
            deadline_seconds=float(deadline_seconds),
            reconcile_only=True,
            run_id=run_id,
        )
        with session as active:
            summary = active.summary()
            manifest_path = _write_sanitized_manifest(
                out_path,
                status="Passou",
                reason_code="reconciled",
                budget_cap_usd=effective_cap,
                charged_usd=Decimal(summary["charged_usd"]),
                actual_usd=Decimal(summary["actual_usd"]),
                retained_usd=Decimal(summary["retained_usd"]),
                pricing_table=pricing_table,
                mode="reconcile",
                run_id=run_id,
                calls_by_operation=summary["calls_by_operation"],
            )
            return {
                "authorization_id": AUTHORIZATION_ID,
                "run_id": run_id,
                "status": "Passou",
                "reason_code": "reconciled",
                "budget_cap_usd": str(effective_cap),
                "charged_usd": summary["charged_usd"],
                "actual_usd": summary["actual_usd"],
                "retained_usd": summary["retained_usd"],
                "unit": "USD",
                "manifest_path": str(manifest_path),
            }

    # Corrida única: se já existe histórico sob history_root, reabrir não autoriza segunda corrida
    # (verificado atomicamente sob o lock exclusivo em GuardSession.__enter__).
    session = GuardSession(
        authorization_id=AUTHORIZATION_ID,
        history_root=hist_path,
        output_dir=out_path,
        budget_cap_usd=effective_cap,
        pricing_table=pricing_table,
        run_limits=run_limits,
        deadline_seconds=float(deadline_seconds),
        reconcile_only=False,
        forbid_prior_runs=True,
        run_id=run_id,
    )

    # Ativa guarda ANTES de importar/inicializar os SDKs e o runner real.
    os.environ["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    with session as active:
        try:
            from evals.judge_transport import redacted_sdk_logging
            from evals import runner_ressalvas as res

            with redacted_sdk_logging():
                spec, dataset_sha = res.load_dataset_spec(Path(dataset_path))
                judge_config = res.EvalJudgeConfig.from_env(Path(env_file))
                if not judge_config.is_candidate:
                    raise FinancialGuardBlockedError("non_candidate_judge_forbidden")
                thresholds = res.EvalThresholds(
                    approved_by_human=bool(approval_ref and approval_ref.strip()),
                    approval_ref=approval_ref,
                )
                thresholds.validate_ready()
                judge_config.require_api_key()

                report = res.execute_isolated_evaluation_or_calibration(
                    mode="calibrate",
                    dataset_spec=spec,
                    dataset_sha256=dataset_sha,
                    dataset_dir=Path(dataset_path).resolve().parent,
                    env_file=Path(env_file),
                    judge_config=judge_config,
                    thresholds=thresholds,
                    retrieval_backend="safe_retriever",
                )
        except FinancialGuardBlockedError as exc:
            summary = active.summary()
            return _blocked_result(
                output_dir=out_path,
                reason_code=exc.reason_code,
                budget_cap_usd=effective_cap,
                charged_usd=Decimal(summary["charged_usd"]),
                actual_usd=Decimal(summary["actual_usd"]),
                retained_usd=Decimal(summary["retained_usd"]),
                pricing_table=pricing_table,
                mode="calibrate",
                run_id=run_id,
                calls_by_operation=summary["calls_by_operation"],
            )
        except Exception:
            summary = active.summary()
            reason = summary.get("blocked_reason") or "calibration_execution_blocked"
            return _blocked_result(
                output_dir=out_path,
                reason_code=reason,
                budget_cap_usd=effective_cap,
                charged_usd=Decimal(summary["charged_usd"]),
                actual_usd=Decimal(summary["actual_usd"]),
                retained_usd=Decimal(summary["retained_usd"]),
                pricing_table=pricing_table,
                mode="calibrate",
                run_id=run_id,
                calls_by_operation=summary["calls_by_operation"],
            )

        summary = active.summary()
        report_status = report.get("status", "Bloqueado")
        if report_status != "Passou":
            reason = summary.get("blocked_reason") or "calibration_controls_not_passed"
            return _blocked_result(
                output_dir=out_path,
                reason_code=reason,
                budget_cap_usd=effective_cap,
                charged_usd=Decimal(summary["charged_usd"]),
                actual_usd=Decimal(summary["actual_usd"]),
                retained_usd=Decimal(summary["retained_usd"]),
                pricing_table=pricing_table,
                mode="calibrate",
                run_id=run_id,
                calls_by_operation=summary["calls_by_operation"],
            )

        manifest_path = _write_sanitized_manifest(
            out_path,
            status="Passou",
            reason_code="ok",
            budget_cap_usd=effective_cap,
            charged_usd=Decimal(summary["charged_usd"]),
            actual_usd=Decimal(summary["actual_usd"]),
            retained_usd=Decimal(summary["retained_usd"]),
            pricing_table=pricing_table,
            mode="calibrate",
            run_id=run_id,
            calls_by_operation=summary["calls_by_operation"],
        )
        calibration_report_path = out_path / "calibration-report.json"
        with calibration_report_path.open("x", encoding="utf-8") as stream:
            stream.write(json.dumps(report, indent=2, sort_keys=True, ensure_ascii=False) + "\n")

        return {
            "authorization_id": AUTHORIZATION_ID,
            "run_id": run_id,
            "status": "Passou",
            "reason_code": "ok",
            "budget_cap_usd": str(effective_cap),
            "charged_usd": summary["charged_usd"],
            "actual_usd": summary["actual_usd"],
            "retained_usd": summary["retained_usd"],
            "unit": "USD",
            "manifest_path": str(manifest_path),
            "calibration_report_path": str(calibration_report_path),
        }


def _clean_operational_env() -> dict[str, str]:
    env = dict(os.environ)
    for key in _SENSITIVE_ENV_KEYS:
        env.pop(key, None)
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Lançador financeiro isolado da calibração DeepSeek (T-053 / T-048)."
    )
    parser.add_argument("--env-file", required=True, type=Path)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--history-root", required=True, type=Path)
    parser.add_argument("--approval-ref", required=True, type=str)
    parser.add_argument("--pricing-table", required=True, type=Path)
    parser.add_argument("--run-limits", required=True, type=Path)
    parser.add_argument("--deadline-seconds", required=True, type=float)
    parser.add_argument("--mode", default="calibrate", type=str)
    parser.add_argument("--reconcile-only", action="store_true")
    parser.add_argument("--_in-isolated-child", action="store_true", help=argparse.SUPPRESS)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_arg_parser().parse_args(argv)
    if args.mode != "calibrate":
        print(json.dumps({"status": "Bloqueado", "reason_code": "unsupported_mode_only_calibrate_allowed"}))
        return 2

    if not args._in_isolated_child:
        cmd = [
            sys.executable,
            "-m",
            "evals.lancador_teto_calibracao_deepseek",
            "--env-file",
            str(args.env_file),
            "--dataset",
            str(args.dataset),
            "--output-dir",
            str(args.output_dir),
            "--history-root",
            str(args.history_root),
            "--approval-ref",
            args.approval_ref,
            "--pricing-table",
            str(args.pricing_table),
            "--run-limits",
            str(args.run_limits),
            "--deadline-seconds",
            str(args.deadline_seconds),
            "--mode",
            args.mode,
            "--_in-isolated-child",
        ]
        if args.reconcile_only:
            cmd.append("--reconcile-only")
        completed = subprocess.run(cmd, env=_clean_operational_env(), check=False)
        return completed.returncode

    result = run_guarded_calibration(
        env_file=args.env_file,
        dataset_path=args.dataset,
        output_dir=args.output_dir,
        history_root=args.history_root,
        approval_ref=args.approval_ref,
        pricing_table_path=args.pricing_table,
        run_limits_path=args.run_limits,
        deadline_seconds=args.deadline_seconds,
        mode=args.mode,
        reconcile_only=args.reconcile_only,
    )
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if result.get("status") == "Passou" else 1


if __name__ == "__main__":
    sys.exit(main())
