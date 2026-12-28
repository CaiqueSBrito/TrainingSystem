"""DEP-LGPD-001 R2: efeito real do filtro idempotente, sem serviço compartilhado."""
from pathlib import Path
import runpy
from types import SimpleNamespace
from uuid import uuid4

import pytest

s = SimpleNamespace(**runpy.run_path(str(Path(__file__).resolve().parents[3] /
    'packages/lineage/tests/erasure_support_t044.py')))
erasure_qdrant_t044 = s.erasure_qdrant_t044


def test_DEP_LGPD_001_CQ04_CQ05_version_filter_preserves_new_uuid_and_other_owner(erasure_qdrant_t044, monkeypatch):
    q = erasure_qdrant_t044
    owner, other, old, new = (str(uuid4()) for _ in range(4))
    old_point = s.put_point(q, owner, old)
    new_point = s.put_point(q, owner, new)
    other_point = s.put_point(q, other, old)
    real_delete = q.client.delete
    waits = []
    def observed(*args, **kwargs):
        waits.append(kwargs.get('wait'))
        return real_delete(*args, **kwargs)
    monkeypatch.setattr(q.client, 'delete', observed)
    index = s.index(q)
    index.erase_version(owner, old)
    assert s.point_ids(q) == {new_point, other_point}
    late = s.put_point(q, owner, old)
    index.erase_version(owner, old)
    index.erase_version(owner, old)
    assert old_point not in s.point_ids(q) and late not in s.point_ids(q)
    assert s.point_ids(q) == {new_point, other_point}
    assert waits == [True, True, True]


def test_DEP_LGPD_001_API07_owner_filter_removes_orphans_but_not_new_account(erasure_qdrant_t044):
    q = erasure_qdrant_t044
    old_owner, new_owner = str(uuid4()), str(uuid4())
    s.put_point(q, old_owner, str(uuid4()))
    s.put_point(q, old_owner, str(uuid4()))
    keep = s.put_point(q, new_owner, str(uuid4()))
    s.index(q).erase_owner(old_owner)
    s.index(q).erase_owner(old_owner)
    assert s.point_ids(q) == {keep}


@pytest.mark.parametrize('owner,version', [('', 'version'), ('owner', ''), (None, 'version'), ('owner', None)])
def test_DEP_LGPD_001_R2_06_invalid_version_filter_fails_closed(erasure_qdrant_t044, owner, version):
    q = erasure_qdrant_t044
    keep = s.put_point(q, 'owner', 'version')
    with pytest.raises(ValueError):
        s.index(q).erase_version(owner, version)
    assert s.point_ids(q) == {keep}
