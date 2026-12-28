"""Ciclo de vida real de PostgreSQL administrativo privado e sentinelas/inventários (T-054 r2, A1/A4).

AVISO DE GOVERNANÇA:
- Módulo exclusivo de teste para `evals/tests/t054_cli_support_r2.py` e
  `evals/tests/test_t054_cli_calibracao_r2.py`. Não altera produto, lançador,
  runners, casos congelados T-053/T-048 nem arquivos aprovados G3 anteriores.
- Nenhuma chamada Docker, leitura de `.env` ou abertura de socket ocorre no tempo
  de importação deste módulo (seguro para `pytest --collect-only`).
- A imagem `postgres:17.11-alpine` (e `qdrant/qdrant:v1.20.2` para sentinelas A4)
  é iniciada exclusivamente com `--pull=never`, porta dinâmica publicada somente em
  `127.0.0.1`, nome único e credenciais sintéticas limitadas à instância descartável.
- Ausência de Docker ou da imagem local falha explicitamente com
  `BlockedInfrastructureError` (`Bloqueado`), nunca fazendo pull, skip, xfail ou
  substituição por fake.
- Em `finally`, remove apenas os recursos de sua própria autoria; recursos
  compartilhados pré-existentes são inspecionados apenas por inventário de
  identidade somente leitura, sem credenciais nem mutações.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
import re
import subprocess
import time
from typing import Any
from uuid import uuid4

PRIVATE_POSTGRES_IMAGE = "postgres:17.11-alpine"
SENTINEL_QDRANT_IMAGE = "qdrant/qdrant:v1.20.2"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})
ADMIN_POSTGRES_ENV_KEYS = (
    "APP_POSTGRES_HOST",
    "APP_POSTGRES_PORT",
    "APP_POSTGRES_DB",
    "APP_POSTGRES_USER",
    "APP_POSTGRES_PASSWORD",
)
_ADMIN_POSTGRES_ENV_KEY_SET = frozenset(ADMIN_POSTGRES_ENV_KEYS)
_SAFE_SQL_IDENT_RE = re.compile(r"^[a-z][a-z0-9_]{2,60}$")


class BlockedInfrastructureError(AssertionError):
    """Falha explícita de pré-condição de infraestrutura local (`Bloqueado`).

    Subclasse de `AssertionError` para registrar falha explícita no pytest sem
    nunca converter ausência de ambiente em `skip`, `xfail` ou sucesso fictício.
    """


@dataclass(frozen=True)
class PrivatePostgresAdmin:
    container_name: str
    container_id: str
    host: str
    port: int
    database: str
    user: str
    password: str
    image: str = PRIVATE_POSTGRES_IMAGE

    def to_validated_env(self) -> dict[str, str]:
        env_map = {
            "APP_POSTGRES_HOST": self.host,
            "APP_POSTGRES_PORT": str(self.port),
            "APP_POSTGRES_DB": self.database,
            "APP_POSTGRES_USER": self.user,
            "APP_POSTGRES_PASSWORD": self.password,
        }
        return validate_loopback_postgres_env(env_map)

    def sanitized_metadata(self) -> dict[str, Any]:
        """Metadados não sensíveis para telemetria/inventário (sem usuário/senha/DSN)."""
        return {
            "container_name": self.container_name,
            "container_id": self.container_id[:12],
            "image": self.image,
            "host": self.host,
            "port": self.port,
            "database": self.database,
        }


@dataclass(frozen=True)
class RealSentinelBundle:
    sentinel_db: str
    sentinel_qdrant_container: str
    sentinel_qdrant_id: str
    sentinel_qdrant_port: int

    def sanitized_metadata(self) -> dict[str, Any]:
        return {
            "sentinel_db": self.sentinel_db,
            "sentinel_qdrant_container": self.sentinel_qdrant_container,
            "sentinel_qdrant_id": self.sentinel_qdrant_id[:12],
            "sentinel_qdrant_port": self.sentinel_qdrant_port,
        }


def is_loopback_host(host: Any) -> bool:
    if not isinstance(host, str):
        return False
    return host.strip().lower().strip("[]") in LOOPBACK_HOSTS


def validate_loopback_postgres_env(pg_env: Mapping[str, str]) -> dict[str, str]:
    """Valida estritamente o mapa `APP_POSTGRES_*` antes de injetá-lo em subprocessos CLI."""
    keys = frozenset(pg_env.keys())
    if keys != _ADMIN_POSTGRES_ENV_KEY_SET:
        extra = sorted(keys - _ADMIN_POSTGRES_ENV_KEY_SET)
        missing = sorted(_ADMIN_POSTGRES_ENV_KEY_SET - keys)
        raise ValueError(
            f"Mapa APP_POSTGRES_* inválido: faltando={missing}, extras={extra}"
        )
    host = str(pg_env["APP_POSTGRES_HOST"]).strip()
    if not is_loopback_host(host):
        raise ValueError(
            f"APP_POSTGRES_HOST fora de loopback recusado pela fixture privada: {host!r}"
        )
    try:
        port = int(str(pg_env["APP_POSTGRES_PORT"]).strip())
    except ValueError as exc:
        raise ValueError("APP_POSTGRES_PORT deve ser inteiro entre 1 e 65535") from exc
    if not 1 <= port <= 65535:
        raise ValueError("APP_POSTGRES_PORT deve estar entre 1 e 65535")

    db = str(pg_env["APP_POSTGRES_DB"]).strip()
    user = str(pg_env["APP_POSTGRES_USER"]).strip()
    password = str(pg_env["APP_POSTGRES_PASSWORD"])
    if not db or not user or not password:
        raise ValueError("APP_POSTGRES_DB, APP_POSTGRES_USER e APP_POSTGRES_PASSWORD devem ser não vazios")

    return {
        "APP_POSTGRES_HOST": host,
        "APP_POSTGRES_PORT": str(port),
        "APP_POSTGRES_DB": db,
        "APP_POSTGRES_USER": user,
        "APP_POSTGRES_PASSWORD": password,
    }


def _run_docker(args: list[str], *, timeout: float = 30.0) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except FileNotFoundError as exc:
        raise BlockedInfrastructureError(
            "Bloqueado: binário `docker` indisponível no ambiente local (sem instalação ou substituto fake)."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise BlockedInfrastructureError(
            f"Bloqueado: comando `docker {args[0] if args else ''}` excedeu timeout de {timeout}s."
        ) from exc


def ensure_local_docker_image(image: str) -> None:
    """Confirma que o daemon Docker responde e que `image` já existe localmente (sem pull)."""
    info = _run_docker(["info", "--format", "{{.ServerVersion}}"], timeout=15.0)
    if info.returncode != 0:
        raise BlockedInfrastructureError(
            "Bloqueado: daemon Docker indisponível para provisionar infraestrutura local descartável."
        )
    inspect = _run_docker(["image", "inspect", image, "--format", "{{.Id}}"], timeout=15.0)
    if inspect.returncode != 0 or not inspect.stdout.strip():
        raise BlockedInfrastructureError(
            f"Bloqueado: imagem local obrigatória `{image}` ausente (política `--pull=never`; "
            "nenhum download, instalação ou substituto fake permitido)."
        )


def _parse_published_loopback_port(raw_port_output: str) -> tuple[str, int]:
    """Extrai `(host, port)` de `docker port` exigindo publicação estrita em loopback."""
    for line in raw_port_output.splitlines():
        candidate = line.strip()
        if not candidate or ":" not in candidate:
            continue
        host_part, port_part = candidate.rsplit(":", 1)
        host = host_part.strip().strip("[]")
        try:
            port = int(port_part.strip())
        except ValueError:
            continue
        if is_loopback_host(host) and 1 <= port <= 65535:
            return host, port
    raise BlockedInfrastructureError(
        "Bloqueado: porta publicada do container descartável não está em loopback (127.0.0.1)."
    )


def _psql_exec(
    admin: PrivatePostgresAdmin,
    sql: str,
    *,
    database: str | None = None,
    timeout: float = 15.0,
) -> subprocess.CompletedProcess[str]:
    target_db = database or admin.database
    return _run_docker(
        [
            "exec",
            "-e",
            f"PGPASSWORD={admin.password}",
            admin.container_name,
            "psql",
            "-h",
            "127.0.0.1",
            "-p",
            "5432",
            "-U",
            admin.user,
            "-d",
            target_db,
            "-v",
            "ON_ERROR_STOP=1",
            "-tAc",
            sql,
        ],
        timeout=timeout,
    )


def start_private_postgres_admin(
    *,
    image: str = PRIVATE_POSTGRES_IMAGE,
    ready_timeout_seconds: float = 30.0,
) -> PrivatePostgresAdmin:
    """Inicia PostgreSQL administrativo privado descartável em loopback com `--pull=never`."""
    ensure_local_docker_image(image)
    token = uuid4().hex[:12]
    container_name = f"t054-r2-pg-admin-{token}"
    db_name = f"t054_r2_admin_{token}"
    user_name = f"t054_r2_user_{token}"
    password = f"t054-r2-pg-synth-{uuid4().hex}"

    started = _run_docker(
        [
            "run",
            "--pull=never",
            "--rm",
            "-d",
            "--name",
            container_name,
            "-p",
            "127.0.0.1::5432",
            "-e",
            f"POSTGRES_DB={db_name}",
            "-e",
            f"POSTGRES_USER={user_name}",
            "-e",
            f"POSTGRES_PASSWORD={password}",
            image,
        ],
        timeout=30.0,
    )
    if started.returncode != 0 or not started.stdout.strip():
        raise BlockedInfrastructureError(
            f"Bloqueado: falha ao iniciar PostgreSQL privado descartável `{image}` (rc={started.returncode})."
        )
    container_id = started.stdout.strip().splitlines()[0].strip()

    try:
        port_res = _run_docker(["port", container_name, "5432/tcp"], timeout=15.0)
        if port_res.returncode != 0:
            raise BlockedInfrastructureError(
                f"Bloqueado: não foi possível resolver porta loopback do container `{container_name}`."
            )
        host, port = _parse_published_loopback_port(port_res.stdout)
        admin = PrivatePostgresAdmin(
            container_name=container_name,
            container_id=container_id,
            host=host,
            port=port,
            database=db_name,
            user=user_name,
            password=password,
            image=image,
        )

        # Espera prontidão real em TCP loopback (evita falso positivo do socket Unix do initdb).
        deadline = time.monotonic() + ready_timeout_seconds
        while True:
            ready = _run_docker(
                [
                    "exec",
                    container_name,
                    "pg_isready",
                    "-h",
                    "127.0.0.1",
                    "-p",
                    "5432",
                    "-U",
                    user_name,
                    "-d",
                    db_name,
                ],
                timeout=10.0,
            )
            if ready.returncode == 0:
                ping = _psql_exec(admin, "SELECT 1", timeout=10.0)
                if ping.returncode == 0 and ping.stdout.strip() == "1":
                    return admin
            if time.monotonic() >= deadline:
                raise BlockedInfrastructureError(
                    f"Bloqueado: PostgreSQL privado `{container_name}` não ficou pronto em "
                    f"{ready_timeout_seconds:.0f}s."
                )
            time.sleep(0.25)
    except BaseException:
        stop_private_postgres_admin(container_name)
        raise


def stop_private_postgres_admin(container_name: str) -> None:
    """Remove exclusivamente o container PostgreSQL privado de autoria desta fixture."""
    res = _run_docker(["rm", "-f", container_name], timeout=30.0)
    if res.returncode != 0:
        inspect = _run_docker(["inspect", container_name], timeout=10.0)
        if inspect.returncode == 0:
            raise RuntimeError(
                f"Falha ao remover container PostgreSQL privado `{container_name}` (rc={res.returncode})."
            )


@contextmanager
def private_postgres_admin_context(
    *,
    image: str = PRIVATE_POSTGRES_IMAGE,
    ready_timeout_seconds: float = 30.0,
) -> Iterator[PrivatePostgresAdmin]:
    """Context manager que garante remoção do PostgreSQL privado em `finally`."""
    admin = start_private_postgres_admin(
        image=image,
        ready_timeout_seconds=ready_timeout_seconds,
    )
    try:
        yield admin
    finally:
        stop_private_postgres_admin(admin.container_name)


def capture_docker_container_inventory() -> list[dict[str, str]]:
    """Inventário somente leitura e sanitizado de containers Docker (identidade apenas)."""
    res = _run_docker(
        ["ps", "-a", "--format", "{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.State}}"],
        timeout=15.0,
    )
    if res.returncode != 0:
        raise BlockedInfrastructureError(
            f"Bloqueado: falha ao capturar inventário Docker somente leitura (rc={res.returncode})."
        )
    items: list[dict[str, str]] = []
    for line in res.stdout.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 4:
            continue
        cid, name, image, state = parts
        items.append(
            {
                "id": cid.strip(),
                "name": name.strip(),
                "image": image.strip(),
                "state": state.strip(),
            }
        )
    items.sort(key=lambda item: (item["name"], item["id"]))
    return items


def capture_postgres_database_inventory(admin: PrivatePostgresAdmin) -> list[str]:
    """Inventário somente leitura dos bancos existentes no PostgreSQL privado de teste."""
    res = _psql_exec(
        admin,
        "SELECT datname FROM pg_database WHERE NOT datistemplate ORDER BY datname",
        timeout=15.0,
    )
    if res.returncode != 0:
        raise BlockedInfrastructureError(
            f"Bloqueado: falha ao capturar inventário de bancos em `{admin.container_name}` (rc={res.returncode})."
        )
    return sorted(line.strip() for line in res.stdout.splitlines() if line.strip())


def _create_sentinel_database(admin: PrivatePostgresAdmin, db_name: str) -> None:
    if not _SAFE_SQL_IDENT_RE.fullmatch(db_name):
        raise ValueError(f"Nome de banco sentinela inválido: {db_name!r}")
    res = _psql_exec(admin, f'CREATE DATABASE "{db_name}" TEMPLATE template0', timeout=15.0)
    if res.returncode != 0:
        raise BlockedInfrastructureError(
            f"Bloqueado: falha ao criar banco sentinela real `{db_name}` (rc={res.returncode})."
        )


def _drop_sentinel_database(admin: PrivatePostgresAdmin, db_name: str) -> None:
    if not _SAFE_SQL_IDENT_RE.fullmatch(db_name):
        raise ValueError(f"Nome de banco sentinela inválido: {db_name!r}")
    res = _psql_exec(admin, f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)', timeout=15.0)
    if res.returncode != 0:
        raise RuntimeError(
            f"Falha ao remover banco sentinela real `{db_name}` no finally da fixture (rc={res.returncode})."
        )


def _start_sentinel_qdrant_container(container_name: str) -> tuple[str, int]:
    ensure_local_docker_image(SENTINEL_QDRANT_IMAGE)
    started = _run_docker(
        [
            "run",
            "--pull=never",
            "--rm",
            "-d",
            "--name",
            container_name,
            "-p",
            "127.0.0.1::6333",
            "-e",
            "QDRANT__TELEMETRY_DISABLED=true",
            SENTINEL_QDRANT_IMAGE,
        ],
        timeout=30.0,
    )
    if started.returncode != 0 or not started.stdout.strip():
        raise BlockedInfrastructureError(
            f"Bloqueado: falha ao iniciar Qdrant sentinela real `{container_name}` (rc={started.returncode})."
        )
    cid = started.stdout.strip().splitlines()[0].strip()
    try:
        port_res = _run_docker(["port", container_name, "6333/tcp"], timeout=15.0)
        if port_res.returncode != 0:
            raise BlockedInfrastructureError(
                f"Bloqueado: falha ao resolver porta loopback do Qdrant sentinela `{container_name}`."
            )
        _, port = _parse_published_loopback_port(port_res.stdout)
        return cid, port
    except BaseException:
        _stop_sentinel_qdrant_container(container_name)
        raise


def _stop_sentinel_qdrant_container(container_name: str) -> None:
    res = _run_docker(["rm", "-f", container_name], timeout=30.0)
    if res.returncode != 0:
        inspect = _run_docker(["inspect", container_name], timeout=10.0)
        if inspect.returncode == 0:
            raise RuntimeError(
                f"Falha ao remover Qdrant sentinela `{container_name}` no finally da fixture (rc={res.returncode})."
            )


@contextmanager
def sentinel_resources_context(admin: PrivatePostgresAdmin) -> Iterator[RealSentinelBundle]:
    """Cria recursos-sentinela REAIS de propriedade desta fixture, fora do namespace
    `eval_ressalvas_*` / `eval-disposable-qdrant-*`, e os remove exclusivamente em `finally`.
    """
    token = uuid4().hex[:10]
    sentinel_db = f"t054_r2_sentinel_db_{token}"
    sentinel_qdrant = f"t054-r2-sentinel-qdrant-{token}"
    db_created = False
    qdrant_started = False
    cleanup_errors: list[str] = []

    try:
        _create_sentinel_database(admin, sentinel_db)
        db_created = True
        qdrant_id, qdrant_port = _start_sentinel_qdrant_container(sentinel_qdrant)
        qdrant_started = True
        yield RealSentinelBundle(
            sentinel_db=sentinel_db,
            sentinel_qdrant_container=sentinel_qdrant,
            sentinel_qdrant_id=qdrant_id,
            sentinel_qdrant_port=qdrant_port,
        )
    finally:
        if qdrant_started:
            try:
                _stop_sentinel_qdrant_container(sentinel_qdrant)
            except Exception as exc:
                cleanup_errors.append(f"sentinel_qdrant: {type(exc).__name__}")
        if db_created:
            try:
                _drop_sentinel_database(admin, sentinel_db)
            except Exception as exc:
                cleanup_errors.append(f"sentinel_db: {type(exc).__name__}")
        if cleanup_errors:
            raise RuntimeError(
                f"Falha no teardown de sentinelas da fixture T-054 r2: {', '.join(cleanup_errors)}"
            )
