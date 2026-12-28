"""DEP-LGPD-001 / ADR-0020 R2: casos novos aguardando G3, não executados."""
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

import erasure_support_t044 as s

erasure_database_t044 = s.erasure_database_t044


@pytest.mark.parametrize('scope', ['document', 'owner'])
@pytest.mark.parametrize('state', ['pendente', 'recusado', 'falhou', 'pronto'])
@pytest.mark.parametrize('commit', [True, False])
def test_DEP_LGPD_001_BD03_BD04_commit_and_rollback_as_training_app(erasure_database_t044, scope, state, commit):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    other = s.user(r.migrator)
    with r.migrator.begin() as c:
        graph = s.version_graph(c, owner) if state == 'pronto' else None
        request, _ = s.request(c, owner, state=state, version=graph.version if graph else None)
        s.request(c, other)
        if graph:
            s.chat_graph(c, owner, graph)
            s.chat_graph(c, owner, graph, candidate_only=True)
    before = s.snapshot(r.migrator)
    with r.app.connect() as c:
        receipt = s.erase(c, owner, request if scope == 'document' else None)
        assert UUID(str(receipt))
        assert c.scalar(text("SELECT current_setting('training.erasure',true)")) == ''
        job = s.enqueue(c, s.payload(receipt, owner if scope == 'owner' else owner if graph else None,
                                    graph.version if graph and scope == 'document' else None))
        assert not s.rows(r.migrator, 'erasure_receipt')
        assert not any(row['id'] == job for row in s.rows(r.migrator, 'procrastinate_jobs'))
        c.commit() if commit else c.rollback()
    if not commit:
        assert s.snapshot(r.migrator) == before
        assert not any(row['id'] == job for row in s.rows(r.migrator, 'procrastinate_jobs'))
        return
    after = s.snapshot(r.migrator)
    assert not any(str(row['request_id']) == str(request) for row in after['document_request'])
    assert not any(row['owner_id'] == owner for row in after['document_request'])
    assert any(row['owner_id'] == other for row in after['document_request'])
    if graph:
        for table in ('chunk', 'document_version', 'canonical_text', 'canonical_span', 'chunk_provenance',
                      'embedding_input', 'ingestion_audit_event', 'effective_chunk_decision', 'index_ack',
                      'ingestion_reservation', 'reconciliation_job', 'chat_turn', 'chat_plan', 'chat_retrieval',
                      'chat_item', 'chat_candidate', 'chat_citation', 'chat_verdict', 'chat_generation_call',
                      'chat_generation_attempt', 'chat_input_audit', 'chat_continuation'):
            assert after[table] == [], table
    assert any(str(row['receipt_id']) == str(receipt) for row in after['erasure_receipt'])
    assert any(row['id'] == job for row in s.rows(r.migrator, 'procrastinate_jobs'))
    if scope == 'owner':
        assert not any(str(row['id']) == owner for row in after['app_user'])


def test_DEP_LGPD_001_API03_BD02_other_owner_and_missing_are_indistinguishable(erasure_database_t044):
    r = erasure_database_t044
    owner, other = s.user(r.migrator), s.user(r.migrator)
    with r.migrator.begin() as c:
        request, _ = s.request(c, owner)
    before = s.snapshot(r.migrator)
    errors = []
    for request_id in (request, uuid4()):
        with pytest.raises(DBAPIError) as caught, r.app.begin() as c:
            s.erase(c, other, request_id)
        errors.append((caught.value.orig.sqlstate, caught.value.orig.diag.message_primary))
        assert s.snapshot(r.migrator) == before
    assert errors[0] == errors[1]
    assert errors[0][0] == 'P0002'


@pytest.mark.parametrize('scope', ['document', 'owner'])
def test_DEP_LGPD_001_API08_refuses_processing_without_receipt(erasure_database_t044, scope):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        request, _ = s.request(c, owner, state='processando')
    before = s.snapshot(r.migrator)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        s.erase(c, owner, request if scope == 'document' else None)
    assert error.value.orig.sqlstate == '55006'
    assert s.snapshot(r.migrator) == before


@pytest.mark.parametrize('bad_hmac', [None, '', 'a'*63, 'a'*65, 'A'*64, 'g'*64])
@pytest.mark.parametrize('scope', ['owner', 'document'])
def test_DEP_LGPD_001_BD10_hmac_format_closed(erasure_database_t044, bad_hmac, scope):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        request, _ = s.request(c, owner)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        if scope == 'owner':
            c.execute(text('SELECT erase_owner(:owner,:h)'), {'owner': owner, 'h': bad_hmac})
        else:
            c.execute(text('SELECT erase_document(:owner,:id,:h,:h)'), {'owner': owner, 'id': request, 'h': bad_hmac})
    assert error.value.orig.sqlstate == '22023'
    assert not s.rows(r.migrator, 'erasure_receipt')


