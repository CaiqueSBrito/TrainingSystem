"""Ciclo de vida real de PostgreSQL administrativo privado, daemon Docker local
verificado e sentinelas/inventários (T-054 r4, B02/B03/B06/B09 — A1/A4/A5).

AVISO DE GOVERNANÇA:
- Módulo exclusivo de teste para `evals/tests/t054_cli_support_r4.py` e
  `evals/tests/test_t054_cli_calibracao_r4.py`. Preserva intactos r3, r2, originais
  aprovados G3 v1, produto, lançador, runners e casos congelados T-053/T-048.
- Nenhuma chamada Docker, leitura de `.env` ou abertura de socket ocorre no tempo
  de importação deste módulo (seguro para `pytest --collect-only`).
- B02 (A1): ambiente Docker privado uniforme (`DOCKER_HOST`, `DOCKER_CONFIG` e
  `HOME` isolados; remoção incondicional de todos `DOCKER_*` e proxies herdados)
  e validação estrita de `ID` e `ServerVersion` não vazios do daemon local.
- B03 (A1/A4): inspeção atômica de ID + rótulos de propriedade (`t054.owner`,
  `t054.run_token`), remoção exclusiva pelo ID imutável comprovado (nunca por
  nome/prefixo) e tratamento fail-closed de criação incerta após timeout.
- B06 (A4): relatório durável de teardown do Postgres administrativo de módulo
  (confirmando ausência do ID admin e preservação dos recursos pré-existentes),
  limpeza de banco sentinela desde a tentativa (`db_attempted=True`) e captura
  completa de `cleanup_errors` antes da cópia do relatório.
- B09 (A5): exceções Docker (`TimeoutExpired`/`FileNotFoundError`) sanitizadas
  com `from None` para nunca encadear `argv` contendo senha sintética.
"""
from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time
from typing import Any
from urllib.parse import urlparse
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

DOCKER_DAEMON_ENV_KEYS = (
    "DOCKER_HOST",
    "DOCKER_CONTEXT",
    "DOCKER_TLS_VERIFY",
    "DOCKER_CERT_PATH",
    "DOCKER_CONFIG",
)

LIBPQ_ENV_KEYS = (
    "PGAPPNAME",
    "PGCHANNELBINDING",
    "PGCLIENTENCODING",
    "PGCONNECT_TIMEOUT",
    "PGDATABASE",
    "PGGSSDELEGATION",
    "PGGSSENCMODE",
    "PGGSSLIB",
    "PGHOST",
    "PGHOSTADDR",
    "PGKRBSRVNAME",
    "PGLOADBALANCEHOSTS",
    "PGMAXPROTOCOLVERSION",
    "PGMINPROTOCOLVERSION",
    "PGOPTIONS",
    "PGPASSFILE",
    "PGPASSWORD",
    "PGPORT",
    "PGREALM",
    "PGREQUIREAUTH",
    "PGREQUIREPEER",
    "PGSERVICE",
    "PGSERVICEFILE",
    "PGSSLCERT",
    "PGSSLCERTMODE",
    "PGSSLCOMPRESSION",
    "PGSSLCRL",
    "PGSSLCRLDIR",
    "PGSSLKEY",
    "PGSSLMAXPROTOCOLVERSION",
    "PGSSLMINPROTOCOLVERSION",
    "PGSSLMODE",
    "PGSSLNEGOTIATION",
    "PGSSLROOTCERT",
    "PGSSLSNI",
    "PGSYSCONFDIR",
    "PGTARGETSESSIONATTRS",
    "PGUSER",
)

_PROXY_ENV_KEYS = (
    "HTTP_PROXY",
    "HTTPS_PROXY",
    "ALL_PROXY",
    "NO_PROXY",
    "http_proxy",
    "https_proxy",
    "all_proxy",
    "no_proxy",
)

OWNER_LABEL_KEY = "t054.owner"
OWNER_LABEL_VALUE = "t054_postgres_support_r4"
TOKEN_LABEL_KEY = "t054.run_token"
ROLE_LABEL_KEY = "t054.role"

_SAFE_SQL_IDENT_RE = re.compile(r"^[a-z][a-z0-9_]{2,60}$")
_DOCKER_ID_RE = re.compile(r"^[0-9a-fA-F]{12,64}$")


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
    password: str = field(repr=False)
    owner_token: str = ""
    docker_env: dict[str, str] = field(default_factory=dict, repr=False)
    daemon_metadata: dict[str, str] = field(default_factory=dict)
    docker_config_dir: Path | None = None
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
            "daemon": dict(self.daemon_metadata),
        }


@dataclass(frozen=True)
class RealSentinelBundle:
    sentinel_db: str
    sentinel_qdrant_container: str
    sentinel_qdrant_id: str
    sentinel_qdrant_port: int
    owner_token: str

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


