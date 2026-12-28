"""T-045 R4, proposta G3: PG/Qdrant reais descartáveis; modelos externos dublados.

Reutiliza fixtures congeladas sem editá-las; não substitui orquestração/RAG/SQL.
Não executar sem G3; Docker/Postgres locais necessários, nunca chamadas pagas.
"""
import asyncio
from hashlib import sha256
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from test_chat_integration import APIs, qdrant_url, sandbox, Reranker
from training_contracts import OutputJudgeResult, RawGenerationOutput
from training_generation import GenerationError
from training_generation.chat import ChatFailure
from training_ingestion import ChunkConfig, Ingestor
from training_lineage import tables as t
from training_lineage.chat import ChatLineageRepository


class BatchModels(APIs):
    """Só fronteira externa: itens distintos e reprovação controlada pelo juiz."""
    def __init__(self, mode, kind, rejected=0, envelope_error=False):
        super().__init__()
        self.mode = mode
        self.intent = 'gerar_flashcards' if kind == 'flashcard' else 'gerar_questionario'
        self.kind = kind
        self.serial = 0
        self.rejected = rejected
        self.envelope_error = envelope_error
        self.requests = []
        self.judgements = 0

    async def plan(self, prompt, classification):
        result = await super().plan(prompt, classification)
        return result.model_copy(update={'consultas': ['células', 'membrana', 'ATP']})

    async def generate(self, prompt, classification, plan, context, count, repair_items=None, *, item_type=None):
        self.calls.append(('E8', count, repair_items))
        self.requests.append((context, count, repair_items))
        if self.envelope_error and len(self.requests) == 1:
            raise GenerationError('invalid_json', stage='E8')
        if repair_items:
            return RawGenerationOutput(itens=[r.item for r in repair_items])
        items = []
        for _ in range(count):
            self.serial += 1
            token = sha256(str(self.serial).encode()).hexdigest()
            chunk = context.chunks[0]
            item = dict(tipo=item_type, bloom_level='lembrar',
                        citations=[dict(chunk_ref=chunk.ref, evidence=chunk.text[:1000])])
            if item_type == 'flashcard':
                item.update(front=token*2, back=token[::-1]*2)
            else:
                item.update(stem=token*2, explanation=chunk.text[:1000],
                            options=[token, token[::-1]], correct_index=0)
            items.append(item)
        return RawGenerationOutput(itens=items)

    async def judge(self, items, context):
        self.calls.append(('E10', len(items)))
        self.judgements += 1
        return OutputJudgeResult(vereditos=[dict(item_index=i,
            fundamentado=not (self.judgements == 1 and i < self.rejected),
            conforme_rubrica=True, motivo='Reprovação controlada' if self.judgements == 1 and i < self.rejected else None)
            for i in range(len(items))])


def compose(box, mode, kind='flashcard', rejected=0, envelope_error=False):
    from training_api.chat_runtime import ChatRuntime
    models = BatchModels(mode, kind, rejected, envelope_error)
    runtime = ChatRuntime.__new__(ChatRuntime)
    runtime.engine = box.engine
    runtime.generation = models
    runtime.processor = SimpleNamespace(index=box.index, model_client=box.embeddings)
    runtime.reranker = Reranker()
    runtime.provider = None
    pipeline = runtime.factory(progress=None)  # composição de admissão real da API
    pipeline.admission.interval = 0  # teste não espera 6 s por chamada
    pipeline.evaluation_capture = True
    return pipeline, models


def turn(box, pipeline, count=20):
    return asyncio.run(pipeline.run('owner', 'session', 'Gere itens',
        document_version_ids=[box.version], count=count))


