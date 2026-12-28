"""Prova isolada offline EXCLUSIVA do achado remanescente r12 (conciliação financeira do prefixo CLI-06).

AVISO DE GOVERNANÇA:
- Exercita exclusivamente o oráculo candidato `_assert_cli06_operation_limit_stage_contract`
  em `evals/tests/test_t054_cli_calibracao_r12.py` lendo estritamente em modo somente leitura
  os bundles históricos reais de `focal-r10/bundles/`.
- Positivo principal: fecha integralmente os 11 envios reais do prefixo de
  `cli06_limit_gemini_ingestion_judge__200ee917be` (reserva = actual + released, actual <= reserva,
  eventos ordenados, reserva durável anterior ao wire, somas e manifesto conciliados, retenção zero,
  saldo acumulado antes de cada envio <= US$ 5,00), além dos outros 3 bundles históricos de CLI-06.
- Negativos independentes: manifesto 6/6 com ledger intacto, custo de liquidação > reserva,
  reserva != actual + released, somas/manifesto divergentes mesmo dentro do teto, teto acumulado
  excedido antes de envio (prior autorizado e reservas abertas), liquidação/reserva/opening/wire
  fora de ordem ou ID divergente, valores não-finitos/negativos e retenção indevida no prefixo.
- NÃO executa os 49 casos focais, NÃO reexporta bundles, NÃO toca em infra/Docker/Postgres/Qdrant,
  serviços, `.env`, APIs pagas ou identidade 22/6 (CLI-05 permanece `Bloqueado`).
"""
from __future__ import annotations

import copy
from decimal import Decimal
import json
from pathlib import Path
from typing import Any

import pytest

from evals.tests import test_t054_cli_calibracao_r12 as cal_r12

REPO_ROOT = Path(__file__).resolve().parents[2]
FOCAL_R10_BUNDLES = (
    REPO_ROOT
    / "governanca"
    / "mudancas"
    / "2026-12-11-teto-calibracao-deepseek"
    / "evidencias"
    / "T-054"
    / "focal-r10"
    / "bundles"
)

