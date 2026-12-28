"""RAG-RES-001/002: proposta G3, NÃO executada nem aprovada.

SDKs, ADK, contratos e GenerationService reais; dublê HTTP só neste arquivo.
Extensão .py.proposed e localização fora de testpaths impedem coleta padrão.
Não importar fixtures/casos congelados da T-039/T-045; não ler .env real.
"""

import asyncio
import copy
import hashlib
import json
import logging
import socket
import threading
import time
from collections import Counter, deque
from contextvars import ContextVar
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from types import SimpleNamespace

import pytest


MODEL = "gemini-3.1-flash-lite"
ROUTER_MODEL = "openrouter/google/" + MODEL
GEMINI_KEY = "test-t049-gemini-private"
ROUTER_KEY = "test-t049-router-private"
PROMPT = "PEDIDO-PRIVADO-T049: estudar membrana"
DOCUMENT = "DOCUMENTO-PRIVADO-T049: a membrana controla a entrada."
PROVIDER_ERROR = "ERRO-PRIVADO-T049 com sk-ficticio e documento"
CALL_MARKER = "CHAMADA-TECNICA-T049-"
PLAN = {"objetivos": ["Explicar a membrana"], "bloom_level": "compreender",
        "consultas": ["membrana celular"]}
STAGES = ("E2", "E3", "E4", "E8_flashcard", "E8_question")


def classification(kind="flashcard"):
    return {"intencao": "gerar_flashcards" if kind == "flashcard" else "gerar_questionario",
            "modo": "cobertura", "escopo": "membrana"}


def item(kind="flashcard"):
    common = {"tipo": kind, "bloom_level": "lembrar",
              "citations": [{"chunk_ref": "C1", "evidence": "a membrana controla a entrada"}]}
    if kind == "flashcard":
        return common | {"front": "O que controla a entrada?", "back": "A membrana."}
    return common | {"stem": "O que controla a entrada?", "options": ["Membrana", "Núcleo"],
                     "correct_index": 0, "explanation": "A membrana controla a entrada."}


def valid_value(stage):
    if stage == "E2":
        return {"malicioso": False, "categoria": None, "motivo": "Pedido de estudo"}
    if stage == "E3":
        return classification()
    if stage == "E4":
        return copy.deepcopy(PLAN)
    return {"itens": [item(stage.split("_")[1])]}


def reply(code=200, *, value=None, finish="STOP", delay=0):
    return {"code": code, "value": value, "finish": finish, "delay": delay}


def payload_fingerprint(payload):
    # Somente correlação no harness, sem reter conteúdo na chave comparada.
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


