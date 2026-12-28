#!/usr/bin/env python3
"""Orquestra o snapshot e a focal sem expor o socket Docker ao teste."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socketserver
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
PRIOR = HERE.parent / "focal-r6-snapshot-release"
PRIOR_MANIFEST = "542316827e90cef3371edeb6d5266c4d2c3ec574c95b0fe5ce657abdfc0ffec7"
SNAPSHOT_SHA = "85783de2d13f7e1db1523aeb6964083975bc764c0a286b8bec488652a094d239"
RUNNER_IMAGE = "pgvector/pgvector:pg16"
INVOCATION = HERE / "invocacao-pytest.json"
MAIN = Path("/home/caique-brito/Documentos/Caique/Training System")
R6 = Path("governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-045")
R6_MANIFEST = R6 / "casos-seguranca-r6-g3.sha256"
R6_SHA = "47ca09e70ed39684d8c40ee38188dbf75ccbf10a5aa3cd971e2a2133145fddf6"
PINNED = {
    "packages/generation/src/training_generation/chat.py":
        "7a29da38860f87a9827677df10a74195bbc4e60369bd599c3aca52d758f23355",
    "packages/generation/src/training_generation/agents.py":
        "32a0a9f517e758eb5ef15b91f1a37a2097d9cafac90cccadffc1c278a6d33b30",
    "packages/generation/src/training_generation/settings.py":
        "10ed8ee89ccf72c46977f41d5e69a85a0e6aecc28249885660d091c3cba0f6d7",
    "packages/llm/src/training_llm/retry.py":
        "a8c00e9f6f3115509afc7775e91428b05dc07792ed7c4add9a51ec96b31fd0b0",
}
FROZEN = (
    "casos-seguranca-r6-g3.sha256", "casos-r4-g3.sha256", "casos-r5-g3.sha256",
    "implementacao-r4/casos-atualizados.sha256",
)
IMAGES = {
    RUNNER_IMAGE: "sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f",
    "postgres:17.11-alpine": "sha256:e5d2edd28b1f8d40a0a6c0c9cdc545b19b56a0d5d88f94bc11a97d970d4700d0",
    "qdrant/qdrant:v1.20.2": "sha256:d277592721d2e3b73f9b797b53cf05e6a5bb2134f6d13fdbda4ca51782afbcac",
}
QDRANT = "qdrant/qdrant:v1.20.2"
LABEL = "training.r6.snapshot.libpq"
DOCKER = ["/usr/bin/docker", "--host", "unix:///var/run/docker.sock"]
HOST_ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LC_ALL": "C"}


def log(**values):
    print(json.dumps(values, sort_keys=True), flush=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest(path):
    return {name: digest for digest, name in (
        line.split(maxsplit=1) for line in path.read_text().splitlines() if line.strip()
    )}


def verify(root, entries):
    for name, digest in entries.items():
        path = root / name
        if path.is_symlink() or not path.resolve().is_relative_to(root) or sha(path) != digest:
            raise ValueError(f"Hash ou origem divergente: {name}")


def source_snapshot(main, worktree, stage):
    if sha(main / R6_MANIFEST) != R6_SHA:
        raise ValueError("Manifesto R6 divergente")
    r6 = manifest(main / R6_MANIFEST)
    verify(main, r6 | PINNED)
    verify(worktree, r6 | {str(R6_MANIFEST): R6_SHA})
    preserved = {}
    for root in (main, worktree):
        candidates = {str(R6 / name) for name in FROZEN}
        for name in tuple(candidates):
            candidates.update(manifest(root / name))
        preserved[root] = {name: sha(root / name) for name in sorted(candidates)}

    entries = manifest(PRIOR / "snapshot.sha256")
    if sha(HERE / "snapshot.sha256") != SNAPSHOT_SHA or len(entries) != 74:
        raise ValueError("Seleção de fontes divergente")
    if any(entries.get(name) != digest for name, digest in (PINNED | r6).items()):
        raise ValueError("Hashes R6 divergentes no snapshot")
    verify(main, entries)
    for name in entries:
        target = stage / "snapshot" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(main / name, target)
    verify(stage / "snapshot", entries)
    shutil.copyfile(PRIOR / "snapshot.sha256", stage / "control/snapshot.sha256")
    if sha(stage / "control/snapshot.sha256") != SNAPSHOT_SHA:
        raise ValueError("Manifesto da montagem divergente")
    for root in (main, worktree):
        head = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True).strip()
        log(type="origin", path=str(root), head=head, preserved_files=preserved[root])
    log(type="source", prior_snapshot_sha256=SNAPSHOT_SHA, files=len(entries), sha256=entries)
    return entries, preserved


def docker(*args, extra_env=None, input_text=None, check=True, timeout=50):
    process = subprocess.run(
        [*DOCKER, *args], text=True, capture_output=True, env=HOST_ENV | (extra_env or {}),
        input=input_text, timeout=timeout,
    )
    if check and process.returncode:
        # stdout/stderr de Docker e pytest podem conter configuração ou dados de teste.
        raise RuntimeError(f"Docker {args[0]} retornou {process.returncode}")
    return process


class LocalDocker:
    def __init__(self, run, anchor):
        self.run = run
        self.anchor = anchor
        self.active = {}

    def create(self, role, *args, extra_env=None):
        name = f"t045-r6-{self.run}-{role}"
        identifier = docker("create", "--pull=never", "--name", name, "--label", f"{LABEL}={self.run}",
                            "--cap-drop=NET_RAW", "--security-opt=no-new-privileges",
                            *args, extra_env=extra_env).stdout.strip()
        if not re.fullmatch(r"[a-f0-9]{64}", identifier):
            raise RuntimeError("ID ausente")
        docker("start", identifier)
        return identifier

    def same_network(self, identifier, anchor_namespace):
        namespace = docker("exec", identifier, "readlink", "/proc/self/ns/net").stdout.strip()
        if namespace != anchor_namespace:
            raise RuntimeError("Namespace de serviço divergente")
        details = docker("inspect", "--format", "{{json .HostConfig.PortBindings}} {{json .NetworkSettings.Ports}}",
                         identifier).stdout.split()
        bindings, ports = map(json.loads, details)
        if bindings or any((ports or {}).values()):
            raise RuntimeError("Porta publicada no host")
        return namespace

    def request(self, request):
        args = request["args"]
        if not isinstance(args, list) or not args or not all(isinstance(arg, str) for arg in args):
            raise ValueError("Operação inválida")
        if (len(args) == 11 and args[:5] == ["run", "--pull=never", "--rm", "-d", "--name"]
                and args[6:] == ["-p", "127.0.0.1::6333", "-e", "QDRANT__TELEMETRY_DISABLED=true", QDRANT]):
            name = args[5]
            port = request["port"]
            if (not re.fullmatch(r"test-t021-[a-f0-9]{32}", name) or self.active
                    or type(port) is not int or not 32768 <= port <= 65535):
                raise ValueError("Identidade ou porta fora dos limites")
            identifier = self.create(
                "qdrant-" + name[-32:], "--rm", "--network", f"container:{self.anchor}",
                "--env", "QDRANT__TELEMETRY_DISABLED=true",
                "--env", f"QDRANT__SERVICE__HTTP_PORT={port}",
                "--env", "QDRANT__SERVICE__HOST=127.0.0.1",
                "--tmpfs", "/qdrant/storage", "--tmpfs", "/qdrant/snapshots", IMAGES[QDRANT],
            )
            self.active[name] = (identifier, port)
            namespace = self.same_network(identifier, self.anchor_namespace)
            log(type="fixture", operation="run", identifier=identifier, port=port,
                namespace=namespace, host_port_bindings=0, image=IMAGES[QDRANT],
                purpose="preflight" if name.endswith("0" * 32) else "pytest")
            return identifier
        if len(args) == 3 and args[0] == "port" and args[2] == "6333/tcp":
            return f"127.0.0.1:{self.active[args[1]][1]}"
        if len(args) == 3 and args[:2] == ["rm", "-f"]:
            identifier, _ = self.active[args[2]]
            docker("rm", "-f", "-v", identifier)
            del self.active[args[2]]
            log(type="fixture", operation="rm", identifier=identifier)
            return identifier
        raise ValueError("Comando fora da fixture")

    def cleanup(self):
        remaining = docker("ps", "-aq", "--filter", f"label={LABEL}={self.run}").stdout.split()
        for identifier in remaining:
            docker("rm", "-f", "-v", identifier)
        after = docker("ps", "-aq", "--filter", f"label={LABEL}={self.run}").stdout.split()
        log(type="cleanup", docker_removed=remaining, docker_remaining=after)
        if after:
            raise RuntimeError("Recursos Docker remanescentes")


class FixtureRequest(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(80)
        try:
            payload = json.loads(self.rfile.readline(4096))
            response = {"ok": True, "value": self.server.controller.request(payload)}
        except Exception as error:
            log(type="fixture", operation="blocked", exception=type(error).__name__)
            response = {"ok": False}
        self.wfile.write(json.dumps(response).encode() + b"\n")


def anchor_call(anchor, mode, request):
    command = [
        "exec", "-i", "-w", "/tmp", anchor, "env", "-i",
        "HOME=/tmp", "PATH=/harness:/usr/bin:/bin", "LANG=C.UTF-8",
        "XDG_CACHE_HOME=/tmp/cache", "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        "LITELLM_LOCAL_MODEL_COST_MAP=True", "OTEL_SDK_DISABLED=true",
        "/opt/python/bin/python3.13", "-ISB", "/harness/runner.py", mode,
    ]
    process = docker(*command, input_text=json.dumps(request), check=False, timeout=600)
    lines = [line.removeprefix("R6_JSON ") for line in process.stdout.splitlines()
             if line.startswith("R6_JSON ")]
    if len(lines) != 1:
        log(type="runner", phase=mode, exit_code=process.returncode, sanitized_report=False)
        return process.returncode or 70, {}
    data = json.loads(lines[0])
    log(type="runner", phase=mode, exit_code=process.returncode, result=data)
    if mode == "pytest" and process.returncode == 0:
        outcomes = Counter(report["outcome"] for report in data["reports"] if report["phase"] == "call")
        if data["calls"] != 34 or outcomes != Counter({"passed": 34}):
            return 70, data
    return process.returncode, data


def authenticate_postgres(identifier):
    until = time.monotonic() + 35
    while time.monotonic() < until:
        response = docker("exec", identifier, "sh", "-ec",
                          'PGPASSWORD="$POSTGRES_PASSWORD" psql -w -h 127.0.0.1 '
                          '-U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atqc "show server_version"',
                          check=False)
        if response.returncode == 0:
            return response.stdout.strip()
        time.sleep(.25)
    raise RuntimeError("PostgreSQL descartável indisponível")


def count_fixture_databases(identifier):
    response = docker(
        "exec", identifier, "sh", "-ec",
        'PGPASSWORD="$POSTGRES_PASSWORD" psql -w -h 127.0.0.1 '
        '-U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atqc "$1"',
        "r6", "select count(*) from pg_database where left(datname, 10) = 'test_t021_'",
    )
    return int(response.stdout.strip())


def isolated_run(stage, python, packages):
    ctx = LocalDocker(secrets.token_hex(8), anchor=None)
    ns_host = os.readlink("/proc/self/ns/net")
    log(type="isolation", run=ctx.run, host_namespace=ns_host,
        engine=DOCKER[-1], mounts="snapshot, interpretador, site-packages e harness em somente leitura")
    for name, expected in IMAGES.items():
        actual = docker("image", "inspect", "--format", "{{.Id}}", name).stdout.strip()
        if actual != expected:
            raise RuntimeError(f"Imagem local divergente: {name}")
    log(type="images", ids=IMAGES)
    try:
        mounts = {
            stage / "snapshot": "/snapshot", stage / "control": "/control",
            stage / "harness": "/harness", python: "/opt/python", packages: "/venv",
        }
        bind = [item for src, dst in mounts.items() for item in (
            "--mount", f"type=bind,src={src},dst={dst},readonly",
        )]
        ctx.anchor = ctx.create(
            "runner", "--network", "none", "--read-only", "--cap-drop", "ALL", "--ipc", "private",
            "--user", f"{os.getuid()}:{os.getgid()}", "--tmpfs", "/tmp:rw,mode=1777",
            "--tmpfs", "/var/lib/postgresql/data", "--no-healthcheck",
            "--entrypoint", "/usr/bin/sleep", *bind, IMAGES[RUNNER_IMAGE], "infinity",
        )
        ctx.anchor_namespace = docker("exec", ctx.anchor, "/usr/bin/readlink", "/proc/self/ns/net").stdout.strip()
        mode = docker("inspect", "--format", "{{.HostConfig.NetworkMode}}", ctx.anchor).stdout.strip()
        if mode != "none" or ctx.anchor_namespace == ns_host:
            raise RuntimeError("Isolamento inicial de rede ausente")
        ctx.same_network(ctx.anchor, ctx.anchor_namespace)
        log(type="anchor", identifier=ctx.anchor, namespace=ctx.anchor_namespace, network_mode=mode,
            host_port_bindings=0, image=IMAGES[RUNNER_IMAGE])

        credentials = {"POSTGRES_USER": "r6_owner", "POSTGRES_DB": "r6_admin",
                       "POSTGRES_PASSWORD": secrets.token_urlsafe(32)}
        pg = ctx.create(
            "postgres", "--rm", "--network", f"container:{ctx.anchor}",
            "--tmpfs", "/var/lib/postgresql/data",
            *(item for key in credentials for item in ("--env", key)),
            IMAGES["postgres:17.11-alpine"], "postgres", "-c", "listen_addresses=127.0.0.1",
            extra_env=credentials,
        )
        namespace = ctx.same_network(pg, ctx.anchor_namespace)
        log(type="postgres", identifier=pg, namespace=namespace, host_port_bindings=0,
            version=authenticate_postgres(pg), endpoint="127.0.0.1:5432")

        with socketserver.UnixStreamServer(str(stage / "control/fixture.sock"), FixtureRequest) as server:
            server.controller = ctx
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                request = {
                    "host_namespace": ns_host,
                    "anchor_namespace": ctx.anchor_namespace,
                    "uid": os.getuid(),
                    "gid": os.getgid(),
                    "postgres": {
                        "APP_" + key: value for key, value in
                        (credentials | {"POSTGRES_HOST": "127.0.0.1", "POSTGRES_PORT": "5432"}).items()
                    },
                }
                status, preflight = anchor_call(ctx.anchor, "preflight", request)
                if status:
                    return status
                if (preflight.get("libpq") != 180007 or preflight.get("qdrant_readyz") != 200
                        or preflight.get("postgres_probe") != ["r6_admin", "r6_owner", "127.0.0.1"]
                        or count_fixture_databases(pg) != 0 or ctx.active):
                    raise RuntimeError("Sondas do executor incompletas")
                request["preflight_context"] = preflight["network"]
                record = {"type": "invocation", "phase": "pytest", "count": 1,
                          "anchor": ctx.anchor, "snapshot_sha256": SNAPSHOT_SHA}
                with INVOCATION.open("x") as marker:
                    json.dump(record, marker, sort_keys=True)
                    marker.write("\n")
                log(**record)
                status, _ = anchor_call(ctx.anchor, "pytest", request)
                remaining = count_fixture_databases(pg)
                log(type="cleanup", fixture_databases_remaining=remaining, qdrant_remaining=len(ctx.active))
                return status or (70 if remaining or ctx.active else 0)
            finally:
                server.shutdown()
                thread.join()
    finally:
        ctx.cleanup()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--main", type=Path, default=MAIN)
    parser.add_argument("--worktree", type=Path, default=Path.cwd())
    args = parser.parse_args()
    if INVOCATION.exists():
        raise RuntimeError("Este despacho já registrou uma invocação")
    if sha(PRIOR / "manifesto.sha256") != PRIOR_MANIFEST:
        raise ValueError("Manifesto anterior divergente")
    prior = manifest(PRIOR / "manifesto.sha256") | {"manifesto.sha256": PRIOR_MANIFEST}
    verify(PRIOR, prior)
    log(type="prior_evidence", phase="before", files=len(prior), sha256=PRIOR_MANIFEST)
    main_root = args.main.resolve(strict=True)
    worktree = args.worktree.resolve(strict=True)
    venv = main_root / ".venv"
    python = (venv / "bin/python").resolve(strict=True).parents[1]
    packages = venv / "lib/python3.13/site-packages"
    log(type="runtime", python=str(python), packages=str(packages), skip_site_pth=True)
    if not (packages / "pytest").is_dir() or not (python / "bin/python3.13").is_file():
        raise RuntimeError("Runtime local indisponível")
    with tempfile.TemporaryDirectory(prefix="t045-r6-", dir="/tmp") as temporary:
        stage = Path(temporary)
        (stage / "control").mkdir()
        (stage / "harness").mkdir()
        for name in ("runner.py", "docker"):
            shutil.copy2(HERE / name, stage / "harness" / name)
        entries, preserved = source_snapshot(main_root, worktree, stage)
        try:
            status = isolated_run(stage, python, packages)
        finally:
            verify(stage / "snapshot", entries)
            verify(main_root, entries)
            for root, hashes in preserved.items():
                verify(root, hashes)
            log(type="integrity", source_files=len(entries), preserved_files=sum(map(len, preserved.values())),
                verified=True)
    verify(PRIOR, prior)
    log(type="prior_evidence", phase="after", files=len(prior), sha256=PRIOR_MANIFEST)
    log(type="cleanup", stage_removed=not stage.exists())
    return status


if __name__ == "__main__":
    def interrupt(signum, frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, interrupt)
    try:
        sys.exit(main())
    except Exception as error:
        # Erros do controlador são registrados sem comandos expandidos ou stderr.
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        log(type="blocked", exception=type(error).__name__,
            frames=[f"{Path(frame.filename).name}:{frame.lineno}" for frame in frames[-8:]])
        sys.exit(70)
