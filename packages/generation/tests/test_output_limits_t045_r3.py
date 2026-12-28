"""T-045 R3: compatibilidade de GenerationOutput e limites só para geração."""
import pytest
from pydantic import ValidationError
from training_contracts import Flashcard, Question, GenerationOutput, validar_item, validar_item_gravado
from training_generation.agents import generation_response_schema
from training_generation.settings import GenerationSettings, ConfiguracaoInvalida


def card(**over):
    return dict(tipo='flashcard', front='x', back='y', bloom_level='lembrar',
                citations=[dict(chunk_ref='C1', evidence='e')]) | over


def test_schema_names_and_limits_visible_in_provider_schema():
    schema = GenerationOutput.model_json_schema()
    assert {'Flashcard', 'Question', 'Citation'} <= schema['$defs'].keys()
    assert not {'GeneratedFlashcard', 'GeneratedQuestion', 'GeneratedCitation'} & schema['$defs'].keys()
    assert schema['$defs']['Flashcard']['properties']['front']['maxLength'] == 2000
    assert schema['$defs']['Question']['properties']['options']['maxItems'] == 6
    assert generation_response_schema('flashcard')['$defs']['Flashcard']['properties']['back']['maxLength'] == 4000
    assert 'maxLength' not in Flashcard.model_json_schema()['properties']['front']


def test_runtime_bounds_and_canonical_roundtrip():
    item = card(front='x' * 2000, back='x' * 4000)
    result = GenerationOutput.model_validate({'itens': [item]})
    assert type(result.itens[0]) is Flashcard
    assert GenerationOutput.model_validate_json(result.model_dump_json()) == result
    assert type(GenerationOutput(itens=[Flashcard.model_validate(item)]).itens[0]) is Flashcard
    with pytest.raises(ValidationError):
        GenerationOutput.model_validate({'itens': [card(front='x' * 2001)]})
    with pytest.raises(ValidationError):
        validar_item(card(front='x' * 2001))
    assert len(validar_item_gravado(card(front='x' * 10000)).front) == 10000


def test_preserved_default_capacity_requires_explicit_operator_choice(make_env):
    # G3 R4: preservar 20 itens e limitar cada chamada, sem reduzir silenciosamente.
    from training_contracts.geracao import minimum_item_output_tokens
    assert minimum_item_output_tokens() == 9216
    default = GenerationSettings.from_mapping(make_env())
    assert default.max_items == 20
    assert default.max_output_tokens('E8') == 6 * 9216 + 1024
    settings = GenerationSettings.from_mapping(make_env(CHAT_MAX_ITEMS='6'))
    assert settings.max_items == 6
    assert settings.max_output_tokens('E8') == 6 * 9216 + 1024
