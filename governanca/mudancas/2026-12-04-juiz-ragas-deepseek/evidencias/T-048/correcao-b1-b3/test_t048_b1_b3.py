"""Focal complementar B1–B3; somente a fronteira HTTP é substituída."""
from __future__ import annotations

import asyncio
from hashlib import sha256
import json
from pathlib import Path
import socket

import httpx
import pytest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
CATALOG = Path(__file__).with_name("catalogo")
PRIVATE = "T048-PRIVADO https://private.invalid/?secret=test\n"
STATEMENT = "A mitocôndria produz ATP."


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("focal B1–B3: rede real proibida")
    for name in ("connect", "connect_ex"):
        monkeypatch.setattr(socket.socket, name, forbidden)
    for name in ("getaddrinfo", "create_connection"):
        monkeypatch.setattr(socket, name, forbidden)
    monkeypatch.setattr(httpx.Client, "send", forbidden)
    monkeypatch.setattr(httpx.AsyncClient, "send", forbidden)
    for key in ("LITELLM_LOG", "OPENAI_LOG", "OPENROUTER_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def binding():
    return json.loads((CATALOG / "vinculo-provedor.json").read_text())["binding"]


def config():
    from evals.runner_ressalvas import EvalJudgeConfig
    from evals.deepseek_judge import DEEPSEEK_MODEL, DEEPSEEK_ENDPOINT
    return EvalJudgeConfig.from_mapping({"EVAL_JUDGE_MODEL": DEEPSEEK_MODEL,
        "OPENROUTER_API_KEY": "test-only-b1-b3", "EVAL_JUDGE_ENDPOINT_SLUG": DEEPSEEK_ENDPOINT,
        "EVAL_JUDGE_MAX_TOKENS": "2048", "EVAL_JUDGE_MAX_CALLS": "4",
        "EVAL_JUDGE_TIMEOUT_SECONDS": "60"})


def bodies(runner):
    if runner == "precision":
        return [{"reason": "supported", "verdict": 1}]
    if runner == "recall":
        return [{"classifications": [{"statement": STATEMENT, "reason": "supported", "attributed": 1}]}]
    return [{"statements": [STATEMENT]},
            {"statements": [{"statement": STATEMENT, "reason": "supported", "verdict": 1}]}]


class Wire:
    def __init__(self, monkeypatch, budget, runner, *, response_id="gen-t048-correlation", cost=None,
                 provider=None, missing_id=False):
        self.requests = []
        self.responses = bodies(runner)
        self.budget = budget
        self.response_id = response_id
        self.cost = cost
        self.provider = binding()["provider_name"] if provider is None else provider
        self.missing_id = missing_id
        monkeypatch.setattr(httpx.AsyncClient, "send", self.send)

    async def send(self, request, *args, **kwargs):
        self.requests.append(request)
        index = len(self.requests) - 1
        assert self.budget.calls == len(self.requests)
        assert index < len(self.responses), "retry não autorizado"
        usage = {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}
        if self.cost is not None:
            usage["cost"] = self.cost
        payload = {"id": None if self.missing_id else self.response_id + "-" + str(index),
            "object": "chat.completion", "created": 1, "model": binding()["model_id"],
            "provider": self.provider, "usage": usage,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {
                "role": "assistant", "content": json.dumps(self.responses[index])}}]}
        return httpx.Response(200, request=request, json=payload)


def metric_and_score(cfg, budget, runner):
    from evals import runner_geracao as gen, runner_ressalvas as res
    if runner == "faithfulness":
        obj = gen.build_faithfulness_metric(cfg, budget=budget)
    else:
        _, metrics = res.build_ragas_judge_And_metrics(cfg, budget=budget)
        obj = metrics["context_precision_with_reference" if runner == "precision" else "context_recall"]
    kwargs = {"user_input": "Qual a função da mitocôndria?", "retrieved_contexts": [STATEMENT]}
    kwargs["response" if runner == "faithfulness" else "reference"] = STATEMENT
    return asyncio.run(obj.ascore(**kwargs))


