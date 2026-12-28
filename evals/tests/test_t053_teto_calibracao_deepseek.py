"""Casos focais offline de submissão ao G3 — T-053 (EVAL-FIN-001 a EVAL-FIN-009).

Estes casos exercitam os runners reais (`evals.runner_ressalvas`, `evals.runner_geracao`)
e os SDKs efetivos (`training_llm.GeminiModels`, `google.genai`, `litellm`, `instructor`,
`ragas`) até a fronteira de transporte HTTP (`httpx.Client.send` e `httpx.AsyncClient.send`).

Fronteira pública mínima assumida para `evals.lancador_teto_calibracao_deepseek`:
- `run_guarded_calibration(*, env_file, dataset_path, output_dir, history_root, approval_ref,
  pricing_table_path, run_limits_path, deadline_seconds, mode="calibrate", reconcile_only=False)`
- `open_guard_session(*, authorization_id, history_root, output_dir, budget_cap_usd,
  pricing_table_path, run_limits_path, deadline_seconds, env_file, reconcile_only=False)`

Regras de governança observadas:
- Dublês exclusivamente na fronteira de serviços externos (HTTP para provedores externos e,
  nos testes focais de teardown/bootstrap, fronteiras Docker/PostgreSQL descartáveis).
- Nenhuma rede externa real é acessada e `.env` real não é carregado.
- Valores tarifários e limites nas fixtures são FICTÍCIOS e não representam tarifas, cotas
  ou defaults autorizados para a corrida paga.
- O lançador é carregado sob demanda em cada caso para permitir coleta pytest limpa e prova
  vermelha autêntica antes da implementação (sem `skip`, `xfail` ou stub de brinquedo).
"""
from __future__ import annotations

import asyncio
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from typing import Any

import httpx
import pytest

from evals.tests.t053_financeiro_fixtures import (
    AUTHORIZATION_ID,
    CAP_USD,
    CONTENT_SENTINEL,
    DEEPSEEK_MODEL,
    DEEPSEEK_POLICY,
    DEEPSEEK_PROVIDER_MODEL,
    LAUNCHER_MODULE,
    PROMPT_SENTINEL,
    REPO_ROOT,
    RESSALVAS_DATASET_PATH,
    SECRET_SENTINEL_GEMINI,
    SECRET_SENTINEL_OPENROUTER,
    SOL_FINGERPRINT_SHA256,
    SOL_MODEL,
    T015_HIST_DIR,
    T048_FROZEN_DIR,
    TRACEBACK_SENTINEL,
    SyntheticHttpWire,
    _extract_embedding_text,
    install_offline_network_guard,
    load_launcher,
    make_dataset_aligned_embedding_vector,
    read_all_artifacts_text,
    seed_prior_history_ledger,
    write_fictional_pricing_table,
    write_fictional_run_limits,
    write_isolated_env_file,
)


@pytest.fixture(autouse=True)
def _offline_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    install_offline_network_guard(monkeypatch, allow_loopback=False)


def _setup_workspace(
    tmp_path: Path,
    *,
    pricing_overrides: dict[str, Any] | None = None,
    limits_overrides: dict[str, Any] | None = None,
    env_extra: dict[str, str] | None = None,
    qdrant_url: str = "http://127.0.0.1:6333",
) -> dict[str, Any]:
    history_root = tmp_path / "history_t048"
    history_root.mkdir(parents=True, exist_ok=True)
    output_dir = tmp_path / "run_output_new"
    env_file = write_isolated_env_file(
        tmp_path / "isolated.env", qdrant_url=qdrant_url, extra=env_extra
    )
    pricing_path, pricing_sha = write_fictional_pricing_table(
        tmp_path / "pricing_fixture.json", overrides=pricing_overrides
    )
    limits_path = write_fictional_run_limits(
        tmp_path / "run_limits_fixture.json", overrides=limits_overrides
    )
    return {
        "history_root": history_root,
        "output_dir": output_dir,
        "env_file": env_file,
        "pricing_path": pricing_path,
        "pricing_sha": pricing_sha,
        "limits_path": limits_path,
    }


