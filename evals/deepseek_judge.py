"""Transporte exclusivo do candidato T-048, sem mudar o transporte histórico Sol.

O catálogo remoto e o custo precisam de prova separada. A política abaixo limita o
pedido efetivo; não afirma que a chave possui acesso ou que o endpoint está disponível.
"""
from __future__ import annotations

from contextvars import ContextVar
from copy import deepcopy
from hashlib import sha256
import json
import math
import re
from types import MappingProxyType
from typing import Any

import instructor

from evals.judge_transport import (
    CallBudget, EvalConfigError, EvalBudgetExceeded, EvalBlockedError, EvalProviderError,
    classify_eval_exception, _exception_chain, redacted_sdk_logging,
)
from training_llm import _guard_sdk_logging

DEEPSEEK_MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
DEEPSEEK_ENDPOINT = "sail-research/fp4/us"
TRANSPORT_FIELDS = ("judge_config_sha256", "endpoint_slug", "provider_policy", "max_tokens",
                    "max_calls", "timeout_seconds", "litellm_version", "instructor_version")


# Identidade conferida por GETs públicos reais, não derivada de uma resposta de teste.
# Bytes e extração: evidencias/T-048/correcao-b1-b3/catalogo/ na mudança T-048.
# Este vínculo não atesta disponibilidade/acesso; revalidar o catálogo antes da prova remota.
PROVIDER_CATALOG_BINDING = MappingProxyType({'captured_at_utc': '2026-12-05T16:55:49.646524+00:00',
 'endpoint_slug': 'sail-research/fp4/us',
 'endpoints_sha256': 'b5ac5dbc7017163055dad9e8a51a8e587e74c0cd10db225998aa8604b350f504',
 'endpoints_source': 'https://openrouter.ai/api/v1/models/deepseek/deepseek-v4.1-flash-1017/endpoints',
 'model_id': 'deepseek/deepseek-v4.1-flash-1017',
 'provider_name': 'Sail Research',
 'zdr_sha256': 'e96e2e0f1d47496cbd64889083790cec5a1d246dfc3f7b140e6fea3e658d6ebc',
 'zdr_source': 'https://openrouter.ai/api/v1/endpoints/zdr'})


def _record_response_id(observed: dict[str, Any], value: Any) -> None:
    """ID de geração reconhecido ou hash, sem copiar campos hostis para a evidência.

    Somente o formato gen-* ASCII limitado pode ser persistido literalmente para
    correlação com a OpenRouter. Outros IDs ficam correlacionáveis por SHA-256.
    Ausência não recebe um identificador inventado pelo runner.
    """
    if (not isinstance(value, str) or not value
            or re.fullmatch(r"chatcmpl-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", value)):
        # LiteLLM 1.109.1 sintetiza chatcmpl-UUID quando a OpenRouter omite id.
        # Esse formato ambíguo não comprova correlação com uma geração remota.
        raise EvalConfigError("DeepSeek: response.id ausente, inválido ou não comprovado")
    digest = sha256(value.encode("utf-8", errors="surrogatepass")).hexdigest()
    observed["response_id_sha256"] = digest
    observed["response_id"] = value if re.fullmatch(r"gen-[A-Za-z0-9_-]{1,180}", value) else "sha256:" + digest
    observed["response_id_status"] = "Passou"


