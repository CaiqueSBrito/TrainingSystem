"""Verificação defensiva focal R2: rollback atômico de ACL/default ACL e fronteira de transação/savepoint.

Executa fora do repositório (scratch) contra PG 17.11 descartável próprio.
Não cria exploração ofensiva; valida somente o comportamento fail-closed do verificador
em erro de configuração conhecido (cabeça divergente e sequência não decidida), tanto em
transação autônoma quanto em transação externa preservada via savepoint.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
import runpy
import secrets
from uuid import uuid4

from psycopg.pq import TransactionStatus
from sqlalchemy import create_engine, text
from training_lineage import create_lineage_engine, migrate

WORKTREE = Path(os.environ["T044_WORKTREE"]).resolve()
MIGRAR_PY = WORKTREE / "infra" / "migrate" / "migrar.py"


def _inspect_acl_state(cur, migrator_role: str, app_role: str) -> dict[str, object]:
    cur.execute(
        "SELECT pg_catalog.has_table_privilege(%s, 'public.app_user', 'SELECT')",
        (app_role,),
    )
    app_select_user = bool(cur.fetchone()[0])

    cur.execute(
        "SELECT pg_catalog.has_function_privilege(%s, 'public.erase_owner(text, text)', 'EXECUTE')",
        (app_role,),
    )
    app_exec_erase = bool(cur.fetchone()[0])

    cur.execute(
        """
        SELECT count(*)
        FROM pg_catalog.pg_default_acl d
        JOIN pg_catalog.pg_roles r ON r.oid = d.defaclrole
        WHERE r.rolname = %s
        """,
        (migrator_role,),
    )
    default_acl_count = int(cur.fetchone()[0])

    return {
        "app_select_app_user": app_select_user,
        "app_exec_erase_owner": app_exec_erase,
        "migrator_default_acl_rows": default_acl_count,
    }


def main() -> int:
    migrar_ns = runpy.run_path(str(MIGRAR_PY))
    apply_fn = migrar_ns["_apply_grants_and_verify"]

    admin = create_lineage_engine(env_file="/nonexistent-env-file")
    suffix = uuid4().hex
    db = f"t044_r2_tx_{suffix}"
    migrator = f"t044_r2_m_{suffix}"
    app_role = f"t044_r2_a_{suffix}"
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
        engines.append(mig_engine)

        with mig_engine.begin() as conn:
            conn.execute(text(f'REVOKE ALL ON DATABASE "{db}" FROM PUBLIC'))
            conn.execute(text(f'GRANT CONNECT ON DATABASE "{db}" TO "{app_role}"'))

        migrate(mig_engine, "head")
        with mig_engine.connect() as conn:
            head = str(conn.scalar(text("SELECT version_num FROM public.alembic_version")))
        assert head == "0009", f"head inesperado: {head!r}"

        # 1. Transação autônoma: erro de configuração conhecido (expected_head divergente)
        # deve reverter tanto ACLs concedidas quanto ALTER DEFAULT PRIVILEGES.
        raw1 = mig_engine.raw_connection()
        try:
            pg_conn1 = raw1.driver_connection
            pg_conn1.autocommit = True
            with pg_conn1.cursor() as cur:
                before_standalone = _inspect_acl_state(cur, migrator, app_role)
            assert before_standalone == {
                "app_select_app_user": False,
                "app_exec_erase_owner": False,
                "migrator_default_acl_rows": 0,
            }, f"Estado inicial inesperado: {before_standalone}"

            try:
                apply_fn(pg_conn1, app_role, "0008")
                raise AssertionError("Esperado RuntimeError por cabeça divergente (0008 vs 0009)")
            except RuntimeError as exc:
                standalone_error = str(exc)

            with pg_conn1.cursor() as cur:
                after_standalone_fail = _inspect_acl_state(cur, migrator, app_role)
            assert after_standalone_fail == before_standalone, (
                f"Rollback autônomo falhou: antes={before_standalone}, depois={after_standalone_fail}"
            )
        finally:
            raw1.close()

        # 2. Transação externa aberta + savepoint: rejeição por erro de configuração
        # (cabeça divergente e sequência não decidida) deve reverter apenas o savepoint,
        # preservando a transação externa ativa (INTRANS) e sem vazar ACL/default ACL.
        raw2 = mig_engine.raw_connection()
        try:
            pg_conn2 = raw2.driver_connection
            assert pg_conn2.autocommit is False
            with pg_conn2.cursor() as cur:
                cur.execute("SELECT 1")
                assert cur.fetchone()[0] == 1
                before_outer = _inspect_acl_state(cur, migrator, app_role)
            assert pg_conn2.info.transaction_status == TransactionStatus.INTRANS
            assert before_outer == {
                "app_select_app_user": False,
                "app_exec_erase_owner": False,
                "migrator_default_acl_rows": 0,
            }

            try:
                apply_fn(pg_conn2, app_role, "0008")
                raise AssertionError("Esperado RuntimeError na transação externa (cabeça divergente)")
            except RuntimeError as exc:
                outer_head_error = str(exc)

            # A transação externa continua ativa (INTRANS) e utilizável após rollback do savepoint
            assert pg_conn2.info.transaction_status == TransactionStatus.INTRANS
            with pg_conn2.cursor() as cur:
                cur.execute("SELECT 42")
                assert cur.fetchone()[0] == 42
                after_outer_head_fail = _inspect_acl_state(cur, migrator, app_role)
            assert after_outer_head_fail == before_outer, (
                f"Savepoint vazou ACL/default ACL: {after_outer_head_fail}"
            )

            # Sequência não decidida dentro da mesma transação externa também falha fechado via savepoint
            with pg_conn2.cursor() as cur:
                cur.execute("CREATE SEQUENCE public.seq_nao_decidida_r2")
            try:
                apply_fn(pg_conn2, app_role, head)
                raise AssertionError("Esperado RuntimeError por sequência não decidida")
            except RuntimeError as exc:
                outer_seq_error = str(exc)

            assert pg_conn2.info.transaction_status == TransactionStatus.INTRANS
            with pg_conn2.cursor() as cur:
                after_outer_seq_fail = _inspect_acl_state(cur, migrator, app_role)
                assert after_outer_seq_fail == before_outer, (
                    f"Savepoint (sequência) vazou ACL/default ACL: {after_outer_seq_fail}"
                )
                cur.execute("DROP SEQUENCE public.seq_nao_decidida_r2")

            # Na mesma transação externa preservada, configuração válida passa e persiste no commit
            apply_fn(pg_conn2, app_role, head)
            assert pg_conn2.info.transaction_status == TransactionStatus.INTRANS
            pg_conn2.commit()
        finally:
            raw2.close()

        # 3. Nova conexão confirma estado aplicado após commit válido
        raw3 = mig_engine.raw_connection()
        try:
            pg_conn3 = raw3.driver_connection
            with pg_conn3.cursor() as cur:
                after_valid_commit = _inspect_acl_state(cur, migrator, app_role)
            assert after_valid_commit == {
                "app_select_app_user": True,
                "app_exec_erase_owner": True,
                "migrator_default_acl_rows": 1,
            }, f"Estado após commit válido inesperado: {after_valid_commit}"
        finally:
            raw3.close()

        summary = {
            "status": "PASS",
            "alembic_head": head,
            "before_standalone": before_standalone,
            "after_standalone_fail": after_standalone_fail,
            "standalone_error": standalone_error,
            "after_outer_head_fail": after_outer_head_fail,
            "outer_head_error": outer_head_error,
            "after_outer_seq_fail": after_outer_seq_fail,
            "outer_seq_error": outer_seq_error,
            "outer_tx_preserved_intrans": True,
            "after_valid_commit": after_valid_commit,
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
