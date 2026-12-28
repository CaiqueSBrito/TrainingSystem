"""Casos NOVOS de infraestrutura para T-044 (G3) — grants, verificador migrate e catálogo Procrastinate.

Cobre DEP-LGPD-001 / DEP-BD-001 (ADR-0020 §6): BD-11, BD-12 e R2-13.
Somente declara casos/fixtures; importar este arquivo não abre rede nem banco.
"""

from __future__ import annotations

from hashlib import sha256
import inspect
from pathlib import Path
import runpy
import secrets
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from training_lineage import create_lineage_engine, migrate

REPO_ROOT = Path(__file__).resolve().parents[2]
GRANTS_SQL = REPO_ROOT / "infra" / "postgres" / "grants.sql"
MIGRAR_PY = REPO_ROOT / "infra" / "migrate" / "migrar.py"
PROCRASTINATE_VENDORED_SQL = (
    REPO_ROOT
    / "packages"
    / "lineage"
    / "src"
    / "training_lineage"
    / "migrations"
    / "sql"
    / "procrastinate-3.12.0-schema.sql"
)
EXPECTED_PROCRASTINATE_SQL_SHA256 = (
    "224a8d0fcaf5ff862aa7d9149169a1733687cf90a3b2494c630ae6d7a500e98b"
)

EXPECTED_ERASE_FUNCTIONS = {
    "erase_document": "p_owner text, p_request uuid, p_owner_hmac text, p_target_hmac text",
    "erase_owner": "p_owner text, p_owner_hmac text",
}
EXPECTED_ERASE_ARG_TYPES = {
    "erase_document": "text, uuid, text, text",
    "erase_owner": "text, text",
}
NO_DELETE_DOMAIN_TABLES = (
    "app_user",
    "document_request",
    "document_version",
    "chunk",
    "canonical_text",
    "canonical_span",
    "chunk_provenance",
    "embedding_input",
    "ingestion_audit_event",
    "ingestion_reservation",
    "reconciliation_job",
    "effective_chunk_decision",
    "index_ack",
    "chat_turn",
    "chat_plan",
    "chat_retrieval",
    "chat_candidate",
    "chat_item",
    "chat_citation",
    "chat_verdict",
    "chat_input_audit",
    "chat_generation_call",
    "chat_generation_attempt",
    "chat_continuation",
    "chat_rate_event",
    "erasure_receipt",
)


@pytest.fixture
def infra_erasure_db_t044():
    """Banco e papéis descartáveis exclusivos por caso (nomes dinâmicos, nunca literal training_migrator)."""
    admin = create_lineage_engine()
    suffix = uuid4().hex
    db = f"t044_inf_{suffix}"
    migrator = f"t044_inf_m_{suffix}"
    app_role = f"t044_inf_a_{suffix}"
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

        yield SimpleNamespace(
            migrator=mig_engine,
            app=app_engine,
            migrator_role=migrator,
            app_role=app_role,
            head=head,
        )
    finally:
        for eng in engines:
            eng.dispose()
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            if database_created:
                conn.execute(text(f'DROP DATABASE "{db}" WITH (FORCE)'))
            for role in reversed(roles_created):
                conn.execute(text(f'DROP ROLE "{role}"'))
        admin.dispose()