def is_local_docker_host_uri(uri: Any) -> bool:
    """Aceita exclusivamente daemon local (`unix://` ou `tcp://` em loopback)."""
    if not isinstance(uri, str):
        return False
    raw = uri.strip()
    if not raw:
        return False
    parsed = urlparse(raw)
    scheme = (parsed.scheme or "").lower()
    if scheme == "unix":
        return bool(parsed.path) and not parsed.netloc
    if scheme == "tcp":
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            return False
        return is_loopback_host(parsed.hostname)
    return False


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
            "APP_POSTGRES_HOST fora de loopback recusado pela fixture privada."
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
        raise ValueError(
            "APP_POSTGRES_DB, APP_POSTGRES_USER e APP_POSTGRES_PASSWORD devem ser não vazios"
        )

    return {
        "APP_POSTGRES_HOST": host,
        "APP_POSTGRES_PORT": str(port),
        "APP_POSTGRES_DB": db,
        "APP_POSTGRES_USER": user,
        "APP_POSTGRES_PASSWORD": password,
    }


def _clean_docker_subprocess_env(
    base_env: Mapping[str, str] | None = None,
    *,
    pinned_docker_host: str | None = None,
    docker_config_dir: Path | None = None,
) -> dict[str, str]:
    """Constrói ambiente limpo e uniforme para comandos `docker` (B02):
    - Remove proxies e TODAS as variáveis `DOCKER_*` herdadas (incluindo `DOCKER_CONFIG`,
      `DOCKER_CONTEXT`, `DOCKER_TLS_VERIFY`, `DOCKER_CERT_PATH`, `DOCKER_API_VERSION`, etc.).
    - Remove overrides libpq `PG*` herdados.
    - Isola `DOCKER_CONFIG` e `HOME` em diretório privado vazio quando fornecido.
    - Fixa exclusivamente `DOCKER_HOST` local validado quando fornecido.
    """
    env = dict(os.environ if base_env is None else base_env)
    for key in _PROXY_ENV_KEYS:
        env.pop(key, None)
    for key in list(env):
        if key.startswith("DOCKER_") or key.startswith("PG"):
            env.pop(key, None)
    if docker_config_dir is not None:
        resolved_cfg = str(docker_config_dir.resolve())
        env["DOCKER_CONFIG"] = resolved_cfg
        env["HOME"] = resolved_cfg
    if pinned_docker_host is not None:
        env["DOCKER_HOST"] = pinned_docker_host
    return env