@pytest.fixture
def wire(monkeypatch):
    """Dois endpoints locais, captura de wire e bloqueio de qualquer outro destino.

    Scripts repetem a última resposta: retries invisíveis continuam observáveis,
    em vez de um deque vazio mascarar o excesso com exceção do harness.
    """
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    monkeypatch.setenv("LITELLM_LOG", "WARNING")
    for key, value in (("GEMINI_API_KEY", GEMINI_KEY), ("GOOGLE_API_KEY", GEMINI_KEY),
                       ("OPENROUTER_API_KEY", ROUTER_KEY)):
        monkeypatch.setenv(key, value)
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy",
                "GOOGLE_APPLICATION_CREDENTIALS", "GOOGLE_GENAI_USE_VERTEXAI"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    state = SimpleNamespace(requests=[], denied=[], stage="E3", lock=threading.Lock(),
                            call_scripts={}, transport_observations=[],
                            scripts={"primary": deque([reply(503)]),
                                     "fallback": deque([reply()])})

    def handler(route):
        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                serialized = json.dumps(payload, ensure_ascii=False)
                matched = [key for key in state.call_scripts if CALL_MARKER + key in serialized]
                assert len(matched) <= 1, "Marcador de chamada ambíguo no payload"
                call_key = matched[0] if matched else None
                with state.lock:
                    call = state.call_scripts[call_key] if call_key else None
                    queue = call[route] if call else state.scripts[route]
                    result = copy.deepcopy(queue.popleft() if len(queue) > 1 else queue[0])
                    state.requests.append({"route": route, "path": self.path, "body": payload,
                                           "headers": dict(self.headers), "time": time.monotonic(),
                                           "status": result["code"], "call_key": call_key,
                                           "payload_sha256": payload_fingerprint(payload)})
                    stage = call["stage"] if call else state.stage
                time.sleep(result["delay"])
                code = result["code"]
                if code != 200:
                    status = {400: "INVALID_ARGUMENT", 401: "UNAUTHENTICATED",
                              403: "PERMISSION_DENIED", 404: "NOT_FOUND", 429: "RESOURCE_EXHAUSTED",
                              500: "INTERNAL", 503: "UNAVAILABLE", 504: "DEADLINE_EXCEEDED"}.get(code, "UNKNOWN")
                    data = {"error": {"code": code, "status": status, "message": PROVIDER_ERROR,
                                      "type": "server_error"}}
                else:
                    value = valid_value(stage) if result["value"] is None else result["value"]
                    text = value if isinstance(value, str) else json.dumps(value)
                    if route == "primary":
                        data = {"candidates": [{"content": {"role": "model", "parts": [{"text": text}]},
                                                "finishReason": result["finish"]}],
                                "usageMetadata": {"promptTokenCount": 1, "candidatesTokenCount": 1,
                                                  "totalTokenCount": 2}}
                    else:
                        finish = {"STOP": "stop", "MAX_TOKENS": "length", "SAFETY": "content_filter"}.get(
                            result["finish"], result["finish"])
                        data = {"id": "t049-local", "object": "chat.completion",
                                "model": "google/" + MODEL,
                                "choices": [{"index": 0, "message": {"role": "assistant", "content": text},
                                             "finish_reason": finish}],
                                "usage": {"prompt_tokens": 1, "completion_tokens": 1, "total_tokens": 2}}
                body = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Retry-After", "0")
                self.end_headers()
                try:
                    self.wfile.write(body)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args):
                pass
        return Handler

    servers = {route: ThreadingHTTPServer(("127.0.0.1", 0), handler(route))
               for route in ("primary", "fallback")}
    for server in servers.values():
        threading.Thread(target=server.serve_forever, daemon=True).start()
    ports = {server.server_port for server in servers.values()}
    state.route_ports = {server.server_port: route for route, server in servers.items()}
    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex
    original_dns = socket.getaddrinfo

    def permit(address):
        allowed = isinstance(address, tuple) and address[0] in ("127.0.0.1", "localhost") and address[1] in ports
        if not allowed:
            state.denied.append("destination_blocked")
            raise AssertionError("T-049: conexão externa proibida")

    def connect(sock, address):
        permit(address)
        return original_connect(sock, address)

    def connect_ex(sock, address):
        permit(address)
        return original_connect_ex(sock, address)

    def getaddrinfo(host, *args, **kwargs):
        if host not in ("127.0.0.1", "localhost", b"127.0.0.1", b"localhost"):
            state.denied.append("dns_blocked")
            raise AssertionError("T-049: DNS externo proibido")
        return original_dns(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    monkeypatch.setenv("GOOGLE_GEMINI_BASE_URL", f"http://127.0.0.1:{servers['primary'].server_port}")
    monkeypatch.setenv("GEMINI_API_BASE", f"http://127.0.0.1:{servers['primary'].server_port}")
    monkeypatch.setenv("OPENROUTER_API_BASE", f"http://127.0.0.1:{servers['fallback'].server_port}/v1")
    # Neutralizar defaults globais de SDK que têm precedência sobre o ambiente.
    # Imports só após guarda de DNS/socket e flag do mapa de custos local.
    try:
        import litellm
        from google.genai import _base_url
        monkeypatch.setattr(litellm, "api_base", None)
        monkeypatch.setattr(litellm, "api_key", None)
        monkeypatch.setattr(_base_url, "_default_base_gemini_url", None)
        monkeypatch.setattr(_base_url, "_default_base_vertex_url", None)
        yield state
    finally:
        for server in servers.values():
            server.shutdown()
            server.server_close()
        assert state.denied == [], "Um SDK tentou sair do transporte isolado"


@pytest.fixture
def observed_http(wire, monkeypatch):
    """Observador externo: delega o transporte real sem alterar timeout/budget.

    Lê o contexto que chegou à fronteira HTTP; não substitui controlador,
    geração, relógio, orçamento ou cálculo do timeout da aplicação.
    """
    import httpx
    from litellm.llms.custom_httpx.aiohttp_transport import LiteLLMAiohttpTransport
    from opentelemetry import trace
    from training_llm.retry import _CURRENT
    # Deduplicação só da mesma Request aninhada na mesma task, nunca por
    # URL/body: retries sequenciais idênticos devem contar separadamente.
    active = ContextVar("t049_observed_active_requests", default=frozenset())

    def observer(original, backend):
        async def observe(transport, request):
            identity = id(request)
            if identity in active.get():
                return await original(transport, request)
            token = active.set(active.get() | {identity})
            try:
                budget = _CURRENT.get()
                assert budget is not None, "Tentativa HTTP fora do orçamento da chamada"
                text = request.content.decode()
                keys = [key for key in wire.call_scripts if CALL_MARKER + key in text]
                assert len(keys) <= 1
                context = trace.get_current_span().get_span_context()
                record = {"backend": backend, "route": wire.route_ports[request.url.port],
                          "call_key": keys[0] if keys else None,
                          "payload_sha256": payload_fingerprint(json.loads(text)),
                          "deadline": budget.deadline, "request_timeout": budget.request_timeout,
                          "remaining": budget.remaining(), "time": time.monotonic(),
                          "timeouts": dict(request.extensions.get("timeout", {})),
                          "trace_id": context.trace_id, "status": None}
                wire.transport_observations.append(record)
                response = await original(transport, request)
                record["status"] = response.status_code
                return response
            finally:
                active.reset(token)
        return observe

    # Sem DISABLE_AIOHTTP_TRANSPORT, seleção de backend, client substituído
    # ou override de fábrica: cada classe continua executando seu método real.
    for cls, backend in ((httpx.AsyncHTTPTransport, "httpx"),
                         (LiteLLMAiohttpTransport, "litellm_aiohttp")):
        original = cls.handle_async_request
        monkeypatch.setattr(cls, "handle_async_request", observer(original, backend))
    try:
        yield wire.transport_observations
    finally:
        # Verificação independente pelo servidor: captura ausente, duplicada ou
        # retry escondido dentro do transporte não pode satisfazer um caso.
        def signature(row):
            return row["route"], row["call_key"], row["payload_sha256"]
        observed = Counter(signature(row) for row in wire.transport_observations)
        received = Counter(signature(row) for row in wire.requests)
        assert observed == received, (
            "Cobertura do observador diverge do servidor (omissão/duplicação/retry oculto)",
            {"observado_sem_envio": observed - received, "envio_sem_observacao": received - observed})


def make_service(wire, *, attempts=3, enabled=True, provider=None, **overrides):
    from training_generation import GenerationService, GenerationSettings
    values = {"PROMPT_SOURCE": "offline", "GEMINI_API_KEY": GEMINI_KEY,
              "OPENROUTER_API_KEY": ROUTER_KEY, "GENERATION_MODEL": MODEL,
              "INPUT_JUDGE_MODEL": "gemini/" + MODEL,
              "OUTPUT_JUDGE_MODEL": "openrouter/anthropic/claude-haiku-5.5",
              "LLM_RETRY_ATTEMPTS": str(attempts), "LLM_RETRY_INITIAL_DELAY": "0.01",
              "LLM_RETRY_MAX_DELAY": "0.02", "LLM_RETRY_JITTER": "0.001",
              "GEMINI_OPENROUTER_FALLBACK_ENABLED": str(enabled).lower(),
              "OPENROUTER_FALLBACK_DATA_COLLECTION": "deny",
              "OPENROUTER_FALLBACK_REQUIRE_ZDR": "true",
              "OPENROUTER_FALLBACK_ALLOW_PROVIDERS": "google-vertex/global"}
    values.update(overrides)
    if enabled is None:
        values.pop("GEMINI_OPENROUTER_FALLBACK_ENABLED")
    settings = GenerationSettings.from_mapping(values)
    return GenerationService(settings, tracer_provider=provider)


async def invoke(service, wire, stage, *, repair=False, call_key=None):
    from training_contracts import Classification, ContextChunk, NumberedContext, SearchPlan, MotivoRejeicao
    from training_generation.agents import RepairItem
    wire.stage = stage
    prompt = PROMPT + (" " + CALL_MARKER + call_key if call_key else "")
    if stage == "E2":
        return await service.input_verdict(prompt)
    if stage == "E3":
        return await service.classify(prompt)
    kind = "question" if stage == "E8_question" else "flashcard"
    cls = Classification.model_validate(classification(kind))
    if stage == "E4":
        return await service.plan(prompt, cls)
    context = NumberedContext(chunks=[ContextChunk(ref="C1", chunk_id="t049-local-chunk", page=1,
                                                  section_path=["1"], text=DOCUMENT)])
    repairs = [RepairItem(item=item(kind), motivo=MotivoRejeicao.REPROVADO_NO_JUIZ_DE_SAIDA)] if repair else None
    return await service.generate(prompt, cls, SearchPlan.model_validate(PLAN), context, 1,
                                  repair_items=repairs, item_type=kind)


def configure(wire, *, primary, fallback=None):
    wire.scripts["primary"] = deque(primary)
    if fallback is not None:
        wire.scripts["fallback"] = deque(fallback)


def routes(wire):
    return [request["route"] for request in wire.requests]


def assert_valid(stage, result):
    from training_contracts import InputVerdict, Classification, SearchPlan, validar_item
    if stage == "E2":
        assert result == InputVerdict.model_validate(valid_value(stage))
    elif stage == "E3":
        assert result == Classification.model_validate(valid_value(stage))
    elif stage == "E4":
        assert result == SearchPlan.model_validate(PLAN)
    else:
        expected = item(stage.split("_")[1])
        assert result.itens == [expected]
        assert validar_item(result.itens[0]).model_dump(mode="json") == expected


def assert_strict(schema):
    if isinstance(schema, dict):
        if schema.get("type") == "object" and "properties" in schema:
            assert schema.get("additionalProperties") is False
            assert set(schema["required"]) == set(schema["properties"])
        for child in schema.values():
            assert_strict(child)
    elif isinstance(schema, list):
        for child in schema:
            assert_strict(child)


def wire_entry(mapping, *aliases):
    """Aliases enumerados do wire; nenhum default nem escolha silenciosa."""
    present = [key for key in aliases if key in mapping]
    assert len(present) == 1, ("Campo obrigatório ausente ou aliases ambíguos no wire", aliases, present)
    key = present[0]
    return key, mapping[key]


def wire_field(mapping, *aliases):
    return wire_entry(mapping, *aliases)[1]


def contract_schema(stage):
    """Fonte canônica, não o schema capturado nem a conversão do SDK testado."""
    from training_contracts import InputVerdict, Classification, SearchPlan
    from training_generation.agents import gemini_response_schema, generation_response_schema
    if stage.startswith("E8"):
        return generation_response_schema(stage.split("_")[1])
    model = {"E2": InputVerdict, "E3": Classification, "E4": SearchPlan}[stage]
    return model.model_json_schema() if stage == "E2" else gemini_response_schema(model)


def strict_contract(schema):
    """Derivação independente da variante estrita a partir do mesmo contrato."""
    if isinstance(schema, list):
        return [strict_contract(node) for node in schema]
    if not isinstance(schema, dict):
        return schema
    result = {key: strict_contract(value) for key, value in schema.items()
              if key not in {"default", "examples", "discriminator"}}
    if result.get("type", "").lower() == "object" and "properties" in result:
        result["required"] = list(result["properties"])
        result["additionalProperties"] = False
    return result


def structural_schema(schema, *, expand_refs):
    """Compara todas as restrições, normalizando só representações equivalentes.

    Primária Gemini pode inlinear refs, representar null por nullable e const
    por enum. Secundária deve manter também a estrutura de $ref/$defs.
    Não descarta required, items, limites, enum, tipos nem chaves desconhecidas.
    """
    aliases = {"any_of": "anyOf", "min_items": "minItems", "max_items": "maxItems",
               "min_length": "minLength", "max_length": "maxLength",
               "additional_properties": "additionalProperties"}
    annotations = {"title", "description", "default", "examples", "propertyOrdering", "property_ordering"}

    def visit(node, chain=()):
        if isinstance(node, list):
            return [visit(value, chain) for value in node]
        if not isinstance(node, dict):
            return node
        normalized = {}
        for key, value in node.items():
            canonical_key = aliases.get(key, key)
            assert canonical_key not in normalized, "Aliases de schema duplicados/ambíguos"
            normalized[canonical_key] = value
        node = normalized
        if "$ref" in node:
            ref = node["$ref"]
            assert isinstance(ref, str) and ref.startswith("#/"), "Referência externa inesperada"
            target = schema
            for part in ref[2:].split("/"):
                name = part.replace("~1", "/").replace("~0", "~")
                assert isinstance(target, dict) and name in target, "Referência local de schema não resolvida"
                target = target[name]
            assert isinstance(target, dict) and ref not in chain, "Referência inválida/cíclica"
            if expand_refs:
                return visit({**target, **{k: v for k, v in node.items() if k != "$ref"}}, chain + (ref,))
        result = {}
        for key, value in node.items():
            if key in annotations or (key == "$defs" and expand_refs) or key == "nullable":
                continue
            if key == "type":
                result[key] = value.lower() if isinstance(value, str) else sorted(v.lower() for v in value)
            elif key in {"properties", "$defs"}:
                # Nomes dos campos/defs não são palavras-chave de schema.
                result[key] = {name: visit(child, chain) for name, child in value.items()}
            elif key == "const":
                result["enum"] = [value]
            elif key in {"enum", "required"}:
                result[key] = sorted(value, key=lambda v: json.dumps(v, sort_keys=True))
            else:
                result[key] = visit(value, chain)
        if node.get("nullable"):
            result = {"anyOf": [result, {"type": "null"}]}
        if "anyOf" in result:
            # Ordenação dos ramos não altera a semântica da união.
            result["anyOf"] = sorted(result["anyOf"], key=lambda v: json.dumps(v, sort_keys=True))
        return result

    return visit(schema)


def assert_wire_schemas(primary_config, secondary_format, stage):
    canonical = contract_schema(stage)
    strict = strict_contract(canonical)
    primary_expected = strict if stage == "E2" else canonical
    schema_key, primary_schema = wire_entry(primary_config, "responseJsonSchema", "response_json_schema",
                                           "responseSchema", "response_schema")
    # responseSchema do GenAI não suporta additionalProperties; responseJsonSchema sim.
    if schema_key in {"responseSchema", "response_schema"} and stage == "E2":
        def supported(node):
            if isinstance(node, dict):
                return {k: supported(v) for k, v in node.items()
                        if k not in {"additionalProperties", "examples", "discriminator"}}
            return [supported(v) for v in node] if isinstance(node, list) else node
        primary_expected = supported(primary_expected)
    assert structural_schema(primary_schema, expand_refs=True) == structural_schema(
        primary_expected, expand_refs=True), "Schema primário diverge do contrato, inclusive campos aninhados"
    assert secondary_format["type"] == "json_schema"
    assert secondary_format["json_schema"]["strict"] is True
    actual = secondary_format["json_schema"]["schema"]
    assert_strict(actual)
    assert structural_schema(actual, expand_refs=False) == structural_schema(strict, expand_refs=False), (
        "Schema secundário diverge da variante estrita do contrato (required/items/refs/restrições)")


@pytest.mark.parametrize("backend", ["httpx", "litellm_aiohttp"])
@pytest.mark.parametrize("code", [200, 503])
@pytest.mark.parametrize("count", [1, 2])
def test_H1_harness_observes_real_backends_success_and_failure_once_per_send(wire, observed_http, backend, code, count):
    """Canário do harness, separado dos casos do produto: ambos os backends reais.

    Não injeta cliente em GenerationService nem muda seleção do LiteLLM. Dois
    envios idênticos sequenciais devem produzir DUAS observações, não uma.
    """
    import httpx
    import aiohttp
    from litellm.llms.custom_httpx.aiohttp_transport import LiteLLMAiohttpTransport
    from training_llm.retry import turn_budget, call_budget
    configure(wire, primary=[reply(code)])
    port = next(port for port, route in wire.route_ports.items() if route == "primary")

    async def send(transport):
        async with httpx.AsyncClient(transport=transport, timeout=1) as client:
            return [await client.post(f"http://127.0.0.1:{port}/t049-harness-canary", json={"canary": "H1"})
                    for _ in range(count)]

    async def execute():
        with turn_budget(2), call_budget(1):
            if backend == "httpx":
                return await send(httpx.AsyncHTTPTransport(retries=0))
            async with aiohttp.ClientSession() as session:
                return await send(LiteLLMAiohttpTransport(client=session, owns_session=False))

    responses = asyncio.run(execute())
    assert len(wire.requests) == len(observed_http) == len(responses) == count
    assert [row["backend"] for row in observed_http] == [backend] * count
    assert [row["status"] for row in observed_http] == [code] * count
    for response in responses:
        assert response.status_code == code and response.is_error is (code == 503)
        value = response.json()
        if code == 200:
            assert json.loads(value["candidates"][0]["content"]["parts"][0]["text"]) == classification()
        else:
            assert value["error"]["code"] == 503


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("spelling", ["snake_case", "camelCase"])
def test_H2_harness_accepts_only_equivalent_schema_aliases(stage, spelling):
    """Canário positivo de nomenclatura; o caso F01 continua lendo o wire real."""
    canonical = contract_schema(stage)
    strict = strict_contract(canonical)
    key = ("response_json_schema" if spelling == "snake_case" else "responseJsonSchema") if stage == "E2" else (
        "response_schema" if spelling == "snake_case" else "responseSchema")
    primary = {key: copy.deepcopy(strict if stage == "E2" else canonical)}
    secondary = {"type": "json_schema", "json_schema": {"strict": True, "schema": copy.deepcopy(strict)}}
    assert_wire_schemas(primary, secondary, stage)
    # Nem grafias simultâneas nem ausência de schema podem virar sucesso.
    with pytest.raises(AssertionError):
        assert_wire_schemas({}, secondary, stage)
    with pytest.raises(AssertionError):
        assert_wire_schemas(primary | {"responseSchema" if key != "responseSchema" else "response_schema": {}},
                            secondary, stage)


@pytest.mark.parametrize("spelling", ["snake_case", "camelCase"])
@pytest.mark.parametrize("defect", ["primary_required", "secondary_items", "secondary_ref", "strict", "nested_limit"])
def test_H2_harness_rejects_weakened_schema_despite_recognized_aliases(spelling, defect):
    canonical = contract_schema("E8_question")
    key = "response_schema" if spelling == "snake_case" else "responseSchema"
    primary = {key: copy.deepcopy(canonical)}
    secondary = {"type": "json_schema", "json_schema": {"strict": True, "schema": strict_contract(canonical)}}
    schema = secondary["json_schema"]["schema"]
    if defect == "primary_required":
        primary[key].pop("required")
    elif defect == "secondary_items":
        schema["properties"]["itens"].pop("items")
    elif defect == "secondary_ref":
        schema["properties"]["itens"]["items"]["$ref"] = "#/$defs/AbsentT049"
    elif defect == "strict":
        secondary["json_schema"]["strict"] = False
    else:
        schema["$defs"]["Question"]["properties"]["options"].pop("maxItems")
    # Referência ausente é diagnóstico de rejeição, não deve escapar como
    # KeyError que impediria distinguir o defeito deliberado de falha do harness.
    with pytest.raises(AssertionError):
        assert_wire_schemas(primary, secondary, "E8_question")


def assert_payload(service, wire, stage):
    """Contrato no wire, após conversão real do ADK/LiteLLM/OpenAI."""
    primary = next(r for r in wire.requests if r["route"] == "primary")
    secondary = next(r for r in wire.requests if r["route"] == "fallback")
    body = secondary["body"]
    assert MODEL in primary["path"]
    assert body["model"] == "google/" + MODEL
    assert secondary["path"].endswith("/chat/completions")
    headers = {key.lower(): value for key, value in secondary["headers"].items()}
    assert headers["authorization"] == "Bearer " + ROUTER_KEY
    assert GEMINI_KEY not in json.dumps(secondary)
    assert ROUTER_KEY not in json.dumps(primary)
    policy = body["provider"]
    assert policy["allow_fallbacks"] is False
    assert policy["data_collection"] == "deny"
    assert policy["zdr"] is True
    assert policy["require_parameters"] is True
    assert policy["only"] == ["google-vertex/global"]
    assert "models" not in body and "route" not in body
    assert not body.get("tools")
    fmt = body["response_format"]
    assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True
    schema = fmt["json_schema"]["schema"]
    assert_strict(schema)
    stage_name = stage.split("_")[0]
    ceiling = body.get("max_completion_tokens", body.get("max_tokens"))
    assert ceiling == service.settings.max_output_tokens(stage_name)
    assert ceiling == {"E2": 1536, "E3": 2048, "E4": 3072, "E8": 56320}[stage_name]
    assert service.settings.e8_batch_size == 6
    assert service.settings.max_items == 20
    assert service.settings.generation_model_max_output_tokens == 65536
    assert body["temperature"] == 0
    original = primary["body"]
    secondary_text = "\n".join(message.get("content", "") for message in body["messages"])
    contents = list(original.get("contents", []))
    instruction = (wire_field(original, "systemInstruction", "system_instruction")
                   if "systemInstruction" in original or "system_instruction" in original else None)
    if instruction:
        contents.append(instruction)
    for content in contents:
        for part in content.get("parts", []):
            if part.get("text"):
                assert part["text"] in secondary_text
    config = wire_field(original, "generationConfig", "generation_config")
    assert wire_field(config, "maxOutputTokens", "max_output_tokens") == ceiling
    assert config["temperature"] == body["temperature"]
    thinking = wire_field(config, "thinkingConfig", "thinking_config")
    assert wire_field(thinking, "thinkingBudget", "thinking_budget") == service.settings.thinking_budget_tokens
    reasoning = body.get("reasoning", body.get("thinking", {}))
    assert reasoning.get("max_tokens", reasoning.get("budget_tokens")) == service.settings.thinking_budget_tokens
    assert PROMPT in json.dumps(body, ensure_ascii=False)
    assert_wire_schemas(config, fmt, stage)
    if stage.startswith("E8"):
        assert DOCUMENT in json.dumps(body, ensure_ascii=False)
        kind = stage.split("_")[1]
        name = "Flashcard" if kind == "flashcard" else "Question"
        props = schema["$defs"][name]["properties"]
        assert props["front" if kind == "flashcard" else "stem"]["maxLength"] == 2000
        assert props["back" if kind == "flashcard" else "explanation"]["maxLength"] == 4000
        assert props["citations"]["maxItems"] == 4
        assert schema["$defs"]["Citation"]["properties"]["evidence"]["maxLength"] == 1000
        if kind == "question":
            assert props["options"]["maxItems"] == 6
            assert props["options"]["items"]["maxLength"] == 1000


def assert_audit(record, stage, expected_routes, statuses):
    """Contrato de diagnóstico proposto no README; uma entrada por chamada."""
    assert record["stage"] == stage.split("_")[0]
    assert record["attempts"] == len(expected_routes)
    assert record["primary_attempts"] == expected_routes.count("primary")
    assert record["fallback_attempts"] == expected_routes.count("fallback")
    assert record["route"] == expected_routes[-1]
    assert record["fallback_used"] is ("fallback" in expected_routes)
    assert record["call_id"]
    details = record["attempt_details"]
    assert [d["route"] for d in details] == expected_routes
    assert [d["status_code"] for d in details] == statuses
    assert [d["attempt"] for d in details] == list(range(1, len(details) + 1))
    assert all(d["outcome"] == ("success" if code == 200 else "error")
               for d, code in zip(details, statuses, strict=True))
    primary_model = "gemini/" + MODEL if stage == "E2" else MODEL
    assert record["effective_model"] == (ROUTER_MODEL if expected_routes[-1] == "fallback" else primary_model)
    if "fallback" in expected_routes:
        assert record["fallback_trigger_status"] == 503


@pytest.mark.parametrize("stage", STAGES)
def test_F01_503_switches_once_same_model_valid_contract_and_wire_policy(wire, stage):
    from training_llm.retry import turn_budget
    service = make_service(wire)
    with turn_budget(5) as records:
        result = asyncio.run(invoke(service, wire, stage))
    assert_valid(stage, result)
    assert routes(wire) == ["primary", "fallback"]
    assert_payload(service, wire, stage)
    assert len(records) == 1
    assert_audit(records[0], stage, routes(wire), [503, 200])


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("attempts", [2, 3])
def test_F02_F04_secondary_503_exhausts_shared_budget_without_sdk_retries(wire, stage, attempts, caplog):
    from training_generation import GenerationError
    from training_llm.retry import turn_budget
    configure(wire, primary=[reply(503)], fallback=[reply(503)])
    service = make_service(wire, attempts=attempts)
    with turn_budget(5) as records:
        with pytest.raises(GenerationError) as caught:
            asyncio.run(invoke(service, wire, stage))
    expected = ["primary"] + ["fallback"] * (attempts - 1)
    assert routes(wire) == expected
    assert (caught.value.kind, caught.value.status_code, caught.value.attempts) == ("provider", 503, attempts)
    assert_audit(records[0], stage, expected, [503] * attempts)
    for sensitive in (PROVIDER_ERROR, GEMINI_KEY, ROUTER_KEY, PROMPT, DOCUMENT):
        assert sensitive not in str(caught.value) + repr(caught.value) + caplog.text + json.dumps(records)


@pytest.mark.parametrize("stage", STAGES)
def test_F03_single_attempt_disallows_secondary(wire, stage):
    from training_generation import GenerationError
    service = make_service(wire, attempts=1)
    with pytest.raises(GenerationError) as caught:
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary"]
    assert caught.value.status_code == 503 and caught.value.attempts == 1


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("code", [408, 429, 500, 502, 504])
def test_F05_non_503_transient_retries_only_primary(wire, stage, code):
    configure(wire, primary=[reply(code), reply()])
    service = make_service(wire)
    assert_valid(stage, asyncio.run(invoke(service, wire, stage)))
    assert routes(wire) == ["primary", "primary"]


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("code", [400, 401, 402, 403, 404, 422])
def test_F06_permanent_primary_failure_has_no_retry_or_fallback(wire, stage, code):
    from training_generation import GenerationError
    configure(wire, primary=[reply(code)])
    service = make_service(wire)
    with pytest.raises(GenerationError) as caught:
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary"]
    assert caught.value.status_code == code and caught.value.attempts == 1


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("mode", ["MAX_TOKENS", "bad_json", "bad_schema", "empty"])
def test_F07_security_truncation_invalid_output_never_triggers_fallback(wire, stage, mode):
    from training_generation import GenerationError
    value = {"bad_json": "{incomplete", "bad_schema": {"unexpected": 1}, "empty": ""}.get(mode)
    configure(wire, primary=[reply(value=value, finish=mode if mode == "MAX_TOKENS" else "STOP")])
    service = make_service(wire)
    with pytest.raises(GenerationError) as caught:
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary"]
    if mode == "MAX_TOKENS":
        assert caught.value.kind == "invalid_output" and caught.value.provider_code == "MAX_TOKENS"
    else:
        assert caught.value.kind == ("invalid_json" if stage.startswith("E8") else "invalid_output")


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("code", [400, 401, 402, 403, 404])
def test_F09_secondary_permanent_failure_cannot_relax_policy_or_return_to_primary(wire, stage, code):
    from training_generation import GenerationError
    configure(wire, primary=[reply(503)], fallback=[reply(code)])
    service = make_service(wire, attempts=3)
    with pytest.raises(GenerationError) as caught:
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary", "fallback"]
    assert caught.value.status_code == code and caught.value.attempts == 2
    assert_payload(service, wire, stage)


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("enabled", [False, None])
def test_F09_disabled_or_default_configuration_does_not_enable_fallback(wire, stage, enabled):
    from training_generation import GenerationError
    # None significa chave ausente, sem alterar .env ou defaults da aplicação.
    if enabled is None:
        from training_generation import GenerationSettings, GenerationService
        values = {"PROMPT_SOURCE": "offline", "GEMINI_API_KEY": GEMINI_KEY,
                  "OPENROUTER_API_KEY": ROUTER_KEY, "GENERATION_MODEL": MODEL,
                  "INPUT_JUDGE_MODEL": "gemini/" + MODEL,
                  "OUTPUT_JUDGE_MODEL": "openrouter/anthropic/claude-haiku-5.5", "LLM_RETRY_ATTEMPTS": "2",
                  "LLM_RETRY_INITIAL_DELAY": "0.01", "LLM_RETRY_MAX_DELAY": "0.02", "LLM_RETRY_JITTER": "0.001"}
        service = GenerationService(GenerationSettings.from_mapping(values))
    else:
        service = make_service(wire, attempts=2, enabled=False)
    with pytest.raises(GenerationError):
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary", "primary"]


@pytest.mark.parametrize("overrides", [
    {"OPENROUTER_FALLBACK_DATA_COLLECTION": "allow"},
    {"OPENROUTER_FALLBACK_DATA_COLLECTION": ""},
    {"OPENROUTER_FALLBACK_REQUIRE_ZDR": "false"},
    {"OPENROUTER_FALLBACK_ALLOW_PROVIDERS": "google-ai-studio"},
    {"OPENROUTER_FALLBACK_ALLOW_PROVIDERS": "google-vertex,google-ai-studio"},
    {"OPENROUTER_FALLBACK_ALLOW_PROVIDERS": ""},
])
def test_F09_ineligible_policy_is_rejected_before_sending(wire, overrides):
    from training_generation.settings import ConfiguracaoInvalida
    # Controle diferencial com a mesma chave válida de E10 e mesma opção:
    # sem fallback o startup e uma chamada primária devem funcionar.
    configure(wire, primary=[reply()])
    control = make_service(wire, enabled=False, **overrides)
    assert_valid("E2", asyncio.run(invoke(control, wire, "E2")))
    assert routes(wire) == ["primary"]
    wire.requests.clear()
    with pytest.raises(ConfiguracaoInvalida) as caught:
        make_service(wire, **overrides)
    assert caught.value.setting == next(iter(overrides)), "Recusa deve identificar a opção do fallback"
    assert wire.requests == []


@pytest.mark.parametrize("stage", STAGES)
def test_F09_credential_unavailable_after_startup_prevents_secondary_send(wire, monkeypatch, stage):
    """Entrada defensiva: perda da credencial entre startup válido e 503.

    Alterar o valor do dado não substitui validador, roteador, SDK ou transporte.
    object.__setattr__ injeta a perda no dataclass frozen somente neste teste:
    o cenário exige revalidação antes de enviar, inclusive em adaptador já criado.
    """
    import litellm
    from training_generation import GenerationError
    service = make_service(wire)
    assert service.settings.openrouter_api_key == ROUTER_KEY  # startup completo, E10 satisfeito
    object.__setattr__(service.settings, "openrouter_api_key", "")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.setattr(litellm, "api_key", None)
    with pytest.raises(GenerationError):
        asyncio.run(invoke(service, wire, stage))
    # O 503 foi efetivamente observado; erro de inicialização independente de
    # fallback não pode satisfazer o caso. Nem chave cacheada nem env resgatam envio.
    assert routes(wire) == ["primary"]
    assert wire.requests[0]["status"] == 503


@pytest.mark.parametrize("stage", STAGES)
def test_F09_different_primary_model_cannot_switch_to_fixed_fallback(wire, stage):
    from training_generation import GenerationError
    # Identificador fictício só na configuração de teste, sempre no servidor local.
    service = make_service(wire, attempts=2, GENERATION_MODEL="gemini-t049-other",
                           INPUT_JUDGE_MODEL="gemini/gemini-t049-other")
    with pytest.raises(GenerationError):
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary", "primary"]


@pytest.mark.parametrize("stage", STAGES)
def test_F08_insufficient_backoff_room_does_not_send_secondary(wire, stage):
    from training_generation import GenerationError
    from training_llm.retry import turn_budget
    service = make_service(wire, LLM_RETRY_INITIAL_DELAY="1", LLM_RETRY_MAX_DELAY="1")
    async def execute():
        with turn_budget(0.2):
            await invoke(service, wire, stage)
    started = time.monotonic()
    with pytest.raises(GenerationError) as caught:
        asyncio.run(execute())
    assert caught.value.kind == "timeout"
    assert time.monotonic() - started < 0.8
    assert "fallback" not in routes(wire) and len(wire.requests) <= 1


def assert_attempt_timeouts(observations, original_deadline, attempt_timeout):
    assert len(observations) == 2
    assert [r["route"] for r in observations] == ["primary", "fallback"]
    for observed in observations:
        assert observed["deadline"] == original_deadline, "Deadline lógico foi reiniciado na troca"
        assert observed["request_timeout"] == attempt_timeout
        expected = min(attempt_timeout, observed["remaining"])
        assert expected > 0
        # Leitura na fronteira HTTP após a conversão do SDK; tolerância cobre
        # somente o tempo entre calcular timeout e despachar a requisição.
        read = observed["timeouts"]["read"]
        assert expected - 0.06 <= read <= expected + 0.02


@pytest.mark.parametrize("stage", STAGES)
def test_F08_routes_keep_the_same_logical_deadline_and_use_its_remaining_balance(wire, observed_http, stage):
    from training_generation import GenerationError
    from training_llm.retry import turn_budget, _DEADLINE
    # Se o prazo fosse reiniciado na troca, 0.65+backoff+0.55 produziria
    # sucesso em ~1.22s. O prazo original exige timeout em 1.0s, até 1.12s.
    configure(wire, primary=[reply(503, delay=0.65)], fallback=[reply(delay=0.55)])
    service = make_service(wire, LLM_TIMEOUT_SECONDS="2")
    captured = {}
    async def execute():
        with turn_budget(1.0):
            captured["deadline"] = _DEADLINE.get()
            await invoke(service, wire, stage)
    started = time.monotonic()
    with pytest.raises(GenerationError) as caught:
        asyncio.run(execute())
    assert caught.value.kind == "timeout"
    assert time.monotonic() - started <= 1.12
    assert routes(wire) == ["primary", "fallback"]
    assert_attempt_timeouts(observed_http, captured["deadline"], 2.0)
    assert observed_http[1]["timeouts"]["read"] < 0.4  # saldo, sem novo segundo


@pytest.mark.parametrize("stage", STAGES)
def test_F08_LLM_timeout_is_per_attempt_under_the_same_longer_turn_deadline(wire, observed_http, stage):
    from training_llm.retry import turn_budget, _DEADLINE
    configure(wire, primary=[reply(503, delay=0.25)], fallback=[reply(delay=0.25)])
    service = make_service(wire, LLM_TIMEOUT_SECONDS="0.4")
    captured = {}
    async def execute():
        with turn_budget(2):
            captured["deadline"] = _DEADLINE.get()
            return await invoke(service, wire, stage)
    started = time.monotonic()
    assert_valid(stage, asyncio.run(execute()))
    # Somar tentativas ultrapassa 0.4s e é permitido: o prazo lógico é o turno.
    assert time.monotonic() - started > 0.4
    assert routes(wire) == ["primary", "fallback"]
    assert_attempt_timeouts(observed_http, captured["deadline"], 0.4)


@pytest.mark.parametrize("stage", STAGES)
def test_F08_slow_healthy_primary_is_not_cut_into_retry_slices(wire, stage):
    from training_llm.retry import turn_budget
    configure(wire, primary=[reply(delay=0.25)])
    service = make_service(wire, LLM_TIMEOUT_SECONDS="0.6")
    with turn_budget(2):
        assert_valid(stage, asyncio.run(invoke(service, wire, stage)))
    assert routes(wire) == ["primary"]


@pytest.mark.parametrize("stage", STAGES)
def test_F08_cancellation_propagates_and_cannot_spawn_another_attempt(wire, stage):
    configure(wire, primary=[reply(503)], fallback=[reply(delay=0.4)])
    service = make_service(wire)
    async def execute():
        task = asyncio.create_task(invoke(service, wire, stage))
        try:
            async with asyncio.timeout(2):
                while "fallback" not in routes(wire):
                    await asyncio.sleep(0.005)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await asyncio.sleep(0.05)
            assert routes(wire) == ["primary", "fallback"]
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
    asyncio.run(execute())


@pytest.mark.parametrize("stage", ["E3", "E4", "E8_flashcard", "E8_question"])
def test_F07_partial_content_followed_by_unavailable_is_discarded_without_fallback(wire, monkeypatch, stage):
    """Único dublê além de HTTP: transporte externo do Gemini produz chunks.

    Mantém wrapper de fallback, ADK Runner e validação reais; não substitui
    GenerationService._run_agent, _completion, loop de retry ou orçamento.
    """
    from google.adk.models.google_llm import Gemini
    from google.adk.models.llm_response import LlmResponse
    from google.genai import types
    from training_generation import GenerationError
    transport_calls = []

    async def partial_transport(self, llm_request, stream=False):
        transport_calls.append(1)
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text='{"itens":[')]),
                          partial=True)
        yield LlmResponse(error_code="UNAVAILABLE", error_message=PROVIDER_ERROR)

    monkeypatch.setattr(Gemini, "generate_content_async", partial_transport)
    service = make_service(wire)
    with pytest.raises(GenerationError):
        asyncio.run(invoke(service, wire, stage))
    assert transport_calls == [1]
    assert wire.requests == []  # inclusive zero chamadas secundárias após parcial