def strict_schema(schema: dict[str, Any]) -> dict[str, Any]:
    """Fecha todos os objetos, inclusive definições referenciadas e itens de listas.

    Copia o schema para não modificar classes/prompts compartilhados com o Sol.
    """
    result = deepcopy(schema)

    def close(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object" or "properties" in node:
                node["additionalProperties"] = False
                node["required"] = sorted(node.get("properties", {}))
            for child in node.values():
                close(child)
        elif isinstance(node, list):
            for child in node:
                close(child)

    close(result)
    return result


def build_candidate_client(config: Any, budget: CallBudget, *, transport: Any = None) -> Any:
    """RAGAS → Instructor JSON_SCHEMA → LiteLLM, uma tentativa admitida por POST.

    A validação extra do corpo ocorre antes de o Instructor descartar campos extras.
    Não se modifica nenhum default global do SDK, nem se usa Router/fallback.
    """
    config.validate_candidate(budget=budget)
    api_key = config.require_api_key()
    _guard_sdk_logging()
    import litellm

    active_transport = transport if transport is not None else litellm.acompletion
    response_model: ContextVar[Any] = ContextVar("t048_response_model")
    # Metadados sanitizados por cliente/corrida: nunca persistir texto, chave ou corpo cru.
    observations = budget.transport_observations

    async def admitted(*args: Any, **kwargs: Any) -> Any:
        _guard_sdk_logging()
        config.validate_candidate(budget=budget)
        call = dict(kwargs)
        fmt = call.get("response_format")
        if not isinstance(fmt, dict) or fmt.get("type") != "json_schema":
            raise EvalConfigError("DeepSeek exige response_format json_schema")
        fmt = deepcopy(fmt)
        fmt["json_schema"]["strict"] = True
        fmt["json_schema"]["schema"] = strict_schema(fmt["json_schema"]["schema"])
        # O transporte é dono dos controles; argumentos conflitantes não os enfraquecem.
        for key in ("tools", "tool_choice", "models", "route", "max_completion_tokens",
                    "api_base", "base_url", "provider", "fallbacks", "retry_policy",
                    "context_window_fallback_dict", "custom_llm_provider", "client"):
            call.pop(key, None)
        call.update(model=config.judge_model, response_format=fmt,
                    extra_body={"provider": config.provider_policy}, api_key=api_key,
                    temperature=config.temperature, top_p=config.top_p, seed=config.seed,
                    max_tokens=config.max_tokens, timeout=config.timeout_seconds,
                    num_retries=0, max_retries=0, caching=False, **{"no-log": True})
        budget.admit()
        observed = {"call_number": budget.calls, "model": config.judge_model,
                    "endpoint_slug_requested": config.endpoint_slug,
                    "provider_policy": config.provider_policy,
                    "max_tokens": config.max_tokens, "timeout_seconds": config.timeout_seconds,
                    "retries": 0,
                    "provider_catalog_binding": dict(PROVIDER_CATALOG_BINDING),
                    "response_id": None, "response_id_sha256": None, "response_id_status": "Bloqueado",
                    "cost_observed": None, "cost_status": "Bloqueado", "cost_source": None,
                    "schema_sha256": sha256(json.dumps(fmt, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}
        observations.append(observed)
        response = await active_transport(*args, **call)
        # Preservar correlação mesmo quando modelo/provedor/schema forem rejeitados depois.
        _record_response_id(observed, getattr(response, "id", None))
        # A identidade retornada é independente do schema. Slug solicitado não é slug observado.
        if response.model not in {config.judge_model, config.provider_model}:
            raise EvalConfigError("DeepSeek: modelo observado incompatível com judge_model")
        hidden = getattr(response, "_hidden_params", {}) or {}
        provider = hidden.get("upstream_provider")
        if provider != PROVIDER_CATALOG_BINDING["provider_name"]:
            raise EvalConfigError("DeepSeek: provedor observado incompatível com endpoint_slug")
        observed["provider_observed"] = provider
        observed["endpoint_slug_observed"] = None
        usage = getattr(response, "usage", None)
        observed["usage"] = {key: value for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                             if type(value := getattr(usage, key, None)) is int and value >= 0}
        # Não inferir economia do preço de catálogo ou de custo calculado pelo SDK.
        cost = hidden.get("additional_headers", {}).get("llm_provider-x-litellm-response-cost")
        observed["cost_observed"] = cost if type(cost) in (int, float) and math.isfinite(cost) and cost >= 0 else None
        if observed["cost_observed"] is not None:
            observed.update(cost_status="Passou", cost_source="openrouter.usage.cost")
        if response.choices and response.choices[0].finish_reason != "length":
            response_model.get().model_validate_json(response.choices[0].message.content,
                                                      strict=True, extra="forbid")
        return response

    client = instructor.from_litellm(admitted, mode=instructor.Mode.JSON_SCHEMA)
    original_create = client.create_fn

    async def create(*args: Any, **kwargs: Any) -> Any:
        token = response_model.set(kwargs["response_model"])
        kwargs["max_retries"] = 0
        try:
            # Inclui validação/encadeamento de erro e logs do próprio Instructor.
            with redacted_sdk_logging():
                try:
                    return await original_create(*args, **kwargs)
                except Exception as exc:
                    chain = _exception_chain(exc)
                    if any(isinstance(e, EvalBudgetExceeded) for e in chain):
                        raise EvalBudgetExceeded("Bloqueado: orçamento real de chamadas esgotado") from None
                    if any(isinstance(e, EvalConfigError) for e in chain):
                        raise EvalBlockedError("Bloqueado: identidade ou contrato do transporte DeepSeek incompatível") from None
                    error = classify_eval_exception(exc)
                    raise EvalProviderError(**error) from None
        finally:
            response_model.reset(token)

    client.create_fn = create
    client.transport_observations = observations
    return client