def _run_docker(
    args: list[str],
    *,
    timeout: float = 30.0,
    docker_env: Mapping[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    """Executa comando `docker` sem NUNCA encadear `TimeoutExpired`/`argv` (B09)."""
    env = dict(docker_env) if docker_env is not None else _clean_docker_subprocess_env()
    subcmd = args[0] if args else ""
    try:
        return subprocess.run(
            ["docker", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            env=env,
        )
    except FileNotFoundError:
        raise BlockedInfrastructureError(
            "Bloqueado: binário `docker` indisponível no ambiente local (sem instalação ou substituto fake)."
        ) from None
    except subprocess.TimeoutExpired:
        raise BlockedInfrastructureError(
            f"Bloqueado: comando `docker {subcmd}` excedeu timeout de {timeout}s "
            "(argumentos omitidos por sanitização)."
        ) from None


def resolve_verified_local_docker_env(
    base_env: Mapping[str, str] | None = None,
    *,
    docker_config_dir: Path | None = None,
) -> tuple[dict[str, str], dict[str, str]]:
    """Valida e fixa o daemon Docker estritamente local com ambiente privado uniforme
    para probe, fixture, subprocesso CLI (`runner_ressalvas`) e inventários (B02/A1).

    Rejeita explicitamente `DOCKER_HOST` remoto/não-local e exige `ID` e `ServerVersion`
    não vazios (nunca aceita `unknown`).
    """
    source_env = os.environ if base_env is None else base_env
    if docker_config_dir is None:
        private_cfg_dir = Path(tempfile.mkdtemp(prefix="t054_r4_docker_cfg_")).resolve()
    else:
        private_cfg_dir = docker_config_dir.resolve()
        private_cfg_dir.mkdir(parents=True, exist_ok=True)

    raw_host = str(source_env.get("DOCKER_HOST", "")).strip()
    if raw_host:
        if not is_local_docker_host_uri(raw_host):
            raise BlockedInfrastructureError(
                "Bloqueado: DOCKER_HOST herdado aponta para daemon remoto/não-local; "
                "somente daemon local (`unix://` ou `tcp://` em loopback) é permitido."
            )
        resolved_host = raw_host
    else:
        probe_env = _clean_docker_subprocess_env(
            source_env,
            pinned_docker_host=None,
            docker_config_dir=private_cfg_dir,
        )
        ctx_res = _run_docker(
            ["context", "inspect", "default", "--format", "{{.Endpoints.docker.Host}}"],
            timeout=10.0,
            docker_env=probe_env,
        )
        candidate = (
            ctx_res.stdout.strip().splitlines()[0].strip()
            if ctx_res.returncode == 0 and ctx_res.stdout.strip()
            else ""
        )
        if not candidate:
            candidate = "unix:///var/run/docker.sock"
        if not is_local_docker_host_uri(candidate):
            raise BlockedInfrastructureError(
                "Bloqueado: endpoint padrão do daemon Docker não é local (`unix://` ou loopback)."
            )
        resolved_host = candidate

    pinned_env = _clean_docker_subprocess_env(
        source_env,
        pinned_docker_host=resolved_host,
        docker_config_dir=private_cfg_dir,
    )
    info = _run_docker(
        ["info", "--format", "{{.ID}}\t{{.ServerVersion}}"],
        timeout=15.0,
        docker_env=pinned_env,
    )
    if info.returncode != 0 or not info.stdout.strip():
        raise BlockedInfrastructureError(
            "Bloqueado: daemon Docker local verificado indisponível para provisionar infraestrutura descartável."
        )
    parts = info.stdout.strip().splitlines()[0].split("\t")
    daemon_id = parts[0].strip() if len(parts) > 0 else ""
    server_version = parts[1].strip() if len(parts) > 1 else ""
    if not daemon_id or not server_version:
        raise BlockedInfrastructureError(
            "Bloqueado: daemon Docker local não retornou identidade (`ID` e `ServerVersion` não vazios)."
        )
    parsed_host = urlparse(resolved_host)
    daemon_meta = {
        "daemon_id": daemon_id,
        "daemon_id_prefix": daemon_id[:12],
        "server_version": server_version,
        "docker_host_scheme": (parsed_host.scheme or "").lower(),
        "docker_host_is_local": "true",
        "docker_config_isolated": "true",
    }
    return pinned_env, daemon_meta


def extract_docker_env_overrides(docker_env: Mapping[str, str]) -> dict[str, str]:
    """Retorna o conjunto uniforme de variáveis Docker/HOME privadas validadas para o CLI (B02)."""
    host = str(docker_env.get("DOCKER_HOST", "")).strip()
    if not is_local_docker_host_uri(host):
        raise BlockedInfrastructureError(
            "Bloqueado: DOCKER_HOST inválido ao preparar ambiente do subprocesso CLI."
        )
    overrides: dict[str, str] = {"DOCKER_HOST": host}
    docker_cfg = str(docker_env.get("DOCKER_CONFIG", "")).strip()
    if not docker_cfg:
        raise BlockedInfrastructureError(
            "Bloqueado: DOCKER_CONFIG privado ausente ao preparar ambiente uniforme do subprocesso CLI."
        )
    overrides["DOCKER_CONFIG"] = docker_cfg
    home_dir = str(docker_env.get("HOME", "")).strip() or docker_cfg
    overrides["HOME"] = home_dir
    return overrides


def ensure_local_docker_image(
    image: str,
    *,
    docker_env: Mapping[str, str],
) -> None:
    """Confirma que `image` já existe localmente no daemon verificado (sem pull)."""
    inspect = _run_docker(
        ["image", "inspect", image, "--format", "{{.Id}}"],
        timeout=15.0,
        docker_env=docker_env,
    )
    if inspect.returncode != 0 or not inspect.stdout.strip():
        raise BlockedInfrastructureError(
            f"Bloqueado: imagem local obrigatória `{image}` ausente (política `--pull=never`; "
            "nenhum download, instalação ou substituto fake permitido)."
        )


def ensure_local_docker_images(
    images: Sequence[str],
    *,
    docker_env: Mapping[str, str],
) -> None:
    """Confirma todas as imagens locais obrigatórias sob `--pull=never`."""
    for image in images:
        ensure_local_docker_image(image, docker_env=docker_env)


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


def _inspect_container_ownership(
    container_ref: str,
    *,
    docker_env: Mapping[str, str],
) -> tuple[bool, str, str, str]:
    """Inspeciona atomicamente existência, ID imutável e rótulos de propriedade (`owner`, `run_token`)."""
    res = _run_docker(
        [
            "inspect",
            "--format",
            f'{{{{.Id}}}}\t{{{{index .Config.Labels "{OWNER_LABEL_KEY}"}}}}\t{{{{index .Config.Labels "{TOKEN_LABEL_KEY}"}}}}',
            container_ref,
        ],
        timeout=10.0,
        docker_env=docker_env,
    )
    if res.returncode != 0:
        # Confirma ausência via listagem filtrada por nome/ID exato.
        if _DOCKER_ID_RE.fullmatch(container_ref):
            ps = _run_docker(
                ["ps", "-a", "--no-trunc", "--format", "{{.ID}}"],
                timeout=10.0,
                docker_env=docker_env,
            )
            if ps.returncode == 0 and all(
                not line.strip().startswith(container_ref)
                for line in ps.stdout.splitlines()
                if line.strip()
            ):
                return False, "", "", ""
        else:
            ps = _run_docker(
                ["ps", "-a", "--filter", f"name=^/{container_ref}$", "--format", "{{.Names}}"],
                timeout=10.0,
                docker_env=docker_env,
            )
            if ps.returncode == 0 and container_ref not in {
                line.strip() for line in ps.stdout.splitlines() if line.strip()
            }:
                return False, "", "", ""
        raise RuntimeError(
            f"Teardown inconclusivo: falha ao confirmar estado/propriedade de `{container_ref}`."
        )
    raw = res.stdout.strip().splitlines()[0] if res.stdout.strip() else ""
    parts = raw.split("\t")
    cid = parts[0].strip() if len(parts) > 0 else ""
    owner = parts[1].strip() if len(parts) > 1 else ""
    token = parts[2].strip() if len(parts) > 2 else ""
    if not cid or not _DOCKER_ID_RE.fullmatch(cid):
        raise RuntimeError(
            f"Teardown inconclusivo: `docker inspect` não retornou ID imutável válido para `{container_ref}`."
        )
    return True, cid, owner, token


def remove_owned_container(
    container_name: str,
    *,
    expected_token: str,
    docker_env: Mapping[str, str],
    expected_container_id: str | None = None,
    creation_uncertain: bool = False,
    settle_timeout_seconds: float = 3.0,
    settle_poll_interval: float = 0.25,
) -> dict[str, Any]:
    """Remove exclusivamente um container cuja identidade (ID imutável) e propriedade
    (`t054.owner` e `t054.run_token`) foram comprovadas no daemon local verificado (B03).

    - Nunca executa `docker rm -f` por nome/prefixo: remove estritamente pelo ID inspecionado.
    - Se `creation_uncertain=True` (ex.: timeout em `docker run`), aguarda janela de
      acomodação; se o container surgir com propriedade comprovada, remove pelo ID e
      confirma ausência. Se não for observado após criação incerta, falha explicitamente
      como `Teardown inconclusivo` (nunca alega ausência conclusiva).
    """
    ref = expected_container_id or container_name
    existed, cid, owner, token = _inspect_container_ownership(ref, docker_env=docker_env)
    if not existed and creation_uncertain:
        deadline = time.monotonic() + max(0.0, settle_timeout_seconds)
        while time.monotonic() < deadline:
            time.sleep(settle_poll_interval)
            existed, cid, owner, token = _inspect_container_ownership(
                container_name, docker_env=docker_env
            )
            if existed:
                break
        if not existed:
            raise RuntimeError(
                f"Teardown inconclusivo (Bloqueado): criação incerta após timeout para "
                f"`{container_name}`; ausência em inspeção isolada não comprova remoção no daemon."
            )

    if not existed:
        return {
            "container_name": container_name,
            "container_id": (expected_container_id[:12] if expected_container_id else None),
            "existed": False,
            "removed": False,
            "conclusive": True,
            "status": "absent",
        }

    if owner != OWNER_LABEL_VALUE or token != expected_token:
        raise RuntimeError(
            f"Teardown recusado por divergência de propriedade em `{container_name}` "
            f"(owner={owner!r}). Recurso não removido."
        )
    if expected_container_id and not (
        cid == expected_container_id or cid.startswith(expected_container_id)
    ):
        raise RuntimeError(
            f"Teardown recusado por divergência de ID imutável em `{container_name}`. Recurso não removido."
        )

    # Remoção vinculada EXCLUSIVAMENTE ao ID imutável inspecionado (nunca por nome).
    rm_res = _run_docker(["rm", "-f", cid], timeout=30.0, docker_env=docker_env)
    still_exists_by_id, _, _, _ = _inspect_container_ownership(cid, docker_env=docker_env)
    still_exists_by_name, _, _, _ = _inspect_container_ownership(
        container_name, docker_env=docker_env
    )
    if rm_res.returncode != 0 or still_exists_by_id or still_exists_by_name:
        raise RuntimeError(
            f"Teardown inconclusivo: falha ao remover container próprio `{container_name}` "
            f"(rc={rm_res.returncode}, still_exists_by_id={still_exists_by_id}, "
            f"still_exists_by_name={still_exists_by_name})."
        )
    return {
        "container_name": container_name,
        "container_id": cid[:12],
        "existed": True,
        "removed": True,
        "conclusive": True,
        "status": "removed",
    }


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
            admin.container_id,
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
        docker_env=admin.docker_env,
    )


def start_private_postgres_admin(
    *,
    image: str = PRIVATE_POSTGRES_IMAGE,
    ready_timeout_seconds: float = 30.0,
    docker_config_dir: Path | None = None,
) -> PrivatePostgresAdmin:
    """Inicia PostgreSQL administrativo privado descartável em loopback com `--pull=never`,
    usando daemon local verificado uniforme e cleanup garantido por ID desde a tentativa.
    """
    owns_config_dir = docker_config_dir is None
    private_cfg_dir = (
        Path(tempfile.mkdtemp(prefix="t054_r4_docker_cfg_")).resolve()
        if owns_config_dir
        else docker_config_dir.resolve()
    )
    try:
        docker_env, daemon_meta = resolve_verified_local_docker_env(
            docker_config_dir=private_cfg_dir
        )
        ensure_local_docker_images((image, SENTINEL_QDRANT_IMAGE), docker_env=docker_env)
    except BaseException:
        if owns_config_dir:
            shutil.rmtree(private_cfg_dir, ignore_errors=True)
        raise

    token = uuid4().hex[:12]
    container_name = f"t054-r4-pg-admin-{token}"
    db_name = f"t054_r4_admin_{token}"
    user_name = f"t054_r4_user_{token}"
    password = f"t054-r4-pg-synth-{uuid4().hex}"
    known_container_id: str | None = None
    creation_uncertain = False

    try:
        try:
            started = _run_docker(
                [
                    "run",
                    "--pull=never",
                    "--rm",
                    "-d",
                    "--name",
                    container_name,
                    "--label",
                    f"{OWNER_LABEL_KEY}={OWNER_LABEL_VALUE}",
                    "--label",
                    f"{TOKEN_LABEL_KEY}={token}",
                    "--label",
                    f"{ROLE_LABEL_KEY}=pg_admin",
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
                docker_env=docker_env,
            )
        except BaseException:
            creation_uncertain = True
            raise
        if started.returncode != 0 or not started.stdout.strip():
            if started.returncode == 0:
                creation_uncertain = True
            raise BlockedInfrastructureError(
                f"Bloqueado: falha ao iniciar PostgreSQL privado descartável `{image}` (rc={started.returncode})."
            )
        container_id = started.stdout.strip().splitlines()[0].strip()
        if not _DOCKER_ID_RE.fullmatch(container_id):
            creation_uncertain = True
            raise BlockedInfrastructureError(
                f"Bloqueado: `docker run` não retornou ID imutável válido para `{container_name}`."
            )
        known_container_id = container_id

        port_res = _run_docker(
            ["port", container_id, "5432/tcp"],
            timeout=15.0,
            docker_env=docker_env,
        )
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
            owner_token=token,
            docker_env=docker_env,
            daemon_metadata=daemon_meta,
            docker_config_dir=private_cfg_dir if owns_config_dir else None,
            image=image,
        )

        deadline = time.monotonic() + ready_timeout_seconds
        while True:
            ready = _run_docker(
                [
                    "exec",
                    container_id,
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
                docker_env=docker_env,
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
    except BaseException as exc:
        try:
            remove_owned_container(
                container_name,
                expected_token=token,
                docker_env=docker_env,
                expected_container_id=known_container_id,
                creation_uncertain=creation_uncertain,
            )
        except Exception as cleanup_exc:
            raise RuntimeError(
                f"Falha no bootstrap de `{container_name}` ({type(exc).__name__}) seguida de "
                f"teardown inconclusivo ({type(cleanup_exc).__name__})."
            ) from None
        finally:
            if owns_config_dir:
                shutil.rmtree(private_cfg_dir, ignore_errors=True)
        raise


def stop_private_postgres_admin(
    admin: PrivatePostgresAdmin,
    *,
    pre_existing_docker_identities: Sequence[tuple[str, str]] | None = None,
) -> dict[str, Any]:
    """Remove exclusivamente o container PostgreSQL privado de autoria desta fixture (por ID)
    e retorna relatório verificável de teardown pós-admin (B03/B06).
    """
    cleanup_errors: list[str] = []
    removal_result: dict[str, Any] = {"status": "not_attempted", "conclusive": False}
    docker_after_admin: list[dict[str, str]] | None = None

    try:
        removal_result = remove_owned_container(
            admin.container_name,
            expected_token=admin.owner_token,
            docker_env=admin.docker_env,
            expected_container_id=admin.container_id,
        )
    except Exception as exc:
        cleanup_errors.append(f"admin_postgres_remove:{type(exc).__name__}")
        removal_result = {
            "status": "error",
            "conclusive": False,
            "error_class": type(exc).__name__,
        }

    try:
        docker_after_admin = capture_docker_container_inventory(docker_env=admin.docker_env)
    except Exception as exc:
        cleanup_errors.append(f"admin_post_inventory:{type(exc).__name__}")

    admin_id_prefix = admin.container_id[:12]
    admin_absent = (
        docker_after_admin is not None
        and all(
            not c["id"].startswith(admin_id_prefix) and c["name"] != admin.container_name
            for c in docker_after_admin
        )
    )
    if not admin_absent:
        cleanup_errors.append("admin_postgres:still_present_or_unverified")

    foreign_preserved: bool | None = None
    missing_foreign_count = 0
    if pre_existing_docker_identities is not None:
        if docker_after_admin is not None:
            after_ids = {(c["id"], c["name"]) for c in docker_after_admin}
            expected_foreign = {
                (cid, cname)
                for cid, cname in pre_existing_docker_identities
                if cname != admin.container_name and not cid.startswith(admin_id_prefix)
            }
            missing = expected_foreign - after_ids
            missing_foreign_count = len(missing)
            foreign_preserved = missing_foreign_count == 0
            if not foreign_preserved:
                cleanup_errors.append("admin_teardown:foreign_resources_altered")
        else:
            foreign_preserved = False
            cleanup_errors.append("admin_teardown:foreign_preservation_unverified")

    report: dict[str, Any] = {
        "schema": "t054-r4-admin-teardown-v1",
        "admin_container_name": admin.container_name,
        "admin_container_id": admin_id_prefix,
        "daemon": dict(admin.daemon_metadata),
        "removal": removal_result,
        "admin_absent_after_teardown": admin_absent,
        "foreign_resources_preserved": foreign_preserved,
        "missing_foreign_count": missing_foreign_count,
        "docker_after_admin_teardown": docker_after_admin if docker_after_admin is not None else [],
        "post_inventory_complete": docker_after_admin is not None,
        "cleanup_errors": list(cleanup_errors),
        "conclusive": bool(
            removal_result.get("conclusive")
            and admin_absent
            and (foreign_preserved is not False)
            and not cleanup_errors
        ),
    }

    if admin.docker_config_dir is not None:
        shutil.rmtree(admin.docker_config_dir, ignore_errors=True)

    return report


def export_admin_teardown_report(
    report: Mapping[str, Any],
    *,
    target_dir: Path | None = None,
) -> Path | None:
    """Persiste relatório durável sanitizado de teardown do Postgres admin (B06)."""
    resolved_dir = target_dir
    if resolved_dir is None:
        env_dir = os.environ.get("T054_R4_EVIDENCE_DIR", "").strip()
        if env_dir:
            resolved_dir = Path(env_dir)
    if resolved_dir is None:
        return None
    resolved_dir.mkdir(parents=True, exist_ok=True)
    report_path = resolved_dir / f"admin_postgres_teardown_{uuid4().hex[:10]}.json"
    report_path.write_text(
        json.dumps(dict(report), indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report_path


@contextmanager
def private_postgres_admin_context(
    *,
    image: str = PRIVATE_POSTGRES_IMAGE,
    ready_timeout_seconds: float = 30.0,
    teardown_report_out: dict[str, Any] | None = None,
    teardown_evidence_dir: Path | None = None,
) -> Iterator[PrivatePostgresAdmin]:
    """Context manager que garante remoção do PostgreSQL privado em `finally`,
    captura evidência durável de teardown pós-admin e nunca mascara exceção ativa (B06).
    """
    pre_existing_identities: list[tuple[str, str]] | None = None
    private_cfg_dir = Path(tempfile.mkdtemp(prefix="t054_r4_docker_cfg_")).resolve()
    try:
        docker_env_pre, _ = resolve_verified_local_docker_env(docker_config_dir=private_cfg_dir)
        pre_inv = capture_docker_container_inventory(docker_env=docker_env_pre)
        pre_existing_identities = [(c["id"], c["name"]) for c in pre_inv]
        admin = start_private_postgres_admin(
            image=image,
            ready_timeout_seconds=ready_timeout_seconds,
            docker_config_dir=private_cfg_dir,
        )
    except BaseException:
        shutil.rmtree(private_cfg_dir, ignore_errors=True)
        raise

    active_exc: BaseException | None = None
    try:
        yield admin
    except BaseException as exc:
        active_exc = exc
        raise
    finally:
        try:
            report = stop_private_postgres_admin(
                admin,
                pre_existing_docker_identities=pre_existing_identities,
            )
            if teardown_report_out is not None:
                teardown_report_out.clear()
                teardown_report_out.update(report)
            try:
                export_admin_teardown_report(report, target_dir=teardown_evidence_dir)
            except Exception as export_exc:
                report.setdefault("cleanup_errors", []).append(
                    f"admin_teardown_export:{type(export_exc).__name__}"
                )
                report["conclusive"] = False
                if teardown_report_out is not None:
                    teardown_report_out.update(report)
            if not report.get("conclusive") and active_exc is None:
                raise RuntimeError(
                    "Teardown inconclusivo do PostgreSQL administrativo privado: "
                    + ", ".join(report.get("cleanup_errors", ["unknown"]))
                )
        finally:
            shutil.rmtree(private_cfg_dir, ignore_errors=True)


def capture_docker_container_inventory(
    *,
    docker_env: Mapping[str, str] | None = None,
) -> list[dict[str, str]]:
    """Inventário somente leitura e sanitizado de containers Docker (identidade apenas)."""
    owns_temp_cfg = False
    temp_cfg_dir: Path | None = None
    if docker_env is None:
        temp_cfg_dir = Path(tempfile.mkdtemp(prefix="t054_r4_inv_cfg_")).resolve()
        owns_temp_cfg = True
        resolved_env, _ = resolve_verified_local_docker_env(docker_config_dir=temp_cfg_dir)
    else:
        resolved_env = dict(docker_env)
    try:
        res = _run_docker(
            ["ps", "-a", "--format", "{{.ID}}\t{{.Names}}\t{{.Image}}\t{{.State}}"],
            timeout=15.0,
            docker_env=resolved_env,
        )
    finally:
        if owns_temp_cfg and temp_cfg_dir is not None:
            shutil.rmtree(temp_cfg_dir, ignore_errors=True)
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


def _start_sentinel_qdrant_container(
    container_name: str,
    *,
    owner_token: str,
    docker_env: Mapping[str, str],
) -> tuple[str, int]:
    ensure_local_docker_image(SENTINEL_QDRANT_IMAGE, docker_env=docker_env)
    known_cid: str | None = None
    creation_uncertain = False
    try:
        try:
            started = _run_docker(
                [
                    "run",
                    "--pull=never",
                    "--rm",
                    "-d",
                    "--name",
                    container_name,
                    "--label",
                    f"{OWNER_LABEL_KEY}={OWNER_LABEL_VALUE}",
                    "--label",
                    f"{TOKEN_LABEL_KEY}={owner_token}",
                    "--label",
                    f"{ROLE_LABEL_KEY}=sentinel_qdrant",
                    "-p",
                    "127.0.0.1::6333",
                    "-e",
                    "QDRANT__TELEMETRY_DISABLED=true",
                    SENTINEL_QDRANT_IMAGE,
                ],
                timeout=30.0,
                docker_env=docker_env,
            )
        except BaseException:
            creation_uncertain = True
            raise
        if started.returncode != 0 or not started.stdout.strip():
            if started.returncode == 0:
                creation_uncertain = True
            raise BlockedInfrastructureError(
                f"Bloqueado: falha ao iniciar Qdrant sentinela real `{container_name}` (rc={started.returncode})."
            )
        cid = started.stdout.strip().splitlines()[0].strip()
        if not _DOCKER_ID_RE.fullmatch(cid):
            creation_uncertain = True
            raise BlockedInfrastructureError(
                f"Bloqueado: `docker run` não retornou ID imutável válido para Qdrant sentinela `{container_name}`."
            )
        known_cid = cid

        port_res = _run_docker(
            ["port", cid, "6333/tcp"],
            timeout=15.0,
            docker_env=docker_env,
        )
        if port_res.returncode != 0:
            raise BlockedInfrastructureError(
                f"Bloqueado: falha ao resolver porta loopback do Qdrant sentinela `{container_name}`."
            )
        _, port = _parse_published_loopback_port(port_res.stdout)
        return cid, port
    except BaseException as exc:
        try:
            remove_owned_container(
                container_name,
                expected_token=owner_token,
                docker_env=docker_env,
                expected_container_id=known_cid,
                creation_uncertain=creation_uncertain,
            )
        except Exception as cleanup_exc:
            raise RuntimeError(
                f"Falha ao iniciar Qdrant sentinela `{container_name}` ({type(exc).__name__}) "
                f"seguida de teardown inconclusivo ({type(cleanup_exc).__name__})."
            ) from None
        raise


@contextmanager
def sentinel_resources_context(
    admin: PrivatePostgresAdmin,
    *,
    cleanup_report_out: dict[str, Any] | None = None,
) -> Iterator[RealSentinelBundle]:
    """Cria recursos-sentinela REAIS de propriedade desta fixture, fora do namespace
    `eval_ressalvas_*` / `eval-disposable-qdrant-*`, e os remove exclusivamente em `finally`
    desde a tentativa (inclusive em timeout de criação do banco), registrando todos os
    erros de limpeza antes de gravar `cleanup_report_out` (B03/B06).
    """
    token = uuid4().hex[:10]
    sentinel_db = f"t054_r4_sentinel_db_{token}"
    sentinel_qdrant = f"t054-r4-sentinel-qdrant-{token}"
    db_attempted = False
    qdrant_attempted = False
    qdrant_id: str | None = None
    qdrant_creation_uncertain = False
    cleanup_errors: list[str] = []
    qdrant_cleanup_status: dict[str, Any] = {"status": "not_attempted", "conclusive": True}
    db_cleanup_status = "not_attempted"
    active_exc: BaseException | None = None

    try:
        db_attempted = True
        _create_sentinel_database(admin, sentinel_db)
        qdrant_attempted = True
        qdrant_creation_uncertain = True
        qdrant_id, qdrant_port = _start_sentinel_qdrant_container(
            sentinel_qdrant,
            owner_token=token,
            docker_env=admin.docker_env,
        )
        qdrant_creation_uncertain = False
        yield RealSentinelBundle(
            sentinel_db=sentinel_db,
            sentinel_qdrant_container=sentinel_qdrant,
            sentinel_qdrant_id=qdrant_id,
            sentinel_qdrant_port=qdrant_port,
            owner_token=token,
        )
    except BaseException as exc:
        active_exc = exc
        raise
    finally:
        if qdrant_attempted:
            try:
                qdrant_cleanup_status = remove_owned_container(
                    sentinel_qdrant,
                    expected_token=token,
                    docker_env=admin.docker_env,
                    expected_container_id=qdrant_id,
                    creation_uncertain=qdrant_creation_uncertain,
                )
            except Exception as exc:
                cleanup_errors.append(f"sentinel_qdrant:{type(exc).__name__}")
                qdrant_cleanup_status = {
                    "status": "error",
                    "conclusive": False,
                    "error_class": type(exc).__name__,
                }
        if db_attempted:
            try:
                _drop_sentinel_database(admin, sentinel_db)
                db_cleanup_status = "dropped"
            except Exception as exc:
                cleanup_errors.append(f"sentinel_db:{type(exc).__name__}")
                db_cleanup_status = f"error:{type(exc).__name__}"

        docker_after_fixture: list[dict[str, str]] | None = None
        pg_dbs_after_fixture: list[str] | None = None
        try:
            docker_after_fixture = capture_docker_container_inventory(
                docker_env=admin.docker_env
            )
        except Exception as exc:
            cleanup_errors.append(f"docker_post_inventory:{type(exc).__name__}")
        try:
            pg_dbs_after_fixture = capture_postgres_database_inventory(admin)
        except Exception as exc:
            cleanup_errors.append(f"pg_post_inventory:{type(exc).__name__}")

        qdrant_absent = (
            docker_after_fixture is not None
            and all(
                c["name"] != sentinel_qdrant
                and (qdrant_id is None or not c["id"].startswith(qdrant_id[:12]))
                for c in docker_after_fixture
            )
        )
        db_absent = (
            pg_dbs_after_fixture is not None
            and sentinel_db not in pg_dbs_after_fixture
        )
        if not qdrant_absent:
            cleanup_errors.append("sentinel_qdrant:still_present_after_fixture")
        if not db_absent:
            cleanup_errors.append("sentinel_db:still_present_after_fixture")

        if cleanup_report_out is not None:
            cleanup_report_out.clear()
            cleanup_report_out.update(
                {
                    "sentinel_qdrant_container": sentinel_qdrant,
                    "sentinel_qdrant_id": qdrant_id[:12] if qdrant_id else None,
                    "sentinel_qdrant_cleanup": qdrant_cleanup_status,
                    "sentinel_qdrant_absent_after_fixture": qdrant_absent,
                    "sentinel_db": sentinel_db,
                    "sentinel_db_cleanup": db_cleanup_status,
                    "sentinel_db_absent_after_fixture": db_absent,
                    "docker_after_fixture": docker_after_fixture or [],
                    "pg_dbs_after_fixture": pg_dbs_after_fixture or [],
                    "post_inventory_complete": (
                        docker_after_fixture is not None and pg_dbs_after_fixture is not None
                    ),
                    "cleanup_errors": list(cleanup_errors),
                    "conclusive": bool(
                        qdrant_absent
                        and db_absent
                        and docker_after_fixture is not None
                        and pg_dbs_after_fixture is not None
                        and not cleanup_errors
                    ),
                }
            )

        if cleanup_errors and active_exc is None:
            raise RuntimeError(
                f"Falha no teardown de sentinelas da fixture T-054 r4: {', '.join(cleanup_errors)}"
            )