@pytest.mark.parametrize('table', ['document_request', 'document_version', 'chunk', 'chat_turn', 'canonical_text'])
def test_DEP_LGPD_001_BD01_forged_flag_does_not_grant_delete(erasure_database_t044, table):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        graph = s.version_graph(c, owner)
        s.request(c, owner, state='pronto', version=graph.version)
        s.chat_graph(c, owner, graph)
    before = s.snapshot(r.migrator)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        c.execute(text("SELECT set_config('training.erasure',:owner,false)"), {'owner': owner})
        c.execute(text(f'DELETE FROM {table}'))
    assert error.value.orig.sqlstate in ('42501', '23514')
    assert s.snapshot(r.migrator) == before


def test_DEP_LGPD_001_BD05_valid_pending_events_are_checked_before_cascade(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.app.begin() as c:
        graph = s.version_graph(c, owner)
        request, _ = s.request(c, owner, state='pronto', version=graph.version)
        receipt = s.erase(c, owner, request)
        s.enqueue(c, s.payload(receipt, owner, graph.version))
    assert s.rows(r.migrator, 'canonical_span') == []
    assert len(s.rows(r.migrator, 'erasure_receipt')) == 1


@pytest.mark.parametrize('corruption', ['bytes', 'canonical'])
def test_DEP_LGPD_001_BD06_invalid_pending_events_reject_before_erasure(erasure_database_t044, corruption):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    before = s.snapshot(r.migrator)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        request, _ = s.request(c, owner)
        if corruption == 'bytes':
            c.execute(text('DELETE FROM document_request_content WHERE request_id=:id'), {'id': request})
        else:
            graph = s.version_graph(c, owner)
            # Novo canônico sem partição, por INSERT legítimo e trigger diferido.
            c.execute(text("INSERT INTO canonical_text VALUES (:id,:v,'incomplete','parser-v1','abc',"
                           "encode(sha256(convert_to('abc','UTF8')),'hex'),now())"),
                      {'id': str(uuid4()), 'v': graph.version})
        c.execute(text("SELECT set_config('training.erasure',:owner,true)"), {'owner': owner})
        s.erase(c, owner, request)
    assert error.value.orig.sqlstate == '23514'
    assert s.snapshot(r.migrator) == before


def test_DEP_LGPD_001_FIL03_enqueue_failure_rolls_back_entire_operation(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        request, job = s.request(c, owner)
    before = s.snapshot(r.migrator)
    with pytest.raises(ValueError), r.app.begin() as c:
        c.execute(text('SELECT procrastinate_cancel_job_v1(:id,false,false)'), {'id': job})
        receipt = s.erase(c, owner, request)
        s.enqueue(c, {'schema_version': 1, 'receipt_id': str(receipt), 'cleanup_kind': 'version'})
    assert s.snapshot(r.migrator) == before
    assert next(row for row in s.rows(r.migrator, 'procrastinate_jobs') if row['id'] == job)['status'] == 'todo'


def test_DEP_LGPD_001_BD08_error_mid_cascade_rolls_back_and_resets_constraints(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        graph = s.version_graph(c, owner)
        request, _ = s.request(c, owner, state='pronto', version=graph.version)
        s.chat_graph(c, owner, graph)
        c.execute(text("CREATE FUNCTION t044_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
                       "RAISE EXCEPTION 'test fault' USING ERRCODE='23514'; END $$"))
        c.execute(text('CREATE TRIGGER t044_fault BEFORE DELETE ON chunk FOR EACH ROW EXECUTE FUNCTION t044_fault()'))
    before = s.snapshot(r.migrator)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        s.erase(c, owner, request)
    assert error.value.orig.sqlstate == '23514'
    assert s.snapshot(r.migrator) == before
    with r.app.begin() as c:
        assert not c.scalar(text("SELECT current_setting('training.erasure',true)"))
        new_request, _ = s.request(c, owner)
        # Upload válido termina normalmente; sem modo IMMEDIATE vazado de outra transação.
    assert any(row['request_id'] == new_request for row in s.rows(r.migrator, 'document_request'))


def test_DEP_LGPD_001_BD10_receipt_has_hmac_and_exact_counts_only(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        request, _ = s.request(c, owner)
    with r.app.begin() as c:
        receipt = s.erase(c, owner, request)
    row = s.rows(r.migrator, 'erasure_receipt')[0]
    assert str(row['receipt_id']) == str(receipt)
    assert row['owner_hmac'] == s.digest(b'erasure-owner-v1:', owner)
    assert row['target_hmac'] == s.digest(b'erasure-target-v1:', request)
    assert row['counts']['document_request'] == row['counts']['document_request_content'] == 1
    assert row['erased_at'].utcoffset().total_seconds() == 0
    for value in (owner, str(request), owner + '@t044.test', 'synthetic.md'):
        assert value not in str(row)
    for statement in ('SELECT * FROM erasure_receipt', 'DELETE FROM erasure_receipt',
                      "UPDATE erasure_receipt SET scope='owner'", 'TRUNCATE erasure_receipt'):
        with pytest.raises(DBAPIError), r.app.begin() as c:
            c.execute(text(statement))


def test_DEP_LGPD_001_R2_01_reupload_uses_fresh_version_after_reservation_removed(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        old = s.version_graph(c, owner)
        request, _ = s.request(c, owner, state='pronto', version=old.version)
        duplicate, _ = s.request(c, owner, state='pronto', version=old.version)
        from training_lineage import LineageRepository
        phase, reused = LineageRepository(c).reserve(owner, old.source_hash, str(uuid4()))
        assert phase == 'ready' and reused.document_version_id == old.version
    with r.app.begin() as c:
        receipt = s.erase(c, owner, request)
        s.enqueue(c, s.payload(receipt, owner, old.version))
    with r.app.begin() as c:
        new = s.version_graph(c, owner, source_hash=old.source_hash)
    assert UUID(new.version) != UUID(old.version)
    assert new.reservation != old.reservation
    assert not any(row['request_id'] in (request, duplicate) for row in s.rows(r.migrator, 'document_request'))
    assert {row['document_version_id'] for row in s.rows(r.migrator, 'ingestion_reservation')} == {new.version}


@pytest.mark.parametrize('scope', ['owner', 'document'])
def test_DEP_LGPD_001_BD07_direct_content_delete_still_fails_at_commit(erasure_database_t044, scope):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        rid, _ = s.request(c, owner)
    before = s.snapshot(r.migrator)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        if scope == 'owner':
            c.execute(text("SELECT set_config('training.erasure',:owner,true)"), {'owner': owner})
        c.execute(text('DELETE FROM document_request_content WHERE request_id=:id'), {'id': rid})
    assert error.value.orig.sqlstate == '23514'
    assert s.snapshot(r.migrator) == before


@pytest.mark.parametrize('statement', [
    "UPDATE document_version SET parser_version='changed'",
    "UPDATE chunk SET text='changed'",
    'TRUNCATE chunk CASCADE',
    'TRUNCATE document_version CASCADE',
])
def test_DEP_LGPD_001_BD01_owner_identity_and_flag_cannot_update_or_truncate(erasure_database_t044, statement):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        s.version_graph(c, owner)
    before = s.snapshot(r.migrator)
    # Até a identidade privilegiada só pode excluir por linha, não alterar história.
    with pytest.raises(DBAPIError) as error, r.migrator.begin() as c:
        c.execute(text("SELECT set_config('training.erasure',:owner,true)"), {'owner': owner})
        c.execute(text(statement))
    assert error.value.orig.sqlstate == '23514'
    assert s.snapshot(r.migrator) == before


def test_DEP_LGPD_001_BD10_bad_target_hmac_rejects_with_valid_owner_hmac(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        rid, _ = s.request(c, owner)
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        c.execute(text('SELECT erase_document(:owner,:id,:oh,:th)'),
                  dict(owner=owner, id=rid, oh=s.digest(b'erasure-owner-v1:', owner), th='invalid'))
    assert error.value.orig.sqlstate == '22023'
    assert len(s.rows(r.migrator, 'document_request')) == 1
    assert not s.rows(r.migrator, 'erasure_receipt')


def test_DEP_LGPD_001_FIL03_real_commit_failure_rolls_back_job_receipt_and_cascade(erasure_database_t044):
    r = erasure_database_t044
    owner = s.user(r.migrator)
    with r.migrator.begin() as c:
        rid, _ = s.request(c, owner)
        c.execute(text("CREATE FUNCTION t044_commit_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
                       "IF NEW.task_name='training.erasure.cleanup' THEN "
                       "RAISE EXCEPTION 'test commit fault' USING ERRCODE='23514'; END IF; RETURN NEW; END $$"))
        c.execute(text('CREATE CONSTRAINT TRIGGER t044_commit_fault AFTER INSERT ON procrastinate_jobs '
                       'DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION t044_commit_fault()'))
    before = s.snapshot(r.migrator)
    returned = False
    with pytest.raises(DBAPIError) as error, r.app.begin() as c:
        receipt = s.erase(c, owner, rid)
        jid = s.enqueue(c, s.payload(receipt, kind='none'))
        returned = True
    assert returned, 'A falha deve ocorrer no commit real, depois de ambos os retornos'
    assert error.value.orig.sqlstate == '23514'
    assert s.snapshot(r.migrator) == before
    assert not any(row['id'] == jid for row in s.rows(r.migrator, 'procrastinate_jobs'))