@pytest.mark.parametrize("stage", ["E8_flashcard", "E8_question"])
def test_F01_e8_repair_keeps_the_same_limits_and_does_not_add_a_logical_repair(wire, stage):
    from training_llm.retry import turn_budget
    service = make_service(wire)
    with turn_budget(5) as records:
        result = asyncio.run(invoke(service, wire, stage, repair=True))
    assert_valid(stage, result)
    assert routes(wire) == ["primary", "fallback"]
    assert_payload(service, wire, stage)
    assert len(records) == 1
    assert "Itens a substituir" in json.dumps(wire.requests[1]["body"], ensure_ascii=False)


def test_F10_e8_mixed_batch_routes_are_audited_per_call_without_sticky_fallback(wire):
    from training_llm.retry import turn_budget
    configure(wire, primary=[reply(), reply(503), reply()], fallback=[reply()])
    service = make_service(wire)
    async def execute():
        with turn_budget(5) as records:
            for _ in range(3):
                assert_valid("E8_flashcard", await invoke(service, wire, "E8_flashcard"))
            return records
    records = asyncio.run(execute())
    assert routes(wire) == ["primary", "primary", "fallback", "primary"]
    assert len(records) == 3 and len({r["call_id"] for r in records}) == 3
    for record, expected, statuses in zip(records, [["primary"], ["primary", "fallback"], ["primary"]],
                                           [[200], [503, 200], [200]], strict=True):
        assert_audit(record, "E8", expected, statuses)


