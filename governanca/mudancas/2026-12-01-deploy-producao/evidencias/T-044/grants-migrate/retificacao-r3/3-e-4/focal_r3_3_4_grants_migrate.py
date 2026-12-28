"""Prova corretiva única dos casos 3 e 4 do fechamento ACL R3 de infra/migrate/migrar.py (T-044)."""

from __future__ import annotations

import inspect
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import sys
import time
from uuid import uuid4

import psycopg
from psycopg import sql
import sqlalchemy
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool
import training_lineage
from training_lineage.migration import migrate

REPO_ROOT = Path("/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate")
MIGRAR_PY = REPO_ROOT / "infra" / "migrate" / "migrar.py"
SCRATCH_DIR = Path("/home/caique-brito/.gemini/antigravity-cli/brain/adc64462-09d6-49fa-9d3f-8902866cd32e/scratch")
PG_IMAGE = "postgres:17.11-alpine"


def _run_migrar_cli(
    *,
    port: int,
    dbname: str,
    user: str,
    password: str,
    app_user: str,
) -> subprocess.CompletedProcess[str]:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": f"{REPO_ROOT / 'packages' / 'lineage' / 'src'}:{REPO_ROOT / 'packages' / 'contracts' / 'src'}",
        "APP_POSTGRES_HOST": "127.0.0.1",
        "APP_POSTGRES_PORT": str(port),
        "APP_POSTGRES_DB": dbname,
        "APP_POSTGRES_USER": user,
        "APP_POSTGRES_PASSWORD": password,
        "APP_POSTGRES_APP_USER": app_user,
    }
    return subprocess.run(
        [sys.executable, str(MIGRAR_PY)],
        env=env,
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def _observe_acl_state(
    *,
    port: int,
    dbname: str,
    user: str,
    password: str,
    migrator_user: str,
    app_user: str,
) -> dict[str, object]:
    with psycopg.connect(
        host="127.0.0.1",
        port=port,
        dbname=dbname,
        user=user,
        password=password,
        connect_timeout=10,
    ) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                (app_user,),
            )
            alembic_select = bool(cur.fetchone()[0])
            cur.execute(
                """
                SELECT count(*)
                FROM pg_catalog.pg_default_acl d
                JOIN pg_catalog.pg_roles r ON r.oid = d.defaclrole
                WHERE r.rolname = %s
                """,
                (migrator_user,),
            )
            default_acl_rows = int(cur.fetchone()[0])
    return {
        "alembic_version_select_for_app_user": alembic_select,
        "migrator_pg_default_acl_rows": default_acl_rows,
    }


