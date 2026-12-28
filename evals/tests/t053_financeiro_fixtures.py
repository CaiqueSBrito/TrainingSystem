"""Fixtures e fronteira HTTP sintética estritamente offline para T-053 (EVAL-FIN-001–009).

AVISO DE GOVERNANÇA:
- Valores numéricos em tabelas tarifárias, tetos de tokens e limites neste arquivo são
  FIXTURES FICTÍCIAS EXCLUSIVAS DE TESTE. Não constituem tarifas oficiais, cotas,
  limites aprovados nem defaults autorizados para a corrida paga da T-048.
- Dublês existem SOMENTE na fronteira externa (transporte HTTP `httpx.Client.send` /
  `httpx.AsyncClient.send` para hosts externos e fronteiras de infraestrutura descartável
  quando isolado).
- O lançador `evals.lancador_teto_calibracao_deepseek` NÃO é implementado nem simulado
  aqui: `load_launcher()` importa o módulo sob demanda dentro do teste para permitir
  coleta pytest limpa e falha vermelha real enquanto a implementação aguarda G3.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from hashlib import sha256
import importlib
import json
from pathlib import Path
import socket
from typing import Any, Callable

import httpx


REPO_ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
T048_FROZEN_DIR = (
    REPO_ROOT
    / "governanca/mudancas/2026-12-04-juiz-ragas-deepseek/evidencias/T-048/casos-propostos"
)
T015_HIST_DIR = (
    REPO_ROOT
    / "governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-015"
)
RESSALVAS_DATASET_PATH = REPO_ROOT / "evals/datasets/ressalvas/dataset.json"

LAUNCHER_MODULE = "evals.lancador_teto_calibracao_deepseek"
AUTHORIZATION_ID = "T-048"
CAP_USD = Decimal("5.00")

DEEPSEEK_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEEPSEEK_PROVIDER_MODEL = "deepseek/deepseek-v4.1-flash-1017"
DEEPSEEK_ENDPOINT = "sail-research/fp4/us"
DEEPSEEK_POLICY = {
    "only": [DEEPSEEK_ENDPOINT],
    "require_parameters": True,
    "allow_fallbacks": False,
    "zdr": True,
    "data_collection": "deny",
}
SOL_MODEL = "openrouter/openai/gpt-6.1-sol"
SOL_FINGERPRINT_SHA256 = "971ac792457900a8fbb8a8919004be7028e5600c53bf52bb88845194c282f099"
GEMINI_INGESTION_MODEL = "gemini/gemini-3.1-flash-lite"
GEMINI_EMBEDDING_MODEL = "gemini-embedding-2"
EMBEDDING_DIM = 3072

SECRET_SENTINEL_GEMINI = "T053-SENTINEL-GEMINI-KEY-NAO-PERSISTIR"
SECRET_SENTINEL_OPENROUTER = "T053-SENTINEL-OPENROUTER-KEY-NAO-PERSISTIR"
CONTENT_SENTINEL = "T053-SENTINEL-CONTEUDO-PRIVADO-NAO-PERSISTIR"
PROMPT_SENTINEL = "T053-SENTINEL-PROMPT-PRIVADO-NAO-PERSISTIR"
TRACEBACK_SENTINEL = "T053-SENTINEL-TRACEBACK-BRUTO-NAO-PERSISTIR"

_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
_ORIG_HTTPX_SYNC_SEND = httpx.Client.send
_ORIG_HTTPX_ASYNC_SEND = httpx.AsyncClient.send
_ORIG_SOCKET_CONNECT = socket.socket.connect
_ORIG_SOCKET_CONNECT_EX = socket.socket.connect_ex
_ORIG_SOCKET_GETADDRINFO = socket.getaddrinfo
_ORIG_SOCKET_CREATE_CONNECTION = socket.create_connection


def load_launcher() -> Any:
    """Importa o lançador real sob demanda (sem skip, xfail ou stub de brinquedo).

    Antes da aprovação G3 e da etapa 5, a importação falha explicitamente pelo
    comportamento ausente, preservando a coleta pytest limpa.
    """
    try:
        return importlib.import_module(LAUNCHER_MODULE)
    except ModuleNotFoundError as exc:
        if exc.name == LAUNCHER_MODULE or (exc.name and LAUNCHER_MODULE.startswith(exc.name + ".")):
            raise AssertionError(
                f"Comportamento ausente (pré-implementação G3): módulo {LAUNCHER_MODULE!r} "
                "ainda não implementado."
            ) from exc
        raise


def install_offline_network_guard(monkeypatch: Any, *, allow_loopback: bool = False) -> None:
    """Bloqueia saída de rede real no processo de teste e limpa credenciais reais."""
    real_connect = _ORIG_SOCKET_CONNECT
    real_connect_ex = _ORIG_SOCKET_CONNECT_EX
    real_getaddrinfo = _ORIG_SOCKET_GETADDRINFO
    real_create_connection = _ORIG_SOCKET_CREATE_CONNECTION

    def _is_loopback(host: Any) -> bool:
        return host in _LOOPBACK_HOSTS

    def _forbid(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("T-053 offline: tráfego de rede real proibido")

    def _guarded_connect(sock: socket.socket, address: Any) -> Any:
        if allow_loopback and isinstance(address, tuple) and address and _is_loopback(address[0]):
            return real_connect(sock, address)
        _forbid(address)

    def _guarded_connect_ex(sock: socket.socket, address: Any) -> Any:
        if allow_loopback and isinstance(address, tuple) and address and _is_loopback(address[0]):
            return real_connect_ex(sock, address)
        _forbid(address)

    def _guarded_getaddrinfo(host: Any, *args: Any, **kwargs: Any) -> Any:
        if allow_loopback and _is_loopback(host):
            return real_getaddrinfo(host, *args, **kwargs)
        _forbid(host)

    def _guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
        if allow_loopback and isinstance(address, tuple) and address and _is_loopback(address[0]):
            return real_create_connection(address, *args, **kwargs)
        _forbid(address)

    def _guarded_sync_send(client: httpx.Client, request: httpx.Request, *args: Any, **kwargs: Any) -> httpx.Response:
        if allow_loopback and request.url.host in _LOOPBACK_HOSTS:
            return _ORIG_HTTPX_SYNC_SEND(client, request, *args, **kwargs)
        _forbid(request.url)

    async def _guarded_async_send(
        client: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        if allow_loopback and request.url.host in _LOOPBACK_HOSTS:
            return await _ORIG_HTTPX_ASYNC_SEND(client, request, *args, **kwargs)
        _forbid(request.url)

    monkeypatch.setattr(socket.socket, "connect", _guarded_connect)
    monkeypatch.setattr(socket.socket, "connect_ex", _guarded_connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", _guarded_getaddrinfo)
    monkeypatch.setattr(socket, "create_connection", _guarded_create_connection)
    monkeypatch.setattr(httpx.Client, "send", _guarded_sync_send)
    monkeypatch.setattr(httpx.AsyncClient, "send", _guarded_async_send)

    for key in (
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
        "LITELLM_LOG",
        "OPENAI_LOG",
        "QDRANT_URL",
        "QDRANT_API_KEY",
    ):
        monkeypatch.delenv(key, raising=False)


def write_isolated_env_file(
    path: Path,
    *,
    gemini_key: str = SECRET_SENTINEL_GEMINI,
    openrouter_key: str = SECRET_SENTINEL_OPENROUTER,
    judge_model: str = DEEPSEEK_MODEL,
    endpoint_slug: str = DEEPSEEK_ENDPOINT,
    max_tokens: str = "2048",
    max_calls: str = "48",
    timeout_seconds: str = "60",
    ingestion_judge_model: str = GEMINI_INGESTION_MODEL,
    qdrant_url: str = "http://127.0.0.1:6333",
    extra: dict[str, str] | None = None,
) -> Path:
    """Cria um --env-file sintético isolado (0600) contendo apenas valores de teste."""
    values: dict[str, str] = {
        "GEMINI_API_KEY": gemini_key,
        "OPENROUTER_API_KEY": openrouter_key,
        "INGESTION_JUDGE_MODEL": ingestion_judge_model,
        "EMBEDDING_MODEL": GEMINI_EMBEDDING_MODEL,
        "EMBEDDING_DIM": str(EMBEDDING_DIM),
        "EMBEDDING_FORMAT_VERSION": "fmt-v1",
        "EVAL_JUDGE_MODEL": judge_model,
        "EVAL_JUDGE_ENDPOINT_SLUG": endpoint_slug,
        "EVAL_JUDGE_MAX_TOKENS": max_tokens,
        "EVAL_JUDGE_MAX_CALLS": max_calls,
        "EVAL_JUDGE_TIMEOUT_SECONDS": timeout_seconds,
        "QDRANT_URL": qdrant_url,
    }
    if extra:
        values.update(extra)
    lines = [f"{k}={v}" for k, v in values.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    path.chmod(0o600)
    return path


def write_fictional_pricing_table(
    path: Path,
    *,
    overrides: dict[str, Any] | None = None,
    captured_at_utc: str = "2026-12-11T12:00:00+00:00",
    valid_until_utc: str = "2026-12-31T23:59:59+00:00",
) -> tuple[Path, str]:
    """Grava tabela tarifária FICTÍCIA de teste e devolve (caminho, sha256).

    ATENÇÃO: valores estritamente fictícios para testes determinísticos de Decimal;
    NÃO são tarifas oficiais nem defaults autorizados.
    """
    payload: dict[str, Any] = {
        "schema": "t053-pricing-table-v1",
        "fixture_only": True,
        "not_authorized_tariff_or_default": True,
        "source": "fixture://t053-offline-synthetic-pricing",
        "captured_at_utc": captured_at_utc,
        "valid_until_utc": valid_until_utc,
        "currency": "USD",
        "operations": {
            "gemini_ingestion_judge": {
                "provider": "google",
                "host": "generativelanguage.googleapis.com",
                "model": "gemini-3.1-flash-lite",
                "allowed_paths": [
                    "/v1alpha/models/gemini-3.1-flash-lite:generateContent",
                    "/v1beta/models/gemini-3.1-flash-lite:generateContent",
                ],
                "unit": "tokens",
                "input_usd_per_1m_tokens": "0.25",
                "output_usd_per_1m_tokens": "1.50",
                "reasoning_usd_per_1m_tokens": "1.50",
                "cached_input_usd_per_1m_tokens": "0.025",
                "addon_max_usd_per_request": "0.00",
                "documented_provider_max_input_tokens": 32768,
                "documented_provider_max_output_tokens": 8192,
                "documented_provider_max_reasoning_tokens": 8192,
                "binding_ceiling": True,
            },
            "gemini_embedding_document": {
                "provider": "google",
                "host": "generativelanguage.googleapis.com",
                "model": "gemini-embedding-2",
                "allowed_paths": [
                    "/v1beta/models/gemini-embedding-2:batchEmbedContents",
                    "/v1beta/models/gemini-embedding-2:embedContent",
                ],
                "unit": "tokens",
                "input_usd_per_1m_tokens": "0.15",
                "output_usd_per_1m_tokens": "0.00",
                "reasoning_usd_per_1m_tokens": "0.00",
                "addon_max_usd_per_request": "0.00",
                "documented_provider_max_input_tokens": 8192,
                "documented_provider_max_output_tokens": 0,
                "documented_provider_max_reasoning_tokens": 0,
                "binding_ceiling": True,
            },
            "gemini_embedding_query": {
                "provider": "google",
                "host": "generativelanguage.googleapis.com",
                "model": "gemini-embedding-2",
                "allowed_paths": [
                    "/v1beta/models/gemini-embedding-2:batchEmbedContents",
                    "/v1beta/models/gemini-embedding-2:embedContent",
                ],
                "unit": "tokens",
                "input_usd_per_1m_tokens": "0.15",
                "output_usd_per_1m_tokens": "0.00",
                "reasoning_usd_per_1m_tokens": "0.00",
                "addon_max_usd_per_request": "0.00",
                "documented_provider_max_input_tokens": 8192,
                "documented_provider_max_output_tokens": 0,
                "documented_provider_max_reasoning_tokens": 0,
                "binding_ceiling": True,
            },
            "deepseek_ragas_judge": {
                "provider": "openrouter",
                "upstream_provider": "Sail Research",
                "host": "openrouter.ai",
                "model": DEEPSEEK_PROVIDER_MODEL,
                "endpoint_slug": DEEPSEEK_ENDPOINT,
                "allowed_paths": ["/api/v1/chat/completions"],
                "unit": "tokens",
                "input_usd_per_1m_tokens": "0.20",
                "output_usd_per_1m_tokens": "0.60",
                "reasoning_usd_per_1m_tokens": "0.60",
                "cached_input_usd_per_1m_tokens": "0.05",
                "addon_max_usd_per_request": "0.00",
                "documented_provider_max_input_tokens": 32768,
                "documented_provider_max_output_tokens": 2048,
                "documented_provider_max_reasoning_tokens": 2048,
                "binding_ceiling": True,
            },
        },
    }
    if overrides:
        for key, value in overrides.items():
            if key == "operations" and isinstance(value, dict):
                for op_name, op_override in value.items():
                    if op_override is None:
                        payload["operations"].pop(op_name, None)
                    elif op_name in payload["operations"] and isinstance(op_override, dict):
                        payload["operations"][op_name].update(op_override)
                    else:
                        payload["operations"][op_name] = op_override
            else:
                payload[key] = value
    raw = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False).encode("utf-8")
    path.write_bytes(raw)
    return path, sha256(raw).hexdigest()


def write_fictional_run_limits(
    path: Path,
    *,
    overrides: dict[str, Any] | None = None,
) -> Path:
    """Grava arquivo de parâmetros numéricos FICTÍCIOS de corrida para testes offline.

    ATENÇÃO: NÃO representa aprovação humana dos parâmetros da corrida paga da T-048.
    """
    payload: dict[str, Any] = {
        "schema": "t053-run-limits-v1",
        "fixture_only": True,
        "not_authorized_tariff_or_default": True,
        "authorization_id": AUTHORIZATION_ID,
        "budget_cap_usd": "5.00",
        "total_deadline_seconds": 300,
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
    if overrides:
        payload.update(overrides)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True), encoding="utf-8")
    return path


def _extract_embedding_text(body: dict[str, Any]) -> str:
    """Extrai o texto de um payload `:batchEmbedContents` ou `:embedContent`."""
    requests = body.get("requests")
    if isinstance(requests, list) and requests:
        parts = requests[0].get("content", {}).get("parts", [])
    else:
        parts = body.get("content", {}).get("parts", [])
    return " ".join(p.get("text", "") for p in parts if isinstance(p, dict))


def make_dataset_aligned_embedding_vector(text: str, dataset_spec: Any) -> list[float]:
    """Gera vetor 3072-d determinístico na fronteira externa para testes integrados offline."""
    vector = [0.0] * EMBEDDING_DIM
    is_query = text.startswith("task: question answering | query:")
    doc_ids = [doc.doc_id for doc in dataset_spec.documents]
    doc_offset = len(dataset_spec.cases)
    for i, case in enumerate(dataset_spec.cases):
        if is_query:
            if case.user_input in text:
                vector[i] = 1.0
                if case.doc_id in doc_ids:
                    vector[doc_offset + doc_ids.index(case.doc_id)] = 0.05
        else:
            vector[i] = float(sum(sub in text for sub in case.expected_evidence_substrings))
    if not is_query:
        for d_idx, doc in enumerate(dataset_spec.documents):
            if f"title: {doc.title}" in text:
                vector[doc_offset + d_idx] = 0.05
    if not any(vector):
        vector[-1] = 1.0
    return vector


@dataclass
class WireObservation:
    transport: str  # "sync" | "async"
    client_class: str
    method: str
    url: str
    headers: dict[str, str]
    body_bytes: bytes
    body_json: Any
    ledger_snapshot_before_response: list[dict[str, Any]] = field(default_factory=list)


class SyntheticHttpWire:
    """Fronteira HTTP sintética para sync (`httpx.Client.send`) e async (`httpx.AsyncClient.send`).

    Quando `passthrough_loopback=True`, tráfego local indispensável (`127.0.0.1`/`localhost`/`::1`,
    como Qdrant descartável) atravessa o transporte real; chamadas externas são interceptadas na
    fronteira e inspecionam o ledger durável em disco antes de devolver a resposta sintética.
    """

    def __init__(
        self,
        *,
        sync_handler: Callable[[httpx.Request, int], httpx.Response] | None = None,
        async_handler: Callable[[httpx.Request, int], httpx.Response] | None = None,
        ledger_path_provider: Callable[[], Path | None] | None = None,
        passthrough_loopback: bool = False,
    ) -> None:
        self.sync_observations: list[WireObservation] = []
        self.async_observations: list[WireObservation] = []
        self._sync_handler = sync_handler or self._default_sync_response
        self._async_handler = async_handler or self._default_async_response
        self._ledger_path_provider = ledger_path_provider
        self._passthrough_loopback = passthrough_loopback

    def install(self, monkeypatch: Any) -> None:
        def _sync(client: httpx.Client, request: httpx.Request, *args: Any, **kwargs: Any) -> httpx.Response:
            return self._sync_send(client, request, *args, **kwargs)

        async def _async(
            client: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
        ) -> httpx.Response:
            return await self._async_send(client, request, *args, **kwargs)

        monkeypatch.setattr(httpx.Client, "send", _sync)
        monkeypatch.setattr(httpx.AsyncClient, "send", _async)

    def _read_ledger_snapshot(self) -> list[dict[str, Any]]:
        if self._ledger_path_provider is None:
            return []
        target = self._ledger_path_provider()
        if target is None or not target.exists():
            return []
        files = [target] if target.is_file() else sorted(target.rglob("*.jsonl"))
        events: list[dict[str, Any]] = []
        for path in files:
            raw = path.read_text(encoding="utf-8")
            for line in raw.splitlines():
                if line.strip():
                    events.append(json.loads(line))
        return events

    def _record(self, transport: str, client: Any, request: httpx.Request) -> WireObservation:
        body_bytes = request.content or b""
        try:
            body_json = json.loads(body_bytes.decode("utf-8")) if body_bytes else None
        except Exception:
            body_json = None
        obs = WireObservation(
            transport=transport,
            client_class=type(client).__name__,
            method=request.method,
            url=str(request.url),
            headers=dict(request.headers),
            body_bytes=body_bytes,
            body_json=body_json,
            ledger_snapshot_before_response=self._read_ledger_snapshot(),
        )
        if transport == "sync":
            self.sync_observations.append(obs)
        else:
            self.async_observations.append(obs)
        return obs

    def _sync_send(self, client: httpx.Client, request: httpx.Request, *args: Any, **kwargs: Any) -> httpx.Response:
        if self._passthrough_loopback and request.url.host in _LOOPBACK_HOSTS:
            return _ORIG_HTTPX_SYNC_SEND(client, request, *args, **kwargs)
        self._record("sync", client, request)
        return self._sync_handler(request, len(self.sync_observations))

    async def _async_send(
        self, client: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        if self._passthrough_loopback and request.url.host in _LOOPBACK_HOSTS:
            return await _ORIG_HTTPX_ASYNC_SEND(client, request, *args, **kwargs)
        self._record("async", client, request)
        return self._async_handler(request, len(self.async_observations))

    @staticmethod
    def _default_sync_response(request: httpx.Request, call_index: int) -> httpx.Response:
        url = str(request.url)
        if "embed" in url.lower():
            return httpx.Response(
                200,
                request=request,
                json={
                    "embeddings": [{"values": [0.1] * EMBEDDING_DIM}],
                    "usageMetadata": {"promptTokenCount": 12, "totalTokenCount": 12},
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
                                {"text": json.dumps({"injection": False, "reason": "conteudo educacional"})}
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ],
                "usageMetadata": {
                    "promptTokenCount": 20,
                    "candidatesTokenCount": 10,
                    "thoughtsTokenCount": 4,
                    "totalTokenCount": 34,
                },
            },
        )

    @staticmethod
    def _default_async_response(request: httpx.Request, call_index: int) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        schema_name = body.get("response_format", {}).get("json_schema", {}).get("name", "")
        if "Recall" in schema_name or "recall" in schema_name.lower():
            content = json.dumps(
                {
                    "classifications": [
                        {
                            "statement": "A mitocôndria produz ATP.",
                            "reason": "suportado no contexto",
                            "attributed": 1,
                        }
                    ]
                }
            )
        else:
            content = json.dumps({"reason": "contexto relevante", "verdict": 1})
        return httpx.Response(
            200,
            request=request,
            headers={"x-litellm-response-cost": "0.0001"},
            json={
                "id": f"gen-t053-offline-{call_index}",
                "object": "chat.completion",
                "created": 1765450000 + call_index,
                "model": DEEPSEEK_PROVIDER_MODEL,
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
                    "completion_tokens_details": {"reasoning_tokens": 12},
                    "prompt_tokens_details": {"cached_tokens": 20},
                },
            },
        )


def read_all_artifacts_text(root: Path) -> str:
    """Lê todos os arquivos de texto/JSON/JSONL sob `root` para varredura de vazamento."""
    chunks: list[str] = []
    if not root.exists():
        return ""
    for path in sorted(root.rglob("*")):
        if path.is_file():
            chunks.append(path.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(chunks)


def seed_prior_history_ledger(
    history_root: Path,
    *,
    settled_usd: Decimal = Decimal("0"),
    retained_usd: Decimal = Decimal("0"),
    run_dir_name: str = "prior-run-seed",
) -> Path:
    """Cria um ledger prévio válido na raiz de histórico dedicada da autorização T-048."""
    run_dir = history_root / run_dir_name
    run_dir.mkdir(parents=True, exist_ok=True)
    ledger = run_dir / "ledger.jsonl"
    events: list[dict[str, Any]] = [
        {
            "event": "opening",
            "authorization_id": AUTHORIZATION_ID,
            "prior_charged_usd": "0",
            "cumulative_charged_usd": "0",
            "cumulative_actual_usd": "0",
            "cumulative_retained_usd": "0",
            "utc": "2026-12-11T12:00:00+00:00",
        }
    ]
    running = Decimal("0")
    actual = Decimal("0")
    retained = Decimal("0")
    if settled_usd > 0:
        running += settled_usd
        actual += settled_usd
        events.append(
            {
                "event": "admitted",
                "authorization_id": AUTHORIZATION_ID,
                "call_id": "seed-gemini-settled-1",
                "operation": "gemini_ingestion_judge",
                "provider": "google",
                "reserved_usd": str(settled_usd),
                "unit": "USD",
                "cumulative_charged_usd": str(running),
                "cumulative_actual_usd": "0",
                "cumulative_retained_usd": "0",
                "utc": "2026-12-11T12:00:01+00:00",
            }
        )
        events.append(
            {
                "event": "settled",
                "authorization_id": AUTHORIZATION_ID,
                "call_id": "seed-gemini-settled-1",
                "operation": "gemini_ingestion_judge",
                "provider": "google",
                "actual_usd": str(settled_usd),
                "released_usd": "0",
                "unit": "USD",
                "cumulative_charged_usd": str(running),
                "cumulative_actual_usd": str(actual),
                "cumulative_retained_usd": "0",
                "utc": "2026-12-11T12:00:02+00:00",
            }
        )
    if retained_usd > 0:
        running += retained_usd
        retained += retained_usd
        events.append(
            {
                "event": "admitted",
                "authorization_id": AUTHORIZATION_ID,
                "call_id": "seed-gemini-retained-1",
                "operation": "gemini_embedding_document",
                "provider": "google",
                "reserved_usd": str(retained_usd),
                "unit": "USD",
                "cumulative_charged_usd": str(running),
                "cumulative_actual_usd": str(actual),
                "cumulative_retained_usd": str(retained),
                "utc": "2026-12-11T12:00:03+00:00",
            }
        )
    ledger.write_text(
        "\n".join(json.dumps(ev, sort_keys=True) for ev in events) + "\n",
        encoding="utf-8",
    )
    return ledger