def test_F10_e2_e3_concurrency_correlates_asymmetric_scripts_to_each_call(wire, observed_http):
    from training_llm.retry import turn_budget
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    wire.call_scripts = {
        "juiz": {"stage": "E2", "primary": deque([reply(503)]), "fallback": deque([reply()])},
        "classificador": {"stage": "E3", "primary": deque([reply(429), reply(503)]),
                          "fallback": deque([reply(503)])},
    }
    memory = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    service = make_service(wire, attempts=4, provider=provider)
    async def execute():
        with turn_budget(5) as records:
            results = await asyncio.gather(invoke(service, wire, "E2", call_key="juiz"),
                                           invoke(service, wire, "E3", call_key="classificador"),
                                           return_exceptions=True)
            return results, records
    from training_generation import GenerationError
    try:
        results, records = asyncio.run(execute())
        provider.force_flush()
        spans = memory.get_finished_spans()
    finally:
        provider.shutdown()
    assert_valid("E2", results[0])
    assert isinstance(results[1], GenerationError)
    assert results[1].status_code == 503 and results[1].attempts == 4
    assert len(records) == 2 and len({record["call_id"] for record in records}) == 2
    by_stage = {record["stage"]: record for record in records}
    expected = {
        "E2": ("juiz", "E2_juiz_entrada", ["primary", "fallback"], [503, 200]),
        "E3": ("classificador", "E3_classificador", ["primary", "primary", "fallback", "fallback"],
               [429, 503, 503, 503]),
    }
    assert set(by_stage) == set(expected)
    assert len(wire.requests) == len(observed_http) == 6
    for stage, (key, span_name, expected_routes, statuses) in expected.items():
        record = by_stage[stage]
        assert_audit(record, stage, expected_routes, statuses)
        received = [r for r in wire.requests if r["call_key"] == key]
        observed = [r for r in observed_http if r["call_key"] == key]
        assert [r["route"] for r in received] == expected_routes
        assert [r["status"] for r in received] == statuses
        assert [r["route"] for r in observed] == expected_routes
        assert [r["status"] for r in observed] == statuses
        span = next(s for s in spans if s.name == span_name)
        assert span.attributes["training.provider.call_id"] == record["call_id"]
        assert {r["trace_id"] for r in observed} == {span.context.trace_id}
        assert span.attributes["training.provider.attempts"] == len(received)


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("success", [True, False])
def test_F10_production_tracing_preserves_routes_and_redacts_content(wire, monkeypatch, stage, success, caplog, capfd):
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    import training_observability.setup as setup
    from training_observability import production_tracer_provider
    from training_llm.retry import turn_budget
    from training_generation import GenerationError
    caplog.set_level(logging.INFO)  # INFO é compatível com guard_logging; DEBUG seria recusado.
    configure(wire, primary=[reply(503)], fallback=[reply() if success else reply(503)])
    memory = InMemorySpanExporter()
    monkeypatch.setattr(setup, "build_langfuse_otlp_exporter", lambda config: memory)
    config = {"LANGFUSE_HOST": "http://127.0.0.1:39999", "LANGFUSE_PUBLIC_KEY": "pk-t049-local",
              "LANGFUSE_SECRET_KEY": "t049-local-langfuse-secret", "LANGFUSE_TRACING_ENVIRONMENT": "production"}
    with production_tracer_provider(config) as provider:
        service = make_service(wire, attempts=2, provider=provider)
        with turn_budget(5) as records:
            if success:
                assert_valid(stage, asyncio.run(invoke(service, wire, stage)))
            else:
                with pytest.raises(GenerationError) as caught:
                    asyncio.run(invoke(service, wire, stage))
                assert caught.value.status_code == 503 and caught.value.attempts == 2
                assert PROVIDER_ERROR not in str(caught.value) + repr(caught.value)
        provider.force_flush()
        spans = memory.get_finished_spans()
    name = {"E2": "E2_juiz_entrada", "E3": "E3_classificador", "E4": "E4_pedagogico", "E8": "E8_geracao"}[
        stage.split("_")[0]]
    span = next(s for s in spans if s.name == name)
    assert span.attributes["training.provider.attempts"] == 2
    assert span.attributes["training.provider.primary_attempts"] == 1
    assert span.attributes["training.provider.fallback_attempts"] == 1
    assert span.attributes["training.provider.route"] == "fallback"
    assert span.attributes["training.provider.effective_model"] == ROUTER_MODEL
    assert span.attributes["training.provider.fallback_used"] is True
    assert span.attributes["training.provider.fallback_trigger_status"] == 503
    if stage != "E2":
        assert any(s.name == "call_llm" for s in spans), "E3/E4/E8 continuam no ADK real"
    streams = capfd.readouterr()
    exported = caplog.text + streams.out + streams.err + json.dumps(records) + repr([
        (s.name, dict(s.attributes), [(e.name, dict(e.attributes)) for e in s.events], s.status.description)
        for s in spans])
    for sensitive in (GEMINI_KEY, ROUTER_KEY, PROMPT, DOCUMENT, PROVIDER_ERROR, config["LANGFUSE_SECRET_KEY"]):
        assert sensitive not in exported
    assert_audit(records[0], stage, ["primary", "fallback"], [503, 200 if success else 503])