def main() -> int:
    # 0. Pré-voo offline
    print("=== PREFLIGHT ===")
    print("python:", sys.executable)
    print("psycopg:", psycopg.__version__, "libpq:", psycopg.pq.version())
    print("sqlalchemy:", sqlalchemy.__version__)
    print("training_lineage:", training_lineage.__file__)
    assert str(REPO_ROOT) in str(Path(training_lineage.__file__).resolve()), (
        f"training_lineage fora do worktree: {training_lineage.__file__}"
    )
    migrar_ns = runpy.run_path(str(MIGRAR_PY))
    sig = inspect.signature(migrar_ns["_apply_grants_and_verify"])
    print("_apply_grants_and_verify:", sig)
    assert len(sig.parameters) == 3

    suffix = uuid4().hex[:12]
    container_name = f"t044-r3-c34-{suffix}"
    admin_user = f"pgadm_{suffix}"
    admin_pass = secrets.token_hex(24)
    migrator_user = f"mig_{suffix}"
    migrator_pass = secrets.token_hex(24)
    app_user = f"app_{suffix}"
    app_pass = secrets.token_hex(24)
    db_main = f"db_main_{suffix}"

    cleanup_info: dict[str, object] = {
        "container_name": container_name,
        "image": PG_IMAGE,
        "started": False,
        "removed": False,
        "remaining_containers": None,
    }

    try:
        print("\n=== SUBINDO PG 17.11 DESCARTAVEL (--pull=never, loopback, tmpfs) ===")
        run_res = subprocess.run(
            [
                "docker",
                "run",
                "-d",
                "--pull=never",
                "--name",
                container_name,
                "-p",
                "127.0.0.1:0:5432",
                "--tmpfs",
                "/var/lib/postgresql/data:rw,size=256m",
                "-e",
                f"POSTGRES_USER={admin_user}",
                "-e",
                f"POSTGRES_PASSWORD={admin_pass}",
                "-e",
                "POSTGRES_DB=postgres",
                PG_IMAGE,
            ],
            capture_output=True,
            text=True,
            check=True,
            timeout=60,
        )
        container_id = run_res.stdout.strip()
        cleanup_info["started"] = True
        cleanup_info["container_id"] = container_id
        print("container:", container_name, container_id[:12])

        port_out = subprocess.run(
            ["docker", "port", container_name, "5432/tcp"],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        ).stdout.strip()
        host_port = int(port_out.splitlines()[0].rsplit(":", 1)[1])
        print("loopback_port:", host_port)

        ready = False
        for _ in range(60):
            chk = subprocess.run(
                ["docker", "exec", container_name, "pg_isready", "-U", admin_user, "-d", "postgres"],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )
            if chk.returncode == 0:
                ready = True
                break
            time.sleep(0.25)
        assert ready, "Postgres descartável não ficou pronto no tempo limite"

        # Setup do estado legítimo de base (sem reexecutar casos/asserções 1A/1B/1C/2A/2B)
        print("\n=== SETUP BASE LEGITIMA (SEM REEXECUTAR 1A/1B/1C/2A/2B) ===")
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname="postgres",
            user=admin_user,
            password=admin_pass,
            autocommit=True,
            connect_timeout=10,
        ) as admin_conn:
            with admin_conn.cursor() as cur:
                cur.execute(
                    sql.SQL(
                        "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Identifier(migrator_user), sql.Literal(migrator_pass))
                )
                cur.execute(
                    sql.SQL(
                        "CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}"
                    ).format(sql.Identifier(app_user), sql.Literal(app_pass))
                )
                cur.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0").format(
                        sql.Identifier(db_main), sql.Identifier(migrator_user)
                    )
                )

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            autocommit=True,
            connect_timeout=10,
        ) as mig_acl_conn:
            with mig_acl_conn.cursor() as cur:
                cur.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(db_main)))
                cur.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        sql.Identifier(db_main), sql.Identifier(app_user)
                    )
                )

        # Migra o esquema até a cabeça 0009 como migrator_user (estado legítimo de base)
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            connect_timeout=10,
            options="-c timezone=UTC",
        ) as mig_setup_conn:
            engine = create_engine(
                "postgresql+psycopg://",
                creator=lambda: mig_setup_conn,
                poolclass=StaticPool,
                hide_parameters=True,
            )
            try:
                migrate(engine, "head")
            finally:
                engine.dispose()

        acl_before_case3 = _observe_acl_state(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            migrator_user=migrator_user,
            app_user=app_user,
        )
        print("acl_before_case3:", json.dumps(acl_before_case3, ensure_ascii=False))
        assert acl_before_case3["alembic_version_select_for_app_user"] is False
        assert acl_before_case3["migrator_pg_default_acl_rows"] == 0

        # === CASO 3: Ownership sintético de large object via pg_shdepend + rollback de ACL ===
        print("\n=== CASO 3: Rejeição causal por ownership de large object via pg_shdepend + rollback de ACL ===")
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            autocommit=True,
            connect_timeout=10,
        ) as adm_main_conn:
            with adm_main_conn.cursor() as cur:
                cur.execute("SELECT pg_catalog.lo_create(0)")
                lo_oid = int(cur.fetchone()[0])
                cur.execute(
                    sql.SQL("ALTER LARGE OBJECT {} OWNER TO {}").format(
                        sql.Literal(lo_oid), sql.Identifier(app_user)
                    )
                )

                cur.execute(
                    """
                    SELECT
                        (SELECT oid FROM pg_catalog.pg_database WHERE datname = pg_catalog.current_database()),
                        (SELECT oid FROM pg_catalog.pg_roles WHERE rolname = %s),
                        'pg_catalog.pg_authid'::regclass::oid
                    """,
                    (app_user,),
                )
                current_db_oid, app_role_oid, pg_authid_oid = (int(v) for v in cur.fetchone())

                cur.execute(
                    """
                    SELECT
                        sd.dbid,
                        sd.classid,
                        COALESCE(c.relname, sd.classid::text) AS class_relname,
                        sd.objid,
                        sd.objsubid,
                        sd.refclassid,
                        sd.refobjid,
                        sd.deptype::text
                    FROM pg_catalog.pg_shdepend sd
                    LEFT JOIN pg_catalog.pg_class c ON c.oid = sd.classid
                    WHERE sd.dbid = %s::oid
                      AND sd.refclassid = 'pg_catalog.pg_authid'::regclass
                      AND sd.refobjid = %s::oid
                      AND sd.deptype = 'o'
                    ORDER BY 3, sd.objid, sd.objsubid
                    """,
                    (current_db_oid, app_role_oid),
                )
                shdepend_rows = cur.fetchall()

                cur.execute(
                    "SELECT oid, lomowner FROM pg_catalog.pg_largeobject_metadata WHERE oid = %s::oid",
                    (lo_oid,),
                )
                lo_meta_row = cur.fetchone()

        assert len(shdepend_rows) == 1, f"Esperado exatamente 1 registro em pg_shdepend, obtido: {shdepend_rows}"
        (
            sd_dbid,
            sd_classid,
            sd_class_relname,
            sd_objid,
            sd_objsubid,
            sd_refclassid,
            sd_refobjid,
            sd_deptype,
        ) = shdepend_rows[0]

        causal_identity = {
            "db_name": db_main,
            "current_db_oid": current_db_oid,
            "app_user": app_user,
            "app_role_oid": app_role_oid,
            "pg_authid_oid": pg_authid_oid,
            "synthetic_lo_oid": lo_oid,
            "pg_largeobject_metadata": {
                "oid": int(lo_meta_row[0]) if lo_meta_row else None,
                "lomowner": int(lo_meta_row[1]) if lo_meta_row else None,
            },
            "pg_shdepend_observed": {
                "dbid": int(sd_dbid),
                "classid": int(sd_classid),
                "class_relname": str(sd_class_relname),
                "objid": int(sd_objid),
                "objsubid": int(sd_objsubid),
                "refclassid": int(sd_refclassid),
                "refobjid": int(sd_refobjid),
                "deptype": str(sd_deptype),
            },
        }
        print("causal_identity:", json.dumps(causal_identity, ensure_ascii=False))

        assert lo_meta_row is not None and int(lo_meta_row[0]) == lo_oid and int(lo_meta_row[1]) == app_role_oid
        assert int(sd_dbid) == current_db_oid
        assert int(sd_refclassid) == pg_authid_oid
        assert int(sd_refobjid) == app_role_oid
        assert str(sd_deptype) == "o"
        assert int(sd_objid) == lo_oid
        assert int(sd_objsubid) == 0
        assert isinstance(sd_class_relname, str) and len(sd_class_relname) > 0

        res_lo = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_lo.returncode, "stdout:", res_lo.stdout.strip(), "stderr:", res_lo.stderr.strip())

        expected_owned = [(str(sd_class_relname), int(sd_objid), int(sd_objsubid))]
        expected_diag = (
            f"migrate FALHOU: RuntimeError: Papel de execução {app_user!r} "
            f"possui objeto(s) no banco {db_main!r}: {expected_owned!r}"
        )
        print("expected_diag:", expected_diag)
        assert res_lo.returncode == 1
        assert any(line.strip() == expected_diag for line in res_lo.stderr.splitlines()), (
            f"Diagnóstico diverge da identidade causal observada em pg_shdepend.\n"
            f"Esperado: {expected_diag}\nObtido: {res_lo.stderr.strip()}"
        )

        acl_after_case3 = _observe_acl_state(
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            migrator_user=migrator_user,
            app_user=app_user,
        )
        print("acl_after_case3:", json.dumps(acl_after_case3, ensure_ascii=False))
        assert acl_after_case3["alembic_version_select_for_app_user"] is False, (
            "Rejeição por large object ownership alterou ACL de public.alembic_version!"
        )
        assert acl_after_case3["migrator_pg_default_acl_rows"] == 0, (
            "Rejeição por large object ownership alterou pg_default_acl!"
        )

        # Remove o desvio sintético e confirma limpeza no catálogo
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            autocommit=True,
            connect_timeout=10,
        ) as adm_main_conn:
            with adm_main_conn.cursor() as cur:
                cur.execute("SELECT pg_catalog.lo_unlink(%s)", (lo_oid,))
                cur.execute(
                    """
                    SELECT count(*)
                    FROM pg_catalog.pg_shdepend sd
                    WHERE sd.dbid = %s::oid
                      AND sd.refclassid = 'pg_catalog.pg_authid'::regclass
                      AND sd.refobjid = %s::oid
                      AND sd.deptype = 'o'
                    """,
                    (current_db_oid, app_role_oid),
                )
                remaining_shdepend = int(cur.fetchone()[0])
                cur.execute(
                    "SELECT count(*) FROM pg_catalog.pg_largeobject_metadata WHERE oid = %s::oid",
                    (lo_oid,),
                )
                remaining_lo_meta = int(cur.fetchone()[0])
        print(
            "after_lo_unlink:",
            json.dumps(
                {
                    "remaining_shdepend_owner_rows": remaining_shdepend,
                    "remaining_lo_metadata_rows": remaining_lo_meta,
                },
                ensure_ascii=False,
            ),
        )
        assert remaining_shdepend == 0
        assert remaining_lo_meta == 0
        print("CASO 3 PASSOU: identidade causal em pg_shdepend == diagnóstico e rollback de ACL preservado")

        # === CASO 4: Aceitação da configuração legítima após remoção do desvio sintético ===
        print("\n=== CASO 4: Revalidação da configuração legítima após remoção do desvio sintético ===")
        res_ok = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_ok.returncode, "stdout:", res_ok.stdout.strip(), "stderr:", res_ok.stderr.strip())
        assert res_ok.returncode == 0, f"Revalidação legítima falhou: {res_ok.stderr}"
        assert res_ok.stdout.strip() == "migrate OK: alembic=0009, grants verificados para papel de execução"
        assert res_ok.stderr.strip() == ""

        acl_after_case4 = _observe_acl_state(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            migrator_user=migrator_user,
            app_user=app_user,
        )
        print("acl_after_case4:", json.dumps(acl_after_case4, ensure_ascii=False))
        assert acl_after_case4["alembic_version_select_for_app_user"] is True
        assert acl_after_case4["migrator_pg_default_acl_rows"] > 0
        print("CASO 4 PASSOU: configuração legítima aceita e ACL aplicada")
        print("\nFOCAL_R3_CASES_3_4_PASSED")
        return 0
    finally:
        if cleanup_info["started"]:
            rm_res = subprocess.run(
                ["docker", "rm", "-f", container_name],
                capture_output=True,
                text=True,
                check=False,
                timeout=30,
            )
            cleanup_info["rm_returncode"] = rm_res.returncode
            cleanup_info["rm_stdout"] = rm_res.stdout.strip()
            cleanup_info["rm_stderr"] = rm_res.stderr.strip()
            chk_rm = subprocess.run(
                ["docker", "ps", "-a", "-q", "--filter", f"name=^{container_name}$"],
                capture_output=True,
                text=True,
                check=False,
                timeout=15,
            )
            cleanup_info["remaining_containers"] = chk_rm.stdout.strip()
            cleanup_info["removed"] = rm_res.returncode == 0 and chk_rm.stdout.strip() == ""
        (SCRATCH_DIR / "cleanup_r3_3_4.json").write_text(
            json.dumps(cleanup_info, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("\n=== CLEANUP ===", json.dumps(cleanup_info, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