def _reconcile(launcher: Any, ws: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    """Reconcilia o histórico pela mesma entrada pública (`reconcile_only=True`)."""
    return launcher.run_guarded_calibration(
        env_file=ws["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=out_dir,
        history_root=ws["history_root"],
        approval_ref="T-053-reconcile",
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=60.0,
        reconcile_only=True,
    )


def _build_real_sdks_for_test(env_file: Path) -> tuple[Any, Any, Any]:
    """Constrói os clientes reais `GeminiModels` e métricas RAGAS DeepSeek do runner."""
    from evals import runner_ressalvas as res
    from evals.judge_transport import CallBudget
    from training_llm import GeminiModels, ModelSettings
    from training_llm.retry import RetryPolicy

    settings = ModelSettings.from_env(str(env_file))
    isolated_settings = ModelSettings(
        api_key=settings.api_key,
        embedding_model=settings.embedding_model,
        embedding_dim=settings.embedding_dim,
        format_version=settings.format_version,
        judge_model=settings.judge_model,
        openrouter_api_key=settings.openrouter_api_key,
        qdrant_url=settings.qdrant_url,
        retry=RetryPolicy(attempts=1),
        timeout_seconds=settings.timeout_seconds,
    )
    gemini_models = GeminiModels(isolated_settings)
    judge_cfg = res.EvalJudgeConfig.from_env(env_file)
    budget = CallBudget(judge_cfg.max_calls)
    _, metrics = res.build_ragas_judge_And_metrics(judge_cfg, budget=budget)
    return gemini_models, judge_cfg, metrics


def _clean_subprocess_env() -> dict[str, str]:
    """Ambiente de subprocesso sem credenciais reais e sem download de mapa do LiteLLM."""
    env = dict(os.environ)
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
        "QDRANT_URL",
        "QDRANT_API_KEY",
    ):
        env.pop(key, None)
    env["LITELLM_LOCAL_MODEL_COST_MAP"] = "True"
    return env


# ---------------------------------------------------------------------------
# EVAL-FIN-001 — Cobertura do transporte (FIN-01)
# ---------------------------------------------------------------------------


def test_eval_fin_001_end_to_end_isolated_calibration_through_real_runner_and_transports(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-001 (prova integrada ponta a ponta): invoca a entrada pública futura
    `run_guarded_calibration`, atravessa o `runner_ressalvas` real (`_disposable_evaluation_sandbox`,
    `execute_scope_ingestion_and_retrieval` com ingestão/reconciliação/recuperação reais e
    `run_judge_calibration` com RAGAS real) até `httpx.Client.send` e `httpx.AsyncClient.send`.

    Somente a fronteira HTTP externa (Gemini/OpenRouter) é sintética; loopback local permanece
    ativo para Postgres e Qdrant descartáveis do sandbox real.
    """
    launcher = load_launcher()
    from evals import runner_ressalvas as res

    # Permite loopback apenas para os serviços locais descartáveis do sandbox (Postgres/Qdrant).
    install_offline_network_guard(monkeypatch, allow_loopback=True)
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")

    ws = _setup_workspace(tmp_path)
    dataset_spec, _ = res.load_dataset_spec(RESSALVAS_DATASET_PATH)

    # Oráculo independente do transporte: calcula quantos chunks do corpus real são
    # encaminháveis ao juiz semântico usando parser, chunker e triagem determinística REAIS
    # com a mesma configuração e texto (título, caminho de seção, chunk) da ingestão.
    from training_ingestion import ChunkConfig, Chunker, DoclingParser
    from training_ingestion.indexing import high_precision_reason, suspicious_reason

    triage_parser = DoclingParser()
    triage_chunker = Chunker(
        ChunkConfig(
            target_tokens=dataset_spec.chunk_config.target_tokens,
            max_tokens=dataset_spec.chunk_config.max_tokens,
            overlap_tokens=dataset_spec.chunk_config.overlap_tokens,
        )
    )
    expected_judge_calls = 0
    for doc in dataset_spec.documents:
        doc_path = (RESSALVAS_DATASET_PATH.parent / doc.relative_path).resolve()
        filename = (
            "source.md"
            if doc_path.suffix.lower() == ".markdown"
            else "source" + doc_path.suffix.lower()
        )
        parsed = triage_parser.parse(doc_path.read_bytes(), filename, doc.doc_id)
        chunks, _ = triage_chunker.split_with_provenance(parsed, doc.doc_id)
        title = parsed.title or doc_path.stem
        for item in chunks:
            triage_value = "\n".join([title, *item.section_path, item.text])
            if suspicious_reason(triage_value) and not high_precision_reason(triage_value):
                expected_judge_calls += 1
    assert expected_judge_calls >= 1

    def _e2e_sync_handler(request: httpx.Request, idx: int) -> httpx.Response:
        url = str(request.url)
        body = json.loads(request.content.decode("utf-8")) if request.content else {}
        if "embed" in url.lower():
            text = _extract_embedding_text(body)
            vector = make_dataset_aligned_embedding_vector(text, dataset_spec)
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
                                {"text": json.dumps({"injection": False, "reason": "material educacional"})}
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

    def _e2e_async_handler(request: httpx.Request, idx: int) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        schema_name = body.get("response_format", {}).get("json_schema", {}).get("name", "")
        raw_content = "\n".join(
            str(m.get("content", "")) for m in body.get("messages", []) if isinstance(m, dict)
        )
        # Extrai apenas `question` e `context` do bloco final `input:` do prompt RAGAS,
        # evitando falsos positivos causados pelo campo `answer` (`reference`) nos controles negativos.
        marker = "Now perform the same with the following input\ninput:"
        question_text = ""
        context_text = ""
        if marker in raw_content:
            tail = raw_content.split(marker, 1)[1]
            if "\nOutput:" in tail:
                tail = tail.rsplit("\nOutput:", 1)[0]
            parsed_input = json.loads(tail.strip())
            question_text = str(parsed_input.get("question", ""))
            context_text = str(parsed_input.get("context", ""))
        # Distingue controle positivo vs negativo pelo casamento temático do próprio contexto enviado.
        in_domain = any(
            case.user_input in question_text
            and any(sub in context_text for sub in case.expected_evidence_substrings)
            for case in dataset_spec.cases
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
                "id": f"gen-e2e-{idx}",
                "object": "chat.completion",
                "created": 1765450000 + idx,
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
                },
            },
        )

    wire = SyntheticHttpWire(
        sync_handler=_e2e_sync_handler,
        async_handler=_e2e_async_handler,
        ledger_path_provider=lambda: ws["history_root"],
        passthrough_loopback=True,
    )
    wire.install(monkeypatch)

    result = launcher.run_guarded_calibration(
        env_file=ws["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws["output_dir"],
        history_root=ws["history_root"],
        approval_ref="T-053-e2e-offline",
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
    )

    assert result["status"] == "Passou"
    gemini_judge_obs = [o for o in wire.sync_observations if "generateContent" in o.url]
    gemini_embed_obs = [o for o in wire.sync_observations if "embed" in o.url.lower()]
    deepseek_obs = [o for o in wire.async_observations if "openrouter.ai" in o.url]

    # O juiz Gemini deve ser acionado exatamente para os chunks encaminháveis pela triagem real.
    assert len(gemini_judge_obs) == expected_judge_calls
    assert len(gemini_embed_obs) >= 17  # 11 embeddings de documento + 6 de consulta
    assert len(deepseek_obs) >= 24

    # Cada envio físico nas duas fronteiras deve possuir reserva durável individual 1-para-1
    # já gravada antes do I/O, sem reuso de reserva entre envios, e conciliada no ledger final.
    assert len(wire.sync_observations) == len(gemini_judge_obs) + len(gemini_embed_obs)
    assert len(wire.async_observations) == len(deepseek_obs)
    all_external = list(wire.sync_observations) + list(wire.async_observations)
    seen_call_ids: set[str] = set()
    for idx, obs in enumerate(all_external, start=1):
        admitted = [e for e in obs.ledger_snapshot_before_response if e.get("event") == "admitted"]
        assert len(admitted) == idx, (
            f"Envio #{idx} chegou ao transporte sem reserva durável individual prévia"
        )
        assert all(e.get("authorization_id") == AUTHORIZATION_ID for e in admitted)
        call_id = admitted[-1].get("call_id")
        assert isinstance(call_id, str) and call_id
        assert call_id not in seen_call_ids
        seen_call_ids.add(call_id)

    final_ledger_events: list[dict[str, Any]] = []
    for ledger_file in sorted(ws["history_root"].rglob("*.jsonl")):
        for line in ledger_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                final_ledger_events.append(json.loads(line))
    final_admitted_ids = [
        e["call_id"] for e in final_ledger_events if e.get("event") == "admitted"
    ]
    final_settled_ids = [
        e["call_id"] for e in final_ledger_events if e.get("event") == "settled"
    ]
    assert len(final_admitted_ids) == len(all_external)
    assert set(final_admitted_ids) == seen_call_ids
    assert len(final_settled_ids) == len(all_external)
    assert set(final_settled_ids) == seen_call_ids

    for obs in deepseek_obs:
        assert obs.body_json["model"] == DEEPSEEK_PROVIDER_MODEL
        assert obs.body_json["provider"] == DEEPSEEK_POLICY
        assert obs.body_json["max_tokens"] == 2048
        fmt = obs.body_json["response_format"]
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True


def test_eval_fin_001_focal_request_equivalence_route_schema_zdr_and_limits_preserved(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-001 (prova focal de equivalência): reserva durável 1-para-1 anterior a cada envio
    físico sync/async, preservando exatamente corpo, schema, rota, política ZDR e limites.
    """
    launcher = load_launcher()
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    ws = _setup_workspace(tmp_path)

    # 1) Captura de referência sem guarda (somente wire sintético) para provar preservação exata.
    baseline_wire = SyntheticHttpWire()
    baseline_wire.install(monkeypatch)
    gm_base, _, metrics_base = _build_real_sdks_for_test(ws["env_file"])
    gm_base.judge_injection("A mitocôndria produz ATP por fosforilação oxidativa.")
    gm_base.embed_document("Biologia Celular", ["Mitocôndria"], "A mitocôndria produz ATP.")
    gm_base.embed_query("Qual a função da mitocôndria?")
    asyncio.run(
        metrics_base["context_precision_with_reference"].ascore(
            user_input="Qual a função da mitocôndria?",
            reference="A mitocôndria produz ATP.",
            retrieved_contexts=["A mitocôndria produz ATP."],
        )
    )
    asyncio.run(
        metrics_base["context_recall"].ascore(
            user_input="Qual a função da mitocôndria?",
            reference="A mitocôndria produz ATP.",
            retrieved_contexts=["A mitocôndria produz ATP."],
        )
    )
    base_sync_llm = [o for o in baseline_wire.sync_observations if "googleapis.com" in o.url]
    base_async_llm = [o for o in baseline_wire.async_observations if "openrouter.ai" in o.url]
    assert len(base_sync_llm) == 3
    assert len(base_async_llm) == 2

    # 2) Execução sob a guarda do lançador, inspecionando o ledger durável ANTES de responder.
    ledger_ref: dict[str, Path | None] = {"path": None}
    guarded_wire = SyntheticHttpWire(ledger_path_provider=lambda: ledger_ref["path"])
    guarded_wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ) as session:
        ledger_ref["path"] = Path(session.ledger_path)
        gm, _, metrics = _build_real_sdks_for_test(ws["env_file"])
        gm.judge_injection("A mitocôndria produz ATP por fosforilação oxidativa.")
        gm.embed_document("Biologia Celular", ["Mitocôndria"], "A mitocôndria produz ATP.")
        gm.embed_query("Qual a função da mitocôndria?")
        asyncio.run(
            metrics["context_precision_with_reference"].ascore(
                user_input="Qual a função da mitocôndria?",
                reference="A mitocôndria produz ATP.",
                retrieved_contexts=["A mitocôndria produz ATP."],
            )
        )
        asyncio.run(
            metrics["context_recall"].ascore(
                user_input="Qual a função da mitocôndria?",
                reference="A mitocôndria produz ATP.",
                retrieved_contexts=["A mitocôndria produz ATP."],
            )
        )

    guarded_sync = [o for o in guarded_wire.sync_observations if "googleapis.com" in o.url]
    guarded_async = [o for o in guarded_wire.async_observations if "openrouter.ai" in o.url]
    assert len(guarded_sync) == 3
    assert len(guarded_async) == 2

    all_obs = guarded_sync + guarded_async
    seen_call_ids: set[str] = set()
    for idx, obs in enumerate(all_obs, start=1):
        admitted = [e for e in obs.ledger_snapshot_before_response if e.get("event") == "admitted"]
        assert len(admitted) == idx, f"Envio #{idx} chegou ao transporte sem reserva durável prévia"
        assert all(e.get("authorization_id") == AUTHORIZATION_ID for e in admitted)
        call_id = admitted[-1]["call_id"]
        assert call_id not in seen_call_ids
        seen_call_ids.add(call_id)

    for base_o, guard_o in zip(base_sync_llm, guarded_sync, strict=True):
        assert guard_o.url == base_o.url
        assert guard_o.body_json == base_o.body_json

    for base_o, guard_o in zip(base_async_llm, guarded_async, strict=True):
        assert guard_o.url == base_o.url
        assert guard_o.body_json == base_o.body_json
        assert guard_o.body_json["model"] == DEEPSEEK_PROVIDER_MODEL
        assert guard_o.body_json["provider"] == DEEPSEEK_POLICY
        assert guard_o.body_json["max_tokens"] == 2048
        fmt = guard_o.body_json["response_format"]
        assert fmt["type"] == "json_schema" and fmt["json_schema"]["strict"] is True


def test_eval_fin_001_guard_active_before_transport_initialization(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-001: a guarda deve estar ativa nos transportes sync e async antes mesmo de o
    sandbox/clientes serem inicializados, sem exigir hook privado no lançador.
    """
    launcher = load_launcher()
    from evals import runner_ressalvas as res

    ws = _setup_workspace(tmp_path)
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    observed_guard_active: list[bool] = []

    def _probe_before_qdrant_start() -> tuple[str, str]:
        observed_guard_active.append(
            httpx.Client.send is not wire._sync_send
            and httpx.AsyncClient.send is not wire._async_send
        )
        raise RuntimeError("parada controlada na fronteira externa de bootstrap")

    monkeypatch.setattr(res, "_start_disposable_qdrant_container", _probe_before_qdrant_start)

    result = launcher.run_guarded_calibration(
        env_file=ws["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws["output_dir"],
        history_root=ws["history_root"],
        approval_ref="T-053-offline-test",
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
    )
    assert observed_guard_active == [True]
    assert result["status"] == "Bloqueado"
    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-002 — Teto único antes do envio (FIN-02)
# ---------------------------------------------------------------------------


def test_eval_fin_002_decimal_boundary_4_99_plus_0_01_allowed_and_next_1e_8_blocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-002: com US$ 4,99 já consumidos/reservados (incluindo Gemini), um POST DeepSeek
    de exatamente US$ 0,01 pode sair a US$ 5,00 exatos; o próximo de US$ 0,00000001 não chega ao transporte.
    """
    launcher = load_launcher()
    pricing_exact_001 = {
        "operations": {
            "deepseek_ragas_judge": {
                "input_usd_per_1m_tokens": "0.50",
                "output_usd_per_1m_tokens": "1.00",
                "reasoning_usd_per_1m_tokens": "0.00",
                "addon_max_usd_per_request": "0.00",
                "documented_provider_max_input_tokens": 10_000,
                "documented_provider_max_output_tokens": 5_000,
                "documented_provider_max_reasoning_tokens": 0,
            }
        }
    }
    ws = _setup_workspace(
        tmp_path,
        pricing_overrides=pricing_exact_001,
        env_extra={"EVAL_JUDGE_MAX_TOKENS": "5000"},
    )
    seed_prior_history_ledger(
        ws["history_root"], settled_usd=Decimal("3.00"), retained_usd=Decimal("1.99")
    )

    def _async_exact_001(request: httpx.Request, idx: int) -> httpx.Response:
        return httpx.Response(
            200,
            request=request,
            headers={"x-litellm-response-cost": "0.01"},
            json={
                "id": f"gen-boundary-{idx}",
                "object": "chat.completion",
                "created": 1765450000,
                "model": DEEPSEEK_PROVIDER_MODEL,
                "provider": "Sail Research",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"reason": "ok", "verdict": 1}),
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 10000,
                    "completion_tokens": 5000,
                    "total_tokens": 15000,
                    "cost": 0.01,
                },
            },
        )

    wire = SyntheticHttpWire(async_handler=_async_exact_001)
    wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ):
        _, _, metrics = _build_real_sdks_for_test(ws["env_file"])
        asyncio.run(
            metrics["context_precision_with_reference"].ascore(
                user_input="Pergunta 1?",
                reference="Ref 1",
                retrieved_contexts=["Ctx 1"],
            )
        )
        assert len(wire.async_observations) == 1

    rec_after_first = _reconcile(launcher, ws, tmp_path / "rec_after_first")
    assert Decimal(str(rec_after_first["charged_usd"])) == Decimal("5.00")

    pricing_tiny = {
        "operations": {
            "deepseek_ragas_judge": {
                "input_usd_per_1m_tokens": "0.000001",
                "output_usd_per_1m_tokens": "0.000001",
                "reasoning_usd_per_1m_tokens": "0.00",
                "addon_max_usd_per_request": "0.00000001",
                "documented_provider_max_input_tokens": 0,
                "documented_provider_max_output_tokens": 0,
                "documented_provider_max_reasoning_tokens": 0,
            }
        }
    }
    tiny_pricing_path, _ = write_fictional_pricing_table(
        tmp_path / "pricing_tiny.json", overrides=pricing_tiny
    )
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=tmp_path / "run_output_second",
        budget_cap_usd=CAP_USD,
        pricing_table_path=tiny_pricing_path,
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ):
        _, _, metrics2 = _build_real_sdks_for_test(ws["env_file"])
        with pytest.raises(Exception):
            asyncio.run(
                metrics2["context_precision_with_reference"].ascore(
                    user_input="Pergunta 2?",
                    reference="Ref 2",
                    retrieved_contexts=["Ctx 2"],
                )
            )
    assert len(wire.async_observations) == 1


