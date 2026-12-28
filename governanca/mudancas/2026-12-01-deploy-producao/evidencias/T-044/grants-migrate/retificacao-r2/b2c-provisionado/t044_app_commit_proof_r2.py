"""Prova corretiva unica de commit de erase_document e erase_owner como LOGIN de execucao restrito.

Fora do repositorio (scratch). Corrige o preparo de auth_access_token conforme 0006_auth.py
e o padrao real de training_api/auth.py + training_api/limits.py (token opaco + csrf_token
derivado via HMAC-SHA256 e persistido via SHA-256, sem imprimir token bruto).
Reutiliza fixtures e repositorios reais preservados, sem fila Procrastinate e sem simulacao de API.
"""

from __future__ import annotations

from hashlib import sha256
import hmac
import json
import os
from pathlib import Path
import runpy
import secrets
from uuid import UUID, uuid4

from sqlalchemy import create_engine, text
from training_contracts.documentos import EstadoPedido, FormatoDocumento
from training_lineage import create_lineage_engine, migrate
from training_lineage.documentos import DocumentRequestRepository

WORKTREE = Path(os.environ["T044_WORKTREE"]).resolve()
MIGRAR_PY = WORKTREE / "infra" / "migrate" / "migrar.py"
SUPPORT_PY = WORKTREE / "packages" / "lineage" / "tests" / "erasure_support_t044.py"


