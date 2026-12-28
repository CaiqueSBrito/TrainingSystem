"""T-045 R5, proposta G3: integração local real, sem editar cenários congelados.

PG/Qdrant e funções de produto reais; reaproveita somente modelos externos dos
testes R4 e as fixtures existentes, sem executá-las durante esta preparação.
"""
import asyncio
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from test_chat_integration import qdrant_url, sandbox, Reranker
from test_chat_limits_t045_r4 import compose, turn
from training_contracts import Classification, SearchPlan
from training_generation.chat import RequestAdmission
from training_generation.settings import GenerationSettings
from training_ingestion import ChunkConfig, Ingestor
from training_lineage import tables as t
from training_lineage.chat import ChatLineageRepository
from training_retrieval import RetrievalService, RetrievalScope


def configured(box, make_env, *, batch=6, limit=None, rejected=0):
    pipeline, models = compose(box, 'consulta', rejected=rejected)
    models.settings = GenerationSettings.from_mapping(make_env(
        GENERATION_MODEL_MAX_OUTPUT_TOKENS=str(batch*9216+1024)))
    if limit is not None:
        admission = RequestAdmission(0, limit)
        pipeline.admission = admission
        pipeline.model.admission = admission  # mesmo contador real para os embeddings
    return pipeline, models


def assert_refused_without_e8(box, pipeline, models, result):
    assert result.status.value == 'erro'
    assert not result.itens and not result.omissoes and not result.fontes
    assert models.requests == [] and models.judgements == 0
    assert not any(isinstance(call, tuple) for call in models.calls)
    with box.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        assert repo.get_generation_calls('owner', result.chat_turn_id) == []
        assert not connection.execute(select(t.chat_item).where(
            t.chat_item.c.chat_turn_id == result.chat_turn_id)).all()
        assert not connection.execute(select(t.chat_continuation)).all()
        saved = connection.execute(select(t.chat_turn.c.response).where(
            t.chat_turn.c.chat_turn_id == result.chat_turn_id)).scalar_one()
        assert saved['status'] == 'erro' and saved['itens'] == []


def test_r5_small_batch_twenty_items_refused_before_first_e8(sandbox, make_env):
    pipeline, models = configured(sandbox, make_env, batch=2)
    result = turn(sandbox, pipeline, count=20)
    assert_refused_without_e8(sandbox, pipeline, models, result)
    assert pipeline.admission.calls == 6  # 3 modelos + 3 embeddings, sem dupla contagem
    assert pipeline.admission.budget == 13 and models.settings.max_items == 20


@pytest.mark.parametrize('rejected', [0, 20])
@pytest.mark.parametrize('count,batch,limit', [(20, 6, 12), (10, 2, 13)])
def test_r5_conservative_reserve_refuses_even_when_happy_path_would_fit(sandbox, make_env, rejected, count, batch, limit):
    pipeline, models = configured(sandbox, make_env, batch=batch, limit=limit, rejected=rejected)
    result = turn(sandbox, pipeline, count=count)
    # A=6; n=20/b=6: sem reparo 11<=12, reserva 13>12.
    # n=10/b=2: sem reparo 12<=13 padrão, reserva 14>13.
    # Recusar sem tentar descobrir, pagando E8, se o juiz aprovaria tudo.
    assert_refused_without_e8(sandbox, pipeline, models, result)
    assert pipeline.admission.calls == 6 and pipeline.admission.budget == limit


@pytest.mark.parametrize('rejected', [0, 20])
def test_r5_exact_limit_keeps_repair_available_without_charging_unused_reserve(sandbox, make_env, rejected):
    pipeline, models = configured(sandbox, make_env, limit=13, rejected=rejected)
    result = turn(sandbox, pipeline, count=20)
    assert result.status.value == 'ok'
    assert len(result.itens) == (20 if rejected == 0 else 6)
    assert len(result.omissoes) == (0 if rejected == 0 else 14)
    assert pipeline.admission.calls == (11 if rejected == 0 else 13)
    assert len([r for r in models.requests if r[2] is not None]) == (0 if rejected == 0 else 1)


def test_r5_small_batch_viable_smaller_request_is_not_reduced(sandbox, make_env):
    pipeline, models = configured(sandbox, make_env, batch=2)
    result = turn(sandbox, pipeline, count=8)
    assert result.status.value == 'ok' and len(result.itens) == 8 and not result.omissoes
    assert [n for _, n, _ in models.requests] == [2, 2, 2, 2]
    assert pipeline.admission.calls == 11 and pipeline.admission.budget == 13


def test_r5_expired_turn_rejects_before_first_e8(sandbox, make_env):
    pipeline, models = configured(sandbox, make_env)
    models.settings.turn_timeout_seconds = .01
    original_plan = models.plan
    async def slow_external_plan(*args, **kwargs):
        await asyncio.sleep(.03)
        return await original_plan(*args, **kwargs)
    models.plan = slow_external_plan  # atraso apenas na API externa de teste
    result = turn(sandbox, pipeline, count=20)
    assert_refused_without_e8(sandbox, pipeline, models, result)