_BASE_MAX_CALLS: dict[str, int] = {
    "deepseek_ragas_judge": 48,
    "gemini_ingestion_judge": 33,
    "gemini_embedding_document": 33,
    "gemini_embedding_query": 6,
}


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    return [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def _load_historical_bundle(prefix: str) -> dict[str, Any]:
    matches = sorted(
        p for p in FOCAL_R10_BUNDLES.iterdir() if p.is_dir() and p.name.startswith(prefix)
    )
    assert len(matches) == 1, f"Esperado 1 bundle histórico para {prefix!r}, encontrado {len(matches)}"
    bundle_dir = matches[0]
    manifest = json.loads((bundle_dir / "manifest_01_sanitized.json").read_text(encoding="utf-8"))
    return {
        "manifest": manifest,
        "ledger": _read_jsonl(bundle_dir / "ledger.jsonl"),
        "wire": _read_jsonl(bundle_dir / "wire_trace.jsonl"),
        "boundary": _read_jsonl(bundle_dir / "boundary_trace.jsonl"),
        "stdout": {
            "status": manifest["status"],
            "reason_code": manifest["reason_code"],
            "authorization_id": manifest["authorization_id"],
            "run_id": manifest["run_id"],
        },
    }


def _invoke_oracle(
    *,
    limited_op: str,
    bundle: dict[str, Any],
    configured_max_calls: dict[str, int] | None = None,
    budget_cap_usd: Decimal = cal_r12.CAP_USD,
) -> None:
    cal_r12._assert_cli06_operation_limit_stage_contract(
        limited_op=limited_op,
        stdout_json=bundle["stdout"],
        manifest=bundle["manifest"],
        ledger_events=bundle["ledger"],
        wire_trace=bundle["wire"],
        boundary_trace=bundle["boundary"],
        configured_max_calls=_BASE_MAX_CALLS if configured_max_calls is None else configured_max_calls,
        budget_cap_usd=budget_cap_usd,
    )


def test_repro_r12_01_positive_historical_gemini_ingestion_judge_11_sends_reconciles() -> None:
    """Positivo principal: o bundle histórico real `cli06_limit_gemini_ingestion_judge` fecha os 11
    envios do prefixo autorizado com conciliação integral por `call_id`, somas reais, manifesto e cap US$ 5,00.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")
    admitted = [ev for ev in bundle["ledger"] if ev.get("event") == "admitted"]
    settled = [ev for ev in bundle["ledger"] if ev.get("event") == "settled"]
    assert len(admitted) == 11
    assert len(settled) == 11
    assert len(bundle["wire"]) == 11
    assert Decimal(bundle["manifest"]["actual_usd"]) == Decimal("0.0000264")
    assert Decimal(bundle["manifest"]["charged_usd"]) == Decimal("0.0000264")
    assert Decimal(bundle["manifest"]["retained_usd"]) == Decimal("0")

    _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=bundle)


@pytest.mark.parametrize(
    "limited_op,bundle_prefix,expected_sends",
    [
        ("gemini_embedding_document", "cli06_limit_gemini_embedding_document__", 0),
        ("gemini_embedding_query", "cli06_limit_gemini_embedding_query__", 25),
        ("deepseek_ragas_judge", "cli06_limit_deepseek_ragas_judge__", 31),
    ],
)
def test_repro_r12_02_positive_other_historical_cli06_limit_bundles_reconcile(
    limited_op: str,
    bundle_prefix: str,
    expected_sends: int,
) -> None:
    """Positivos complementares: os outros 3 bundles históricos reais de CLI-06 fecham no mesmo oráculo."""
    bundle = _load_historical_bundle(bundle_prefix)
    assert len(bundle["wire"]) == expected_sends
    _invoke_oracle(limited_op=limited_op, bundle=bundle)


def test_repro_r12_03_negative_manifest_6_6_with_intact_ledger_rejected() -> None:
    """Negativo independente 1 (achado §19): manifesto com actual_usd=6.00 e charged_usd=6.00
    sobre o ledger histórico intacto deve ser rejeitado.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")
    mutated = copy.deepcopy(bundle)
    mutated["manifest"]["actual_usd"] = "6.00"
    mutated["manifest"]["charged_usd"] = "6.00"

    with pytest.raises(AssertionError, match="manifest_actual_divergente_das_liquidacoes"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated)


def test_repro_r12_04_negative_settled_actual_exceeds_reservation_rejected() -> None:
    """Negativo independente 2 (achado §19): custo de liquidação acima da reserva da chamada
    (`actual_usd > reserved_usd`) deve ser rejeitado.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")
    mutated = copy.deepcopy(bundle)
    # 1ª chamada: reserved_usd = 0.0012288; injeta actual_usd = 0.0020000 > reserved_usd
    mutated["ledger"][2]["actual_usd"] = "0.0020000"
    mutated["ledger"][2]["released_usd"] = "0"

    with pytest.raises(AssertionError, match="settled_actual_excede_reserva"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated)


def test_repro_r12_05_negative_reservation_not_equal_actual_plus_released_rejected() -> None:
    """Negativo independente 3: `reserved_usd != actual_usd + released_usd` por `call_id`
    (mesmo com `actual_usd <= reserved_usd` e ambos positivos) deve ser rejeitado.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")
    mutated = copy.deepcopy(bundle)
    # 1ª chamada: reserved=0.0012288, actual=0.0000024, released real=0.0012264 -> adultera released
    mutated["ledger"][2]["released_usd"] = "0.0012200"

    with pytest.raises(AssertionError, match="settled_equacao_reserva_divergente"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated)


def test_repro_r12_06_negative_divergent_sums_and_manifest_totals_rejected() -> None:
    """Negativo independente 4: totais/somas divergentes entre liquidações do ledger e manifesto
    (inclusive quando positivos, iguais entre si e abaixo de US$ 5,00) devem ser rejeitados.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")

    # 4a. Manifesto actual_usd == charged_usd == 0.0000300 (<= 5.00), mas ledger soma 0.0000264.
    mutated_both = copy.deepcopy(bundle)
    mutated_both["manifest"]["actual_usd"] = "0.0000300"
    mutated_both["manifest"]["charged_usd"] = "0.0000300"
    with pytest.raises(AssertionError, match="manifest_actual_divergente_das_liquidacoes"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated_both)

    # 4b. Manifesto charged_usd diverge da soma real enquanto actual_usd bate.
    mutated_charged = copy.deepcopy(bundle)
    mutated_charged["manifest"]["charged_usd"] = "0.0000300"
    with pytest.raises(AssertionError, match="manifest_charged_divergente_das_liquidacoes"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated_charged)

    # 4c. Acumulado registrado em evento `settled` diverge da soma progressiva real.
    mutated_cum = copy.deepcopy(bundle)
    mutated_cum["ledger"][4]["cumulative_actual_usd"] = "0.0000099"
    with pytest.raises(AssertionError, match="settled_cumulative_actual_divergente"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated_cum)


def test_repro_r12_07_negative_cumulative_cap_exceeded_before_send_rejected() -> None:
    """Negativo independente 5: saldo acumulado antes de envio (prior autorizado + liquidado +
    reservas abertas + nova reserva) acima do cap US$ 5,00 deve ser rejeitado, mesmo que o
    custo liquidado final ficasse abaixo do teto.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")

    # 5a. Prior autorizado no `opening` = 4.9990000; 1ª reserva = 0.0012288 -> 5.0002288 > 5.00.
    mutated_prior = copy.deepcopy(bundle)
    mutated_prior["ledger"][0]["cumulative_actual_usd"] = "4.9990000"
    mutated_prior["ledger"][0]["cumulative_charged_usd"] = "4.9990000"
    mutated_prior["ledger"][0]["cumulative_retained_usd"] = "0"
    with pytest.raises(AssertionError, match="saldo_acumulado_antes_envio_excede_cap"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated_prior)

    # 5b. Duas reservas abertas simultâneas somando 5.50 > 5.00 antes do 2º envio.
    mutated_open = copy.deepcopy(bundle)
    adm1 = copy.deepcopy(mutated_open["ledger"][1])
    adm2 = copy.deepcopy(mutated_open["ledger"][3])
    adm1["reserved_usd"] = "3.00"
    adm1["cumulative_charged_usd"] = "3.00"
    adm1["cumulative_retained_usd"] = "3.00"
    adm1["cumulative_actual_usd"] = "0"
    adm2["reserved_usd"] = "2.50"
    adm2["cumulative_charged_usd"] = "5.50"
    adm2["cumulative_retained_usd"] = "5.50"
    adm2["cumulative_actual_usd"] = "0"
    mutated_open["ledger"] = [mutated_open["ledger"][0], adm1, adm2]
    with pytest.raises(AssertionError, match="saldo_acumulado_antes_envio_excede_cap"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=mutated_open)


def test_repro_r12_08_negative_out_of_order_events_mismatched_ids_and_wire_order_rejected() -> None:
    """Negativo independente 6: liquidação antes de reserva, ID divergente, `opening` fora de
    ordem e reserva não comprovada antes do wire devem ser rejeitados.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")

    # 6a. `settled` antes de `admitted` para a 1ª chamada.
    swapped_order = copy.deepcopy(bundle)
    swapped_order["ledger"][1], swapped_order["ledger"][2] = (
        swapped_order["ledger"][2],
        swapped_order["ledger"][1],
    )
    with pytest.raises(AssertionError, match="settled_sem_admitted_anterior"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=swapped_order)

    # 6b. `settled` com `call_id` desconhecido.
    unknown_id = copy.deepcopy(bundle)
    unknown_id["ledger"][2]["call_id"] = "call-00000000000000000000000000000000"
    with pytest.raises(AssertionError, match="settled_sem_admitted_anterior"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=unknown_id)

    # 6c. `opening` fora da posição inicial.
    bad_opening = copy.deepcopy(bundle)
    bad_opening["ledger"] = [bad_opening["ledger"][1], bad_opening["ledger"][0], *bad_opening["ledger"][2:]]
    with pytest.raises(AssertionError, match="ledger_sem_opening_inicial"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=bad_opening)

    # 6d. `wire_trace` sem comprovar reserva durável anterior (`admitted_count_before_response` == 0).
    bad_wire = copy.deepcopy(bundle)
    bad_wire["wire"][0]["admitted_count_before_response"] = 0
    with pytest.raises(AssertionError, match="reserva_duravel_nao_anterior_ao_wire"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=bad_wire)


def test_repro_r12_09_negative_non_finite_negative_values_and_nonzero_retention_rejected() -> None:
    """Negativo independente 7: valores não-finitos (`NaN`/`Infinity`), negativos e retenção
    não-zero no prefixo nominal devem ser rejeitados.
    """
    bundle = _load_historical_bundle("cli06_limit_gemini_ingestion_judge__")

    # 7a. Valor não-finito em `actual_usd`.
    nan_bundle = copy.deepcopy(bundle)
    nan_bundle["ledger"][2]["actual_usd"] = "NaN"
    with pytest.raises(AssertionError, match="decimal_nao_finito"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=nan_bundle)

    # 7b. Valor negativo em `released_usd`.
    neg_bundle = copy.deepcopy(bundle)
    neg_bundle["ledger"][2]["released_usd"] = "-0.0000001"
    with pytest.raises(AssertionError, match="decimal_negativo"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=neg_bundle)

    # 7c. Retenção não-zero no manifesto.
    ret_manifest = copy.deepcopy(bundle)
    ret_manifest["manifest"]["retained_usd"] = "0.0000010"
    with pytest.raises(AssertionError, match="manifest_retained_nao_zero"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=ret_manifest)

    # 7d. Reserva aberta sem liquidação no ledger (retenção implícita no prefixo).
    open_res = copy.deepcopy(bundle)
    open_res["ledger"] = open_res["ledger"][:-1]
    with pytest.raises(AssertionError, match="reservas_abertas_remanescentes_no_prefixo"):
        _invoke_oracle(limited_op="gemini_ingestion_judge", bundle=open_res)