def _sha256_hex(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def _synthetic_session_row(user_id: UUID, csrf_secret: str) -> dict[str, object]:
    """Gera uma sessao sintetica valida no padrao real de HashedDatabaseStrategy.write_token.

    Nunca retorna nem imprime o token bruto ou o csrf_token bruto.
    """
    raw_token = secrets.token_urlsafe(32)
    raw_csrf = hmac.new(csrf_secret.encode(), b"csrf-v1:" + raw_token.encode(), "sha256").hexdigest()
    return {
        "token": _sha256_hex(raw_token),
        "user_id": user_id,
        "csrf_token": _sha256_hex(raw_csrf),
    }


def _create_request_without_queue(
    conn,
    owner: str,
    *,
    state: str = "pendente",
    version: str | None = None,
    job_id: int,
) -> UUID:
    rid = uuid4()
    repo = DocumentRequestRepository(conn)
    repo.create(
        request_id=rid,
        owner_id=str(owner),
        filename="synthetic.md",
        format=FormatoDocumento.MARKDOWN,
        data=b"# Material\n\nConteudo sintetico para prova de grants/commit.\n",
        job_id=job_id,
    )
    if state != "pendente":
        repo.claim(rid, job_id=job_id)
    if state == "pronto":
        repo.finish(rid, job_id=job_id, state=EstadoPedido.PRONTO, reason=None, document_version_id=version)
    return rid


def main() -> int:
    support = runpy.run_path(str(SUPPORT_PY))
    migrar_ns = runpy.run_path(str(MIGRAR_PY))

    digest = support["digest"]
    erase = support["erase"]
    create_user = support["user"]
    version_graph = support["version_graph"]
    chat_graph = support["chat_graph"]

    admin = create_lineage_engine(env_file="/nonexistent-env-file")
    suffix = uuid4().hex
    db = f"t044_app_proof_{suffix}"
    migrator = f"t044_pm_{suffix}"
    app_role = f"t044_pa_{suffix}"
    password = secrets.token_hex(24)
    synthetic_csrf_secret = secrets.token_hex(32)

    engines = []
    roles_created = []
    database_created = False

    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            for role in (migrator, app_role):
                conn.execute(
                    text(
                        f'CREATE ROLE "{role}" LOGIN NOSUPERUSER NOCREATEDB '
                        f"NOCREATEROLE NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD '{password}'"
                    )
                )
                roles_created.append(role)
            conn.execute(text(f'CREATE DATABASE "{db}" OWNER "{migrator}" TEMPLATE template0'))
            database_created = True

        mig_engine = create_engine(
            admin.url.set(database=db, username=migrator, password=password),
            hide_parameters=True,
        )
        app_engine = create_engine(
            admin.url.set(database=db, username=app_role, password=password),
            hide_parameters=True,
        )
        engines.extend((mig_engine, app_engine))

        with mig_engine.begin() as conn:
            conn.execute(text(f'REVOKE ALL ON DATABASE "{db}" FROM PUBLIC'))
            conn.execute(text(f'GRANT CONNECT ON DATABASE "{db}" TO "{app_role}"'))

        migrate(mig_engine, "head")
        with mig_engine.connect() as conn:
            head = str(conn.scalar(text("SELECT version_num FROM alembic_version")))
        assert head == "0009", f"head inesperado: {head!r}"

        raw = mig_engine.raw_connection()
        try:
            migrar_ns["_apply_grants_and_verify"](raw.driver_connection, app_role, head)
            raw.commit()
        finally:
            raw.close()

        # 1. Confirmar identidade LOGIN atual == sessao e privilegios restritos (sem SET ROLE)
        with app_engine.connect() as conn:
            ident = conn.execute(
                text(
                    """
                    SELECT
                        session_user,
                        current_user,
                        r.rolcanlogin,
                        r.rolsuper,
                        r.rolcreatedb,
                        r.rolcreaterole,
                        r.rolreplication,
                        r.rolbypassrls,
                        r.rolinherit,
                        (SELECT count(*) FROM pg_class c
                          JOIN pg_namespace n ON n.oid = c.relnamespace
                         WHERE n.nspname = 'public' AND c.relowner = r.oid) AS owned_rels,
                        (SELECT count(*) FROM pg_proc p
                          JOIN pg_namespace n ON n.oid = p.pronamespace
                         WHERE n.nspname = 'public' AND p.proowner = r.oid) AS owned_procs
                    FROM pg_roles r
                    WHERE r.rolname = current_user
                    """
                )
            ).mappings().one()
            assert ident["session_user"] == app_role
            assert ident["current_user"] == app_role
            assert ident["rolcanlogin"] is True
            assert ident["rolsuper"] is False
            assert ident["rolcreatedb"] is False
            assert ident["rolcreaterole"] is False
            assert ident["rolreplication"] is False
            assert ident["rolbypassrls"] is False
            assert ident["rolinherit"] is False
            assert ident["owned_rels"] == 0
            assert ident["owned_procs"] == 0

            # Confirmar recusa 42501 em SELECT direto de public.erasure_receipt
            try:
                conn.execute(text("SELECT count(*) FROM public.erasure_receipt"))
                raise AssertionError("app_role nao deveria conseguir ler erasure_receipt")
            except Exception as exc:
                assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501", exc
            finally:
                conn.rollback()

        # 2. Preparar estado real de dois titulares (A e B) via papel de execucao
        owner_a = create_user(app_engine)
        owner_b = create_user(app_engine)

        sess_a = _synthetic_session_row(UUID(owner_a), synthetic_csrf_secret)
        sess_b = _synthetic_session_row(UUID(owner_b), synthetic_csrf_secret)
        assert sess_a["token"] != sess_b["token"]
        assert sess_a["csrf_token"] != sess_b["csrf_token"]
        assert len(str(sess_a["token"])) == 64 and len(str(sess_a["csrf_token"])) == 64
        assert len(str(sess_b["token"])) == 64 and len(str(sess_b["csrf_token"])) == 64

        with app_engine.begin() as conn:
            # Duas sessoes sinteticas validas conforme 0006_auth.py (token + user_id + csrf_token)
            conn.execute(
                text(
                    "INSERT INTO public.auth_access_token (token, user_id, csrf_token) "
                    "VALUES (:token, :user_id, :csrf_token)"
                ),
                [sess_a, sess_b],
            )
            # Owner A: pedido pendente com bytes (sem versao) + documento versionado pronto com chat
            req_a_pending = _create_request_without_queue(conn, owner_a, state="pendente", job_id=1001)
            graph_a = version_graph(conn, owner_a)
            req_a_ready = _create_request_without_queue(
                conn, owner_a, state="pronto", version=graph_a.version, job_id=1002
            )
            turn_a = chat_graph(conn, owner_a, graph_a)

            # Owner B: pedido pendente com bytes + documento versionado pronto
            req_b_pending = _create_request_without_queue(conn, owner_b, state="pendente", job_id=2001)
            graph_b = version_graph(conn, owner_b)
            req_b_ready = _create_request_without_queue(
                conn, owner_b, state="pronto", version=graph_b.version, job_id=2002
            )

        # 3. Recusa de DELETE direto mesmo com set_config('training.erasure', owner_a, false)
        with app_engine.connect() as conn:
            conn.execute(text("SELECT set_config('training.erasure', :owner, false)"), {"owner": owner_a})
            try:
                conn.execute(text("DELETE FROM public.document_request WHERE request_id = :rid"), {"rid": req_a_pending})
                raise AssertionError("DELETE direto em document_request deveria falhar com 42501")
            except Exception as exc:
                assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501", exc
            finally:
                conn.rollback()

        # 4. Isolamento entre titulares: erase_document de A sobre pedido de B falha com P0002
        with app_engine.connect() as conn:
            try:
                erase(conn, owner_a, req_b_pending)
                raise AssertionError("erase_document entre titulares deveria falhar com P0002")
            except Exception as exc:
                assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "P0002", exc
            finally:
                conn.rollback()

        # 5. Commit real de erase_document como app_role (pedido pendente com bytes)
        with app_engine.begin() as conn:
            receipt_doc = erase(conn, owner_a, req_a_pending)
            flag_after_doc = conn.scalar(text("SELECT current_setting('training.erasure', true)"))
            assert flag_after_doc == "", f"sinal deveria estar vazio apos retorno: {flag_after_doc!r}"

        # Conferir recibo e estado no lado migrador (nova conexao)
        with mig_engine.connect() as conn:
            rec_doc = conn.execute(
                text("SELECT * FROM public.erasure_receipt WHERE receipt_id = :rid"),
                {"rid": receipt_doc},
            ).mappings().one()
            assert rec_doc["scope"] == "document"
            assert rec_doc["owner_hmac"] == digest(b"erasure-owner-v1:", owner_a)
            assert rec_doc["target_hmac"] == digest(b"erasure-target-v1:", req_a_pending)
            rec_doc_json = json.dumps(dict(rec_doc), default=str)
            assert owner_a not in rec_doc_json
            assert str(req_a_pending) not in rec_doc_json
            assert rec_doc["counts"]["document_request"] == 1
            assert rec_doc["counts"]["document_request_content"] == 1

            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE request_id = :r"), {"r": req_a_pending}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_request_content WHERE request_id = :r"), {"r": req_a_pending}) == 0
            # Outro pedido de A e todos de B intactos
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE request_id = :r"), {"r": req_a_ready}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_b}) == 2

        # 6. Commit real de erase_owner como app_role (apaga todo restante de A: versao, chat, pedido, sessao, usuario)
        with app_engine.begin() as conn:
            receipt_owner = erase(conn, owner_a)
            flag_after_owner = conn.scalar(text("SELECT current_setting('training.erasure', true)"))
            assert flag_after_owner == "", f"sinal deveria estar vazio apos retorno: {flag_after_owner!r}"

        # Confirmar novamente que app_role continua sem SELECT direto no recibo apos os commits
        with app_engine.connect() as conn:
            try:
                conn.execute(text("SELECT receipt_id FROM public.erasure_receipt"))
                raise AssertionError("app_role nao deveria conseguir ler erasure_receipt apos commits")
            except Exception as exc:
                assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501", exc
            finally:
                conn.rollback()

        # Conferir recibo, cascata completa de A e preservacao integral de B no lado migrador
        with mig_engine.connect() as conn:
            rec_owner = conn.execute(
                text("SELECT * FROM public.erasure_receipt WHERE receipt_id = :rid"),
                {"rid": receipt_owner},
            ).mappings().one()
            assert rec_owner["scope"] == "owner"
            assert rec_owner["owner_hmac"] == digest(b"erasure-owner-v1:", owner_a)
            assert rec_owner["target_hmac"] is None
            assert owner_a not in json.dumps(dict(rec_owner), default=str)
            assert rec_owner["counts"]["app_user"] == 1
            assert rec_owner["counts"]["auth_access_token"] == 1
            assert rec_owner["counts"]["document_request"] == 1
            assert rec_owner["counts"]["document_version"] == 1
            assert rec_owner["counts"]["chunk"] == 1
            assert rec_owner["counts"]["canonical_text"] == 1
            assert rec_owner["counts"]["chat_turn"] == 1

            # Zero vestigios de Owner A em toda a cascata
            assert conn.scalar(text("SELECT count(*) FROM public.app_user WHERE id = :u"), {"u": UUID(owner_a)}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.auth_access_token WHERE user_id = :u"), {"u": UUID(owner_a)}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_version WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chunk WHERE document_version_id = :v"), {"v": graph_a.version}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.canonical_text WHERE document_version_id = :v"), {"v": graph_a.version}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.canonical_span WHERE canonical_id = :c"), {"c": graph_a.records[1].canonical_id}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chunk_provenance WHERE chunk_id = :c"), {"c": graph_a.chunk}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.embedding_input WHERE chunk_id = :c"), {"c": graph_a.chunk}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.ingestion_audit_event WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.effective_chunk_decision WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.index_ack WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.ingestion_reservation WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.reconciliation_job WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_turn WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_plan WHERE chat_turn_id = :t"), {"t": turn_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_retrieval WHERE chat_turn_id = :t"), {"t": turn_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_candidate WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_item WHERE chat_turn_id = :t"), {"t": turn_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_citation WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_continuation WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_rate_event WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_input_audit WHERE chat_turn_id = :t"), {"t": turn_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_generation_call WHERE chat_turn_id = :t"), {"t": turn_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_generation_attempt WHERE chat_turn_id = :t"), {"t": turn_a}) == 0

            # Owner B integralmente preservado (incluindo sua sessao)
            assert conn.scalar(text("SELECT count(*) FROM public.app_user WHERE id = :u"), {"u": UUID(owner_b)}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.auth_access_token WHERE user_id = :u"), {"u": UUID(owner_b)}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_b}) == 2
            assert conn.scalar(text("SELECT count(*) FROM public.document_request_content WHERE request_id = :r"), {"r": req_b_pending}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_version WHERE owner_id = :o"), {"o": owner_b}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.chunk WHERE document_version_id = :v"), {"v": graph_b.version}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.canonical_text WHERE document_version_id = :v"), {"v": graph_b.version}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.ingestion_reservation WHERE owner_id = :o"), {"o": owner_b}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.reconciliation_job WHERE owner_id = :o"), {"o": owner_b}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.erasure_receipt")) == 2

        summary = {
            "status": "PASS",
            "alembic_head": head,
            "app_role_login_equals_session_user": True,
            "rolcanlogin": True,
            "rolsuper": False,
            "rolcreatedb": False,
            "rolcreaterole": False,
            "rolreplication": False,
            "rolbypassrls": False,
            "rolinherit": False,
            "owned_rels": 0,
            "owned_procs": 0,
            "set_role_used": False,
            "erasure_receipt_direct_select_denied_42501": True,
            "direct_delete_with_set_config_denied_42501": True,
            "cross_owner_erase_document_denied_P0002": True,
            "sessions_prepared_distinct_hashed": True,
            "receipt_document": str(receipt_doc),
            "counts_document": rec_doc["counts"],
            "receipt_owner": str(receipt_owner),
            "counts_owner": rec_owner["counts"],
            "owner_a_erased_completely": True,
            "owner_b_preserved": True,
            "queue_used": False,
            "api_simulated": False,
        }
        print(json.dumps(summary, indent=2, sort_keys=True))
        return 0
    finally:
        for eng in engines:
            eng.dispose()
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            if database_created:
                conn.execute(text(f'DROP DATABASE "{db}" WITH (FORCE)'))
            for role in reversed(roles_created):
                conn.execute(text(f'DROP ROLE "{role}"'))
        admin.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