@pytest.mark.parametrize('kind', ['flashcard', 'question'])
def test_r4_consulta_twenty_items_four_batches_one_judge_and_audit(sandbox, kind):
    pipeline, models = compose(sandbox, 'consulta', kind)
    result = turn(sandbox, pipeline)
    assert result.status.value == 'ok' and len(result.itens) == 20 and not result.omissoes
    assert [n for _, n, _ in models.requests] == [6, 6, 6, 2]
    assert len({context.model_dump_json() for context, _, _ in models.requests}) == 1
    assert models.judgements == 1
    assert pipeline.admission.budget == 13 and pipeline.admission.calls == 11  # 8 LLM + 3 embeddings
    with sandbox.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        calls = repo.get_generation_calls('owner', result.chat_turn_id)
        assert len(calls) == 4 and {c['kind'] for c in calls} == {'inicial'}
        assert len({c['call_id'] for c in calls}) == 4
        assert repo.get_generation_calls('other', result.chat_turn_id) == []
        for delivered in result.itens:
            history = repo.get_generation_attempts('owner', delivered.item_id)
            assert len(history) == 1 and history[0]['attempt'] == 1
            assert 0 <= history[0]['generation_item_index'] < 6
            assert repo.get_item_lineage('owner', delivered.item_id)['spans']


@pytest.mark.parametrize('rejected', [1, 6, 7, 20])
def test_r4_one_repair_first_six_failed_and_explicit_excess_omissions(sandbox, rejected):
    pipeline, models = compose(sandbox, 'consulta', rejected=rejected)
    result = turn(sandbox, pipeline)
    repairs = [(ctx, n, items) for ctx, n, items in models.requests if items is not None]
    assert len(repairs) == 1 and repairs[0][1] == min(rejected, 6)
    assert len(result.itens) == 20-max(0, rejected-6)
    assert len(result.omissoes) == max(0, rejected-6)
    assert models.judgements == 2
    assert pipeline.admission.calls == 13 and pipeline.admission.budget == 13
    with pytest.raises(ChatFailure, match='Orçamento de chamadas esgotado'):
        pipeline.admission.acquire()
    assert all(o.item_id and o.motivo and o.detalhe for o in result.omissoes)
    with sandbox.engine.connect() as connection:
        records = connection.execute(select(t.chat_item.c.record)).scalars().all()
        assert len(records) == 20
        repo = ChatLineageRepository(connection)
        histories = [repo.get_generation_attempts('owner', r['item_id']) for r in records]
        assert sum(len(h) == 2 for h in histories) == min(rejected, 6)
        initial = [r for r in records if repo.get_generation_attempts('owner', r['item_id'])[0]['raw_content']
                   in [repair.item for repair in repairs[0][2]]]
        # Seleção determinística: primeiros índices reprovados globais, e bons sem regeneração.
        assert len(initial) == min(rejected, 6)
        assert {r.item['front'] for r in repairs[0][2]} == {
            sha256(str(i).encode()).hexdigest()*2 for i in range(1, min(rejected, 6)+1)}


def test_r4_envelope_repair_consumes_same_global_allowance(sandbox):
    pipeline, models = compose(sandbox, 'consulta', rejected=20, envelope_error=True)
    result = turn(sandbox, pipeline)
    assert [n for _, n, _ in models.requests] == [6, 6, 6, 6, 2]
    assert models.judgements == 1  # nenhum segundo reparo após o juiz
    assert len(result.itens) == 0 and len(result.omissoes) == 20
    with sandbox.engine.connect() as connection:
        calls = ChatLineageRepository(connection).get_generation_calls('owner', result.chat_turn_id)
        assert sum(c['kind'] == 'reparo' for c in calls) == 1
        repair = next(c for c in calls if c['kind'] == 'reparo')
        assert repair['repairs_call_id'] in {c['call_id'] for c in calls if c['status'] == 'failed'}


def test_r4_coverage_preserves_allocation_context_and_caps_single_repair(sandbox):
    pipeline, models = compose(sandbox, 'cobertura', rejected=20)
    result = turn(sandbox, pipeline)
    initial = [(ctx, n) for ctx, n, repair in models.requests if repair is None]
    assert len(initial) >= 2 and sum(n for _, n in initial) == 20
    assert all(n <= 6 for _, n in initial)
    assert all(len({tuple(c.section_path) for c in ctx.chunks}) == 1 for ctx, _ in initial)
    repairs = [(ctx, n) for ctx, n, repair in models.requests if repair is not None]
    assert len(repairs) == 1 and repairs[0][1] == 6
    assert len(result.itens) == 6 and len(result.omissoes) == 14
    assert pipeline.admission.budget == 26
    # Auditoria prova que citações reparadas não ganham fontes de outra alocação.
    with sandbox.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        for item in result.itens:
            history = repo.get_generation_attempts('owner', item.item_id)
            assert [h['attempt'] for h in history] == [1, 2]
            assert {c['chunk_id'] for c in history[0]['context']['chunks']} >= {
                citation.chunk_id for citation in repo.get_item_lineage('owner', item.item_id)['lineage'].citations}


