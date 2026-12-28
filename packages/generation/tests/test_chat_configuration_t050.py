"""T-050: leitor de geração, composições SDK e admissão local."""

import asyncio
import os
import time

import pytest

from training_contracts import Flashcard
from training_generation import GenerationService
from training_generation.chat import ChatFailure, RequestAdmission
from training_generation.cli import parser
from training_generation.settings import ConfiguracaoInvalida, GenerationSettings
from training_llm.retry import turn_budget


@pytest.fixture
def generation_env(tmp_path, monkeypatch, make_env):
    values = make_env(LLM_RETRY_ATTEMPTS=None)
    for key in os.environ.copy():
        if key.startswith(("GENERATION_", "CHAT_", "LLM_", "API_CHAT_", "OPENROUTER_FALLBACK_")):
            monkeypatch.delenv(key)
    for key in (*values, "OPENAI_LOG", "GEMINI_OPENROUTER_FALLBACK_ENABLED"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("LITELLM_LOG", "WARNING")
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    env_file = tmp_path / "chat.env"
    env_file.write_text("".join(f"{key}={value}\n" for key, value in values.items()), encoding="utf-8")
    return env_file


@pytest.mark.parametrize("blank", [None, "", " "], ids=["ausente", "vazio", "espaco"])
def test_t050_generation_reader_and_constructor_defaults(generation_env, monkeypatch, blank):
    if blank is not None:
        for key in ("CHAT_MAX_ITEMS", "CHAT_MAX_INPUT_CHARS", "LLM_TIMEOUT_SECONDS",
                    "CHAT_TURN_TIMEOUT_SECONDS", "GENERATION_E2_MAX_OUTPUT_TOKENS",
                    "GENERATION_E3_MAX_OUTPUT_TOKENS", "GENERATION_E4_MAX_OUTPUT_TOKENS"):
            monkeypatch.setenv(key, blank)
    direct = GenerationSettings(
        prompt_source="offline",
        generation_model="gemini-3.1-flash-lite",
        input_judge_model="gemini/gemini-3.1-flash-lite",
        output_judge_model="openrouter/anthropic/claude-haiku-5.5",
        gemini_api_key="gemini-synthetic",
        openrouter_api_key="router-synthetic",
    )
    for settings in (direct, GenerationSettings.from_env(generation_env)):
        limits = (
            settings.max_items, settings.max_input_chars, settings.timeout_seconds,
            settings.turn_timeout_seconds, settings.e2_max_output_tokens,
            settings.e3_max_output_tokens, settings.e4_max_output_tokens,
        )
        assert limits == (20, 8000, 60.0, 180.0, 512, 1024, 2048)
        assert tuple(map(type, limits)) == (int, int, float, float, int, int, int)
        retry = settings.retry
        assert (retry.attempts, retry.initial_delay, retry.max_delay, retry.jitter) == (3, 1.0, 8.0, 1.0)


def test_t050_generation_env_precedence_and_blank_default(generation_env, monkeypatch):
    with generation_env.open("a", encoding="utf-8") as stream:
        stream.write(
            "CHAT_MAX_ITEMS=7\nCHAT_MAX_INPUT_CHARS=513\n"
            "GENERATION_E2_MAX_OUTPUT_TOKENS=221\nGENERATION_E3_MAX_OUTPUT_TOKENS=332\n"
            "GENERATION_E4_MAX_OUTPUT_TOKENS=443\nGENERATION_E10_MAX_OUTPUT_TOKENS=554\n"
            "GENERATION_MAX_ITEM_OUTPUT_TOKENS=16384\n"
            "LLM_TIMEOUT_SECONDS=21.75\nCHAT_TURN_TIMEOUT_SECONDS=99.25\nLLM_RETRY_ATTEMPTS=5\n"
        )
    for key, value in {
        "CHAT_MAX_INPUT_CHARS": " ", "GENERATION_E4_MAX_OUTPUT_TOKENS": "",
        "GENERATION_E10_MAX_OUTPUT_TOKENS": "555", "API_CHAT_TURN_TIMEOUT_SECONDS": "9",
        "LLM_TIMEOUT_SECONDS": " ", "LLM_RETRY_ATTEMPTS": "6",
    }.items():
        monkeypatch.setenv(key, value)
    settings = GenerationSettings.from_env(generation_env)

    assert (settings.max_items, settings.max_input_chars) == (7, 8000)
    assert (settings.timeout_seconds, settings.turn_timeout_seconds) == (60.0, 99.25)
    assert (settings.e2_max_output_tokens, settings.e3_max_output_tokens,
            settings.e4_max_output_tokens, settings.e10_max_output_tokens,
            settings.max_item_output_tokens) == (221, 332, 2048, 555, 16384)
    assert settings.retry.attempts == 6
    assert settings.retry.initial_delay == 1.0


@pytest.mark.parametrize(
    "key,value",
    [
        ("CHAT_MAX_ITEMS", "1.5"), ("CHAT_MAX_INPUT_CHARS", "nan"),
        ("CHAT_TURN_TIMEOUT_SECONDS", "-1"), ("CHAT_TURN_TIMEOUT_SECONDS", "inf"),
        ("LLM_TIMEOUT_SECONDS", "nan"), ("LLM_TIMEOUT_SECONDS", "inválido"),
        ("GENERATION_E2_MAX_OUTPUT_TOKENS", "1.5"),
        ("GENERATION_E3_MAX_OUTPUT_TOKENS", "1.5"),
        ("GENERATION_E4_MAX_OUTPUT_TOKENS", "1.5"),
        ("GENERATION_E10_MAX_OUTPUT_TOKENS", "1.5"),
        ("GENERATION_MAX_ITEM_OUTPUT_TOKENS", "1.5"),
    ],
)
def test_t050_generation_env_rejects_invalid_values(generation_env, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ConfiguracaoInvalida, match=f"^{key} deve ser (inteiro|número) positivo$"):
        GenerationSettings.from_env(generation_env)


@pytest.mark.parametrize(
    "timeout,expected",
    [(None, 60.0), ("21.75", 21.75), ("", 60.0)],
    ids=["ausente", "fracionario", "vazio"],
)
def test_t050_chat_sends_independent_llm_timeout_to_e2_and_e10(
    generation_env, monkeypatch, fake_litellm, context, timeout, expected,
):
    monkeypatch.setenv("INPUT_JUDGE_MODEL", "openrouter/input-test")
    if timeout is not None:
        monkeypatch.setenv("LLM_TIMEOUT_SECONDS", timeout)
    monkeypatch.setenv("CHAT_TURN_TIMEOUT_SECONDS", "141.5")
    data = GenerationSettings.from_env(generation_env)
    assert data.turn_timeout_seconds == 141.5
    service = GenerationService(data)
    fake_litellm.responses.extend([
        '{"malicioso": false, "motivo": "Pedido de estudo", "categoria": null}',
        '{"vereditos": [{"item_index": 0, "fundamentado": true, "conforme_rubrica": true, "motivo": null}]}',
    ])
    card = Flashcard(
        tipo="flashcard", front="O que a fase clara libera?", back="Oxigênio.", bloom_level="lembrar",
        citations=[{"chunk_ref": "C1", "evidence": "liberando oxigênio"}],
    )

    async def judge():
        with turn_budget(data.turn_timeout_seconds):
            return await service.input_verdict("Gere um flashcard"), await service.judge([card], context)

    input_verdict, output_result = asyncio.run(judge())
    assert input_verdict.malicioso is False
    assert [verdict.item_index for verdict in output_result.vereditos if verdict.fundamentado] == [0]
    assert [(call["model"], call["timeout"]) for call in fake_litellm.calls] == [
        ("openrouter/input-test", expected),
        ("openrouter/anthropic/claude-haiku-5.5", expected),
    ]


CLI_ARGS = ["--owner", "owner", "--session", "session", "--version", "version",
            "--message", "Gere um flashcard", "--calibration", "calibration.json"]


@pytest.mark.parametrize("override,interval", [([], 6), (["--request-interval", "1.25"], 1.25),
                                               (["--request-interval", "0"], 0.0)])
def test_t050_cli_interval_and_explicit_call_budget(override, interval, monkeypatch):
    args = parser().parse_args(CLI_ARGS + ["--max-model-calls", "2"] + override)
    assert args.request_interval == interval
    assert args.max_model_calls == 2
    assert type(args.request_interval) is (float if override else int)
    admission = RequestAdmission(args.request_interval, args.max_model_calls)
    assert RequestAdmission().interval == 6
    delays = []
    monkeypatch.setattr(time, "monotonic", lambda: 100.0)
    monkeypatch.setattr(time, "sleep", delays.append)

    admission.acquire()
    admission.acquire()
    with pytest.raises(ChatFailure, match="Orçamento de chamadas esgotado"):
        admission.acquire()
    assert admission.calls == 2
    assert delays == ([interval] if interval else [])


@pytest.mark.parametrize("value", ["", "inválido"])
def test_t050_cli_rejects_invalid_interval_syntax(value, capsys):
    with pytest.raises(SystemExit) as error:
        parser().parse_args(CLI_ARGS + ["--request-interval", value])
    assert error.value.code == 2
    assert "--request-interval" in capsys.readouterr().err


@pytest.mark.parametrize("value", ["-1", "inf", "nan"])
def test_t050_admission_rejects_invalid_interval(value):
    args = parser().parse_args(CLI_ARGS + ["--request-interval", value])
    with pytest.raises(ValueError, match="Orçamento de chamadas inválido"):
        RequestAdmission(args.request_interval, args.max_model_calls)