def _run_apply_grants_and_verify(mig_engine, app_role: str, head: str) -> None:
    migrar_ns = runpy.run_path(str(MIGRAR_PY))
    apply_fn = migrar_ns["_apply_grants_and_verify"]
    raw = mig_engine.raw_connection()
    try:
        apply_fn(raw.driver_connection, app_role, head)
        raw.commit()
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def test_DEP_LGPD_001_BD11_grants_e_assinaturas_erase_e_recibo_sem_privilegio(
    infra_erasure_db_t044,
) -> None:
    """DEP-LGPD-001 / DEP-BD-001 (BD-11): erase_* com assinatura/dono/prosecdef/search_path exatos, nenhum definer extra e erasure_receipt sem privilégio."""
    db = infra_erasure_db_t044
    _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)

    with db.migrator.connect() as conn:
        # 1. Apenas erase_document e erase_owner são SECURITY DEFINER em public
        definers = conn.execute(
            text(
                """
                SELECT
                    p.proname,
                    pg_get_function_identity_arguments(p.oid) AS identity_args,
                    pg_get_function_result(p.oid) AS result_type,
                    r.rolname AS owner_role,
                    p.prosecdef,
                    p.proconfig,
                    has_function_privilege(:app_role, p.oid, 'EXECUTE') AS app_exec,
                    has_function_privilege('public', p.oid, 'EXECUTE') AS pub_exec
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                JOIN pg_roles r ON r.oid = p.proowner
                WHERE n.nspname = 'public' AND p.prosecdef IS TRUE
                ORDER BY p.proname
                """
            ),
            {"app_role": db.app_role},
        ).mappings().all()

        assert {row["proname"] for row in definers} == set(EXPECTED_ERASE_ARG_TYPES.keys()), (
            f"Conjunto de funções SECURITY DEFINER em public divergente: {[dict(r) for r in definers]}"
        )

        for row in definers:
            name = row["proname"]
            # Normaliza nomes opcionais de parâmetros comparando os tipos da assinatura
            arg_types = ", ".join(
                part.strip().split()[-1] for part in row["identity_args"].split(",") if part.strip()
            )
            assert arg_types == EXPECTED_ERASE_ARG_TYPES[name], (
                f"Assinatura de {name} divergente: obtido {row['identity_args']!r}"
            )
            assert row["result_type"] == "uuid", f"Retorno de {name} deve ser uuid, obtido {row['result_type']!r}"
            assert row["owner_role"] == db.migrator_role, (
                f"Dono de {name} deve ser o papel de migração autenticado ({db.migrator_role}), obtido {row['owner_role']!r}"
            )
            proconfig = list(row["proconfig"] or [])
            assert any(
                cfg.replace(" ", "") == "search_path=pg_catalog,public,pg_temp" for cfg in proconfig
            ), f"{name} deve fixar search_path=pg_catalog, public, pg_temp; obtido {proconfig!r}"
            assert row["app_exec"] is True, f"{name} deve conceder EXECUTE ao papel de execução"
            assert row["pub_exec"] is False, f"{name} não pode conceder EXECUTE a PUBLIC"

        # 2. erasure_receipt existe em public, pertence ao migrador e tem ZERO privilégios para app_role e PUBLIC
        receipt_owner = conn.scalar(
            text(
                """
                SELECT r.rolname
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                JOIN pg_roles r ON r.oid = c.relowner
                WHERE n.nspname = 'public' AND c.relname = 'erasure_receipt' AND c.relkind = 'r'
                """
            )
        )
        assert receipt_owner == db.migrator_role, (
            f"Tabela erasure_receipt deve existir e pertencer ao papel de migração ({db.migrator_role})"
        )

        for priv in ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "TRIGGER", "REFERENCES"):
            app_has = conn.scalar(
                text("SELECT has_table_privilege(:role, 'public.erasure_receipt', :priv)"),
                {"role": db.app_role, "priv": priv},
            )
            pub_has = conn.scalar(
                text("SELECT has_table_privilege('public', 'public.erasure_receipt', :priv)"),
                {"priv": priv},
            )
            assert app_has is False, f"Papel de execução não pode ter {priv} em erasure_receipt"
            assert pub_has is False, f"PUBLIC não pode ter {priv} em erasure_receipt"

        # 3. Papel de execução continua sem DELETE direto em nenhuma tabela de domínio/histórico
        for table in NO_DELETE_DOMAIN_TABLES:
            has_del = conn.scalar(
                text("SELECT has_table_privilege(:role, :tbl, 'DELETE')"),
                {"role": db.app_role, "tbl": f"public.{table}"},
            )
            assert has_del is False, f"Papel de execução não pode ter DELETE direto em public.{table}"


