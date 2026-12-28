"""T-050: paridade de ModelSettings e RetryPolicy nas entradas reais."""

import os
from types import SimpleNamespace

import pytest

from training_llm import GeminiModels, ModelSettings
from training_llm.retry import RetryPolicy, turn_budget


MODEL_KEYS = {
    "GEMINI_API_KEY", "OPENROUTER_API_KEY", "EMBEDDING_MODEL", "EMBEDDING_DIM",
    "EMBEDDING_FORMAT_VERSION", "INGESTION_JUDGE_MODEL", "INPUT_JUDGE_MODEL",
    "QDRANT_URL", "QDRANT_API_KEY", "LLM_TIMEOUT_SECONDS", "OPENAI_LOG",
}


@pytest.fixture
def env_file(tmp_path, monkeypatch):
    for key in os.environ.copy():
        if key in MODEL_KEYS or key.startswith("LLM_RETRY_"):
            monkeypatch.delenv(key)
    monkeypatch.setenv("LITELLM_LOG", "WARNING")
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    return tmp_path / "models.env"


def test_t050_model_defaults_in_constructor_and_env(env_file):
    expected = ("", "gemini-embedding-2", 3072, "fmt-v1", "", "",
                "http://localhost:6333", None, 60.0)
    for settings in (ModelSettings(), ModelSettings.from_env(env_file)):
        values = (settings.api_key, settings.embedding_model, settings.embedding_dim,
                  settings.format_version, settings.judge_model, settings.openrouter_api_key,
                  settings.qdrant_url, settings.qdrant_api_key, settings.timeout_seconds)
        assert values == expected
        assert type(settings.embedding_dim) is int
        assert type(settings.timeout_seconds) is float
        assert settings.embedding_key == "gemini-embedding-2@3072@fmt-v1"
        assert settings.retry == RetryPolicy(3, 1.0, 8.0, 1.0)


def test_t050_model_env_process_overrides_only_its_file_keys(env_file, monkeypatch):
    env_file.write_text(
        "GEMINI_API_KEY=gemini-synthetic\nOPENROUTER_API_KEY=router-synthetic\n"
        "EMBEDDING_MODEL=synthetic-model\nEMBEDDING_DIM=1536\nEMBEDDING_FORMAT_VERSION=fmt-test\n"
        "QDRANT_URL=http://127.0.0.1:6334\nQDRANT_API_KEY=qdrant-synthetic\n"
        "LLM_TIMEOUT_SECONDS=17.25\nLLM_RETRY_ATTEMPTS=4\nLLM_RETRY_MAX_DELAY=9.25\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("EMBEDDING_DIM", "2048")
    monkeypatch.setenv("QDRANT_API_KEY", "")
    monkeypatch.setenv("LLM_RETRY_ATTEMPTS", "6")
    settings = ModelSettings.from_env(env_file)

    assert settings.embedding_key == "synthetic-model@2048@fmt-test"
    assert settings.embedding_dim == 2048 and type(settings.embedding_dim) is int
    assert settings.timeout_seconds == 17.25 and type(settings.timeout_seconds) is float
    assert settings.qdrant_url == "http://127.0.0.1:6334"
    assert settings.qdrant_api_key is None
    assert (settings.api_key, settings.openrouter_api_key) == ("gemini-synthetic", "router-synthetic")
    assert settings.retry == RetryPolicy(6, 1.0, 9.25, 1.0)


@pytest.mark.parametrize(
    "ingestion,input_judge,expected",
    [
        (None, "gemini/input-test", "gemini/input-test"),
        ("", "gemini/input-test", "gemini/input-test"),
        (" ", "gemini/input-test", " "),
        ("openrouter/ingestion-test", "gemini/input-test", "openrouter/ingestion-test"),
        (None, "", ""),
    ],
)
def test_t050_ingestion_judge_key_precedence(env_file, monkeypatch, ingestion, input_judge, expected):
    if ingestion is not None:
        monkeypatch.setenv("INGESTION_JUDGE_MODEL", ingestion)
    monkeypatch.setenv("INPUT_JUDGE_MODEL", input_judge)
    assert ModelSettings.from_env(env_file).judge_model == expected


def test_t050_explicit_empty_model_strings_are_preserved(env_file, monkeypatch):
    env_file.write_text("GEMINI_API_KEY=gemini-synthetic\nOPENROUTER_API_KEY=router-synthetic\n",
                        encoding="utf-8")
    for key in ("GEMINI_API_KEY", "OPENROUTER_API_KEY", "EMBEDDING_MODEL",
                "EMBEDDING_FORMAT_VERSION", "QDRANT_URL"):
        monkeypatch.setenv(key, "")
    settings = ModelSettings.from_env(env_file)
    assert (settings.api_key, settings.openrouter_api_key) == ("", "")
    assert settings.embedding_key == "@3072@"
    assert settings.qdrant_url == ""


@pytest.mark.parametrize(
    "key,value,message",
    [
        ("EMBEDDING_DIM", "", "invalid literal for int"),
        ("EMBEDDING_DIM", "1.5", "invalid literal for int"),
        ("LLM_TIMEOUT_SECONDS", "", "could not convert string to float"),
        ("LLM_TIMEOUT_SECONDS", "ambíguo", "could not convert string to float"),
        ("LLM_TIMEOUT_SECONDS", "0", "LLM_TIMEOUT_SECONDS deve ser finito e positivo"),
        ("LLM_TIMEOUT_SECONDS", "nan", "LLM_TIMEOUT_SECONDS deve ser finito e positivo"),
        ("LLM_TIMEOUT_SECONDS", "inf", "LLM_TIMEOUT_SECONDS deve ser finito e positivo"),
    ],
)
def test_t050_invalid_model_env_preserves_error(env_file, monkeypatch, key, value, message):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=message):
        ModelSettings.from_env(env_file)


