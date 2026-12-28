"""T-045 R5, proposta G3: preflight de capacidade/prazo sem consumir admissão.

API proposta: RequestAdmission.preflight(required_calls, *, deadline), com deadline
monotônico absoluto do turno existente; required_calls inclui G+3 após E7.
Relógio é dependência externa controlada somente nestes testes, sem rede/esperas.
"""
import pytest

from training_generation.chat import ChatFailure, RequestAdmission
from training_llm.retry import turn_budget


@pytest.fixture
def clock(monkeypatch):
    value = {'now': 100.0}
    monkeypatch.setattr('time.monotonic', lambda: value['now'])
    monkeypatch.setattr('time.sleep', lambda seconds: pytest.fail('preflight/recusa não deve dormir'))
    return value


@pytest.mark.parametrize('limit,accepted', [(13, True), (12, False)])
def test_r5_exact_capacity_reserves_initial_judge_and_one_repair(clock, limit, accepted):
    admission = RequestAdmission(6, limit)
    admission.calls = 6  # E2/E3/E4 + três embeddings já consumidos
    admission.next = 100.0
    before = (admission.calls, admission.next, admission.budget)
    if accepted:
        admission.preflight(7, deadline=280.0)  # quatro E8 + juiz + reparo + juiz
    else:
        # Sem reparo bastariam cinco slots e 6+5<=12, mas 6+7>12: recusa conservadora.
        assert admission.calls + 5 <= admission.budget
        with pytest.raises(ChatFailure):
            admission.preflight(7, deadline=280.0)
    assert (admission.calls, admission.next, admission.budget) == before


@pytest.mark.parametrize('deadline,accepted', [(136.0, False), (136.001, True), (100.0, False)])
def test_r5_spacing_boundary_uses_existing_absolute_deadline(clock, deadline, accepted):
    admission = RequestAdmission(6, 13)
    admission.calls = 6
    admission.next = 100.0
    before = (admission.calls, admission.next)
    # Sete admissões: último início mínimo em t=136; igualdade não deixa prazo de resposta.
    if accepted:
        admission.preflight(7, deadline=deadline)
    else:
        with pytest.raises(ChatFailure):
            admission.preflight(7, deadline=deadline)
    assert (admission.calls, admission.next) == before


def test_r5_preflight_includes_wait_until_next_available_slot(clock):
    admission = RequestAdmission(6, 13)
    admission.calls = 6
    admission.next = 110.0
    with pytest.raises(ChatFailure):
        admission.preflight(7, deadline=146.0)  # 10 + 6*6 = 46
    assert admission.calls == 6 and admission.next == 110.0


def test_r5_future_slot_beyond_turn_deadline_is_not_admitted_or_slept(clock):
    admission = RequestAdmission(6, 13)
    admission.next = 111.0
    with turn_budget(10):  # deadline absoluto 110, não reiniciar para esperar até 111
        with pytest.raises((ChatFailure, TimeoutError)):
            admission.acquire()
    assert admission.calls == 0 and admission.next == 111.0


def test_r5_oversleep_rechecks_deadline_before_returning_admission(clock, monkeypatch):
    admission = RequestAdmission(6, 13)
    admission.next = 105.0
    waits = []
    def oversleep(seconds):
        waits.append(seconds)
        clock['now'] = 111.0  # atraso de agendamento do SO atravessou o deadline
    monkeypatch.setattr('time.sleep', oversleep)
    with turn_budget(10):
        with pytest.raises((ChatFailure, TimeoutError)):
            admission.acquire()
    assert waits == [5.0]