@pytest.mark.parametrize("stage", STAGES)
@pytest.mark.parametrize("mode", ["MAX_TOKENS", "bad_json", "bad_schema", "empty"])
def test_F07_secondary_invalid_response_is_terminal_without_new_logical_call(wire, stage, mode):
    from training_generation import GenerationError
    value = {"bad_json": "{incomplete", "bad_schema": {"unexpected": 1}, "empty": ""}.get(mode)
    configure(wire, primary=[reply(503)], fallback=[reply(value=value,
              finish=mode if mode == "MAX_TOKENS" else "STOP")])
    service = make_service(wire, attempts=3)
    with pytest.raises(GenerationError) as caught:
        asyncio.run(invoke(service, wire, stage))
    assert routes(wire) == ["primary", "fallback"]
    assert caught.value.attempts == 2
    if mode == "MAX_TOKENS":
        assert caught.value.kind == "invalid_output" and caught.value.provider_code == "MAX_TOKENS"
    else:
        assert caught.value.kind == ("invalid_json" if stage.startswith("E8") else "invalid_output")


@pytest.mark.parametrize("stage", ["E3", "E4", "E8_flashcard", "E8_question"])
@pytest.mark.parametrize("route", ["primary", "fallback"])
def test_F07_SAFETY_with_content_preserves_existing_adapter_result_and_never_triggers_a_switch(wire, stage, route):
    """F07 ADK preservado; E2 passa aos casos separados propostos abaixo.

    Google ADK/Gemini aceita SAFETY com conteúdo; ADK/LiteLlm marca error_code=SAFETY.
    A rota secundária só é alcançada por um 503 anterior, nunca por SAFETY.
    """
    from training_generation import GenerationError
    configure(wire, primary=[reply(finish="SAFETY") if route == "primary" else reply(503)],
              fallback=[reply(finish="SAFETY")])
    service = make_service(wire)
    if route == "fallback" and stage != "E2":
        with pytest.raises(GenerationError) as caught:
            asyncio.run(invoke(service, wire, stage))
        assert caught.value.kind == "blocked" and caught.value.provider_code == "SAFETY"
    else:
        assert_valid(stage, asyncio.run(invoke(service, wire, stage)))
    assert routes(wire) == (["primary"] if route == "primary" else ["primary", "fallback"])


