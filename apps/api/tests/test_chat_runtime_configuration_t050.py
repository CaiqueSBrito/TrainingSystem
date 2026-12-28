"""T-050: configuração e composição reais do runtime da API, sem serviços."""

import json
import os
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest
from qdrant_client import models
import qdrant_client

from training_api.chat_runtime import ChatRuntime
from training_api.config import ApiSettings
from training_llm.retry import call_budget, turn_budget


COLLECTION = "gemini-embedding-2@3072@fmt-v1"
CALIBRATION = Path(__file__).resolve().parents[3] / "packages/retrieval/calibration/bge-v1.json"
PAYLOAD_INDEXES = {
    "document_version_id": models.PayloadSchemaType.KEYWORD,
    "owner_id": models.PayloadSchemaType.KEYWORD,
    "chunk_id": models.PayloadSchemaType.KEYWORD,
    "injection_flagged": models.PayloadSchemaType.BOOL,
    "decision_revision": models.PayloadSchemaType.INTEGER,
    "input_sha256": models.PayloadSchemaType.KEYWORD,
}


@pytest.fixture
def runtime_env(tmp_path, monkeypatch):
    values = {
        "APP_POSTGRES_DB": "test_t050", "APP_POSTGRES_USER": "synthetic",
        "APP_POSTGRES_PASSWORD": "synthetic-db-password", "APP_POSTGRES_HOST": "127.0.0.1",
        "API_ATTEMPT_KEY_SECRET": "synthetic-attempt-secret",
        "API_CSRF_SECRET": "synthetic-csrf-secret-for-local-tests",
        "CHAT_RERANKER_CALIBRATION": str(CALIBRATION),
        "PROMPT_SOURCE": "offline", "GENERATION_MODEL": "gemini-3.1-flash-lite",
        "GEMINI_API_KEY": "gemini-synthetic", "OPENROUTER_API_KEY": "router-synthetic",
        "INPUT_JUDGE_MODEL": "gemini/gemini-3.1-flash-lite",
        "OUTPUT_JUDGE_MODEL": "openrouter/anthropic/claude-haiku-5.5",
        "QDRANT_URL": "http://127.0.0.1:6333",
    }
    prefixes = ("APP_POSTGRES_", "API_", "CHAT_", "LLM_", "EMBEDDING_", "QDRANT_",
                "GENERATION_", "LANGFUSE_", "OPENROUTER_FALLBACK_")
    other_keys = {"OPENAI_LOG", "INGESTION_JUDGE_MODEL", "GEMINI_OPENROUTER_FALLBACK_ENABLED"}
    for key in os.environ.copy():
        if key.startswith(prefixes) or key in values or key in other_keys:
            monkeypatch.delenv(key)
    monkeypatch.setenv("LITELLM_LOG", "WARNING")
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", "http://127.0.0.1:18765")
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "false")
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")
    file = tmp_path / "api.env"
    file.write_text("".join(f'{key}="{value}"\n' for key, value in values.items()), encoding="utf-8")
    return file


@pytest.fixture
def collection(monkeypatch):
    class CollectionEndpoint:
        def __init__(self, **kwargs):
            self.timeout = kwargs.get("timeout")

        def collection_exists(self, name):
            assert name == COLLECTION
            return True

        def get_collection(self, name):
            assert name == COLLECTION
            # Perfil persistido da coleção, independente do ambiente do runtime.
            return SimpleNamespace(
                config=SimpleNamespace(
                    params=SimpleNamespace(
                        vectors={"dense": models.VectorParams(size=3072, distance=models.Distance.COSINE)},
                        sparse_vectors={"bm25": models.SparseVectorParams(modifier=models.Modifier.IDF)},
                    ),
                    metadata={"embedding_key": COLLECTION,
                              "bm25": {"model": "qdrant/bm25", "language": "portuguese"}},
                ),
                payload_schema={key: SimpleNamespace(data_type=schema) for key, schema in PAYLOAD_INDEXES.items()},
            )

        def close(self):
            pass

    monkeypatch.setattr(qdrant_client, "QdrantClient", CollectionEndpoint)
    # A CLI importa o pipeline de ingestão, cujo alias do cliente é criado ao importar o módulo.
    from training_ingestion import indexing

    monkeypatch.setattr(indexing, "QdrantClient", CollectionEndpoint)


def test_t050_api_turn_timeout_defaults_keep_integer_type(runtime_env, monkeypatch):
    monkeypatch.setenv("CHAT_TURN_TIMEOUT_SECONDS", "137.5")
    read = ApiSettings.from_env(runtime_env)
    direct = ApiSettings(
        database_url=read.database_url, attempt_key_secret="synthetic-attempt-secret",
        csrf_secret="synthetic-csrf-secret-for-local-tests",
    )
    for settings in (direct, read):
        assert settings.chat_turn_timeout_seconds == 180
        assert type(settings.chat_turn_timeout_seconds) is int


@pytest.mark.parametrize("value", ["", "12.5", "nan", "inválido"])
def test_t050_api_turn_deadline_override_requires_integer(runtime_env, monkeypatch, value):
    monkeypatch.setenv("API_CHAT_TURN_TIMEOUT_SECONDS", value)
    with pytest.raises(ValueError, match="^API_CHAT_TURN_TIMEOUT_SECONDS deve ser um inteiro positivo$"):
        ApiSettings.from_env(runtime_env)