@pytest.mark.parametrize("value", [0.0, -1.0, float("inf"), float("nan")])
def test_t050_invalid_model_timeout_in_constructor(value):
    with pytest.raises(ValueError, match="LLM_TIMEOUT_SECONDS deve ser finito e positivo"):
        ModelSettings(timeout_seconds=value)


@pytest.mark.parametrize(
    "mapping,expected",
    [
        ({}, (3, 1.0, 8.0, 1.0)),
        ({"LLM_RETRY_ATTEMPTS": "1"}, (1, 1.0, 8.0, 1.0)),
        ({"LLM_RETRY_ATTEMPTS": "10"}, (10, 1.0, 8.0, 1.0)),
        ({"LLM_RETRY_INITIAL_DELAY": "8"}, (3, 8.0, 8.0, 1.0)),
        ({"LLM_RETRY_MAX_DELAY": "9.5"}, (3, 1.0, 9.5, 1.0)),
        ({"LLM_RETRY_JITTER": "0.25"}, (3, 1.0, 8.0, 0.25)),
    ],
)
def test_t050_retry_override_preserves_other_fields_and_types(mapping, expected):
    for policy in (RetryPolicy(*expected) if mapping else RetryPolicy(), RetryPolicy.from_mapping(mapping)):
        fields = (policy.attempts, policy.initial_delay, policy.max_delay, policy.jitter)
        assert fields == expected
        assert tuple(map(type, fields)) == (int, float, float, float)


@pytest.mark.parametrize(
    "key,value",
    [
        ("LLM_RETRY_ATTEMPTS", ""), ("LLM_RETRY_ATTEMPTS", "11"),
        ("LLM_RETRY_ATTEMPTS", "3.0"), ("LLM_RETRY_INITIAL_DELAY", ""),
        ("LLM_RETRY_INITIAL_DELAY", "8.01"), ("LLM_RETRY_MAX_DELAY", ""),
        ("LLM_RETRY_MAX_DELAY", "0.99"), ("LLM_RETRY_JITTER", ""),
        ("LLM_RETRY_JITTER", "inf"),
    ],
)
def test_t050_invalid_retry_override_has_normalized_error(key, value):
    with pytest.raises(ValueError, match="^Configuração LLM_RETRY inválida$"):
        RetryPolicy.from_mapping({key: value})


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"attempts": True}, "LLM_RETRY_ATTEMPTS deve estar entre 1 e 10"),
        ({"jitter": 0.0}, "Esperas e jitter de retry devem ser finitos e positivos"),
        ({"initial_delay": 9.0}, "LLM_RETRY_INITIAL_DELAY deve ser <= LLM_RETRY_MAX_DELAY"),
    ],
)
def test_t050_invalid_retry_constructor_keeps_specific_error(kwargs, message):
    with pytest.raises(ValueError, match=message):
        RetryPolicy(**kwargs)


@pytest.mark.parametrize("override,expected", [("", 60.0), ("LLM_TIMEOUT_SECONDS=21.75\n", 21.75)])
def test_t050_ingestion_judge_sends_per_call_timeout(env_file, monkeypatch, override, expected):
    import litellm

    received = []

    def completion(**kwargs):
        received.append(kwargs["timeout"])
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(
            content='{"injection": false, "reason": "Texto de estudo"}',
        ))])

    monkeypatch.setattr(litellm, "completion", completion)
    env_file.write_text(
        "GEMINI_API_KEY=gemini-synthetic\nOPENROUTER_API_KEY=router-synthetic\n"
        "INGESTION_JUDGE_MODEL=openrouter/ingestion-test\n" + override,
        encoding="utf-8",
    )
    models = GeminiModels(ModelSettings.from_env(env_file))
    try:
        # O prazo do turno é maior e o timeout da tentativa chega ao transporte.
        with turn_budget(120):
            verdict = models.judge_injection("Texto de estudo")
        assert verdict.injection is False and verdict.reason == "Texto de estudo"
        assert received == [expected] and type(received[0]) is float
    finally:
        models.client.close()
