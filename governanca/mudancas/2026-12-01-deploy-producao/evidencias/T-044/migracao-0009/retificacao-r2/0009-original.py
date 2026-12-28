"""ADR-0020 §6: exclusão física restrita e recibo imutável."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0009'
down_revision = '0008'
branch_labels = None
depends_on = None

# Trecho compartilhado pelos gatilhos invocadores: o sinal sozinho não autoriza nada.
_ERASURE_CONTEXT = """NULLIF(pg_catalog.current_setting('training.erasure', true), '') IS NOT NULL
       AND current_user = (
           SELECT pg_catalog.pg_get_userbyid(c.relowner)
             FROM pg_catalog.pg_class c WHERE c.oid = TG_RELID
       )"""

_IMMUTABLE = (
    ('reject_document_version_mutation', 'document_version is immutable', {
        'document_version': 'OLD.owner_id',
    }),
    ('reject_chunk_mutation', 'chunk is immutable', {
        'chunk': '(SELECT v.owner_id FROM public.document_version v'
                 ' WHERE v.document_version_id = OLD.document_version_id)',
    }),
    ('t011_immutable', 'append-only history is immutable', {
        'ingestion_audit_event': 'OLD.owner_id',
        'canonical_text': '(SELECT v.owner_id FROM public.document_version v'
                          ' WHERE v.document_version_id = OLD.document_version_id)',
        'canonical_span': '(SELECT v.owner_id FROM public.canonical_text t'
                          ' JOIN public.document_version v USING (document_version_id)'
                          ' WHERE t.canonical_id = OLD.canonical_id)',
        'chunk_provenance': '(SELECT v.owner_id FROM public.chunk c'
                            ' JOIN public.document_version v USING (document_version_id)'
                            ' WHERE c.chunk_id = OLD.chunk_id)',
        'embedding_input': '(SELECT v.owner_id FROM public.chunk c'
                           ' JOIN public.document_version v USING (document_version_id)'
                           ' WHERE c.chunk_id = OLD.chunk_id)',
    }),
    ('chat_reject_mutation', 'história de chat imutável', {
        'chat_turn': 'OLD.owner_id',
        'chat_candidate': 'OLD.owner_id',
        'chat_citation': 'OLD.owner_id',
        **{table: '(SELECT t.owner_id FROM public.chat_turn t WHERE t.chat_turn_id = OLD.chat_turn_id)'
           for table in ('chat_plan', 'chat_retrieval', 'chat_item', 'chat_input_audit',
                         'chat_generation_call', 'chat_generation_attempt')},
        'chat_verdict': '(SELECT t.owner_id FROM public.chat_item i'
                        ' JOIN public.chat_turn t USING (chat_turn_id) WHERE i.item_id = OLD.item_id)',
    }),
    ('document_request_no_delete', 'pedido de documento imutável para exclusão', {
        'document_request': 'OLD.owner_id',
    }),
)


def _replace_immutability_guards(*, erasure):
    for function, message, owners in _IMMUTABLE:
        exception = f"RAISE EXCEPTION '{message}' USING ERRCODE = '23514';"
        guard = ''
        if erasure:
            cases = '\n'.join(f"WHEN '{table}' THEN row_owner := {owner};"
                              for table, owner in owners.items())
            guard = f"""
    IF TG_OP = 'DELETE' AND TG_LEVEL = 'ROW' AND {_ERASURE_CONTEXT} THEN
        CASE TG_TABLE_NAME
            {cases}
            ELSE row_owner := NULL;
        END CASE;
        IF row_owner = pg_catalog.current_setting('training.erasure', true) THEN
            RETURN OLD;
        END IF;
    END IF;"""
        declaration = 'DECLARE row_owner text;' if erasure else ''
        op.execute(f"""
CREATE OR REPLACE FUNCTION public.{function}() RETURNS trigger LANGUAGE plpgsql AS $$
{declaration}
BEGIN
    {guard}
    {exception}
END;
$$""")

    # Ao reverter, repõe a conferência da 0008 sem a exceção do DELETE em cascata.
    schema = 'public.' if erasure else ''
    cascade_exception = f"""
        IF TG_TABLE_NAME = 'document_request_content' AND TG_OP = 'DELETE'
           AND {_ERASURE_CONTEXT} THEN
            RETURN NULL;
        END IF;""" if erasure else ''
    op.execute(f"""
