"""T-045 R4, proposta G3: limites aprovados; produto ainda não implementado.

Sem rede: Runner/contratos reais, somente transporte Gemini substituído.
Não altera nem reinterpreta as expectativas congeladas de R1/R2/R3.
"""
import asyncio
import json
from dataclasses import replace

import pytest
from pydantic import ValidationError

from training_contracts import Classification, Flashcard, GenerationOutput, Question, SearchPlan
from training_contracts import validar_item, validar_item_gravado
from training_generation.agents import GenerationService, generation_response_schema
from training_generation.settings import ConfiguracaoInvalida, GenerationSettings
from training_llm.retry import RetryPolicy, call_budget, request_http_options, turn_budget
from test_retry_t039 import transport


def card(**over):
    return dict(tipo='flashcard', front='Pergunta', back='Resposta', bloom_level='lembrar',
                citations=[dict(chunk_ref='C1', evidence='Fonte')]) | over


def test_r4_default_configuration_starts_with_twenty_public_items(make_env):
    settings = GenerationSettings.from_mapping(make_env())
    assert settings.max_items == 20
    assert settings.max_item_output_tokens == 9216
    assert settings.generation_model_max_output_tokens == 65536
    assert settings.max_output_tokens('E8') == 56320  # 6*9216 + reserva contábil
    assert settings.max_output_tokens('E10') == 6144
    assert settings.turn_timeout_seconds == 180
    assert settings.timeout_seconds == 60


def test_r4_remote_ceiling_controls_each_call_instead_of_public_turn(make_env):
    settings = GenerationSettings.from_mapping(make_env(GENERATION_MODEL_MAX_OUTPUT_TOKENS='20000'))
    assert settings.max_items == 20
    assert settings.max_output_tokens('E8') == 19456  # dois itens, nunca seis acima do remoto
    for stage in ('E3', 'E4', 'E8'):
        assert 0 < settings.max_output_tokens(stage) <= 20000
    with pytest.raises(ConfiguracaoInvalida):
        replace(settings, generation_model_max_output_tokens=10239)  # nem um item+reserva


@pytest.mark.parametrize('count', [1, 6])
@pytest.mark.parametrize('kind,intent', [('flashcard', 'gerar_flashcards'), ('question', 'gerar_questionario')])
def test_r4_e8_real_runner_transmits_bounded_total(count, kind, intent, make_env, context, fake_gemini):
    settings = GenerationSettings.from_mapping(make_env())
    service = GenerationService(settings)
    # O envelope vazio é resposta do transporte de teste; este caso mede configuração,
    # não qualidade, cardinalidade produzida nem aceitação remota do provedor.
    fake_gemini.responses.append(json.dumps({'itens': []}))
    result = asyncio.run(service.generate('Estudar', Classification(intencao=intent, modo='consulta'),
        SearchPlan(objetivos=['Estudar'], bloom_level='lembrar', consultas=['estudo']), context, count,
        item_type=kind))
    assert result.itens == []
    config = fake_gemini.requests[0].request.config
    assert config.max_output_tokens == 56320 <= settings.generation_model_max_output_tokens
    # Nenhuma asserção transforma thinking_level ou reserva em teto separado.


def test_r4_canonical_types_history_and_generation_boundaries():
    maximal = card(front='x'*2000, back='y'*4000,
                   citations=[dict(chunk_ref='C1', evidence='e'*1000)]*4)
    assert type(validar_item(maximal)) is Flashcard
    output = GenerationOutput(itens=[maximal])
    assert type(GenerationOutput.model_validate_json(output.model_dump_json()).itens[0]) is Flashcard
    assert type(GenerationOutput(itens=[Flashcard.model_validate(maximal)]).itens[0]) is Flashcard
    question = dict(tipo='question', stem='s'*2000, explanation='e'*4000,
                    options=[str(i)+'o'*999 for i in range(6)], correct_index=0,
                    bloom_level='lembrar', citations=maximal['citations'])
    assert type(validar_item(question)) is Question
    assert len(validar_item_gravado(card(front='h'*10000)).front) == 10000
    for invalid in (maximal | {'front': 'x'*2001}, maximal | {'back': 'y'*4001},
                    maximal | {'citations': maximal['citations']*2},
                    question | {'options': question['options']+['sétima']},
                    question | {'stem': 's'*2001}, question | {'explanation': 'e'*4001},
                    question | {'options': ['x'*1001, 'outra']}):
        with pytest.raises(ValidationError):
            validar_item(invalid)
    schema = generation_response_schema('question')
    assert {'Flashcard', 'Question', 'Citation'} <= GenerationOutput.model_json_schema()['$defs'].keys()
    assert schema['$defs']['Question']['properties']['stem']['maxLength'] == 2000
    assert 'maxLength' not in Question.model_json_schema()['properties']['stem']


def test_r4_deadline_and_retry_policy_remain_shared_across_batches(make_env):
    settings = GenerationSettings.from_mapping(make_env(LLM_RETRY_ATTEMPTS='3'))
    assert settings.retry.attempts == 3
    with turn_budget(9), call_budget(settings.timeout_seconds):
        assert 8000 < request_http_options(settings.retry).timeout <= 9000
    with turn_budget(180), call_budget(settings.timeout_seconds):
        assert 59000 < request_http_options(RetryPolicy(attempts=3)).timeout <= 60000


def test_r4_repeated_calls_keep_three_transport_attempts_and_one_turn_deadline(transport):
    # Fixture HTTP local já existente: SDK/ADK reais, sem endpoint pago.
    from test_retry_t039 import service, invoke
    transport['codes'] = [503, 503, 200, 503, 503, 200]
    product, _ = service()
    with turn_budget(180) as records:
        asyncio.run(invoke(product, 'adk'))
        asyncio.run(invoke(product, 'adk'))
    assert len(transport['times']) == 6
    assert [r['attempts'] for r in records] == [3, 3]