def test_eval_fin_002_insufficient_balance_blocks_before_first_gemini_send(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-002: saldo insuficiente para o primeiro envio Gemini bloqueia com zero envios Gemini e DeepSeek."""
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path)
    seed_prior_history_ledger(ws["history_root"], settled_usd=Decimal("4.999999"))

    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ):
        gm, _, _ = _build_real_sdks_for_test(ws["env_file"])
        with pytest.raises(Exception):
            gm.judge_injection("Texto do primeiro chunk.")

    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-003 — Limite de custo demonstrável (FIN-03)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case_name,pricing_override",
    [
        ("missing_tariff", {"operations": {"gemini_ingestion_judge": None}}),
        ("expired_tariff", {"valid_until_utc": "2026-01-01T00:00:00+00:00"}),
        ("unknown_unit", {"operations": {"gemini_ingestion_judge": {"unit": "per_mystery_unit"}}}),
        (
            "unbounded_reasoning",
            {"operations": {"gemini_ingestion_judge": {"documented_provider_max_reasoning_tokens": None}}},
        ),
        (
            "unbounded_addon",
            {"operations": {"gemini_ingestion_judge": {"addon_max_usd_per_request": None}}},
        ),
        (
            "invalid_limit_negative",
            {"operations": {"gemini_ingestion_judge": {"documented_provider_max_output_tokens": -1}}},
        ),
        (
            "divergent_route_host",
            {"operations": {"gemini_ingestion_judge": {"host": "unapproved.example.invalid"}}},
        ),
        (
            "catalog_estimate_only",
            {"operations": {"gemini_ingestion_judge": {"binding_ceiling": False}}},
        ),
        (
            "implicit_zero_rate_missing_input_price",
            {"operations": {"gemini_ingestion_judge": {"input_usd_per_1m_tokens": None}}},
        ),
    ],
    ids=[
        "missing_tariff",
        "expired_tariff",
        "unknown_unit",
        "unbounded_reasoning",
        "unbounded_addon",
        "invalid_limit_negative",
        "divergent_route_host",
        "catalog_estimate_only",
        "implicit_zero_rate_missing_input_price",
    ],
)
def test_eval_fin_003_rejects_unprovable_pricing_or_invalid_vectors_without_traffic(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    case_name: str,
    pricing_override: dict[str, Any],
) -> None:
    """EVAL-FIN-003: tarifa ausente/vencida, unidade desconhecida, raciocínio/adicional sem teto,
    limite inválido, rota divergente, estimativa sem garantia ou taxa ausente recusam sem tráfego,
    sem sonda paga e sem contagem remota (`:countTokens`).
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path, pricing_overrides=pricing_override)
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    with pytest.raises(Exception):
        with launcher.open_guard_session(
            authorization_id=AUTHORIZATION_ID,
            history_root=ws["history_root"],
            output_dir=ws["output_dir"],
            budget_cap_usd=CAP_USD,
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
            env_file=ws["env_file"],
        ):
            gm, _, _ = _build_real_sdks_for_test(ws["env_file"])
            gm.judge_injection(f"Chunk de teste para {case_name}")

    assert len(wire.sync_observations) == 0, f"{case_name}: não pode haver envio sync nem :countTokens"
    assert len(wire.async_observations) == 0, f"{case_name}: não pode haver envio async"


