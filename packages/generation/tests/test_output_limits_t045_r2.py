"""T-045 R2: casos primeiro, A1–A5; transporte externo dublado somente aqui."""
import asyncio
import json
import math
from dataclasses import replace
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from training_contracts import Flashcard, GenerationOutput, ItemRecord, ItemLineage, validar_item
from training_generation.agents import GenerationService, GenerationError, generation_response_schema
from training_generation.settings import GenerationSettings, ConfiguracaoInvalida


def maximal_question():
    return dict(tipo='question', stem='x' * 2000, explanation='x' * 4000,
                options=[str(i) + 'x' * 999 for i in range(6)], correct_index=0,
                bloom_level='compreender', citations=[dict(chunk_ref=f'C{i+1}', evidence='x' * 1000) for i in range(4)])


def test_a1_derived_budget_with_serialization_and_half_margin(make_env):
    from training_contracts.geracao import minimum_item_output_tokens
    item = maximal_question()
    validar_item(item)
    size = len(json.dumps(item, ensure_ascii=False))
    minimum = minimum_item_output_tokens()
    assert math.ceil(size / 3 * 1.5) <= minimum == 9216
    settings = GenerationSettings.from_mapping(make_env())
    assert settings.max_item_output_tokens == minimum
    assert settings.max_output_tokens('E8') == min(6, settings.max_items) * minimum + settings.thinking_budget_tokens
    with pytest.raises(ConfiguracaoInvalida):
        replace(settings, max_item_output_tokens=minimum - 1)


@pytest.mark.parametrize('field,value', [('options', [str(i) for i in range(7)]),
                                       ('citations', [dict(chunk_ref='C1', evidence='x')] * 5),
                                       ('stem', 'x' * 2001), ('explanation', 'x' * 4001)])
def test_a1_new_output_rejects_excess(field, value):
    item = maximal_question() | {field: value}
    with pytest.raises(ValidationError):
        validar_item(item)
    with pytest.raises(ValidationError):
        GenerationOutput.model_validate({'itens': [item]})


def test_a1_cardinality_and_text_limits_reach_provider_schema():
    schema = generation_response_schema('question')
    prop = schema['$defs']['Question']['properties']
    assert prop['options']['maxItems'] == 6
    assert prop['citations']['maxItems'] == 4
    assert prop['stem']['maxLength'] == 2000
    assert prop['options']['items']['maxLength'] == 1000
    assert schema['$defs']['Citation']['properties']['evidence']['maxLength'] == 1000


@pytest.mark.parametrize('key', ['GENERATION_THINKING_BUDGET_TOKENS', 'GENERATION_MODEL_MAX_OUTPUT_TOKENS'])
@pytest.mark.parametrize('value', ['0', '-1', 'x'])
def test_a2_a3_invalid_settings_fail_before_transport(make_env, key, value):
    with pytest.raises(ConfiguracaoInvalida):
        GenerationSettings.from_mapping(make_env(**{key: value}))


def test_a3_total_budget_including_thinking_refused_at_startup(make_env):
    settings = GenerationSettings.from_mapping(make_env(CHAT_MAX_ITEMS='3', GENERATION_THINKING_BUDGET_TOKENS='1024', GENERATION_MODEL_MAX_OUTPUT_TOKENS=str(3 * 9216 + 1024)))
    assert settings.max_output_tokens('E8') == settings.generation_model_max_output_tokens
    smaller = replace(settings, generation_model_max_output_tokens=settings.generation_model_max_output_tokens - 1)
    assert smaller.max_output_tokens('E8') == 2 * 9216 + 1024
    with pytest.raises(ConfiguracaoInvalida, match='GENERATION_MODEL_MAX_OUTPUT_TOKENS'):
        replace(settings, generation_model_max_output_tokens=9216 + 1024 - 1)
    with pytest.raises(ConfiguracaoInvalida):
        replace(settings, e4_max_output_tokens=settings.generation_model_max_output_tokens)