def test_r5_continuation_inherits_coverage_budget_and_skips_e4(sandbox, make_env):
    first, initial_models = compose(sandbox, 'cobertura')
    initial = turn(sandbox, first, count=1)
    assert initial.status.value == 'ok' and len(initial.itens) == 1
    later, models = configured(sandbox, make_env, batch=1, rejected=20)
    models.intent = 'gerar_mais'
    models.mode = 'consulta'  # classificação nova diverge; modo salvo deve prevalecer
    models.serial = initial_models.serial
    result = turn(sandbox, later, count=20)
    assert result.status.value == 'ok' and len(result.itens) == 1 and len(result.omissoes) == 19
    assert 'E4' not in models.calls
    assert later.admission.budget == 26 and later.admission.calls == 25
    with sandbox.engine.connect() as connection:
        state = ChatLineageRepository(connection).get_continuation('owner', 'session')
        assert state['quantity'] == 2  # somente os itens efetivamente entregues


def test_r5_refused_inherited_mode_preserves_existing_cursor_and_quantity(sandbox, make_env):
    first, initial_models = compose(sandbox, 'cobertura')
    assert len(turn(sandbox, first, count=1).itens) == 1
    with sandbox.engine.connect() as connection:
        before = ChatLineageRepository(connection).get_continuation('owner', 'session')
    later, models = configured(sandbox, make_env, batch=1, limit=24)
    models.intent = 'gerar_mais'
    models.mode = 'consulta'
    models.serial = initial_models.serial
    result = turn(sandbox, later, count=20)
    assert result.status.value == 'erro' and not result.itens
    assert models.requests == [] and models.judgements == 0 and 'E4' not in models.calls
    assert later.admission.budget == 24 and later.admission.calls == 2
    # G=20; A=2 (sem E4 nem embeddings), A+G+3=25>24.
    with sandbox.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        assert repo.get_continuation('owner', 'session') == before
        assert repo.get_generation_calls('owner', result.chat_turn_id) == []


def mixed_context(box, tmp_path):
    path = tmp_path/'r5-mixed.md'
    path.write_text('# Manual\n\nEste manual reúne conceitos de biologia celular para estudo dirigido.\n\n'
        '## Permitida\n\nA membrana controla substâncias.\n\n'
        '## Outra\n\nFORA_DA_SECAO: A mitocôndria produz energia.', encoding='utf-8')
    version = Ingestor(box.engine, processor=box.processor,
        config=ChunkConfig(target_tokens=18, max_tokens=38, overlap_tokens=0)).ingest(path, 'owner')
    result = RetrievalService(box.engine, box.index, box.embeddings, Reranker(),
        chat_turn_id='r5-context-metadata').retrieve('owner',
        SearchPlan(objetivos=['Estudar'], bloom_level='lembrar', consultas=['membrana']),
        Classification(intencao='gerar_flashcards', modo='cobertura'),
        RetrievalScope((version.version.document_version_id,)), 20)
    one = next(a for a in result.allocations if a.section_path == ('Manual', 'Permitida'))
    two = next(a for a in result.allocations if a.section_path == ('Manual', 'Outra'))
    shared = sorted(set(one.chunk_ids) & set(two.chunk_ids))
    assert shared, 'Pré-condição: chunk real deve cruzar as duas subseções canônicas'
    state = SimpleNamespace(owner='owner', retrieval=result, scope={'section_prefix': []})
    return state, one, two, shared


def test_r5_combined_single_allocation_matches_singular_context(sandbox, tmp_path):
    state, one, two, shared = mixed_context(sandbox, tmp_path)
    singular = sandbox.pipeline._context_for(state, shared, two)
    combined = sandbox.pipeline._context_for(state, shared, allocations=[two])
    assert combined == singular
    assert all(c.section_path == ['Manual', 'Outra'] for c in combined.chunks)
    assert all('A membrana controla' not in c.text for c in combined.chunks)


def test_r5_combined_shared_chunk_metadata_uses_included_span_common_prefix(sandbox, tmp_path):
    state, one, two, shared = mixed_context(sandbox, tmp_path)
    combined = sandbox.pipeline._context_for(state, shared, allocations=[one, two])
    assert len(combined.chunks) == len(shared)
    assert len({c.chunk_id for c in combined.chunks}) == len(combined.chunks)
    assert [c.ref for c in combined.chunks] == [f'C{i+1}' for i in range(len(shared))]
    assert all(c.section_path == ['Manual'] for c in combined.chunks)
    text = '\n'.join(c.text for c in combined.chunks)
    assert 'A membrana controla substâncias.' in text
    assert 'FORA_DA_SECAO' in text  # autorizado nesta união, sem atribuir só uma subseção
    repeated = sandbox.pipeline._context_for(state, shared, allocations=[one, one, two])
    assert repeated == combined  # vários lotes da mesma alocação não duplicam texto/refs