CREATE OR REPLACE FUNCTION public.document_request_integrity() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE r {schema}document_request%ROWTYPE; data bytea; id uuid;
BEGIN
    id := COALESCE(NEW.request_id, OLD.request_id);
    SELECT * INTO r FROM {schema}document_request WHERE request_id = id FOR UPDATE;
    IF NOT FOUND THEN
        {cascade_exception}
        RAISE EXCEPTION 'pedido ausente' USING ERRCODE = '23514';
    END IF;
    SELECT content INTO data FROM {schema}document_request_content WHERE request_id = id;
    IF r.state IN ('pronto', 'recusado', 'falhou') THEN
        IF FOUND THEN
            RAISE EXCEPTION 'pedido terminal com conteúdo' USING ERRCODE = '23514';
        END IF;
    ELSE
        IF NOT FOUND OR pg_catalog.octet_length(data) <> r.size_bytes
                     OR pg_catalog.encode(pg_catalog.sha256(data), 'hex') <> r.sha256 THEN
            RAISE EXCEPTION 'conteúdo do pedido inconsistente' USING ERRCODE = '23514';
        END IF;
    END IF;
    RETURN NULL;
END;
$$""")


def _delete_and_count(table, predicate):
    return f"""
    DELETE FROM public.{table} d WHERE {predicate};
    GET DIAGNOSTICS deleted = ROW_COUNT;
    counts := counts || pg_catalog.jsonb_build_object('{table}', deleted);"""


def _delete_chat(*, document):
    turns = " AND t.chat_turn_id = ANY(target_turns)" if document else ''
    turn = f"t.owner_id = p_owner{turns}"
    by_turn = f"EXISTS (SELECT 1 FROM public.chat_turn t WHERE t.chat_turn_id = d.chat_turn_id AND {turn})"
    by_item = ("EXISTS (SELECT 1 FROM public.chat_item i JOIN public.chat_turn t USING (chat_turn_id)"
               f" WHERE i.item_id = d.item_id AND {turn})")
    steps = [
        ('chat_generation_attempt', by_turn),
        ('chat_generation_call', by_turn),
        ('chat_input_audit', by_turn),
        ('chat_verdict', by_item),
        ('chat_citation', f'd.owner_id = p_owner AND {by_turn}'),
        ('chat_candidate', f'd.owner_id = p_owner AND {by_turn}'),
        ('chat_item', by_turn),
        ('chat_retrieval', by_turn),
        ('chat_plan', by_turn),
        ('chat_continuation', f'd.owner_id = p_owner AND {by_turn}'),
        ('chat_turn', f"d.owner_id = p_owner{' AND d.chat_turn_id = ANY(target_turns)' if document else ''}"),
    ]
    if not document:
        # A API usa um namespace próprio para o limite de admissão do mesmo titular.
        steps.append(('chat_rate_event', "d.owner_id IN (p_owner, 'api-chat:' || p_owner)"))
    return ''.join(_delete_and_count(table, predicate) for table, predicate in steps)


def _ingestion_scope(*, document):
    owning = 'd.owner_id = p_owner'
    if document:
        owning += ' AND d.document_version_id = target_version'
    version = f"v.owner_id = p_owner{' AND v.document_version_id = target_version' if document else ''}"
    by_chunk = ("EXISTS (SELECT 1 FROM public.chunk c JOIN public.document_version v USING (document_version_id)"
                f" WHERE c.chunk_id = d.chunk_id AND {version})")
    by_version = (f"EXISTS (SELECT 1 FROM public.document_version v"
                  f" WHERE v.document_version_id = d.document_version_id AND {version})")
    by_canonical = ("EXISTS (SELECT 1 FROM public.canonical_text t"
                    " JOIN public.document_version v USING (document_version_id)"
                    f" WHERE t.canonical_id = d.canonical_id AND {version})")
    return [
        ('index_ack', owning),
        ('effective_chunk_decision', owning),
        ('reconciliation_job', owning),
        ('ingestion_reservation', owning),
        ('ingestion_audit_event', owning),
        ('embedding_input', by_chunk),
        ('chunk_provenance', by_chunk),
        ('canonical_span', by_canonical),
        ('canonical_text', by_version),
        ('chunk', by_version),
        ('document_version', owning),
    ]


def _delete_requests(request_scope):
    # Trava os filhos contados: somente o DELETE do pai remove esses bytes.
    return f"""
    SELECT pg_catalog.count(*) INTO deleted
      FROM (SELECT c.request_id FROM public.document_request_content c
              JOIN public.document_request r USING (request_id)
             WHERE {request_scope} FOR UPDATE OF c) locked_content;
    counts := counts || pg_catalog.jsonb_build_object('document_request_content', deleted);

    DELETE FROM public.document_request r WHERE {request_scope};
    GET DIAGNOSTICS deleted = ROW_COUNT;
    counts := counts || pg_catalog.jsonb_build_object('document_request', deleted);
