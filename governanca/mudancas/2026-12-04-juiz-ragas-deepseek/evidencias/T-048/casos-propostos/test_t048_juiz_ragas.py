"""G3 PROPOSTO — Não executado, fora dos testpaths; sem alteração de produto.

Somente HTTP é substituído na prova das métricas reais RAGAS/Instructor/LiteLLM.
Relatórios sintéticos de comparação são locais ao teste, nunca calibração/baseline.
Interfaces aditivas e nomes de ambiente propostos estão em casos-g3.md.
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import socket

import httpx
import pytest

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "AGENTS.md").is_file())
HIST = ROOT / "governanca/mudancas/2026-11-24-correcao-integral-ressalvas/evidencias/T-015"
MODEL = "openrouter/deepseek/deepseek-v4.1-flash-1017"
SOL = "openrouter/openai/gpt-6.1-sol"
SOL_SHA = "971ac792457900a8fbb8a8919004be7028e5600c53bf52bb88845194c282f099"
ENDPOINT = "sail-research/fp4/us"
SENTINEL = "T048-PRIVADO-NAO-PERSISTIR"
STATEMENT = "A mitocôndria produz ATP."
POLICY = {"only": [ENDPOINT], "require_parameters": True, "allow_fallbacks": False,
          "zdr": True, "data_collection": "deny"}
ENV_FIELDS = {"endpoint_slug": "EVAL_JUDGE_ENDPOINT_SLUG", "max_tokens": "EVAL_JUDGE_MAX_TOKENS",
              "max_calls": "EVAL_JUDGE_MAX_CALLS", "timeout_seconds": "EVAL_JUDGE_TIMEOUT_SECONDS"}
# Inclui ausência, vazio e sintaxe/tipo inválidos pela entrada real, sem dataclass.replace.
BAD_ENV = [(key, value) for key in ENV_FIELDS.values() for value in (None, "", " ")]
BAD_ENV += [("EVAL_JUDGE_MAX_TOKENS", v) for v in ("0", "-1", "true", "1.5", "abc")]
BAD_ENV += [("EVAL_JUDGE_MAX_CALLS", v) for v in ("-1", "true", "1.5", "abc")]
BAD_ENV += [("EVAL_JUDGE_TIMEOUT_SECONDS", v) for v in ("0", "-1", "nan", "inf", "true", "abc")]


@pytest.fixture(autouse=True)
def no_external_network(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("G3 offline: rede real proibida")
    monkeypatch.setattr(socket.socket, "connect", forbidden)
    monkeypatch.setattr(socket.socket, "connect_ex", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(httpx.Client, "send", forbidden)
    monkeypatch.setattr(httpx.AsyncClient, "send", forbidden)
    # read_settings dá precedência ao processo; não herdar credenciais/configuração real.
    for key in (*ENV_FIELDS.values(), "EVAL_JUDGE_MODEL", "OPENROUTER_API_KEY",
                "EMBEDDING_MODEL", "EMBEDDING_DIM", "EMBEDDING_FORMAT_VERSION",
                "GEMINI_API_KEY", "LITELLM_LOG", "OPENAI_LOG"):
        monkeypatch.delenv(key, raising=False)


@pytest.fixture
def modules():
    from evals import runner_geracao as gen, runner_ressalvas as res
    return res, gen


def mapping():
    return {"EVAL_JUDGE_MODEL": MODEL, "OPENROUTER_API_KEY": "test-key-t048",
            "EVAL_JUDGE_ENDPOINT_SLUG": ENDPOINT, "EVAL_JUDGE_MAX_TOKENS": "2048",
            "EVAL_JUDGE_MAX_CALLS": "4", "EVAL_JUDGE_TIMEOUT_SECONDS": "60"}


def config(res, **overrides):
    return replace(res.EvalJudgeConfig.from_mapping(mapping()), **overrides)


def assert_config(cfg):
    assert cfg.judge_model == MODEL
    assert cfg.endpoint_slug == ENDPOINT
    assert cfg.max_tokens == 2048 and type(cfg.max_tokens) is int
    assert cfg.max_calls == 4 and type(cfg.max_calls) is int
    assert cfg.timeout_seconds == 60
    assert cfg.config_payload()["provider_policy"] == POLICY


def valid_bodies(runner):
    if runner == "precision":
        return [{"reason": "educational test", "verdict": 1}]
    if runner == "recall":
        return [{"classifications": [{"statement": STATEMENT, "reason": "supported", "attributed": 1}]}]
    return [{"statements": [STATEMENT]},
            {"statements": [{"statement": STATEMENT, "reason": "supported", "verdict": 1}]}]


class Wire:
    """Sequência HTTP finita: envio adicional falha, sem fallback sintético."""
    def __init__(self, monkeypatch, responses, budget, *, model=MODEL, tools=False):
        self.requests = []
        self.responses = responses
        self.budget = budget
        self.model = model
        self.tools = tools
        monkeypatch.setattr(httpx.AsyncClient, "send", self.send)

    async def send(self, request, *args, **kwargs):
        self.requests.append(request)
        if self.budget is not None:
            assert self.budget.calls == len(self.requests)  # admissão anterior ao I/O
        assert len(self.requests) <= len(self.responses), "retry/reparo HTTP não autorizado"
        spec = self.responses[len(self.requests) - 1]
        if spec.get("timeout"):
            raise httpx.ReadTimeout(SENTINEL, request=request)
        status = spec.get("status", 200)
        if status != 200:
            return httpx.Response(status, request=request,
                                  json={"error": {"message": SENTINEL, "code": status}})
        message = {"role": "assistant", "content": spec["body"]}
        if self.tools:
            body = json.loads(request.content)
            message = {"role": "assistant", "content": None, "tool_calls": [{
                "id": "call-t048", "type": "function", "function": {
                    "name": body["tools"][0]["function"]["name"], "arguments": spec["body"]}}]}
        return httpx.Response(200, request=request, json={
            "id": "test-t048", "object": "chat.completion", "created": 1,
            "model": self.model.removeprefix("openrouter/"),
            "provider": "OpenAI" if self.model == SOL else "Sail Research",
            "choices": [{"index": 0, "finish_reason": spec.get("finish", "tool_calls" if self.tools else "stop"),
                         "message": message}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20}})


def metric(modules, runner, cfg, budget):
    res, gen = modules
    if runner in {"precision", "recall"}:
        _, metrics = res.build_ragas_judge_And_metrics(cfg, budget=budget)
        return metrics["context_precision_with_reference" if runner == "precision" else "context_recall"]
    return gen.build_faithfulness_metric(cfg, budget=budget)


def score(obj, runner):
    kwargs = {"user_input": "Qual a função da mitocôndria?", "retrieved_contexts": [STATEMENT]}
    kwargs["reference" if runner in {"precision", "recall"} else "response"] = STATEMENT
    return asyncio.run(obj.ascore(**kwargs))


def assert_schema(actual, expected, actual_root, expected_root):
    # Resolve refs no schema capturado, não basta fechar um objeto de raiz vazio.
    if "$ref" in actual:
        actual = actual_root["$defs"][actual["$ref"].removeprefix("#/$defs/")]
    if "$ref" in expected:
        expected = expected_root["$defs"][expected["$ref"].removeprefix("#/$defs/")]
    assert actual["type"] == expected["type"]
    if expected["type"] == "object":
        assert actual["additionalProperties"] is False
        assert set(actual["required"]) == set(actual["properties"]) == set(expected["properties"])
        for name, node in expected["properties"].items():
            assert_schema(actual["properties"][name], node, actual_root, expected_root)
    elif expected["type"] == "array":
        assert_schema(actual["items"], expected["items"], actual_root, expected_root)


def output_model(runner, stage):
    from ragas.metrics.collections.context_precision.util import ContextPrecisionOutput
    from ragas.metrics.collections.context_recall.util import ContextRecallOutput
    from ragas.metrics.collections.faithfulness.util import StatementGeneratorOutput, NLIStatementOutput
    models = {"precision": [ContextPrecisionOutput], "recall": [ContextRecallOutput],
              "faithfulness": [StatementGeneratorOutput, NLIStatementOutput]}
    return models[runner][stage]


def assert_wire(request, runner, stage):
    assert request.url.scheme == "https" and request.url.host == "openrouter.ai"
    assert request.url.path == "/api/v1/chat/completions"
    body = json.loads(request.content)
    assert body["model"] == MODEL.removeprefix("openrouter/")
    assert body["provider"] == POLICY
    assert body["max_tokens"] == 2048
    assert body.get("models") is None and body.get("route") != "fallback"
    fmt = body["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    schema = fmt["json_schema"]["schema"]
    expected = output_model(runner, stage).model_json_schema()
    assert_schema(schema, expected, schema, expected)
    assert 0 < request.extensions["timeout"]["read"] <= 60
    return body


def successful_score(modules, monkeypatch, runner):
    res, gen = modules
    responses = [{"body": json.dumps(b)} for b in valid_bodies(runner)]
    budget = gen.CallBudget(4)
    wire = Wire(monkeypatch, responses, budget)
    result = score(metric(modules, runner, config(res), budget), runner)
    assert result.value == pytest.approx(1.0)
    assert len(wire.requests) == budget.calls == len(responses)
    for stage, request in enumerate(wire.requests):
        assert_wire(request, runner, stage)
    return wire


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
def test_T048_C01_C02_C12_full_http_schema_and_positive_score(modules, monkeypatch, runner):
    successful_score(modules, monkeypatch, runner)


@pytest.mark.parametrize("runner,stage,failure", [
    (runner, stage, failure)
    for runner, stage in [("precision", 0), ("recall", 0), ("faithfulness", 0), ("faithfulness", 1)]
    for failure in ["json", "schema", "length", "400", "429", "503", "timeout"]
] + [("recall", 0, "nested_schema"), ("faithfulness", 1, "nested_schema")])
def test_T048_C03_C07_exact_failure_no_retry(modules, monkeypatch, capfd, caplog, runner, stage, failure):
    res, gen = modules
    # Controle positivo completo antes de cada falha: não passa por builder quebrado.
    successful_score(modules, monkeypatch, runner)
    capfd.readouterr()
    caplog.clear()
    bad = {"body": json.dumps({"unexpected": SENTINEL})}
    if failure == "nested_schema":
        key, verdict = ("classifications", "attributed") if runner == "recall" else ("statements", "verdict")
        # Raiz e lista válidas, objeto aninhado sem reason obrigatório.
        bad = {"body": json.dumps({key: [{"statement": SENTINEL, verdict: 1}]})}
    elif failure == "json":
        bad = {"body": SENTINEL}
    elif failure == "length":
        bad = {"body": '{"reason":"' + SENTINEL, "finish": "length"}
    elif failure.isdigit():
        bad = {"status": int(failure)}
    elif failure == "timeout":
        bad = {"timeout": True}
    responses = [{"body": json.dumps(b)} for b in valid_bodies(runner)[:stage]] + [bad]
    budget = gen.CallBudget(4)
    wire = Wire(monkeypatch, responses, budget)
    with pytest.raises(Exception) as caught:  # wrapper SDK varia; categoria exata abaixo é obrigatória
        score(metric(modules, runner, config(res), budget), runner)
    assert len(wire.requests) == budget.calls == stage + 1
    for index, request in enumerate(wire.requests):
        assert_wire(request, runner, index)
    expected = {"category": "invalid_output", "status_code": None, "retryable": False}
    if failure.isdigit():
        expected = {"category": "provider", "status_code": int(failure),
                    "retryable": int(failure) in {429, 503}}
    elif failure == "timeout":
        expected = {"category": "timeout", "status_code": None, "retryable": True}
    if runner in {"precision", "recall"}:
        error = res._sanitize_provider_exception(caught.value)
        assert isinstance(error, res.EvalProviderError)
        diagnostic = str(error)
        actual = {"category": error.category, "status_code": error.status_code, "retryable": error.retryable}
    else:
        actual = gen.classify_eval_exception(caught.value)
        diagnostic = json.dumps(actual)
    assert actual == expected
    captured = capfd.readouterr()
    assert SENTINEL not in diagnostic + captured.out + captured.err + caplog.text


def score_in_ressalvas(res, obj, runner):
    name = "context_precision_with_reference" if runner == "precision" else "context_recall"
    return asyncio.run(res._ascore_case_metrics({name: obj}, user_input="Qual a função da mitocôndria?",
        reference=STATEMENT, retrieved_contexts=[STATEMENT]))


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
def test_T048_C04_zero_budget_blocks_before_http(modules, monkeypatch, runner):
    res, gen = modules
    successful_score(modules, monkeypatch, runner)
    budget = gen.CallBudget(0)
    wire = Wire(monkeypatch, [], budget)
    obj = metric(modules, runner, config(res, max_calls=0), budget)
    if runner in {"precision", "recall"}:
        # Caminho consumidor real de ressalvas: não usar o classificador de geração.
        with pytest.raises(gen.EvalBudgetExceeded, match="orçamento"):
            score_in_ressalvas(res, obj, runner)
    else:
        with pytest.raises(Exception) as caught:
            score(obj, runner)
        assert gen.classify_eval_exception(caught.value) == {
            "category": "budget", "status_code": None, "retryable": False}
    assert wire.requests == [] and budget.calls == 0


@pytest.mark.parametrize("runner", ["precision", "recall"])
def test_T048_C05_budget_is_run_wide_and_admitted_before_io(modules, monkeypatch, runner):
    res, gen = modules
    successful_score(modules, monkeypatch, runner)
    budget = gen.CallBudget(1)
    wire = Wire(monkeypatch, [{"status": 503}], budget)
    obj = metric(modules, runner, config(res, max_calls=1), budget)
    with pytest.raises(res.EvalProviderError) as first:
        score_in_ressalvas(res, obj, runner)
    assert (first.value.category, first.value.status_code, first.value.retryable) == ("provider", 503, True)
    with pytest.raises(gen.EvalBudgetExceeded, match="orçamento"):
        score_in_ressalvas(res, obj, runner)
    assert len(wire.requests) == budget.calls == 1


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
@pytest.mark.parametrize("limit", [3, 5])
def test_T048_C06_candidate_budget_must_match_config(modules, monkeypatch, runner, limit):
    res, gen = modules
    successful_score(modules, monkeypatch, runner)
    budget = gen.CallBudget(limit)
    wire = Wire(monkeypatch, [], budget)
    with pytest.raises(res.EvalConfigError, match="max_calls"):
        metric(modules, runner, config(res), budget)
    assert budget.calls == 0 and wire.requests == []


@pytest.mark.parametrize("field,value", [("max_tokens", 0), ("max_tokens", -1),
    ("max_tokens", True), ("max_calls", -1), ("max_calls", True),
    ("timeout_seconds", 0), ("timeout_seconds", float("inf")), ("endpoint_slug", "")])
def test_T048_C06_invalid_direct_config(modules, monkeypatch, field, value):
    res, gen = modules
    budget = gen.CallBudget(4)
    wire = Wire(monkeypatch, [], budget)
    assert_config(config(res))
    with pytest.raises(res.EvalConfigError, match=field):
        obj = metric(modules, "precision", config(res, **{field: value}), budget)
        score(obj, "precision")
    assert wire.requests == [] and budget.calls == 0


@pytest.mark.parametrize("key,value", BAD_ENV)
def test_T048_C06_from_mapping_rejects_missing_or_invalid_settings(modules, key, value):
    res, _ = modules
    assert_config(res.EvalJudgeConfig.from_mapping(mapping()))
    env = mapping()
    if value is None:
        del env[key]
    else:
        env[key] = value
    with pytest.raises(res.EvalConfigError, match=key):
        res.EvalJudgeConfig.from_mapping(env)


@pytest.mark.parametrize("key,value", BAD_ENV)
def test_T048_C06_real_cli_env_file_rejects_missing_or_invalid_settings(
        modules, monkeypatch, tmp_path, capsys, key, value):
    res, gen = modules
    budget = gen.CallBudget(1)
    wire = Wire(monkeypatch, [], budget)
    path = tmp_path / "isolated.env"
    def write_env(env):
        path.write_text("\n".join(f"{k}={v}" for k, v in env.items()) + "\n", encoding="utf-8")
        path.chmod(0o600)
    write_env(mapping())
    assert_config(res.EvalJudgeConfig.from_env(path))
    # Pré-flight válido não exige calibração nem banco; jamais é score de qualidade.
    assert res.main(["--preflight", "--env-file", str(path)]) == 0
    positive = json.loads(capsys.readouterr().out)
    assert positive["mode"] == "preflight_dry_run" and positive["is_evaluation_score"] is False
    assert positive["manifest"]["judge_model"] == MODEL
    assert positive["manifest"]["judge_config_sha256"] == config(res).config_sha256
    env = mapping()
    if value is None:
        del env[key]
    else:
        env[key] = value
    write_env(env)
    # Entrada real de main/from_env/read_settings, sem substituir parser/preflight/config.
    with pytest.raises(res.EvalConfigError, match=key):
        res.main(["--preflight", "--env-file", str(path)])
    assert wire.requests == [] and budget.calls == 0


def test_T048_C06_zero_calls_is_explicit_valid_mapping(modules):
    res, _ = modules
    env = dict(mapping(), EVAL_JUDGE_MAX_CALLS="0")
    cfg = res.EvalJudgeConfig.from_mapping(env)
    assert cfg.max_calls == 0 and type(cfg.max_calls) is int


def test_T048_C08_fingerprint_covers_route_policy_and_limits_without_secret(modules):
    res, _ = modules
    cfg = config(res)
    payload = cfg.config_payload()
    assert payload["endpoint_slug"] == ENDPOINT and payload["provider_policy"] == POLICY
    for field, value in [("max_tokens", 1024), ("max_calls", 5), ("timeout_seconds", 30),
                         ("endpoint_slug", "another-provider/endpoint")]:
        assert replace(cfg, **{field: value}).config_sha256 != cfg.config_sha256
    assert replace(cfg, api_key="rotated-test-key").config_sha256 == cfg.config_sha256
    assert "test-key-t048" not in json.dumps(payload) + repr(cfg)
    assert cfg.config_sha256 == sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def observe_sol_transport(monkeypatch, gen):
    """Observadores pass-through: nunca substituem cálculo nem resposta de SDK."""
    import litellm
    real_completion, real_admit = litellm.acompletion, gen.CallBudget.admit
    observed = {"calls": [], "admissions": []}

    async def completion(*args, **kwargs):
        # Não guardar chave, prompt ou contexto no diagnóstico do observador.
        observed["calls"].append({k: v for k, v in kwargs.items()
                                  if k not in {"api_key", "messages"}})
        return await real_completion(*args, **kwargs)

    def admit(budget):
        observed["admissions"].append(budget)
        return real_admit(budget)

    monkeypatch.setattr(litellm, "acompletion", completion)
    monkeypatch.setattr(gen.CallBudget, "admit", admit)
    return observed


def sol_metric(modules, runner, budget):
    res, gen = modules
    cfg = res.EvalJudgeConfig.from_mapping({"EVAL_JUDGE_MODEL": SOL, "OPENROUTER_API_KEY": "test-sol"})
    assert cfg.config_sha256 == SOL_SHA
    if runner in {"precision", "recall"}:
        # Assinatura legada, sem budget novo; não aplicar a política DeepSeek ao Sol.
        _, metrics = res.build_ragas_judge_And_metrics(cfg)
        return metrics["context_precision_with_reference" if runner == "precision" else "context_recall"]
    return gen.build_faithfulness_metric(cfg, budget=budget)


def assert_sol_wire(request, runner, stage):
    assert request.url.scheme == "https" and request.url.host == "openrouter.ai"
    assert request.url.path == "/api/v1/chat/completions"
    body = json.loads(request.content)
    assert body["model"] == SOL.removeprefix("openrouter/")
    assert body["temperature"] == 0.0 and body["top_p"] == 1.0 and body["seed"] == 42
    # Ausência é parte do contrato legado; não aceitar null, zero ou defaults novos.
    for key in ("provider", "response_format", "max_tokens", "max_completion_tokens", "models", "route"):
        assert key not in body
    model = output_model(runner, stage)
    original = model.model_json_schema()
    parameters = {k: v for k, v in original.items() if k not in {"title", "description"}}
    parameters["required"] = sorted(original["required"])
    function = {"name": original["title"], "description": original["description"], "parameters": parameters}
    assert body["tools"] == [{"type": "function", "function": function}]
    assert body["tool_choice"] == {"type": "function", "function": {"name": model.__name__}}
    assert request.extensions["timeout"]["read"] == 60


def assert_sol_policy(obj, runner, wire, observed, budget, stages):
    import instructor
    assert obj.llm.client.mode == instructor.Mode.TOOLS
    args = obj.llm.model_args
    assert all(args[k] == v for k, v in {"temperature": 0.0, "top_p": 1.0, "seed": 42}.items())
    assert "max_tokens" not in args and "max_calls" not in args
    if runner == "faithfulness":
        assert args["max_retries"] == 0
        assert budget.calls == len(wire.requests)
        assert observed["admissions"] == [budget] * len(wire.requests)
    else:
        assert "max_retries" not in args
        assert observed["admissions"] == []
    assert len(observed["calls"]) == len(wire.requests) == len(stages)
    for call, request, stage in zip(observed["calls"], wire.requests, stages):
        assert call["num_retries"] == 0 and call["timeout"] == 60 and call["no-log"] is True
        if runner == "faithfulness":
            assert call["max_retries"] == 0
        else:
            assert "max_retries" not in call
        for key in ("provider", "response_format", "max_tokens", "max_calls"):
            assert key not in call
        assert_sol_wire(request, runner, stage)


@pytest.mark.parametrize("runner", ["precision", "recall", "faithfulness"])
def test_T048_C22_N1_sol_legacy_mode_wire_and_budget(modules, monkeypatch, runner):
    _, gen = modules
    observed = observe_sol_transport(monkeypatch, gen)
    budget = gen.CallBudget(4) if runner == "faithfulness" else None
    responses = [{"body": json.dumps(b)} for b in valid_bodies(runner)]
    wire = Wire(monkeypatch, responses, budget, model=SOL, tools=True)
    obj = sol_metric(modules, runner, budget)
    assert score(obj, runner).value == pytest.approx(1.0)
    assert_sol_policy(obj, runner, wire, observed, budget, list(range(len(responses))))


@pytest.mark.parametrize("runner,stage,recover", [
    ("precision", 0, True), ("precision", 0, False),
    ("recall", 0, True), ("recall", 0, False),
    ("faithfulness", 0, False), ("faithfulness", 1, False)])
def test_T048_C22_N1_sol_legacy_instructor_retry_policy(modules, monkeypatch, runner, stage, recover):
    _, gen = modules
    observed = observe_sol_transport(monkeypatch, gen)
    budget = gen.CallBudget(8) if runner == "faithfulness" else None
    valid = valid_bodies(runner)
    # Controle positivo completo antes do estímulo de erro, no mesmo caminho real.
    wire = Wire(monkeypatch, [{"body": json.dumps(b)} for b in valid], budget, model=SOL, tools=True)
    obj = sol_metric(modules, runner, budget)
    assert score(obj, runner).value == pytest.approx(1.0)
    assert_sol_policy(obj, runner, wire, observed, budget, list(range(len(valid))))
    observed["calls"].clear()
    observed["admissions"].clear()
    budget = gen.CallBudget(8) if runner == "faithfulness" else None
    # Instructor 1.17.0 vigente: ressalvas usa default 3 retries (até 4 tentativas).
    # Faithfulness mantém max_retries=0 e não pode consumir a resposta de recuperação.
    prefix = [{"body": json.dumps(b)} for b in valid[:stage]]
    if runner == "faithfulness":
        responses = prefix + [{"body": "{}"}]
    elif recover:
        responses = [{"body": "{}"}, {"body": json.dumps(valid[0])}]
    else:
        responses = [{"body": "{}"}] * 4
    wire = Wire(monkeypatch, responses, budget, model=SOL, tools=True)
    obj = sol_metric(modules, runner, budget)
    if recover and runner != "faithfulness":
        assert score(obj, runner).value == pytest.approx(1.0)
    else:
        from instructor.v2.core.errors import InstructorRetryException
        with pytest.raises(InstructorRetryException) as caught:
            score(obj, runner)
        expected_attempts = 1 if runner == "faithfulness" else 4
        assert caught.value.n_attempts == expected_attempts
        assert gen.classify_eval_exception(caught.value) == {
            "category": "invalid_output", "status_code": None, "retryable": False}
    assert_sol_policy(obj, runner, wire, observed, budget, list(range(stage)) + [stage] * (len(responses) - stage))


def test_T048_C22_N1_sol_faithfulness_keeps_existing_zero_budget_guard(modules, monkeypatch):
    _, gen = modules
    observed = observe_sol_transport(monkeypatch, gen)
    budget = gen.CallBudget(0)
    wire = Wire(monkeypatch, [], budget, model=SOL, tools=True)
    obj = sol_metric(modules, "faithfulness", budget)
    with pytest.raises(Exception) as caught:
        score(obj, "faithfulness")
    assert gen.classify_eval_exception(caught.value) == {
        "category": "budget", "status_code": None, "retryable": False}
    assert budget.calls == 0 and observed["admissions"] == [budget]
    assert observed["calls"] == [] and wire.requests == []


@pytest.mark.parametrize("judge_model", [SOL, "openrouter/test/other-judge"])
def test_T048_C22_new_environment_controls_are_deepseek_only(modules, judge_model):
    res, _ = modules
    plain = {"EVAL_JUDGE_MODEL": judge_model, "OPENROUTER_API_KEY": "test-only"}
    original = res.EvalJudgeConfig.from_mapping(plain)
    extra = dict(plain, **{key: "invalid-for-deepseek" for key in ENV_FIELDS.values()})
    # Preserva o parser genérico vigente: campos exclusivos do candidato não atuam no outro juiz.
    unchanged = res.EvalJudgeConfig.from_mapping(extra)
    assert unchanged.config_payload() == original.config_payload()
    assert unchanged.config_sha256 == original.config_sha256


def historical(res):
    base = json.loads((HIST / "baseline-inicial-v1.0.1.json").read_text())
    calibration = json.loads((HIST / "calibracao-real-v1.0.1.json").read_text())
    thresholds = res.EvalThresholds(approved_by_human=True,
                                  approval_ref=base["manifest"]["thresholds_approval_ref"])
    return base, calibration, thresholds


def test_T048_C08_C09_C10_sol_historical_fingerprint_calibration_and_diff_regression(modules):
    res, _ = modules
    base, calibration, thresholds = historical(res)
    cfg = res.EvalJudgeConfig.from_mapping({"EVAL_JUDGE_MODEL": SOL, "OPENROUTER_API_KEY": "test-sol"})
    # Payload legado byte a byte canônico: nenhum campo novo, nem null/default, para Sol.
    assert cfg.config_payload() == {"adapter": "litellm", "config_version": "ragas-0.4-litellm-instructor-v1",
        "embedding_key": "gemini-embedding-2@3072@fmt-v1", "judge_model": SOL, "provider": "openrouter",
        "provider_model": "openai/gpt-6.1-sol", "seed": 42, "temperature": 0.0, "top_p": 1.0}
    assert cfg.config_sha256 == base["manifest"]["judge_config_sha256"] == SOL_SHA
    assert calibration["manifest"]["judge_config_sha256"] == SOL_SHA
    spec, digest = res.load_dataset_spec()
    admitted = res.validate_calibration_report(calibration, dataset_spec=spec,
        dataset_sha256=digest, judge_config=cfg, thresholds=thresholds)
    assert admitted == (base["manifest"]["calibration_run_id"], base["manifest"]["calibration_manifest_sha256"])
    diff = res.compare_with_baseline(base, deepcopy(base), thresholds=thresholds)
    assert diff["status"] == "Passou" and diff["judge_config_sha256"] == SOL_SHA
    # Recusa só depois de demonstrar que a mesma calibração é válida para Sol.
    with pytest.raises(res.EvalBlockedError, match="judge_model"):
        res.validate_calibration_report(calibration, dataset_spec=spec,
            dataset_sha256=digest, judge_config=config(res), thresholds=thresholds)
    tampered = deepcopy(base)
    tampered["manifest"]["judge_config_sha256"] = "0" * 64
    with pytest.raises(res.EvalBlockedError, match="judge_config_sha256"):
        res.compare_with_baseline(base, tampered, thresholds=thresholds)


TRANSPORT_FIELDS = ["judge_config_sha256", "endpoint_slug", "provider_policy", "max_tokens",
                    "max_calls", "timeout_seconds", "litellm_version", "instructor_version"]


def candidate_report(res):
    # Cópia sintética em memória, schema de manifesto real; nunca salva como baseline.
    base, _, thresholds = historical(res)
    cfg = config(res)
    spec, digest = res.load_dataset_spec()
    base["manifest"] = res.build_evaluation_manifest(dataset_spec=spec, dataset_sha256=digest,
        judge_config=cfg, thresholds=thresholds, thresholds_approval_ref=thresholds.approval_ref,
        calibration_run_id="test-only-calibration", calibration_manifest_sha256="c" * 64).model_dump()
    for key in ("endpoint_slug", "provider_policy", "max_tokens", "max_calls", "timeout_seconds"):
        assert base["manifest"][key] == cfg.config_payload()[key]
    assert base["manifest"]["judge_config_sha256"] == cfg.config_sha256
    return base, thresholds


def mutate(value):
    if isinstance(value, dict):
        return dict(value, zdr=False)
    if isinstance(value, (int, float)):
        return value + 1
    return "different-" + value


@pytest.mark.parametrize("field", TRANSPORT_FIELDS)
@pytest.mark.parametrize("mode", ["different", "missing_both"])
def test_T048_C09_candidate_comparison_positive_then_incompatible_rejected(modules, field, mode):
    res, _ = modules
    base, thresholds = candidate_report(res)
    candidate = deepcopy(base)
    positive = res.compare_with_baseline(base, candidate, thresholds=thresholds)
    assert positive["status"] == "Passou"
    if mode == "different":
        candidate["manifest"][field] = mutate(candidate["manifest"][field])
    else:
        del base["manifest"][field]
        del candidate["manifest"][field]
    with pytest.raises(res.EvalBlockedError, match=field):
        res.compare_with_baseline(base, candidate, thresholds=thresholds)


def faithfulness_report(res, gen):
    # Contrato real do comparador, dados sintéticos exclusivamente neste teste.
    cfg = config(res)
    identity = {k: cfg.config_payload()[k] for k in
                ("endpoint_slug", "provider_policy", "max_tokens", "max_calls", "timeout_seconds")}
    return {"schema": gen.FAITHFULNESS_REPORT_SCHEMA, "run_id": "test-faithfulness",
        "config": dict(identity, judge=cfg.config_payload(), judge_config_sha256=cfg.config_sha256,
            faithfulness_prompt_sha256=gen.compute_faithfulness_prompt_sha256(), prompt_versions={},
            ragas_version=res.pkg_version("ragas"), litellm_version=res.pkg_version("litellm"),
            instructor_version=res.pkg_version("instructor")),
        "artifacts": [{"case_id": "test-case", "chat_turn_id": "test-turn",
            "case_protocol": {"case_id": "test-case", "request_sha256": "a" * 64},
            "models": {"E8": "test-generation", "E10": SOL},
            "embedding_key": cfg.embedding_key, "documents": [], "reranker": {}}],
        "items": [{"chat_turn_id": "test-turn", "status": "scored", "score": 1.0}]}


@pytest.mark.parametrize("field", TRANSPORT_FIELDS)
@pytest.mark.parametrize("mode", ["different", "missing_both"])
def test_T048_C19_faithfulness_comparison_positive_then_incompatible_rejected(modules, field, mode):
    res, gen = modules
    base = faithfulness_report(res, gen)
    candidate = deepcopy(base)
    positive = gen.compare_faithfulness_reports(base, candidate)
    assert positive["cases"]["test-case"]["delta_mean"] == 0
    if mode == "different":
        candidate["config"][field] = mutate(candidate["config"][field])
    else:
        del base["config"][field]
        del candidate["config"][field]
    # Ausência dos campos estruturais já obrigatórios é erro de contrato, não incompatibilidade.
    expected = res.EvalConfigError if mode == "missing_both" and field == "judge_config_sha256" else res.EvalBlockedError
    pattern = "contrato" if expected is res.EvalConfigError else field
    with pytest.raises(expected, match=pattern):
        gen.compare_faithfulness_reports(base, candidate)


@pytest.mark.parametrize("field", ["endpoint_slug", "provider_policy", "max_tokens", "max_calls", "timeout_seconds"])
def test_T048_C19_same_inconsistent_faithfulness_identity_is_rejected(modules, field):
    res, gen = modules
    valid = faithfulness_report(res, gen)
    assert gen.compare_faithfulness_reports(valid, deepcopy(valid))["cases"]["test-case"]["delta_mean"] == 0
    invalid = deepcopy(valid)
    invalid["config"][field] = mutate(invalid["config"][field])
    with pytest.raises(res.EvalBlockedError, match=field):
        gen.compare_faithfulness_reports(invalid, deepcopy(invalid))


def test_T048_C11_preserved_bytes():
    for line in Path(__file__).with_name("preservados.sha256").read_text().splitlines():
        digest, relative = line.split("  ", 1)
        assert sha256((ROOT / relative).read_bytes()).hexdigest() == digest, relative


def test_T048_C13_thresholds_and_original_protocol_are_preserved(modules):
    res, _ = modules
    assert res.EvalThresholds().protocol_thresholds_payload() == {
        "calibration_protocol_version": "ressalvas-calibration-paired-positive-negative-v1",
        "context_precision_with_reference": 0.80, "context_recall": 0.85,
        "min_case_context_precision": 0.65, "min_case_context_recall": 0.75,
        "deterministic_provenance_hit_rate": 1.0,
        "max_negative_control_score": 0.0, "max_allowed_regression_drop": 0.02}
    spec, digest = res.load_dataset_spec()
    assert digest == "8f0d3582ffca643727089879959982f25c87387b56db93fb2a95f1ce339bae8d"
    assert len(spec.cases) == 6
