"""SegT045R4 — proposta G3: chunk_ref inválido isola um item, nunca o turno.

Cada valor é JSON real possível no envelope bruto de E8. Nenhuma função interna
de remapeamento/validação é substituída; somente os modelos externos são dublês.
"""
from copy import deepcopy

import pytest
from sqlalchemy import select

from test_chat_integration import qdrant_url, sandbox
from test_chat_limits_t045_r4 import BatchModels, compose, turn
from training_contracts import OutputJudgeResult
from training_lineage import tables as t
from training_lineage.chat import ChatLineageRepository


BAD_REFS = [[], {}, None, 7, True]


def key(item):
    return item.get('front', item.get('stem'))


class MalformedRefModels(BatchModels):
    def __init__(self, kind, bad_ref, phase, persistent):
        super().__init__('consulta', kind)
        self.bad_ref = bad_ref
        self.phase = phase
        self.persistent = persistent
        self.initial = {}
        self.bad_identity = None
        self.judge_seen = []

    async def generate(self, *args, **kwargs):
        output = await super().generate(*args, **kwargs)
        repair = kwargs.get('repair_items') or (args[5] if len(args) > 5 else None)
        if repair is None:
            self.bad_identity = key(output.itens[1])
            self.initial = {key(item): deepcopy(item) for item in output.itens}
        for item in output.itens:
            if key(item) != self.bad_identity:
                continue
            corrupt = (repair is None and self.phase == 'initial') or (
                repair is not None and (self.phase == 'repair' or self.persistent))
            if corrupt:
                item['citations'][0]['chunk_ref'] = deepcopy(self.bad_ref)
            elif repair is not None:
                chunk = args[3].chunks[0]
                item['citations'] = [dict(chunk_ref=chunk.ref, evidence=chunk.text[:1000])]
        return output

    async def judge(self, items, context):
        self.calls.append(('E10', len(items)))
        self.judgements += 1
        identities = [key(item.model_dump(mode='json')) for item in items]
        self.judge_seen.append(identities)
        return OutputJudgeResult(vereditos=[dict(item_index=index,
            fundamentado=not (self.phase == 'repair' and self.judgements == 1 and identity == self.bad_identity),
            conforme_rubrica=True,
            motivo='Reprovação controlada' if self.phase == 'repair' and self.judgements == 1 and identity == self.bad_identity else None)
            for index, identity in enumerate(identities)])


def scenario(box, kind, bad_ref, phase, persistent):
    pipeline, _ = compose(box, 'consulta', kind)
    models = MalformedRefModels(kind, bad_ref, phase, persistent)
    pipeline.generation = models
    return pipeline, models


def assert_good_items_unchanged(box, models, response):
    assert response.status.value == 'ok'
    good = set(models.initial)-{models.bad_identity}
    delivered = {key(item.conteudo.model_dump(mode='json')): item for item in response.itens}
    assert good <= delivered.keys()
    with box.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        records = connection.execute(select(t.chat_item.c.record).where(
            t.chat_item.c.chat_turn_id == response.chat_turn_id)).scalars().all()
        assert len(records) == 3
        for identity in good:
            item = delivered[identity]
            content = item.conteudo.model_dump(mode='json')
            expected = models.initial[identity]
            for field in ('front', 'back') if content['tipo'] == 'flashcard' else (
                    'stem', 'options', 'correct_index', 'explanation'):
                assert content[field] == expected[field]
            assert [h['attempt'] for h in repo.get_generation_attempts('owner', item.item_id)] == [1]
        bad = next(r for r in records if key(r['raw_content']) == models.bad_identity)
        history = repo.get_generation_attempts('owner', bad['item_id'])
        assert [h['attempt'] for h in history] == [1, 2]
        verdicts = connection.execute(select(t.chat_verdict.c.record).where(
            t.chat_verdict.c.item_id == bad['item_id'])).scalars().all()
        assert any(v['origem'] == 'E9' and not v['aprovado'] and
            v['motivo'] == 'violacao_de_schema' for v in verdicts)
    return bad, history


@pytest.mark.parametrize('bad_ref', BAD_REFS, ids=['array', 'object', 'null', 'number', 'boolean'])
@pytest.mark.parametrize('kind', ['flashcard', 'question'])
@pytest.mark.parametrize('persistent', [False, True])
def test_r6_initial_nontext_ref_rejects_only_item_and_uses_one_repair(sandbox, kind, bad_ref, persistent):
    pipeline, models = scenario(sandbox, kind, bad_ref, 'initial', persistent)
    response = turn(sandbox, pipeline, count=3)
    bad, history = assert_good_items_unchanged(sandbox, models, response)
    assert history[0]['raw_content']['citations'][0]['chunk_ref'] == bad_ref
    assert models.bad_identity not in models.judge_seen[0]  # inválido não chega ao primeiro E10
    assert [n for _, n, _ in models.requests] == [3, 1]
    assert len(response.itens) == (2 if persistent else 3)
    assert len(response.omissoes) == (1 if persistent else 0)
    assert models.judgements == (1 if persistent else 2)
    if persistent:
        assert history[1]['raw_content']['citations'][0]['chunk_ref'] == bad_ref
        assert response.omissoes[0].item_id == bad['item_id']
        assert response.omissoes[0].motivo.value == 'violacao_de_schema'
        assert all(models.bad_identity not in seen for seen in models.judge_seen)
    else:
        assert models.judge_seen[1] == [models.bad_identity]
        assert any(item.item_id == bad['item_id'] for item in response.itens)


@pytest.mark.parametrize('bad_ref', BAD_REFS, ids=['array', 'object', 'null', 'number', 'boolean'])
@pytest.mark.parametrize('kind', ['flashcard', 'question'])
def test_r6_repair_nontext_ref_omits_only_failed_item_without_third_generation(sandbox, kind, bad_ref):
    pipeline, models = scenario(sandbox, kind, bad_ref, 'repair', True)
    response = turn(sandbox, pipeline, count=3)
    bad, history = assert_good_items_unchanged(sandbox, models, response)
    assert history[1]['raw_content']['citations'][0]['chunk_ref'] == bad_ref
    assert len(response.itens) == 2 and len(response.omissoes) == 1
    assert response.omissoes[0].item_id == bad['item_id']
    assert response.omissoes[0].detalhe
    assert [n for _, n, _ in models.requests] == [3, 1]
    assert models.judgements == 1  # E9 rejeita reparo malformado antes de novo E10
    assert models.bad_identity in models.judge_seen[0]  # inicialmente tinha referência válida