"""


def _create_erasure_function(*, document):
    scope = 'document' if document else 'owner'
    invalid_hmac = "p_owner_hmac IS NULL OR p_owner_hmac !~ '^[0-9a-f]{64}$'"
    if document:
        invalid_hmac += " OR p_target_hmac IS NULL OR p_target_hmac !~ '^[0-9a-f]{64}$'"
    owner_requests = 'r.owner_id = p_owner'
    request_scope = owner_requests
    if document:
        request_scope += """
           AND CASE WHEN target_version IS NULL THEN r.request_id = p_request
                    ELSE r.document_version_id = target_version END"""
        first_lock = f"""
    SELECT r.document_version_id INTO target_version
      FROM public.document_request r
     WHERE {owner_requests} AND r.request_id = p_request FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'pedido ausente' USING ERRCODE = 'P0002';
    END IF;"""
    else:
        first_lock = """
    SELECT u.id INTO target_user FROM public.app_user u WHERE u.id::text = p_owner FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'usuário ausente' USING ERRCODE = 'P0002';
    END IF;"""
    version_scope = 'v.owner_id = p_owner'
    if document:
        version_scope += ' AND v.document_version_id = target_version'
    # FKs das versões/chunks impedem novos vínculos enquanto o escopo é apurado.
    version_locks = f"""
    PERFORM 1 FROM public.document_version v WHERE {version_scope}
     ORDER BY v.document_version_id FOR UPDATE;
    PERFORM 1 FROM public.chunk c JOIN public.document_version v USING (document_version_id)
     WHERE {version_scope} ORDER BY c.chunk_id FOR UPDATE OF c;
"""
    ingestion = _ingestion_scope(document=document)
    before_requests = ''.join(_delete_and_count(*step) for step in ingestion[:-2])
    after_requests = ''.join(_delete_and_count(*step) for step in ingestion[-2:])
    if document:
        signature = 'p_owner text, p_request uuid, p_owner_hmac text, p_target_hmac text'
        declarations = 'target_version text; target_turns text[];'
        target_hmac = 'p_target_hmac'
        cascade = f"""
    IF target_version IS NOT NULL THEN
        {version_locks}
        SELECT ARRAY(
            SELECT t.chat_turn_id FROM public.chat_turn t
             WHERE t.owner_id = p_owner
               AND (EXISTS (SELECT 1 FROM public.chat_candidate d JOIN public.chunk c USING (chunk_id)
                             WHERE d.chat_turn_id = t.chat_turn_id AND d.owner_id = p_owner
                               AND c.document_version_id = target_version)
                 OR EXISTS (SELECT 1 FROM public.chat_citation d JOIN public.chunk c USING (chunk_id)
                             WHERE d.chat_turn_id = t.chat_turn_id AND d.owner_id = p_owner
                               AND c.document_version_id = target_version))
             ORDER BY t.chat_turn_id FOR UPDATE
        ) INTO target_turns;
        {_delete_chat(document=True)}
        {before_requests}
    END IF;
    {_delete_requests(request_scope)}
    IF target_version IS NOT NULL THEN
        {after_requests}
    END IF;"""
    else:
        signature = 'p_owner text, p_owner_hmac text'
        declarations = 'target_user uuid;'
        target_hmac = 'NULL'
        cascade = f"""
    {version_locks}
    {_delete_chat(document=False)}
    {before_requests}
    {_delete_requests(request_scope)}
    {after_requests}

    -- O pai já está travado; trava também os tokens contados até a cascata.
    SELECT pg_catalog.count(*) INTO deleted
      FROM (SELECT t.token FROM public.auth_access_token t
             WHERE t.user_id = target_user FOR UPDATE) locked_tokens;
    counts := counts || pg_catalog.jsonb_build_object('auth_access_token', deleted);
    {_delete_and_count('app_user', 'd.id = target_user')}
"""
    op.execute(f"""
CREATE FUNCTION public.erase_{scope}({signature}) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp AS $$
DECLARE
    {declarations}
    receipt uuid := pg_catalog.gen_random_uuid();
    counts jsonb := '{{}}'::jsonb;
    deleted bigint;