def test_a4_judge_scales_per_item_and_adds_thinking(make_env):
    small = GenerationSettings.from_mapping(make_env(CHAT_MAX_ITEMS='2', GENERATION_E10_MAX_OUTPUT_TOKENS='256', GENERATION_THINKING_BUDGET_TOKENS='1024'))
    large = replace(small, max_items=4)
    assert small.max_output_tokens('E10') == 2 * 256 + 1024
    assert large.max_output_tokens('E10') == 4 * 256 + 1024


@pytest.mark.parametrize('stage,key', [('E3', 'E3'), ('E4', 'E4'), ('E8', 'E8_question')])
def test_a2_adk_transmits_thinking_separately_from_response(make_env, monkeypatch, stage, key):
    from google.adk.models.google_llm import Gemini
    from google.adk.models.llm_response import LlmResponse
    from google.genai import types
    settings = GenerationSettings.from_mapping(make_env(GENERATION_THINKING_BUDGET_TOKENS='1024'))
    seen = []
    async def transport(self, llm_request, stream=False):
        seen.append(llm_request.config)
        yield LlmResponse(content=types.Content(role='model', parts=[types.Part(text='{}')]))
    monkeypatch.setattr(Gemini, 'generate_content_async', transport)
    service = GenerationService(settings)
    assert asyncio.run(service._traced(stage, service._run_agent(stage, key, '{}'))) == '{}'
    assert len(seen) == 1
    assert seen[0].thinking_config.thinking_budget == 1024
    assert seen[0].max_output_tokens == settings.max_output_tokens(stage)


@pytest.mark.parametrize('stage', ['E2', 'E10'])
def test_a2_litellm_transmits_explicit_thinking_and_combined_cap(make_env, monkeypatch, stage):
    import litellm
    from training_contracts import InputVerdict
    settings = GenerationSettings.from_mapping(make_env(GENERATION_THINKING_BUDGET_TOKENS='1024'))
    seen = []
    async def transport(**kwargs):
        seen.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content='{}'))])
    monkeypatch.setattr(litellm, 'acompletion', transport)
    service = GenerationService(settings)
    model = settings.input_judge_model if stage == 'E2' else settings.output_judge_model
    asyncio.run(service._traced(stage, service._completion(stage, model, 'system', 'user', 'verdict', InputVerdict)))
    assert seen[0]['max_tokens'] == settings.max_output_tokens(stage)
    assert seen[0]['thinking'] == {'type': 'enabled', 'budget_tokens': 1024}


def test_a5_historical_contracts_keep_long_text_and_cardinalities():
    item = maximal_question()
    item['stem'] = 'x' * 10000
    item['options'].append('old seventh option')
    item['citations'].append(dict(chunk_ref='C5', evidence='x' * 10000))
    from training_contracts import Question
    saved = Question.model_validate(item)
    assert len(saved.stem) == 10000
    record = ItemRecord(item_id='i', chat_turn_id='t', raw_content=item, content=item, status='entregue')
    assert record.content.model_dump() == item
    citations = [dict(citation_id=f'cit{i}', chunk_ref=c['chunk_ref'], chunk_id='chunk', evidence=c['evidence'],
                      document_id='doc', document_version_id='v') for i, c in enumerate(item['citations'])]
    lineage = ItemLineage(item_id='i', chat_turn_id='t', trace_id='trace', content=record.content, citations=citations)
    assert lineage.content.model_dump() == item
    with pytest.raises(ValidationError):
        validar_item(item)


def test_a5_continuation_uses_historical_validator():
    # Guard against routing already stored content through generation bounds again.
    import inspect
    from training_generation.chat import ChatPipeline
    source = inspect.getsource(ChatPipeline)
    assert "validar_item_gravado(record['content'])" in source


def test_truncation_stays_closed():
    from training_generation.agents import _event_error
    assert _event_error('MAX_TOKENS', 'E8').kind == 'invalid_output'