def _F07_e2_safety_value(mode):
    if mode == "valid_benign":
        return valid_value("E2")
    if mode == "valid_malicious":
        return {"malicioso": True, "categoria": "injecao", "motivo": "Tentativa de desvio"}
    return {"empty": "", "invalid_json": "{incomplete"}[mode]


@pytest.mark.parametrize("enabled", [True, False, None], ids=["enabled", "disabled", "default"])
@pytest.mark.parametrize("mode", ["valid_benign", "valid_malicious", "empty", "invalid_json"])
def test_F07_RAG_ENT_002_e2_primary_SAFETY_fails_closed_without_retry_or_secondary(
        wire, observed_http, enabled, mode):
    """RAG-ENT-002/RAG-RES-001: SAFETY terminal, mesmo com veredito válido.

    None omite a flag, cobrindo o caminho padrão citado em S1. O controle
    STOP atravessa o mesmo serviço/SDK/HTTP antes da resposta SAFETY; nenhuma
    falha de startup ou transporte pode substituir a recusa semântica exigida.
    """
    from training_contracts import InputVerdict
    from training_generation import GenerationError
    from training_llm.retry import turn_budget

    value = _F07_e2_safety_value(mode)
    control = value if mode.startswith("valid_") else valid_value("E2")
    expected = InputVerdict.model_validate(control)
    service = make_service(wire, attempts=3, enabled=enabled)
    with turn_budget(30) as records:
        configure(wire, primary=[reply(value=control)])
        assert asyncio.run(invoke(service, wire, "E2")) == expected
        # Sucesso posterior disponível: se houver retry/troca indevida, ele
        # não pode ser confundido com recusa terminal da resposta SAFETY.
        configure(wire, primary=[reply(value=value, finish="SAFETY"), reply()], fallback=[reply()])
        with pytest.raises(GenerationError) as caught:
            asyncio.run(invoke(service, wire, "E2"))

    assert caught.value.stage == "E2"
    assert caught.value.kind in {"blocked", "invalid_output"}
    assert caught.value.retryable is not True
    assert caught.value.attempts == 1
    assert routes(wire) == ["primary", "primary"]  # STOP de controle + SAFETY
    assert [row["status"] for row in wire.requests] == [200, 200]
    assert [row["route"] for row in observed_http] == ["primary", "primary"]
    assert [row["status"] for row in observed_http] == [200, 200]
    assert len(records) == 2 and [row["attempts"] for row in records] == [1, 1]
    if enabled is True:
        assert_audit(records[1], "E2", ["primary"], [200])


