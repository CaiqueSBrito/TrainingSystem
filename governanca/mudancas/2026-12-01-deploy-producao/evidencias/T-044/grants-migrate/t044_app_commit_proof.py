"""Prova observada independente e minima de commit de erase_document e erase_owner como LOGIN de execucao descartavel.

Fora do repositorio (scratch). Reutiliza fixtures reais preservadas (erasure_support_t044, migrar.py,
DocumentRequestRepository, LineageRepository), sem fila Procrastinate e sem simulacao de API.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import secrets
import sys
from uuid import UUID, uuid4

from sqlalchemy import create_engine, text
from training_contracts.documentos import EstadoPedido, FormatoDocumento
from training_lineage import create_lineage_engine, migrate
from training_lineage.documentos import DocumentRequestRepository

WORKTREE = Path(os.environ["T044_WORKTREE"]).resolve()
MIGRAR_PY = WORKTREE / "infra" / "migrate" / "migrar.py"
SUPPORT_PY = WORKTREE / "packages" / "lineage" / "tests" / "erasure_support_t044.py"


def _create_request_without_queue(conn, owner: str, *, state: str = "pendente", version: str | None = None, job_id: int) -> UUID:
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

        # 1. Confirmar identidade de LOGIN descartavel autenticado (sem superuser, sem dono, sem SET ROLE)
        with app_engine.connect() as conn:
            ident = conn.execute(
                text(
                    """
                    SELECT
                        session_user,
                        current_user,
                        r.rolsuper,
                        r.rolinherit,
                        (SELECT count(*) FROM pg_class c
                          JOIN pg_namespace n ON n.oid = c.relnamespace
                         WHERE n.nspname = 'public' AND c.relowner = r.oid) AS owned_rels
                    FROM pg_roles r
                    WHERE r.rolname = current_user
                    """
                )
            ).mappings().one()
            assert ident["session_user"] == app_role
            assert ident["current_user"] == app_role
            assert ident["rolsuper"] is False
            assert ident["rolinherit"] is False
            assert ident["owned_rels"] == 0

            # Confirmar recusa 42501 em erasure_receipt
            try:
                conn.execute(text("SELECT count(*) FROM public.erasure_receipt"))
                raise AssertionError("app_role nao deveria conseguir ler erasure_receipt")
            except Exception as exc:
                assert "42501" in str(exc) or getattr(getattr(exc, "orig", None), "sqlstate", None) == "42501", exc

        # 2. Preparar estado real de dois titulares (A e B) via papel de execucao
        owner_a = create_user(app_engine)
        owner_b = create_user(app_engine)

        with app_engine.begin() as conn:
            # Token de sessao para A e B
            conn.execute(
                text(
                    "INSERT INTO public.auth_access_token (token, user_id, created_at) "
                    "VALUES (:tok_a, :ua, now()), (:tok_b, :ub, now())"
                ),
                {"tok_a": "tok-a-" + suffix, "ua": UUID(owner_a), "tok_b": "tok-b-" + suffix, "ub": UUID(owner_b)},
            )
            # Owner A: pedido pendente com bytes (sem versao) + documento versionado pronto com chat
            req_a_pending = _create_request_without_queue(conn, owner_a, state="pendente", job_id=1001)
            graph_a = version_graph(conn, owner_a)
            req_a_ready = _create_request_without_queue(conn, owner_a, state="pronto", version=graph_a.version, job_id=1002)
            turn_a = chat_graph(conn, owner_a, graph_a)

            # Owner B: pedido pendente com bytes + documento versionado pronto
            req_b_pending = _create_request_without_queue(conn, owner_b, state="pendente", job_id=2001)
            graph_b = version_graph(conn, owner_b)
            req_b_ready = _create_request_without_queue(conn, owner_b, state="pronto", version=graph_b.version, job_id=2002)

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
            assert owner_a not in json.dumps(dict(rec_doc), default=str)
            assert str(req_a_pending) not in json.dumps(dict(rec_doc), default=str)
            assert rec_doc["counts"]["document_request"] == 1
            assert rec_doc["counts"]["document_request_content"] == 1

            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE request_id = :r"), {"r": req_a_pending}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_request_content WHERE request_id = :r"), {"r": req_a_pending}) == 0
            # Outro pedido de A e todos de B intactos
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE request_id = :r"), {"r": req_a_ready}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_b}) == 2

        # 6. Commit real de erase_owner como app_role (apaga todo restante de A: versao, chat, pedido, token, usuario)
        with app_engine.begin() as conn:
            receipt_owner = erase(conn, owner_a)
            flag_after_owner = conn.scalar(text("SELECT current_setting('training.erasure', true)"))
            assert flag_after_owner == "", f"sinal deveria estar vazio apos retorno: {flag_after_owner!r}"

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

            # Zero vestigios de Owner A
            assert conn.scalar(text("SELECT count(*) FROM public.app_user WHERE id = :u"), {"u": UUID(owner_a)}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.auth_access_token WHERE user_id = :u"), {"u": UUID(owner_a)}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.document_version WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_turn WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.chat_rate_event WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.ingestion_reservation WHERE owner_id = :o"), {"o": owner_a}) == 0
            assert conn.scalar(text("SELECT count(*) FROM public.reconciliation_job WHERE owner_id = :o"), {"o": owner_a}) == 0

            # Owner B integralmente preservado
            assert conn.scalar(text("SELECT count(*) FROM public.app_user WHERE id = :u"), {"u": UUID(owner_b)}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.auth_access_token WHERE user_id = :u"), {"u": UUID(owner_b)}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_request WHERE owner_id = :o"), {"o": owner_b}) == 2
            assert conn.scalar(text("SELECT count(*) FROM public.document_request_content WHERE request_id = :r"), {"r": req_b_pending}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.document_version WHERE owner_id = :o"), {"o": owner_b}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.chunk WHERE document_version_id = :v"), {"v": graph_b.version}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.canonical_text WHERE document_version_id = :v"), {"v": graph_b.version}) == 1
            assert conn.scalar(text("SELECT count(*) FROM public.erasure_receipt")) == 2

        summary = {
            "status": "PASS",
            "alembic_head": head,
            "app_role_authenticated_login": True,
            "superuser": False,
            "owner_of_public_objects": False,
            "set_role_used": False,
            "receipt_document": str(receipt_doc),
            "counts_document": rec_doc["counts"],
            "receipt_owner": str(receipt_owner),
            "counts_owner": rec_owner["counts"],
            "owner_b_preserved": True,
            "owner_a_turn_erased": turn_a is not None,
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
