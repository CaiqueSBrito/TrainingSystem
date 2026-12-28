"""SegT045R4 — proposta G3: isolamento por item no payload real do juiz.

SQL, Qdrant, pipeline e GenerationService.judge reais; só os modelos externos
E2/E3/E4/E8 e o transporte LiteLLM são dublados nos testes.
"""
import json
from copy import deepcopy
from types import SimpleNamespace

import pytest

from test_chat_integration import qdrant_url, sandbox
from test_chat_limits_t045_r4 import BatchModels, compose, turn
from training_generation import GenerationService
from training_generation.settings import GenerationSettings
from training_ingestion import ChunkConfig, Ingestor
from training_lineage.chat import ChatLineageRepository


def key(item):
    return item.get('front', item.get('stem'))


class OriginalSlices(BatchModels):
    def __init__(self, real_judge, kind):
        super().__init__('cobertura', kind)
        self.real_judge = real_judge
        self.settings = real_judge.settings
        self.original = {}

    async def generate(self, *args, **kwargs):
        output = await super().generate(*args, **kwargs)
        repair = kwargs.get('repair_items') or (args[5] if len(args) > 5 else None)
        if repair is None:
            context = args[3]
            for item in output.itens:
                self.original[key(item)] = (deepcopy(item), context.model_copy(deep=True))
        return output

    async def judge(self, *args, **kwargs):
        # Não prescreve a interface futura do contexto por item: observa o payload
        # produzido pelo serviço real que a pipeline invoca, inclusive no reparo.
        return await self.real_judge.judge(*args, **kwargs)


@pytest.mark.parametrize('repair', [False, True])
@pytest.mark.parametrize('kind', ['flashcard', 'question'])
def test_r6_e10_batches_only_original_slice_per_item_with_shared_chunk(sandbox, tmp_path, make_env, monkeypatch, repair, kind):
    import litellm
    source = tmp_path/'r6-shared.md'
    source.write_text('# Manual\n\nEste manual reúne conceitos de biologia celular para estudo dirigido.\n\n'
        '## Permitida\n\nA membrana controla substâncias.\n\n'
        '## Outra\n\nFORA_DA_SECAO: A mitocôndria produz energia.', encoding='utf-8')
    version = Ingestor(sandbox.engine, processor=sandbox.processor,
        config=ChunkConfig(target_tokens=18, max_tokens=38, overlap_tokens=0)).ingest(source, 'owner')
    sandbox.version = version.version.document_version_id
    real_judge = GenerationService(GenerationSettings.from_mapping(make_env()))
    models = OriginalSlices(real_judge, kind)
    pipeline, _ = compose(sandbox, 'cobertura', kind)
    pipeline.generation = models
    payloads, rejected = [], []
    selected_sections = set()

    async def external_completion(**kwargs):
        assert kwargs['response_format']['json_schema']['name'] == 'output_judge_result'
        user = kwargs['messages'][-1]['content']
        data = json.loads(user.split('\n', 1)[1].rsplit('\n', 1)[0])
        rows = data['itens']
        payloads.append(deepcopy(rows))
        verdicts = []
        for index, row in enumerate(rows):
            identity = key(row['item'])
            original, context = models.original[identity]
            chunk = context.chunk(original['citations'][0]['chunk_ref'])
            section = tuple(chunk.section_path)
            reject = (repair and len(payloads) == 1 and section in {
                ('Manual', 'Permitida'), ('Manual', 'Outra')} and section not in selected_sections)
            if reject:
                selected_sections.add(section)
                rejected.append(identity)
            verdicts.append(dict(item_index=index, fundamentado=not reject,
                conforme_rubrica=True, motivo='Reprovação controlada por alocação' if reject else None))
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop',
            message=SimpleNamespace(content=json.dumps({'vereditos': verdicts})))])

    monkeypatch.setattr(litellm, 'acompletion', external_completion)
    response = turn(sandbox, pipeline, count=20)
    assert response.status.value == 'ok' and len(response.itens) == 20 and not response.omissoes
    assert len(payloads) == (2 if repair else 1)  # uma chamada E10 por rodada, não por alocação
    assert len(payloads[0]) == 20
    if repair:
        assert selected_sections == {('Manual', 'Permitida'), ('Manual', 'Outra')}
        assert len(payloads[1]) == 2 and {key(r['item']) for r in payloads[1]} == set(rejected)
    assert len([r for r in models.requests if r[2] is not None]) == (1 if repair else 0)

    # Pré-condição real: o MESMO chunk_id sustenta recortes distintos de alocações.
    by_chunk = {}
    for original, context in models.original.values():
        chunk = context.chunk(original['citations'][0]['chunk_ref'])
        by_chunk.setdefault(chunk.chunk_id, set()).add((tuple(chunk.section_path), chunk.text))
    assert any(len(slices) > 1 for slices in by_chunk.values())
    for rows in payloads:
        assert [row['item_index'] for row in rows] == list(range(len(rows)))
        for row in rows:
            original, context = models.original[key(row['item'])]
            expected = context.chunk(original['citations'][0]['chunk_ref'])
            assert len(row['trechos_citados']) == 1
            supplied = row['trechos_citados'][0]
            assert supplied['texto'] == expected.text  # nunca a união de outra alocação
            assert supplied['secao'] == expected.section_path
            assert supplied['ref'] == row['item']['citations'][0]['chunk_ref']

    with sandbox.engine.connect() as connection:
        repo = ChatLineageRepository(connection)
        calls = repo.get_generation_calls('owner', response.chat_turn_id)
        assert sum(call['kind'] == 'reparo' for call in calls) == (1 if repair else 0)
        for delivered in response.itens:
            item = delivered.conteudo.model_dump(mode='json')
            history = repo.get_generation_attempts('owner', delivered.item_id)
            assert [h['attempt'] for h in history] == ([1, 2] if key(item) in rejected else [1])
            assert repo.get_item_lineage('other', delivered.item_id) is None