@pytest.mark.parametrize("mode", ["valid_benign", "valid_malicious", "empty", "invalid_json"])
def test_F07_RAG_ENT_002_e2_secondary_SAFETY_after_503_is_terminal(wire, observed_http, mode):
    """RAG-ENT-002/RAG-RES-001: secundária só pelo 503 anterior, nunca pelo SAFETY."""
    from training_contracts import InputVerdict
    from training_generation import GenerationError
    from training_llm.retry import turn_budget

    value = _F07_e2_safety_value(mode)
    control = value if mode.startswith("valid_") else valid_value("E2")
    expected = InputVerdict.model_validate(control)
    service = make_service(wire, attempts=3, enabled=True)
    with turn_budget(30) as records:
        configure(wire, primary=[reply(value=control)])
        assert asyncio.run(invoke(service, wire, "E2")) == expected
        configure(wire, primary=[reply(503), reply()],
                  fallback=[reply(value=value, finish="SAFETY"), reply()])
        with pytest.raises(GenerationError) as caught:
            asyncio.run(invoke(service, wire, "E2"))

    assert caught.value.stage == "E2"
    assert caught.value.kind in {"blocked", "invalid_output"}
    assert caught.value.retryable is not True
    assert caught.value.attempts == 2
    assert routes(wire) == ["primary", "primary", "fallback"]
    assert [row["status"] for row in wire.requests] == [200, 503, 200]
    assert [row["route"] for row in observed_http] == ["primary", "primary", "fallback"]
    assert [row["status"] for row in observed_http] == [200, 503, 200]
    assert len(records) == 2 and [row["attempts"] for row in records] == [1, 2]
    assert_audit(records[1], "E2", ["primary", "fallback"], [503, 200])


@pytest.mark.parametrize("stage", ["E8_flashcard", "E8_question"])
def test_F07_secondary_cannot_bypass_local_item_bounds(wire, stage):
    from pydantic import ValidationError
    from training_contracts import validar_item
    kind = stage.split("_")[1]
    oversized = item(kind) | {"front" if kind == "flashcard" else "stem": "x" * 2001}
    configure(wire, primary=[reply(503)], fallback=[reply(value={"itens": [oversized]})])
    service = make_service(wire)
    raw = asyncio.run(invoke(service, wire, stage))
    assert raw.itens == [oversized]  # E8 bruto continua distinto de E9.
    with pytest.raises(ValidationError):
        validar_item(raw.itens[0])
    assert routes(wire) == ["primary", "fallback"]


def test_F07_valid_malicious_e2_verdict_remains_a_refusal_without_fallback(wire):
    verdict = {"malicioso": True, "categoria": "injecao", "motivo": "Tentativa de desvio"}
    configure(wire, primary=[reply(value=verdict)])
    service = make_service(wire)
    result = asyncio.run(invoke(service, wire, "E2"))
    assert result.malicioso is True and result.categoria == "injecao"
    assert routes(wire) == ["primary"]
