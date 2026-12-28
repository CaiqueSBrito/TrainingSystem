"""Prova focal defensiva única dos 3 fechamentos R3 de infra/migrate/migrar.py (T-044)."""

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
import training_lineage

REPO_ROOT = Path("/home/caique-brito/orca/workspaces/Training System/T-044-grants-migrate")
MIGRAR_PY = REPO_ROOT / "infra" / "migrate" / "migrar.py"
SCRATCH_DIR = Path("/home/caique-brito/.gemini/antigravity-cli/brain/c178d1ae-ffb4-4b66-8c36-6a296bcd9d67/scratch")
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


def main() -> int:
    # 0. Pré-voo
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
    container_name = f"t044-r3-focal-{suffix}"
    admin_user = f"pgadm_{suffix}"
    admin_pass = secrets.token_hex(24)
    migrator_user = f"mig_{suffix}"
    migrator_pass = secrets.token_hex(24)
    app_user = f"app_{suffix}"
    app_pass = secrets.token_hex(24)
    bad_migrator_user = f"badmig_{suffix}"
    bad_migrator_pass = secrets.token_hex(24)
    db_main = f"db_main_{suffix}"
    db_other = f"db_other_{suffix}"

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

        # Setup papéis e bancos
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
                    sql.SQL(
                        "CREATE ROLE {} LOGIN NOSUPERUSER CREATEDB NOCREATEROLE "
                        "NOREPLICATION NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Identifier(bad_migrator_user), sql.Literal(bad_migrator_pass))
                )
                cur.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0").format(
                        sql.Identifier(db_main), sql.Identifier(migrator_user)
                    )
                )
                cur.execute(
                    sql.SQL("CREATE DATABASE {} OWNER {} TEMPLATE template0").format(
                        sql.Identifier(db_other), sql.Identifier(admin_user)
                    )
                )

        # Configura ACL do db_main e cria objeto pertencente a app_user no db_other (outro banco)
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            autocommit=True,
            connect_timeout=10,
        ) as mig_conn:
            with mig_conn.cursor() as cur:
                cur.execute(sql.SQL("REVOKE ALL ON DATABASE {} FROM PUBLIC").format(sql.Identifier(db_main)))
                cur.execute(
                    sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                        sql.Identifier(db_main), sql.Identifier(app_user)
                    )
                )

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_other,
            user=admin_user,
            password=admin_pass,
            autocommit=True,
            connect_timeout=10,
        ) as other_conn:
            with other_conn.cursor() as cur:
                cur.execute("CREATE TABLE public.other_db_owned_by_app (id int)")
                cur.execute(
                    sql.SQL("ALTER TABLE public.other_db_owned_by_app OWNER TO {}").format(
                        sql.Identifier(app_user)
                    )
                )

        # === FECHAMENTO 1: Recusa de papel inadequado ANTES de Alembic / qualquer escrita ===
        print("\n=== CASO 1A: Recusa de superuser antes de Alembic ===")
        res_super = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            app_user=app_user,
        )
        print("exit:", res_super.returncode, "stderr:", res_super.stderr.strip())
        assert res_super.returncode != 0, "Superuser deveria ser recusado antes da migração"
        assert "Atributos do papel de migração" in res_super.stderr

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            connect_timeout=10,
        ) as chk_conn:
            with chk_conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM pg_catalog.pg_class c "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public'"
                )
                assert cur.fetchone()[0] == 0, "Alembic ou DDL executou indevidamente com superuser"
                cur.execute(
                    "SELECT count(*) FROM pg_catalog.pg_proc p "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = p.pronamespace "
                    "WHERE n.nspname = 'public'"
                )
                assert cur.fetchone()[0] == 0, "Funções criadas indevidamente com superuser"
                cur.execute("SELECT count(*) FROM pg_catalog.pg_default_acl")
                assert cur.fetchone()[0] == 0, "Default ACL alterada indevidamente com superuser"
        print("CASO 1A PASSOU: zero tabelas/funções/default_acl após recusa de superuser")

        print("\n=== CASO 1B: Recusa de papel com CREATEDB antes de Alembic ===")
        res_bad = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=bad_migrator_user,
            password=bad_migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_bad.returncode, "stderr:", res_bad.stderr.strip())
        assert res_bad.returncode != 0, "Papel com CREATEDB deveria ser recusado antes da migração"
        assert "Atributos do papel de migração" in res_bad.stderr

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=admin_user,
            password=admin_pass,
            connect_timeout=10,
        ) as chk_conn:
            with chk_conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) FROM pg_catalog.pg_class c "
                    "JOIN pg_catalog.pg_namespace n ON n.oid = c.relnamespace "
                    "WHERE n.nspname = 'public'"
                )
                assert cur.fetchone()[0] == 0, "Alembic executou indevidamente com papel CREATEDB"
        print("CASO 1B PASSOU: zero tabelas após recusa de papel CREATEDB")

        print("\n=== CASO 1C: Execução legítima com migrador (mesma conexão + db_other com objeto de app_user) ===")
        res_ok1 = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_ok1.returncode, "stdout:", res_ok1.stdout.strip(), "stderr:", res_ok1.stderr.strip())
        assert res_ok1.returncode == 0, f"Migração legítima falhou: {res_ok1.stderr}"
        assert "migrate OK: alembic=0009" in res_ok1.stdout
        print("CASO 1C PASSOU: configuração legítima aceita (e objeto de app_user em outro banco não gerou falso positivo)")

        # === FECHAMENTO 2: CREATE efetivo em outro esquema (direto e via PUBLIC) sem alterar ACL ===
        print("\n=== CASO 2A: Rejeição por CREATE direto em outro esquema + rollback de ACL ===")
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            autocommit=True,
            connect_timeout=10,
        ) as mig_conn:
            with mig_conn.cursor() as cur:
                cur.execute("CREATE SCHEMA extra_schema_r3")
                cur.execute(
                    sql.SQL("GRANT CREATE ON SCHEMA extra_schema_r3 TO {}").format(sql.Identifier(app_user))
                )
                # Sentinela: revoga SELECT em alembic_version antes da tentativa; se rollback funcionar, continua revogado
                cur.execute(
                    sql.SQL("REVOKE SELECT ON TABLE public.alembic_version FROM {}").format(
                        sql.Identifier(app_user)
                    )
                )
                cur.execute(
                    "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                    (app_user,),
                )
                assert cur.fetchone()[0] is False

        res_schema_direct = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_schema_direct.returncode, "stderr:", res_schema_direct.stderr.strip())
        assert res_schema_direct.returncode != 0
        assert "CREATE efetivo em esquema(s) do banco" in res_schema_direct.stderr
        assert "extra_schema_r3" in res_schema_direct.stderr

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            connect_timeout=10,
        ) as chk_conn:
            with chk_conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                    (app_user,),
                )
                assert cur.fetchone()[0] is False, "Rejeição por CREATE em outro esquema alterou ACL!"
        print("CASO 2A PASSOU: CREATE direto em extra_schema_r3 rejeitado e ACL preservada")

        print("\n=== CASO 2B: Rejeição por CREATE via PUBLIC em outro esquema + rollback de ACL ===")
        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            autocommit=True,
            connect_timeout=10,
        ) as mig_conn:
            with mig_conn.cursor() as cur:
                cur.execute(
                    sql.SQL("REVOKE CREATE ON SCHEMA extra_schema_r3 FROM {}").format(sql.Identifier(app_user))
                )
                cur.execute("GRANT CREATE ON SCHEMA extra_schema_r3 TO PUBLIC")

        res_schema_pub = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_schema_pub.returncode, "stderr:", res_schema_pub.stderr.strip())
        assert res_schema_pub.returncode != 0
        assert "CREATE efetivo em esquema(s) do banco" in res_schema_pub.stderr
        assert "extra_schema_r3" in res_schema_pub.stderr

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            autocommit=True,
            connect_timeout=10,
        ) as mig_conn:
            with mig_conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                    (app_user,),
                )
                assert cur.fetchone()[0] is False, "Rejeição por CREATE via PUBLIC alterou ACL!"
                cur.execute("DROP SCHEMA extra_schema_r3")
        print("CASO 2B PASSOU: CREATE via PUBLIC em extra_schema_r3 rejeitado e ACL preservada")

        # === FECHAMENTO 3: Ownership de objeto de outra classe (large object via pg_shdepend) sem alterar ACL ===
        print("\n=== CASO 3: Rejeição por ownership de large object via pg_shdepend + rollback de ACL ===")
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
        print("large_object_oid:", lo_oid)

        res_lo = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_lo.returncode, "stderr:", res_lo.stderr.strip())
        assert res_lo.returncode != 0
        assert "pg_largeobject_metadata" in res_lo.stderr
        assert str(lo_oid) in res_lo.stderr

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
                cur.execute(
                    "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                    (app_user,),
                )
                assert cur.fetchone()[0] is False, "Rejeição por large object ownership alterou ACL!"
                cur.execute("SELECT pg_catalog.lo_unlink(%s)", (lo_oid,))
        print("CASO 3 PASSOU: ownership de large object rejeitado via pg_shdepend e ACL preservada")

        # === CASO 4: Configuração legítima volta a ser aceita e restaura ACL ===
        print("\n=== CASO 4: Revalidação da configuração legítima após remoção dos desvios ===")
        res_ok2 = _run_migrar_cli(
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            app_user=app_user,
        )
        print("exit:", res_ok2.returncode, "stdout:", res_ok2.stdout.strip(), "stderr:", res_ok2.stderr.strip())
        assert res_ok2.returncode == 0, f"Revalidação legítima falhou: {res_ok2.stderr}"
        assert "migrate OK: alembic=0009" in res_ok2.stdout

        with psycopg.connect(
            host="127.0.0.1",
            port=host_port,
            dbname=db_main,
            user=migrator_user,
            password=migrator_pass,
            connect_timeout=10,
        ) as chk_conn:
            with chk_conn.cursor() as cur:
                cur.execute(
                    "SELECT pg_catalog.has_table_privilege(%s, 'public.alembic_version', 'SELECT')",
                    (app_user,),
                )
                assert cur.fetchone()[0] is True
        print("CASO 4 PASSOU: configuração legítima aceita e ACL restaurada")
        print("\nFOCAL_R3_ALL_PASSED")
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
        (SCRATCH_DIR / "cleanup_r3.json").write_text(
            json.dumps(cleanup_info, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print("\n=== CLEANUP ===", json.dumps(cleanup_info, ensure_ascii=False))


if __name__ == "__main__":
    raise SystemExit(main())