def test_t050_api_turn_deadline_override_requires_positive_value(runtime_env, monkeypatch):
    monkeypatch.setenv("API_CHAT_TURN_TIMEOUT_SECONDS", "0")
    with pytest.raises(ValueError, match="^chat_turn_timeout_seconds deve ser um inteiro positivo$"):
        ApiSettings.from_env(runtime_env)


@pytest.mark.parametrize(
    "overrides,request_timeout,api_deadline,generation_deadline,qdrant_timeout",
    [
        ({}, 60.0, 180, 180.0, 5),
        ({"API_CHAT_TURN_TIMEOUT_SECONDS": "91", "CHAT_TURN_TIMEOUT_SECONDS": "137.5",
          "LLM_TIMEOUT_SECONDS": "23.75", "API_CHAT_QDRANT_TIMEOUT_SECONDS": "7"},
         23.75, 91, 137.5, 7),
    ],
    ids=["defaults", "overrides-independentes"],
)
def test_t050_api_runtime_sends_embedding_timeout_and_keeps_chat_policies_independent(
    runtime_env, collection, monkeypatch, overrides, request_timeout, api_deadline,
    generation_deadline, qdrant_timeout,
):
    for key, value in overrides.items():
        monkeypatch.setenv(key, value)
    replies = []

    def embedding_transport(self, request):
        assert request.url.host == "127.0.0.1" and request.url.port == 18765
        assert request.method == "POST" and request.url.path.endswith("/gemini-embedding-2:batchEmbedContents")
        replies.append((json.loads(request.content), request.extensions["timeout"]["connect"]))
        return httpx.Response(200, json={"embeddings": [{"values": [1.0] + [0.0] * 3071}]})

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", embedding_transport)
    api = ApiSettings.from_env(runtime_env)
    runtime = ChatRuntime(api.database_url, env_file=runtime_env, api_settings=api)
    try:
        chat = runtime.factory(progress=None)
        assert api.chat_turn_timeout_seconds == api_deadline
        assert type(api.chat_turn_timeout_seconds) is int
        assert chat.generation.settings.turn_timeout_seconds == generation_deadline
        assert type(chat.generation.settings.turn_timeout_seconds) is float
        assert chat.index.client.timeout == qdrant_timeout
        assert chat.index.collection_name == COLLECTION
        assert chat.admission.interval == 6
        with turn_budget(120):
            assert chat.model.embed_query("O que é fotossíntese?") == [1.0] + [0.0] * 3071
        assert chat.admission.calls == 1
        assert len(replies) == 1
        payload, sent = replies[0]
        assert [entry["outputDimensionality"] for entry in payload["requests"]] == [3072]
        assert sent == request_timeout
    finally:
        runtime.close()


@pytest.mark.parametrize(
    "key,value",
    [("EMBEDDING_DIM", "1536"), ("EMBEDDING_MODEL", "divergente"),
     ("EMBEDDING_FORMAT_VERSION", "")],
)
def test_ING_IDX_002_t050_api_startup_rejects_mismatched_embedding_profile(
    runtime_env, collection, monkeypatch, key, value,
):
    monkeypatch.setenv(key, value)
    api = ApiSettings.from_env(runtime_env)
    with pytest.raises(ValueError, match="^Chave de embedding incompatível com ADR-0002$"):
        ChatRuntime(api.database_url, env_file=runtime_env, api_settings=api)


@pytest.mark.parametrize(
    "dim,turn_override,expected_deadline",
    [("3072", None, 180.0), ("3072", "137.5", 137.5), ("1536", None, None)],
    ids=["perfil-aprovado", "prazo-cli-fracionario", "perfil-divergente"],
)
def test_ING_IDX_002_t050_cli_admits_only_matching_embedding_before_turn(
    runtime_env, collection, monkeypatch, capsys, dim, turn_override, expected_deadline,
):
    import psycopg
    from training_generation.cli import main

    # O controle positivo avança até a persistência de um turno sem conteúdo.
    # A fronteira do driver encerra a tentativa sem banco nem requisição de modelo.
    database_attempts = []

    def refused_connection(*args, **kwargs):
        with call_budget(1) as budget:
            database_attempts.append((kwargs["dbname"], budget.remaining()))
        raise psycopg.OperationalError("Banco indisponível no teste")

    monkeypatch.setattr(psycopg, "connect", refused_connection)
    monkeypatch.setenv("EMBEDDING_DIM", dim)
    monkeypatch.setenv("API_CHAT_TURN_TIMEOUT_SECONDS", "91")
    if turn_override is not None:
        monkeypatch.setenv("CHAT_TURN_TIMEOUT_SECONDS", turn_override)
    result = main([
        "--owner", "owner", "--session", "session", "--version", "version",
        "--message", " ", "--calibration", str(CALIBRATION),
        "--env-file", str(runtime_env),
    ])
    captured = capsys.readouterr()
    if expected_deadline is not None:
        assert result == 1
        assert json.loads(captured.out)["status"] == "erro"
        assert database_attempts
        for database, remaining in database_attempts:
            assert database == "test_t050"
            assert expected_deadline - 5 < remaining <= expected_deadline
    else:
        assert result == 2
        assert captured.out == ""
        assert database_attempts == []
        assert json.loads(captured.err) == {
            "status": "erro", "mensagem": "Configuração ou infraestrutura indisponível.",
        }