BEGIN
    IF {invalid_hmac} THEN
        RAISE EXCEPTION 'HMAC de exclusão inválido' USING ERRCODE = '22023';
    END IF;

    -- Mesmo lock de DocumentRequestRepository.lock_owner, antes dos locks de linhas.
    PERFORM pg_catalog.pg_advisory_xact_lock(28001, pg_catalog.hashtext(p_owner));
    {first_lock}
    PERFORM 1 FROM public.document_request r WHERE {request_scope}
     ORDER BY r.request_id FOR UPDATE;
    IF EXISTS (SELECT 1 FROM public.document_request r WHERE {request_scope} AND r.state = 'processando') THEN
        RAISE EXCEPTION 'pedido em processamento' USING ERRCODE = '55006';
    END IF;

    PERFORM pg_catalog.set_config('training.erasure', '', true);
    SET CONSTRAINTS public.canonical_partition_complete, public.document_request_integrity,
                    public.document_request_content_integrity IMMEDIATE;
    PERFORM pg_catalog.set_config('training.erasure', p_owner, true);

    {cascade}

    PERFORM pg_catalog.set_config('training.erasure', '', true);
    INSERT INTO public.erasure_receipt (receipt_id, scope, owner_hmac, target_hmac, erased_at, counts)
        VALUES (receipt, '{scope}', p_owner_hmac, {target_hmac}, pg_catalog.clock_timestamp(), counts);
    RETURN receipt;
END;
$$""")


def upgrade():
    op.create_table(
        'erasure_receipt',
        sa.Column('receipt_id', sa.Uuid(), primary_key=True),
        sa.Column('scope', sa.Text(), nullable=False),
        sa.Column('owner_hmac', sa.Text(), nullable=False),
        sa.Column('target_hmac', sa.Text()),
        sa.Column('erased_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('counts', JSONB(), nullable=False),
        sa.CheckConstraint("scope IN ('document','owner')", name='erasure_receipt_scope'),
        sa.CheckConstraint("owner_hmac ~ '^[0-9a-f]{64}$'", name='erasure_receipt_owner_hmac'),
        sa.CheckConstraint(
            "(scope = 'document' AND target_hmac IS NOT NULL AND target_hmac ~ '^[0-9a-f]{64}$')"
            " OR (scope = 'owner' AND target_hmac IS NULL)",
            name='erasure_receipt_target_hmac',
        ),
        sa.CheckConstraint("jsonb_typeof(counts) = 'object'", name='erasure_receipt_counts'),
        schema='public',
    )
    op.execute("""
CREATE FUNCTION public.reject_erasure_receipt_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'recibo de exclusão imutável' USING ERRCODE = '23514';
END;
$$""")
    op.execute("""CREATE TRIGGER erasure_receipt_immutable_rows
        BEFORE UPDATE OR DELETE ON public.erasure_receipt FOR EACH ROW
        EXECUTE FUNCTION public.reject_erasure_receipt_mutation()""")
    op.execute("""CREATE TRIGGER erasure_receipt_immutable_truncate
        BEFORE TRUNCATE ON public.erasure_receipt FOR EACH STATEMENT
        EXECUTE FUNCTION public.reject_erasure_receipt_mutation()""")
    op.execute('REVOKE ALL ON TABLE public.erasure_receipt FROM PUBLIC')
    op.execute('REVOKE EXECUTE ON FUNCTION public.reject_erasure_receipt_mutation() FROM PUBLIC')

    _replace_immutability_guards(erasure=True)
    _create_erasure_function(document=True)
    _create_erasure_function(document=False)
    op.execute('REVOKE EXECUTE ON FUNCTION public.erase_document(text, uuid, text, text),'
               ' public.erase_owner(text, text) FROM PUBLIC')


def downgrade():
    # Recibos são permanentes. A prova de vazio e o DROP estão na mesma transação.
    op.execute('LOCK TABLE public.erasure_receipt IN ACCESS EXCLUSIVE MODE')
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM public.erasure_receipt) THEN
            RAISE EXCEPTION 'recibos de exclusão existentes impedem downgrade' USING ERRCODE = '23514';
        END IF;
    END; $$""")
    op.execute('DROP FUNCTION public.erase_document(text, uuid, text, text), public.erase_owner(text, text)')
    _replace_immutability_guards(erasure=False)
    op.drop_table('erasure_receipt', schema='public')
    op.execute('DROP FUNCTION public.reject_erasure_receipt_mutation()')