def test_B1_provider_binding_matches_real_catalog_bytes():
    from evals.deepseek_judge import PROVIDER_CATALOG_BINDING
    expected = binding()
    assert dict(PROVIDER_CATALOG_BINDING) == expected
    for name, key in (("endpoints.json", "endpoints_sha256"), ("zdr.json", "zdr_sha256")):
        assert sha256((CATALOG / name).read_bytes()).hexdigest() == expected[key]
    endpoint_doc = json.loads((CATALOG / "endpoints.json").read_text())["data"]
    endpoints = endpoint_doc["endpoints"]
    zdr = json.loads((CATALOG / "zdr.json").read_text())["data"]
    for entries in (endpoints, zdr):
        selected = [e for e in entries if e["tag"] == expected["endpoint_slug"] and e["model_id"] == expected["model_id"]]
        assert len(selected) == 1
        assert selected[0]["provider_name"] == expected["provider_name"]
        assert {"response_format", "structured_outputs"} <= set(selected[0]["supported_parameters"])
    assert next(e for e in zdr if e["tag"] == expected["endpoint_slug"] and e["model_id"] == expected["model_id"])["safety_retention"] is False


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
@pytest.mark.parametrize("response_id", ["gen-t048-correlation", PRIVATE])
def test_B1_B2_response_ids_and_catalog_correlation_survive_without_private_data(monkeypatch, runner, response_id):
    from evals.judge_transport import CallBudget
    cfg, budget = config(), CallBudget(4)
    wire = Wire(monkeypatch, budget, runner, response_id=response_id)
    assert metric_and_score(cfg, budget, runner).value == pytest.approx(1.0)
    assert len(wire.requests) == len(budget.transport_observations) == len(bodies(runner))
    for index, observed in enumerate(budget.transport_observations):
        raw_id = response_id + "-" + str(index)
        digest = sha256(raw_id.encode()).hexdigest()
        assert observed["response_id_sha256"] == digest
        assert observed["response_id"] == (raw_id if response_id.startswith("gen-") else "sha256:" + digest)
        assert observed["response_id_status"] == "Passou"
        assert observed["provider_observed"] == binding()["provider_name"]
        assert observed["provider_catalog_binding"] == binding()
        assert observed["endpoint_slug_observed"] is None
    assert PRIVATE not in json.dumps(budget.transport_observations)


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
@pytest.mark.parametrize("cost", [None, 0.0, 0.00125])
def test_B3_existing_sdk_requests_usage_and_only_returned_cost_is_observed(monkeypatch, runner, cost):
    from evals.judge_transport import CallBudget
    from evals.runner_ressalvas import _candidate_transport_report
    cfg, budget = config(), CallBudget(4)
    wire = Wire(monkeypatch, budget, runner, cost=cost)
    assert metric_and_score(cfg, budget, runner).value == pytest.approx(1.0)
    for request, observed in zip(wire.requests, budget.transport_observations):
        body = json.loads(request.content)
        assert body["usage"] == {"include": True}
        assert body["provider"] == cfg.provider_policy
        assert body["max_tokens"] == cfg.max_tokens
        assert observed["cost_observed"] == cost
        assert observed["cost_status"] == ("Bloqueado" if cost is None else "Passou")
        assert observed["cost_source"] == (None if cost is None else "openrouter.usage.cost")
    report = _candidate_transport_report(cfg, budget)["transport"]
    assert report["cost_status"] == ("Bloqueado" if cost is None else "Passou")
    assert report["cost_usd_observed"] == (None if cost is None else cost * len(wire.requests))


@pytest.mark.parametrize("provider", ["different-provider", PRIVATE, ""])
def test_B1_mismatched_provider_blocks_once_but_keeps_response_correlation(monkeypatch, provider, capfd, caplog):
    from evals.judge_transport import CallBudget, EvalBlockedError
    cfg, budget = config(), CallBudget(4)
    wire = Wire(monkeypatch, budget, "precision", provider=provider)
    with pytest.raises(EvalBlockedError):
        metric_and_score(cfg, budget, "precision")
    assert len(wire.requests) == budget.calls == 1
    assert budget.transport_observations[0]["response_id"] == "gen-t048-correlation-0"
    captured = capfd.readouterr()
    assert PRIVATE not in json.dumps(budget.transport_observations) + captured.out + captured.err + caplog.text


def test_B2_missing_response_id_blocks_without_fabricated_id(monkeypatch):
    from evals.judge_transport import CallBudget, EvalBlockedError
    cfg, budget = config(), CallBudget(4)
    wire = Wire(monkeypatch, budget, "precision", missing_id=True)
    with pytest.raises(EvalBlockedError):
        metric_and_score(cfg, budget, "precision")
    assert len(wire.requests) == budget.calls == 1
    observed = budget.transport_observations[0]
    assert observed["response_id"] is None and observed["response_id_sha256"] is None
    assert observed["response_id_status"] == "Bloqueado"