def test_r4_coverage_twenty_allocations_can_use_all_twenty_six_admissions(sandbox, tmp_path):
    path = tmp_path/'twenty.md'
    path.write_text('\n\n'.join(f'# Seção {i:02d}\n\n'+f'O processo {i:02d} controla substâncias e preserva energia celular.'
                                for i in range(20)), encoding='utf-8')
    ingested = Ingestor(sandbox.engine, processor=sandbox.processor,
        config=ChunkConfig(target_tokens=18, max_tokens=38, overlap_tokens=0)).ingest(path, 'owner')
    sandbox.version = ingested.version.document_version_id
    pipeline, models = compose(sandbox, 'cobertura', rejected=20)
    result = turn(sandbox, pipeline)
    assert len([r for r in models.requests if r[2] is None]) == 20
    assert pipeline.admission.calls == 26 and pipeline.admission.budget == 26
    assert len(result.itens) == 6 and len(result.omissoes) == 14
    with pytest.raises(ChatFailure, match='Orçamento de chamadas esgotado'):
        pipeline.admission.acquire()


def test_r4_repair_cannot_borrow_citation_from_other_allocation(sandbox):
    pipeline, models = compose(sandbox, 'cobertura', rejected=20)
    original = models.generate
    async def crossed_external(prompt, classification, plan, context, count, repair_items=None, **kwargs):
        result = await original(prompt, classification, plan, context, count, repair_items, **kwargs)
        if repair_items:
            own = context.chunk(result.itens[0]['citations'][0]['chunk_ref'])
            other = next(c for c in context.chunks if c.section_path != own.section_path)
            result.itens[0]['citations'] = [dict(chunk_ref=other.ref, evidence=other.text[:1000])]
        return result
    models.generate = crossed_external
    result = turn(sandbox, pipeline)
    assert len(result.itens) == 5 and len(result.omissoes) == 15
    assert len([r for r in models.requests if r[2] is not None]) == 1
    assert all(item.conteudo.front != sha256(b'1').hexdigest()*2 for item in result.itens)


def test_r4_persistent_repair_failure_does_not_start_a_third_attempt(sandbox):
    pipeline, models = compose(sandbox, 'consulta', rejected=20)
    original = models.generate
    async def invalid_repair(*args, **kwargs):
        result = await original(*args, **kwargs)
        if len(args) > 5 and args[5] is not None:
            for item in result.itens:
                item['citations'] = []
        return result
    models.generate = invalid_repair
    result = turn(sandbox, pipeline)
    assert not result.itens and len(result.omissoes) == 20
    assert len(models.requests) == 5 and models.requests[-1][1] == 6
    assert models.judgements == 1  # E9 rejeita os seis reparos sem novo juiz


def test_r4_turn_deadline_is_not_restarted_for_later_batches(sandbox):
    pipeline, models = compose(sandbox, 'consulta')
    from training_llm.retry import call_budget
    models.settings.turn_timeout_seconds = .25
    original = models.generate
    async def slow_external(*args, **kwargs):
        with call_budget(60) as budget:
            try:
                async with asyncio.timeout(budget.remaining()):
                    await asyncio.sleep(.15)
                    return await original(*args, **kwargs)
            except TimeoutError:
                raise GenerationError('timeout', stage='E8') from None
    models.generate = slow_external  # substitui apenas API do modelo
    result = turn(sandbox, pipeline)
    assert result.status.value == 'erro' and not result.itens
    assert len(models.requests) < 4


def test_r4_count_above_twenty_rejected_before_any_model(sandbox):
    pipeline, models = compose(sandbox, 'consulta')
    with pytest.raises(ValueError, match='Quantidade'):
        turn(sandbox, pipeline, count=21)
    assert models.calls == []