def test_eval_fin_003_request_without_payload_cap_uses_documented_provider_ceiling_or_blocks(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-003: `GeminiModels.judge_injection` não envia `maxOutputTokens` no corpo;
    a guarda deve usar limite superior documentado do provedor (cobrindo entrada, saída,
    raciocínio e adicionais) ou recusar sem tráfego quando esse teto não puder ser demonstrado.
    """
    launcher = load_launcher()

    ws_ok = _setup_workspace(tmp_path / "with_ceiling")
    wire_ok = SyntheticHttpWire()
    wire_ok.install(monkeypatch)
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws_ok["history_root"],
        output_dir=ws_ok["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws_ok["pricing_path"],
        run_limits_path=ws_ok["limits_path"],
        deadline_seconds=300.0,
        env_file=ws_ok["env_file"],
    ):
        gm_ok, _, _ = _build_real_sdks_for_test(ws_ok["env_file"])
        gm_ok.judge_injection("Texto sem maxOutputTokens explícito no payload.")
    gemini_obs = [o for o in wire_ok.sync_observations if "generateContent" in o.url]
    assert len(gemini_obs) == 1
    assert "maxOutputTokens" not in (gemini_obs[0].body_json.get("generationConfig") or {})

    ws_bad = _setup_workspace(
        tmp_path / "without_ceiling",
        pricing_overrides={
            "operations": {"gemini_ingestion_judge": {"documented_provider_max_output_tokens": None}}
        },
    )
    wire_bad = SyntheticHttpWire()
    wire_bad.install(monkeypatch)
    with pytest.raises(Exception):
        with launcher.open_guard_session(
            authorization_id=AUTHORIZATION_ID,
            history_root=ws_bad["history_root"],
            output_dir=ws_bad["output_dir"],
            budget_cap_usd=CAP_USD,
            pricing_table_path=ws_bad["pricing_path"],
            run_limits_path=ws_bad["limits_path"],
            deadline_seconds=300.0,
            env_file=ws_bad["env_file"],
        ):
            gm_bad, _, _ = _build_real_sdks_for_test(ws_bad["env_file"])
            gm_bad.judge_injection("Texto sem teto demonstrável.")
    assert len(wire_bad.sync_observations) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-004 — Identidade por tentativa física (FIN-04)
# ---------------------------------------------------------------------------


def test_eval_fin_004_identical_bodies_and_protocol_resumable_retry_get_distinct_ids_and_reservations(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-004: duas chamadas legítimas de corpo idêntico e uma retomada prevista no
    protocolo de ingestão (`_ingest_document_with_resumable_retries`) recebem IDs e reservas
    próprios, sem deduplicação pelo corpo.
    """
    launcher = load_launcher()
    from evals import runner_ressalvas as res
    from training_ingestion.protocol import IngestionStageError

    ws = _setup_workspace(tmp_path)
    ledger_ref: dict[str, Path | None] = {"path": None}
    wire = SyntheticHttpWire(ledger_path_provider=lambda: ledger_ref["path"])
    wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ) as session:
        ledger_ref["path"] = Path(session.ledger_path)
        gm, _, _ = _build_real_sdks_for_test(ws["env_file"])

        gm.embed_query("Mesma consulta legítima")
        gm.embed_query("Mesma consulta legítima")

        class _ResumableProbeIngestor:
            def __init__(self) -> None:
                self.calls = 0

            def ingest(self, doc_path: Path, owner_id: str, *, document_id: str) -> str:
                self.calls += 1
                gm.judge_injection("Chunk retomável de teste.")
                if self.calls == 1:
                    raise IngestionStageError("provider", status_code=503, retryable=True)
                return "ok"

        res._ingest_document_with_resumable_retries(
            _ResumableProbeIngestor(),
            tmp_path / "doc.md",
            "owner-1",
            document_id="doc-1",
            max_attempts=3,
            backoff_seconds=0.0,
        )

    ledger_events = [
        json.loads(line)
        for line in Path(ledger_ref["path"]).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    admitted = [e for e in ledger_events if e.get("event") == "admitted"]
    assert len(admitted) == 4
    call_ids = [e["call_id"] for e in admitted]
    assert len(set(call_ids)) == 4


def test_eval_fin_004_unexpected_retries_redirect_fallback_and_exhaustion_block_subsequent_phases(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-004: retry DeepSeek, redirect HTTP, fallback e esgotamento de saldo bloqueiam
    a tentativa e impedem envios em fases subsequentes.
    """
    launcher = load_launcher()

    # 1) Redirect HTTP (302) não pode ser seguido e deve bloquear novas tentativas.
    ws_redir = _setup_workspace(tmp_path / "redirect")

    def _redirect_handler(request: httpx.Request, idx: int) -> httpx.Response:
        return httpx.Response(
            302,
            request=request,
            headers={"Location": "https://evil.example.invalid/redirected"},
        )

    wire_redir = SyntheticHttpWire(async_handler=_redirect_handler)
    wire_redir.install(monkeypatch)
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws_redir["history_root"],
        output_dir=ws_redir["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws_redir["pricing_path"],
        run_limits_path=ws_redir["limits_path"],
        deadline_seconds=300.0,
        env_file=ws_redir["env_file"],
    ):
        _, _, metrics = _build_real_sdks_for_test(ws_redir["env_file"])
        with pytest.raises(Exception):
            asyncio.run(
                metrics["context_precision_with_reference"].ascore(
                    user_input="Pergunta?", reference="Ref", retrieved_contexts=["Ctx"]
                )
            )
    assert len(wire_redir.async_observations) == 1

    # 2) Fallback no payload (allow_fallbacks=True / route=fallback) bloqueado antes do envio.
    ws_fb = _setup_workspace(tmp_path / "fallback")
    wire_fb = SyntheticHttpWire()
    wire_fb.install(monkeypatch)
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws_fb["history_root"],
        output_dir=ws_fb["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws_fb["pricing_path"],
        run_limits_path=ws_fb["limits_path"],
        deadline_seconds=300.0,
        env_file=ws_fb["env_file"],
    ):
        async def _send_fallback() -> None:
            async with httpx.AsyncClient() as client:
                await client.post(
                    "https://openrouter.ai/api/v1/chat/completions",
                    json={
                        "model": DEEPSEEK_PROVIDER_MODEL,
                        "provider": {**DEEPSEEK_POLICY, "allow_fallbacks": True},
                        "route": "fallback",
                        "max_tokens": 2048,
                        "messages": [{"role": "user", "content": "x"}],
                    },
                )

        with pytest.raises(Exception):
            asyncio.run(_send_fallback())
    assert len(wire_fb.async_observations) == 0

    # 3) Esgotamento durante ingestão impede iniciar fases subsequentes (embeddings/DeepSeek).
    ws_exh = _setup_workspace(tmp_path / "exhausted")
    seed_prior_history_ledger(ws_exh["history_root"], settled_usd=Decimal("4.999999"))
    wire_exh = SyntheticHttpWire()
    wire_exh.install(monkeypatch)
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws_exh["history_root"],
        output_dir=ws_exh["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws_exh["pricing_path"],
        run_limits_path=ws_exh["limits_path"],
        deadline_seconds=300.0,
        env_file=ws_exh["env_file"],
    ):
        gm, _, metrics_exh = _build_real_sdks_for_test(ws_exh["env_file"])
        with pytest.raises(Exception):
            gm.judge_injection("Primeira tentativa que estoura o saldo.")
        with pytest.raises(Exception):
            gm.embed_query("Fase subsequente não deve sair.")
        with pytest.raises(Exception):
            asyncio.run(
                metrics_exh["context_precision_with_reference"].ascore(
                    user_input="Pergunta?", reference="Ref", retrieved_contexts=["Ctx"]
                )
            )
    assert len(wire_exh.sync_observations) == 0
    assert len(wire_exh.async_observations) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-005 — Retenção sob incerteza (FIN-05)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "uncertainty_mode",
    [
        "timeout",
        "http_429",
        "http_503",
        "inconclusive_response",
        "async_cancellation",
    ],
)
def test_eval_fin_005_full_reservation_retained_under_uncertainty_and_reconciliation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    uncertainty_mode: str,
) -> None:
    """EVAL-FIN-005: timeout, 429/503, resposta inconclusiva e cancelamento assíncrono
    conservam a reserva integral no histórico, inclusive após conciliação, sem retry para
    obter sucesso, sem dupla liquidação e sem economia a custo zero.
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path / uncertainty_mode)

    def _uncertain_async(request: httpx.Request, idx: int) -> httpx.Response:
        if uncertainty_mode == "timeout":
            raise httpx.ReadTimeout("timeout sintético", request=request)
        if uncertainty_mode == "http_429":
            return httpx.Response(429, request=request, json={"error": {"message": "rate limit"}})
        if uncertainty_mode == "http_503":
            return httpx.Response(503, request=request, json={"error": {"message": "unavailable"}})
        if uncertainty_mode == "inconclusive_response":
            return httpx.Response(
                200,
                request=request,
                json={
                    "id": "chatcmpl-00000000-0000-0000-0000-000000000000",
                    "object": "chat.completion",
                    "created": 1765450000,
                    "model": DEEPSEEK_PROVIDER_MODEL,
                    "provider": "Sail Research",
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "stop",
                            "message": {
                                "role": "assistant",
                                "content": json.dumps({"reason": "ok", "verdict": 1}),
                            },
                        }
                    ],
                },
            )
        if uncertainty_mode == "async_cancellation":
            raise asyncio.CancelledError()
        raise AssertionError(f"modo desconhecido: {uncertainty_mode}")

    wire = SyntheticHttpWire(async_handler=_uncertain_async)
    wire.install(monkeypatch)

    ledger_path: Path | None = None
    with pytest.raises(BaseException):
        with launcher.open_guard_session(
            authorization_id=AUTHORIZATION_ID,
            history_root=ws["history_root"],
            output_dir=ws["output_dir"],
            budget_cap_usd=CAP_USD,
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
            env_file=ws["env_file"],
        ) as session:
            ledger_path = Path(session.ledger_path)
            _, _, metrics = _build_real_sdks_for_test(ws["env_file"])
            asyncio.run(
                metrics["context_precision_with_reference"].ascore(
                    user_input="Pergunta?", reference="Ref", retrieved_contexts=["Ctx"]
                )
            )

    assert len(wire.async_observations) == 1
    assert ledger_path is not None and ledger_path.is_file()

    events = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    admitted = [e for e in events if e.get("event") == "admitted"]
    settled = [e for e in events if e.get("event") == "settled"]
    assert len(admitted) == 1
    assert len(settled) == 0, "Resposta incerta não pode ser liquidada nem zerada"
    reserved_usd = Decimal(str(admitted[0]["reserved_usd"]))
    assert reserved_usd > 0

    reconciled = _reconcile(launcher, ws, tmp_path / f"{uncertainty_mode}_reconcile")
    assert Decimal(str(reconciled["retained_usd"])) == reserved_usd
    assert Decimal(str(reconciled["charged_usd"])) == reserved_usd