def test_DEP_LGPD_001_BD12_migrar_falha_fechado_em_definer_extra_search_path_recibo_e_tabela_desconhecida(
    infra_erasure_db_t044,
) -> None:
    """DEP-LGPD-001 / DEP-BD-001 (BD-12): _apply_grants_and_verify mantém assinatura de 3 args e falha fechado em desvios de segurança."""
    db = infra_erasure_db_t044

    # Preserva assinatura exata exigida pelo pacote backend
    migrar_ns = runpy.run_path(str(MIGRAR_PY))
    sig = inspect.signature(migrar_ns["_apply_grants_and_verify"])
    assert len(sig.parameters) == 3, (
        f"_apply_grants_and_verify deve manter assinatura de 3 argumentos (conn, app_user, expected_head), obtido: {sig}"
    )

    # Linha de base válida passa
    _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)

    # 1. Função SECURITY DEFINER extra não autorizada em public -> falha fechado
    with db.migrator.begin() as conn:
        conn.execute(
            text(
                """
                CREATE FUNCTION public.invasor_definer_t044() RETURNS void
                LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public, pg_temp
                AS $$ SELECT 1; $$
                """
            )
        )
    try:
        with pytest.raises(RuntimeError):
            _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)
    finally:
        with db.migrator.begin() as conn:
            conn.execute(text("DROP FUNCTION IF EXISTS public.invasor_definer_t044()"))

    # 2. Remoção do search_path fixo em erase_owner -> falha fechado
    with db.migrator.begin() as conn:
        conn.execute(text("ALTER FUNCTION public.erase_owner(text, text) RESET search_path"))
    try:
        with pytest.raises(RuntimeError):
            _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)
    finally:
        with db.migrator.begin() as conn:
            conn.execute(
                text("ALTER FUNCTION public.erase_owner(text, text) SET search_path = pg_catalog, public, pg_temp")
            )

    # 3. Remoção de SECURITY DEFINER (troca para SECURITY INVOKER) em erase_document -> falha fechado
    with db.migrator.begin() as conn:
        conn.execute(
            text("ALTER FUNCTION public.erase_document(text, uuid, text, text) SECURITY INVOKER")
        )
    try:
        with pytest.raises(RuntimeError):
            _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)
    finally:
        with db.migrator.begin() as conn:
            conn.execute(
                text("ALTER FUNCTION public.erase_document(text, uuid, text, text) SECURITY DEFINER")
            )

    # 4. Tabela desconhecida sem decisão na matriz (diferente de erasure_receipt) -> falha fechado
    with db.migrator.begin() as conn:
        conn.execute(text("CREATE TABLE public.tabela_desconhecida_t044 (id int)"))
    try:
        with pytest.raises(RuntimeError):
            _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)
    finally:
        with db.migrator.begin() as conn:
            conn.execute(text("DROP TABLE IF EXISTS public.tabela_desconhecida_t044"))


def test_DEP_LGPD_001_R2_13_procrastinate_vendorizado_intacto_e_catalogo_real(
    infra_erasure_db_t044,
) -> None:
    """DEP-LGPD-001 (R2-13): SQL vendorizado da Procrastinate 3.12.0 intacto e catálogo real sem SECURITY DEFINER na fila."""
    db = infra_erasure_db_t044

    # 1. SQL vendorizado não alterado
    actual_sha = sha256(PROCRASTINATE_VENDORED_SQL.read_bytes()).hexdigest()
    assert actual_sha == EXPECTED_PROCRASTINATE_SQL_SHA256, (
        f"SQL vendorizado da Procrastinate foi alterado: esperado {EXPECTED_PROCRASTINATE_SQL_SHA256}, obtido {actual_sha}"
    )

    _run_apply_grants_and_verify(db.migrator, db.app_role, db.head)

    # 2. Inspeciona definição real de procrastinate_retry_job_v2 no catálogo e ausência de SECURITY DEFINER na fila
    with db.migrator.connect() as conn:
        retry_row = conn.execute(
            text(
                """
                SELECT
                    pg_get_functiondef(p.oid) AS definition,
                    p.prosecdef
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'public' AND p.proname = 'procrastinate_retry_job_v2'
                """
            )
        ).mappings().one()

        assert retry_row["prosecdef"] is False, "procrastinate_retry_job_v2 não deve ser SECURITY DEFINER"
        func_def = str(retry_row["definition"])
        assert "'doing'" in func_def and "'failed'" in func_def, (
            "Definição real de procrastinate_retry_job_v2 divergiu do SQL vendorizado 3.12.0 (doing/failed)"
        )

        definer_queue_funcs = conn.scalars(
            text(
                """
                SELECT p.proname
                FROM pg_proc p
                JOIN pg_namespace n ON n.oid = p.pronamespace
                WHERE n.nspname = 'public'
                  AND p.proname LIKE 'procrastinate_%'
                  AND p.prosecdef IS TRUE
                """
            )
        ).all()
        assert list(definer_queue_funcs) == [], (
            f"Funções da Procrastinate não devem ser SECURITY DEFINER: {definer_queue_funcs}"
        )