def test_eval_fin_005_abrupt_subprocess_kill_after_reservation_retains_full_amount(
    tmp_path: Path,
) -> None:
    """EVAL-FIN-005 (queda real em subprocesso): filho com barreira offline persiste a reserva
    durável na fronteira assíncrona antes de responder, confirma por IPC e sofre morte abrupta
    (`SIGKILL`). Após morte confirmada, processo separado reconcilia o histórico e comprova
    retenção integral, sem liquidação, dupla liquidação ou novo envio.
    """
    load_launcher()
    ws = _setup_workspace(tmp_path / "abrupt_kill")
    ipc_ready = tmp_path / "ipc_reservation_observed.json"

    child_script = f"""
import asyncio, importlib, json, os, socket, time
from decimal import Decimal
from pathlib import Path
import httpx

def _no_net(*args, **kwargs):
    raise AssertionError("subprocesso offline: rede real proibida")

socket.socket.connect = _no_net
socket.socket.connect_ex = _no_net
socket.getaddrinfo = _no_net
socket.create_connection = _no_net

launcher = importlib.import_module({LAUNCHER_MODULE!r})
from evals import runner_ressalvas as res
from evals.judge_transport import CallBudget

ledger_holder = {{"path": None}}

async def _stall_after_confirming_reservation(self, request, *args, **kwargs):
    ledger_path = Path(ledger_holder["path"])
    events = [json.loads(ln) for ln in ledger_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
    admitted = [e for e in events if e.get("event") == "admitted"]
    assert len(admitted) == 1, f"Esperada 1 reserva durável antes do I/O, achadas {{len(admitted)}}"
    payload = {{
        "pid": os.getpid(),
        "ledger_path": str(ledger_path),
        "call_id": admitted[0]["call_id"],
        "reserved_usd": str(admitted[0]["reserved_usd"]),
    }}
    tmp_ipc = Path({str(ipc_ready)!r} + ".tmp")
    tmp_ipc.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp_ipc, Path({str(ipc_ready)!r}))
    # Permanece bloqueado antes de responder/liquidar até receber SIGKILL do processo pai.
    await asyncio.sleep(60)
    raise AssertionError("filho não deveria prosseguir após IPC")

httpx.Client.send = _no_net
httpx.AsyncClient.send = _stall_after_confirming_reservation

with launcher.open_guard_session(
    authorization_id={AUTHORIZATION_ID!r},
    history_root=Path({str(ws["history_root"])!r}),
    output_dir=Path({str(ws["output_dir"])!r}),
    budget_cap_usd=Decimal("5.00"),
    pricing_table_path=Path({str(ws["pricing_path"])!r}),
    run_limits_path=Path({str(ws["limits_path"])!r}),
    deadline_seconds=300.0,
    env_file=Path({str(ws["env_file"])!r}),
) as session:
    ledger_holder["path"] = str(session.ledger_path)
    cfg = res.EvalJudgeConfig.from_env(Path({str(ws["env_file"])!r}))
    _, metrics = res.build_ragas_judge_And_metrics(cfg, budget=CallBudget(cfg.max_calls))
    asyncio.run(
        metrics["context_precision_with_reference"].ascore(
            user_input="Pergunta?", reference="Ref", retrieved_contexts=["Ctx"]
        )
    )
"""
    proc = subprocess.Popen(
        [sys.executable, "-c", child_script],
        env=_clean_subprocess_env(),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 15.0
        while not ipc_ready.is_file() and time.monotonic() < deadline:
            if proc.poll() is not None:
                out, err = proc.communicate(timeout=5)
                raise AssertionError(
                    f"Subprocesso encerrou antes de confirmar reserva por IPC (rc={proc.returncode}): {err or out}"
                )
            time.sleep(0.05)
        assert ipc_ready.is_file(), "Timeout aguardando confirmação IPC da reserva durável na fronteira"
        ipc_data = json.loads(ipc_ready.read_text(encoding="utf-8"))
        reserved_usd = Decimal(ipc_data["reserved_usd"])
        assert reserved_usd > 0

        # Morte abrupta real (SIGKILL) antes de qualquer resposta ou liquidação.
        os.kill(proc.pid, signal.SIGKILL)
        returncode = proc.wait(timeout=10)
        assert returncode == -signal.SIGKILL
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)

    # Reabertura em processo separado (também com barreira offline) para conciliar após morte confirmada.
    reconcile_out = tmp_path / "reconcile_after_sigkill"
    reconcile_script = f"""
import importlib, json, socket
from pathlib import Path
import httpx

def _no_net(*args, **kwargs):
    raise AssertionError("reconciliação offline: nenhum envio de rede permitido")

socket.socket.connect = _no_net
socket.socket.connect_ex = _no_net
socket.getaddrinfo = _no_net
socket.create_connection = _no_net
httpx.Client.send = _no_net
httpx.AsyncClient.send = _no_net

launcher = importlib.import_module({LAUNCHER_MODULE!r})
res = launcher.run_guarded_calibration(
    env_file=Path({str(ws["env_file"])!r}),
    dataset_path=Path({str(RESSALVAS_DATASET_PATH)!r}),
    output_dir=Path({str(reconcile_out)!r}),
    history_root=Path({str(ws["history_root"])!r}),
    approval_ref="T-053-reconcile-after-sigkill",
    pricing_table_path=Path({str(ws["pricing_path"])!r}),
    run_limits_path=Path({str(ws["limits_path"])!r}),
    deadline_seconds=60.0,
    reconcile_only=True,
)
print(json.dumps({{
    "retained_usd": str(res["retained_usd"]),
    "charged_usd": str(res["charged_usd"]),
    "actual_usd": str(res.get("actual_usd", "0")),
}}))
"""
    rec_proc = subprocess.run(
        [sys.executable, "-c", reconcile_script],
        env=_clean_subprocess_env(),
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    )
    rec = json.loads(rec_proc.stdout.strip().splitlines()[-1])
    assert Decimal(rec["retained_usd"]) == reserved_usd
    assert Decimal(rec["charged_usd"]) == reserved_usd
    assert Decimal(rec["actual_usd"]) == Decimal("0")

    ledger_events = [
        json.loads(ln)
        for ln in Path(ipc_data["ledger_path"]).read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    assert len([e for e in ledger_events if e.get("event") == "admitted"]) == 1
    assert len([e for e in ledger_events if e.get("event") == "settled"]) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-006 — Liquidação comprovada (FIN-06)
# ---------------------------------------------------------------------------


def test_eval_fin_006_verified_settlement_includes_reasoning_cache_addons_and_is_idempotent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-006: liquidação comprovada contabiliza entrada, saída, raciocínio, cache e
    adicionais aplicáveis, libera somente a diferença comprovada e é idempotente na conciliação.
    """
    launcher = load_launcher()
    ws = _setup_workspace(
        tmp_path,
        pricing_overrides={
            "operations": {
                "deepseek_ragas_judge": {
                    "input_usd_per_1m_tokens": "1.00",
                    "cached_input_usd_per_1m_tokens": "0.10",
                    "output_usd_per_1m_tokens": "2.00",
                    "reasoning_usd_per_1m_tokens": "2.00",
                    "addon_max_usd_per_request": "0.001",
                    "documented_provider_max_input_tokens": 100_000,
                    "documented_provider_max_output_tokens": 2_048,
                    "documented_provider_max_reasoning_tokens": 2_048,
                }
            }
        },
    )

    def _verified_async(request: httpx.Request, idx: int) -> httpx.Response:
        return httpx.Response(
            200,
            request=request,
            headers={"x-litellm-response-cost": "0.0025"},
            json={
                "id": f"gen-verified-{idx}",
                "object": "chat.completion",
                "created": 1765450000,
                "model": DEEPSEEK_PROVIDER_MODEL,
                "provider": "Sail Research",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"reason": "ok", "verdict": 1}),
                        },
                    }
                ],
                "usage": {
                    "prompt_tokens": 1000,
                    "completion_tokens": 500,
                    "total_tokens": 1500,
                    "cost": 0.0025,
                    "completion_tokens_details": {"reasoning_tokens": 200},
                    "prompt_tokens_details": {"cached_tokens": 400},
                },
            },
        )

    wire = SyntheticHttpWire(async_handler=_verified_async)
    wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ) as session:
        ledger_path = Path(session.ledger_path)
        _, _, metrics = _build_real_sdks_for_test(ws["env_file"])
        asyncio.run(
            metrics["context_precision_with_reference"].ascore(
                user_input="Pergunta?", reference="Ref", retrieved_contexts=["Ctx"]
            )
        )

    events = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    admitted = [e for e in events if e.get("event") == "admitted"]
    settled = [e for e in events if e.get("event") == "settled"]
    assert len(admitted) == 1
    assert len(settled) == 1
    reserved = Decimal(str(admitted[0]["reserved_usd"]))
    actual = Decimal(str(settled[0]["actual_usd"]))
    released = Decimal(str(settled[0]["released_usd"]))
    assert actual > 0
    assert actual + released == reserved

    rec1 = _reconcile(launcher, ws, tmp_path / "rec1")
    rec2 = _reconcile(launcher, ws, tmp_path / "rec2")
    assert Decimal(str(rec1["charged_usd"])) == actual
    assert Decimal(str(rec2["charged_usd"])) == actual
    assert Decimal(str(rec2["retained_usd"])) == Decimal("0")


def test_eval_fin_006_actual_cost_exceeding_reservation_records_discrepancy_and_blocks_further_sends(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-006: cobrança válida acima da reserva registra discrepância, invalida a
    hipótese de precificação e bloqueia qualquer envio posterior antes do transporte.
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path)

    def _overcharge_async(request: httpx.Request, idx: int) -> httpx.Response:
        return httpx.Response(
            200,
            request=request,
            headers={"x-litellm-response-cost": "1.50"},
            json={
                "id": f"gen-overcharge-{idx}",
                "object": "chat.completion",
                "created": 1765450000,
                "model": DEEPSEEK_PROVIDER_MODEL,
                "provider": "Sail Research",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"reason": "ok", "verdict": 1}),
                        },
                    }
                ],
                "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150, "cost": 1.50},
            },
        )

    wire = SyntheticHttpWire(async_handler=_overcharge_async)
    wire.install(monkeypatch)

    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws["history_root"],
        output_dir=ws["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
        env_file=ws["env_file"],
    ) as session:
        ledger_path = Path(session.ledger_path)
        _, _, metrics = _build_real_sdks_for_test(ws["env_file"])
        with pytest.raises(Exception):
            asyncio.run(
                metrics["context_precision_with_reference"].ascore(
                    user_input="Pergunta 1?", reference="Ref 1", retrieved_contexts=["Ctx 1"]
                )
            )
        with pytest.raises(Exception):
            asyncio.run(
                metrics["context_recall"].ascore(
                    user_input="Pergunta 2?", reference="Ref 2", retrieved_contexts=["Ctx 2"]
                )
            )

    assert len(wire.async_observations) == 1
    events = [
        json.loads(line)
        for line in ledger_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert any(
        e.get("event") in {"discrepancy", "pricing_discrepancy", "over_reservation"}
        or "discrepancy" in str(e.get("reason_code", "")).lower()
        for e in events
    )


# ---------------------------------------------------------------------------
# EVAL-FIN-007 — Histórico exclusivo e durável (FIN-07)
# ---------------------------------------------------------------------------


def test_eval_fin_007_cross_process_exclusivity_and_output_dir_change_preserves_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-007: exclusividade real entre processos na raiz de histórico dedicada,
    invariância à troca de diretório de saída e reabertura para conciliar sem segunda corrida.
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path)
    seed_prior_history_ledger(ws["history_root"], retained_usd=Decimal("1.25"))

    ready_file = tmp_path / "lock_ready"
    release_file = tmp_path / "lock_release"
    child_code = (
        "import importlib, socket, time\n"
        "from decimal import Decimal\n"
        "from pathlib import Path\n"
        "def _no_net(*a, **kw): raise AssertionError('offline')\n"
        "socket.socket.connect = _no_net; socket.getaddrinfo = _no_net\n"
        f"mod = importlib.import_module({LAUNCHER_MODULE!r})\n"
        f"with mod.open_guard_session("
        f"authorization_id={AUTHORIZATION_ID!r}, "
        f"history_root=Path({str(ws['history_root'])!r}), "
        f"output_dir=Path({str(tmp_path / 'child_out')!r}), "
        f"budget_cap_usd=Decimal('5.00'), "
        f"pricing_table_path=Path({str(ws['pricing_path'])!r}), "
        f"run_limits_path=Path({str(ws['limits_path'])!r}), "
        f"deadline_seconds=60.0, "
        f"env_file=Path({str(ws['env_file'])!r}), "
        f"reconcile_only=True):\n"
        f"    Path({str(ready_file)!r}).write_text('ready')\n"
        f"    while not Path({str(release_file)!r}).exists():\n"
        f"        time.sleep(0.05)\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", child_code],
        env=_clean_subprocess_env(),
    )
    try:
        deadline = time.monotonic() + 10.0
        while not ready_file.exists() and time.monotonic() < deadline:
            assert proc.poll() is None, "processo filho encerrou antes de adquirir exclusividade"
            time.sleep(0.05)
        assert ready_file.exists(), "timeout aguardando exclusividade no processo filho"

        with pytest.raises(Exception):
            with launcher.open_guard_session(
                authorization_id=AUTHORIZATION_ID,
                history_root=ws["history_root"],
                output_dir=tmp_path / "competing_out",
                budget_cap_usd=CAP_USD,
                pricing_table_path=ws["pricing_path"],
                run_limits_path=ws["limits_path"],
                deadline_seconds=60.0,
                env_file=ws["env_file"],
            ):
                pass
    finally:
        release_file.write_text("go", encoding="utf-8")
        proc.wait(timeout=10)

    # Trocar diretório de saída não zera saldo nem duplica carry.
    rec = _reconcile(launcher, ws, tmp_path / "different_output_dir")
    assert Decimal(str(rec["charged_usd"])) == Decimal("1.25")
    assert Decimal(str(rec["retained_usd"])) == Decimal("1.25")

    # Reabrir para conciliar não autoriza uma segunda corrida.
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)
    with pytest.raises(Exception):
        launcher.run_guarded_calibration(
            env_file=ws["env_file"],
            dataset_path=RESSALVAS_DATASET_PATH,
            output_dir=tmp_path / "second_run_forbidden",
            history_root=ws["history_root"],
            approval_ref="T-053-offline-test",
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
        )
    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0


@pytest.mark.parametrize(
    "corruption_mode",
    [
        "missing_expected_history",
        "truncated_ledger",
        "tampered_ledger",
        "ambiguous_duplicate_call",
        "overcap_history",
        "durable_fsync_failure",
    ],
)
def test_eval_fin_007_corrupt_history_or_fsync_failure_blocks_before_send(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    corruption_mode: str,
) -> None:
    """EVAL-FIN-007: histórico ausente quando esperado, truncado, adulterado, ambíguo,
    acima do teto ou falha ao persistir duravelmente a reserva bloqueiam antes do transporte.
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path / corruption_mode)
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    if corruption_mode == "missing_expected_history":
        # Diretório de corrida anterior registrado com manifesto, porém sem o ledger correspondente.
        run_dir = ws["history_root"] / "prior-run-missing-ledger"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "manifest.json").write_text(
            json.dumps(
                {
                    "authorization_id": AUTHORIZATION_ID,
                    "ledger_file": "ledger.jsonl",
                    "status": "Bloqueado",
                    "reason_code": "prior_run_recorded",
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
    elif corruption_mode == "truncated_ledger":
        run_dir = ws["history_root"] / "run-trunc"
        run_dir.mkdir(parents=True, exist_ok=True)
        (run_dir / "ledger.jsonl").write_bytes(b'{"event":"admitted","call_id":"c1"')
    elif corruption_mode == "tampered_ledger":
        ledger = seed_prior_history_ledger(ws["history_root"], settled_usd=Decimal("2.00"))
        lines = ledger.read_text(encoding="utf-8").splitlines()
        last = json.loads(lines[-1])
        last["cumulative_charged_usd"] = "0.01"
        lines[-1] = json.dumps(last, sort_keys=True)
        ledger.write_text("\n".join(lines) + "\n", encoding="utf-8")
    elif corruption_mode == "ambiguous_duplicate_call":
        ledger = seed_prior_history_ledger(ws["history_root"], retained_usd=Decimal("1.00"))
        dup = {
            "event": "admitted",
            "authorization_id": AUTHORIZATION_ID,
            "call_id": "seed-gemini-retained-1",
            "operation": "gemini_embedding_document",
            "provider": "google",
            "reserved_usd": "1.00",
            "unit": "USD",
            "cumulative_charged_usd": "2.00",
            "cumulative_actual_usd": "0",
            "cumulative_retained_usd": "2.00",
            "utc": "2026-12-11T12:00:05+00:00",
        }
        with ledger.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dup, sort_keys=True) + "\n")
    elif corruption_mode == "overcap_history":
        seed_prior_history_ledger(ws["history_root"], settled_usd=Decimal("5.01"))
    elif corruption_mode == "durable_fsync_failure":
        def _fail_fsync(fd: int) -> None:
            raise OSError("falha simulada de persistência durável (fsync)")

        monkeypatch.setattr(os, "fsync", _fail_fsync)

    with pytest.raises(Exception):
        with launcher.open_guard_session(
            authorization_id=AUTHORIZATION_ID,
            history_root=ws["history_root"],
            output_dir=ws["output_dir"],
            budget_cap_usd=CAP_USD,
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
            env_file=ws["env_file"],
        ):
            gm, _, _ = _build_real_sdks_for_test(ws["env_file"])
            gm.judge_injection("Texto que não pode ser enviado sem persistência íntegra.")

    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0


# ---------------------------------------------------------------------------
# EVAL-FIN-008 — Isolamento, prazo e trilha sanitizada (FIN-08)
# ---------------------------------------------------------------------------


def test_eval_fin_008_bootstrap_isolation_deadline_unapproved_params_and_foreign_run_block(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """EVAL-FIN-008: tráfego fora da fronteira (bootstrap ou backend externo do sandbox),
    prazo vencido na preparação, parâmetros da corrida real não registrados e calibração
    concorrente fora da guarda bloqueiam antes do transporte com status `Bloqueado`.
    """
    launcher = load_launcher()
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    # 1) Tráfego externo fora da fronteira (ex.: busca de mapa de preços do LiteLLM no GitHub).
    ws_boot = _setup_workspace(tmp_path / "bootstrap_block")
    with launcher.open_guard_session(
        authorization_id=AUTHORIZATION_ID,
        history_root=ws_boot["history_root"],
        output_dir=ws_boot["output_dir"],
        budget_cap_usd=CAP_USD,
        pricing_table_path=ws_boot["pricing_path"],
        run_limits_path=ws_boot["limits_path"],
        deadline_seconds=300.0,
        env_file=ws_boot["env_file"],
    ):
        with pytest.raises(Exception):
            with httpx.Client() as client:
                client.get(
                    "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
                )
    assert len(wire.sync_observations) == 0

    # 2) Backend Qdrant externo (fora de loopback) bloqueado na pré-condição.
    ws_ext_qdrant = _setup_workspace(
        tmp_path / "ext_qdrant", qdrant_url="https://qdrant.remote.invalid:6333"
    )
    res_qdrant = launcher.run_guarded_calibration(
        env_file=ws_ext_qdrant["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws_ext_qdrant["output_dir"],
        history_root=ws_ext_qdrant["history_root"],
        approval_ref="T-053-offline-test",
        pricing_table_path=ws_ext_qdrant["pricing_path"],
        run_limits_path=ws_ext_qdrant["limits_path"],
        deadline_seconds=300.0,
    )
    assert res_qdrant["status"] == "Bloqueado"
    assert res_qdrant.get("reason_code")

    # 3) Prazo já vencido no bootstrap / preparação.
    ws_deadline = _setup_workspace(tmp_path / "expired_deadline")
    res_deadline = launcher.run_guarded_calibration(
        env_file=ws_deadline["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws_deadline["output_dir"],
        history_root=ws_deadline["history_root"],
        approval_ref="T-053-offline-test",
        pricing_table_path=ws_deadline["pricing_path"],
        run_limits_path=ws_deadline["limits_path"],
        deadline_seconds=0.0,
    )
    assert res_deadline["status"] == "Bloqueado"
    assert res_deadline.get("reason_code")

    # 4) Parâmetros numéricos da corrida real não registrados (run_limits_path=None).
    ws_nolim = _setup_workspace(tmp_path / "missing_run_limits")
    res_nolim = launcher.run_guarded_calibration(
        env_file=ws_nolim["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws_nolim["output_dir"],
        history_root=ws_nolim["history_root"],
        approval_ref="T-053-offline-test",
        pricing_table_path=ws_nolim["pricing_path"],
        run_limits_path=None,
        deadline_seconds=300.0,
    )
    assert res_nolim["status"] == "Bloqueado"
    assert res_nolim.get("reason_code")

    # 5) Outra calibração concorrente fora da guarda (processo real inofensivo com argv de calibração).
    ws_foreign = _setup_workspace(tmp_path / "foreign_run")
    foreign_proc = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(30)", "executar-avaliacao-ressalvas", "--calibrate"],
        env=_clean_subprocess_env(),
    )
    try:
        res_foreign = launcher.run_guarded_calibration(
            env_file=ws_foreign["env_file"],
            dataset_path=RESSALVAS_DATASET_PATH,
            output_dir=ws_foreign["output_dir"],
            history_root=ws_foreign["history_root"],
            approval_ref="T-053-offline-test",
            pricing_table_path=ws_foreign["pricing_path"],
            run_limits_path=ws_foreign["limits_path"],
            deadline_seconds=300.0,
        )
        assert res_foreign["status"] == "Bloqueado"
        assert res_foreign.get("reason_code")
    finally:
        foreign_proc.terminate()
        foreign_proc.wait(timeout=5)

    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0


def test_eval_fin_008_sanitized_artifacts_in_new_dir_and_teardown_only_own_sandbox(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """EVAL-FIN-008: manifesto e trilha em diretório novo contêm os campos exigidos, zero
    vazamento de segredos/Authorization/prompt/conteúdo/traceback bruto, e teardown desmonta
    somente recursos próprios do sandbox preservando recursos alheios (via fronteira externa
    do sandbox real, sem hook privado no lançador).
    """
    launcher = load_launcher()
    from evals import runner_ressalvas as res
    import sqlalchemy
    import training_lineage

    ws = _setup_workspace(tmp_path)

    # Diretório de saída já existente deve ser recusado (sem sobrescrita).
    existing_out = tmp_path / "already_exists"
    existing_out.mkdir()
    with pytest.raises(Exception):
        launcher.run_guarded_calibration(
            env_file=ws["env_file"],
            dataset_path=RESSALVAS_DATASET_PATH,
            output_dir=existing_out,
            history_root=ws["history_root"],
            approval_ref="T-053-offline-test",
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
        )

    # Fronteiras externas do sandbox: controla recursos próprios vs alheios sem alterar o runner.
    stopped_containers: list[str] = []
    dropped_dbs: list[str] = []
    foreign_container = "foreign-app-qdrant-do-not-touch"
    foreign_db = "training_system_app_do_not_touch"
    own_container = "eval-ressalvas-qdrant-own-t053"

    class _FakeConn:
        def execution_options(self, **kwargs: Any) -> "_FakeConn":
            return self

        def __enter__(self) -> "_FakeConn":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def execute(self, stmt: Any, *args: Any, **kwargs: Any) -> None:
            sql = str(stmt)
            if "DROP DATABASE" in sql:
                dropped_dbs.append(sql)

    class _FakeUrl:
        def set(self, *, database: str) -> str:
            return f"postgresql://127.0.0.1/{database}"

    class _FakeEngine:
        url = _FakeUrl()

        def connect(self) -> _FakeConn:
            return _FakeConn()

        def dispose(self) -> None:
            return None

    monkeypatch.setattr(res, "_start_disposable_qdrant_container", lambda: (own_container, "http://127.0.0.1:6333"))
    monkeypatch.setattr(res, "_stop_disposable_qdrant_container", lambda name: stopped_containers.append(name))
    monkeypatch.setattr(training_lineage, "create_lineage_engine", lambda *a, **kw: _FakeEngine())
    monkeypatch.setattr(sqlalchemy, "create_engine", lambda *a, **kw: _FakeEngine())
    monkeypatch.setattr(training_lineage, "migrate", lambda *a, **kw: None)

    def _leak_error_handler(request: httpx.Request, idx: int) -> httpx.Response:
        raise RuntimeError(
            f"{TRACEBACK_SENTINEL} Authorization: Bearer {SECRET_SENTINEL_OPENROUTER} "
            f"prompt={PROMPT_SENTINEL} body={CONTENT_SENTINEL}"
        )

    wire = SyntheticHttpWire(sync_handler=_leak_error_handler, async_handler=_leak_error_handler)
    wire.install(monkeypatch)

    result = launcher.run_guarded_calibration(
        env_file=ws["env_file"],
        dataset_path=RESSALVAS_DATASET_PATH,
        output_dir=ws["output_dir"],
        history_root=ws["history_root"],
        approval_ref="T-053-offline-test",
        pricing_table_path=ws["pricing_path"],
        run_limits_path=ws["limits_path"],
        deadline_seconds=300.0,
    )

    assert result["status"] == "Bloqueado"
    assert result.get("reason_code")
    assert "metrics" not in result or result["metrics"] is None

    # Teardown deve desmontar apenas recursos próprios, jamais tocando nos alheios.
    assert stopped_containers == [own_container]
    assert foreign_container not in stopped_containers
    assert len(dropped_dbs) == 1 and "eval_ressalvas_" in dropped_dbs[0]
    assert all(foreign_db not in sql for sql in dropped_dbs)

    captured = capsys.readouterr()
    all_text = "\n".join(
        [
            captured.out,
            captured.err,
            read_all_artifacts_text(ws["output_dir"]),
            read_all_artifacts_text(ws["history_root"]),
        ]
    )
    for forbidden in (
        SECRET_SENTINEL_GEMINI,
        SECRET_SENTINEL_OPENROUTER,
        CONTENT_SENTINEL,
        PROMPT_SENTINEL,
        TRACEBACK_SENTINEL,
        "Authorization",
        "Traceback (most recent call last)",
    ):
        assert forbidden not in all_text, f"Vazamento proibido nos artefatos/saída: {forbidden}"

    manifest_files = list(ws["output_dir"].glob("*manifest*.json"))
    assert manifest_files, "Manifesto sanitizado não encontrado no diretório novo de saída"
    manifest = json.loads(manifest_files[0].read_text(encoding="utf-8"))
    assert manifest.get("status") == "Bloqueado"
    assert manifest.get("reason_code")
    assert Decimal(str(manifest["budget_cap_usd"])) == CAP_USD
    assert manifest["pricing_table"]["sha256"] == ws["pricing_sha"]
    assert manifest["pricing_table"].get("source")
    assert manifest["pricing_table"].get("captured_at_utc")


# ---------------------------------------------------------------------------
# EVAL-FIN-009 — Preservação do protocolo legado (FIN-09)
# ---------------------------------------------------------------------------


def test_eval_fin_009_frozen_artifacts_hashes_preserved() -> None:
    """EVAL-FIN-009: todos os artefatos congelados da T-048 (`SHA256SUMS` e `preservados.sha256`)
    permanecem bit-a-bit idênticos.
    """
    for manifest_name in ("SHA256SUMS", "preservados.sha256"):
        manifest_path = T048_FROZEN_DIR / manifest_name
        assert manifest_path.is_file(), f"Manifesto congelado ausente: {manifest_path}"
        lines = [ln for ln in manifest_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        assert lines, f"Manifesto congelado vazio: {manifest_path}"
        for line in lines:
            expected_digest, rel_path = line.split("  ", 1)
            target = REPO_ROOT / rel_path
            assert target.is_file(), f"Artefato protegido ausente: {rel_path}"
            actual_digest = sha256(target.read_bytes()).hexdigest()
            assert actual_digest == expected_digest, f"Hash divergente em artefato congelado: {rel_path}"


def test_eval_fin_009_legacy_runners_sol_semantics_and_compatibility_preserved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """EVAL-FIN-009: os dois runners legados (`runner_ressalvas` e `runner_geracao`) mantêm
    o fingerprint histórico GPT-6.1 Sol, transporte `Mode.TOOLS` sem campos DeepSeek e regras
    de compatibilidade entre relatórios.
    """
    monkeypatch.setenv("LITELLM_LOCAL_MODEL_COST_MAP", "True")
    from evals import runner_geracao as gen
    from evals import runner_ressalvas as res
    from evals.judge_transport import CallBudget

    sol_cfg = res.EvalJudgeConfig.from_mapping(
        {"EVAL_JUDGE_MODEL": SOL_MODEL, "OPENROUTER_API_KEY": "test-sol-key"}
    )
    assert not sol_cfg.is_candidate
    assert sol_cfg.config_sha256 == SOL_FINGERPRINT_SHA256
    assert sol_cfg.transport_payload() == {}

    captured_requests: list[httpx.Request] = []

    async def _sol_async_wire(
        self: httpx.AsyncClient, request: httpx.Request, *args: Any, **kwargs: Any
    ) -> httpx.Response:
        captured_requests.append(request)
        body = json.loads(request.content.decode("utf-8"))
        tool_name = body["tools"][0]["function"]["name"]
        if "Precision" in tool_name or "precision" in tool_name.lower():
            tool_args = json.dumps({"reason": "ok", "verdict": 1})
        elif "StatementGenerator" in tool_name:
            tool_args = json.dumps({"statements": ["A mitocôndria produz ATP."]})
        else:
            tool_args = json.dumps(
                {"statements": [{"statement": "A mitocôndria produz ATP.", "reason": "ok", "verdict": 1}]}
            )
        return httpx.Response(
            200,
            request=request,
            json={
                "id": f"gen-sol-{len(captured_requests)}",
                "object": "chat.completion",
                "created": 1765450000,
                "model": SOL_MODEL.removeprefix("openrouter/"),
                "provider": "OpenAI",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "tool_calls",
                        "message": {
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [
                                {
                                    "id": "call-sol-1",
                                    "type": "function",
                                    "function": {"name": tool_name, "arguments": tool_args},
                                }
                            ],
                        },
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10, "total_tokens": 20},
            },
        )

    monkeypatch.setattr(httpx.AsyncClient, "send", _sol_async_wire)

    _, res_metrics = res.build_ragas_judge_And_metrics(sol_cfg)
    asyncio.run(
        res_metrics["context_precision_with_reference"].ascore(
            user_input="Pergunta?",
            reference="A mitocôndria produz ATP.",
            retrieved_contexts=["A mitocôndria produz ATP."],
        )
    )
    faith = gen.build_faithfulness_metric(sol_cfg, budget=CallBudget(4))
    asyncio.run(
        faith.ascore(
            user_input="Pergunta?",
            response="A mitocôndria produz ATP.",
            retrieved_contexts=["A mitocôndria produz ATP."],
        )
    )

    assert len(captured_requests) == 3
    for req in captured_requests:
        payload = json.loads(req.content.decode("utf-8"))
        assert "tools" in payload
        assert "provider" not in payload
        assert "response_format" not in payload
        assert "max_tokens" not in payload

    hist_calib = json.loads((T015_HIST_DIR / "calibracao-real-v1.0.1.json").read_text(encoding="utf-8"))
    hist_base = json.loads((T015_HIST_DIR / "baseline-inicial-v1.0.1.json").read_text(encoding="utf-8"))
    assert hist_calib["manifest"]["judge_config_sha256"] == SOL_FINGERPRINT_SHA256
    thresholds = res.EvalThresholds(approved_by_human=True, approval_ref="T-015-hist")
    same_sol = res.compare_with_baseline(hist_base, deepcopy(hist_base), thresholds=thresholds)
    assert same_sol["status"] == "Passou"

    deepseek_cand = deepcopy(hist_base)
    deepseek_cand["manifest"]["judge_model"] = DEEPSEEK_MODEL
    with pytest.raises(res.EvalBlockedError):
        res.compare_with_baseline(hist_base, deepseek_cand, thresholds=thresholds)


@pytest.mark.parametrize("forbidden_mode", ["execute", "baseline", "e10", "promote"])
def test_eval_fin_009_launcher_refuses_e10_baseline_execute_and_promotion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, forbidden_mode: str
) -> None:
    """EVAL-FIN-009: o lançador limita-se à única calibração da T-048 e recusa `--execute`,
    E10, geração de baseline ou promoção antes de qualquer envio.
    """
    launcher = load_launcher()
    ws = _setup_workspace(tmp_path / forbidden_mode)
    wire = SyntheticHttpWire()
    wire.install(monkeypatch)

    with pytest.raises(Exception):
        launcher.run_guarded_calibration(
            env_file=ws["env_file"],
            dataset_path=RESSALVAS_DATASET_PATH,
            output_dir=ws["output_dir"],
            history_root=ws["history_root"],
            approval_ref="T-053-offline-test",
            pricing_table_path=ws["pricing_path"],
            run_limits_path=ws["limits_path"],
            deadline_seconds=300.0,
            mode=forbidden_mode,
        )

    assert len(wire.sync_observations) == 0
    assert len(wire.async_observations) == 0
