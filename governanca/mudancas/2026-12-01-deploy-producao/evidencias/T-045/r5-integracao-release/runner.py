"""Executa uma seleção explícita e emite só metadados sanitizados."""
import hashlib
import json
import os
from pathlib import Path
from contextlib import closing
import re
import socket
import subprocess
import sys
import time
from urllib.request import urlopen


ROOT = Path("/snapshot")
UNIT = {"test_preflight_t045_r5.py": 8}
INTEGRATION = {"test_chat_preflight_t045_r5.py": 13, "test_e10_isolation_t045_r6.py": 4}
E10 = "test_r6_e10_batches_only_original_slice_per_item_with_shared_chunk"
MODULES = (
    "training_generation.chat", "training_generation.agents",
    "training_generation.settings", "training_generation.fallback",
    "training_generation.input_transport", "training_llm.retry",
    "training_llm.routing", "training_api.chat_runtime",
)
TESTS = ROOT / "packages/generation/tests"
results = {"calls": 0, "reports": [], "modules": {}}


def emit(payload):
    print("R5_JSON " + json.dumps(payload, sort_keys=True), flush=True)


def verify_isolation(request):
    network = os.readlink("/proc/self/ns/net")
    interfaces = sorted(name for _, name in socket.if_nameindex())
    routes = Path("/proc/net/route").read_text().splitlines()[1:]
    if (network == request["host_namespace"] or network != request["anchor_namespace"]
            or interfaces != ["lo"] or routes):
        raise RuntimeError("Rede inesperada")
    if Path("/var/run/docker.sock").exists() or Path("/run/docker.sock").exists():
        raise RuntimeError("Socket Docker visível")
    if os.access("/root", os.X_OK):
        raise RuntimeError("Home de root acessível")
    mounts = {fields[4]: fields[5].split(",") for fields in (
        line.split() for line in Path("/proc/self/mountinfo").read_text().splitlines()
    )}
    if any("ro" not in mounts.get(path, ()) for path in (
        "/", "/snapshot", "/control", "/harness", "/opt/python", "/venv",
    )):
        raise RuntimeError("Montagem inesperada")
    for path in (Path("/home"), Path("/snapshot"), Path("/venv"), Path("/tmp")):
        if (path / ".env").exists():
            raise RuntimeError("Arquivo de configuração inesperado")
    uid, gid = os.geteuid(), os.getegid()
    status = dict(line.split(":\t", 1) for line in Path("/proc/self/status").read_text().splitlines()
                  if ":\t" in line)
    if (uid, gid) != (request["uid"], request["gid"]) or uid == 0:
        raise RuntimeError("Identidade inesperada")
    if int(status["CapEff"], 16) or status["NoNewPrivs"] != "1":
        raise RuntimeError("Privilégios inesperados")
    return {
        "namespace": network, "mount_namespace": os.readlink("/proc/self/ns/mnt"),
        "interfaces": interfaces, "ipv4_routes": len(routes), "uid": uid,
        "gid": gid, "cap_effective": status["CapEff"], "no_new_privs": True,
        "mounts_readonly": ["/", "/snapshot", "/control", "/harness", "/opt/python", "/venv"],
    }


def audit(event, args):
    if event == "open" and isinstance(args[0], (str, bytes)):
        name = Path(os.fsdecode(args[0])).name
        if name == ".env" or name.startswith(".env."):
            results["dotenv_denied"] = results.get("dotenv_denied", 0) + 1
            raise PermissionError("dotenv bloqueado")
    if event == "subprocess.Popen":
        executable, argv, cwd, env = args
        if (executable == "/sbin/ldconfig" and tuple(argv) == ("/sbin/ldconfig", "-p")
                and cwd is None and env == {"LC_ALL": "C", "LANG": "C"}):
            results["ldconfig_readonly"] = results.get("ldconfig_readonly", 0) + 1
        elif (executable, cwd, env) != ("docker", None, None):
            results["subprocess_denied"] = results.get("subprocess_denied", 0) + 1
            raise PermissionError("Subprocesso fora da fixture")
    if event == "socket.connect" and len(args) > 1:
        address = args[1]
        if isinstance(address, tuple) and address[0] not in ("127.0.0.1", "::1"):
            results["nonloopback_denied"] = results.get("nonloopback_denied", 0) + 1
            raise PermissionError("Conexão fora de loopback")
    if event == "socket.getaddrinfo" and args[0] not in (None, "127.0.0.1", "::1", "localhost"):
        results["dns_denied"] = results.get("dns_denied", 0) + 1
        raise PermissionError("Resolução externa bloqueada")


def verify_snapshot():
    entries = {}
    for line in Path("/control/snapshot.sha256").read_text().splitlines():
        expected, name = line.split("  ", 1)
        path = ROOT / name
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise RuntimeError("Identidade do snapshot divergente")
        entries[name] = expected
    return entries


def probe_qdrant():
    name = "test-t021-" + "0" * 32
    subprocess.run([
        "docker", "run", "--pull=never", "--rm", "-d", "--name", name,
        "-p", "127.0.0.1::6333", "-e", "QDRANT__TELEMETRY_DISABLED=true",
        "qdrant/qdrant:v1.20.2",
    ], check=True, capture_output=True)
    try:
        address = subprocess.check_output(["docker", "port", name, "6333/tcp"], text=True).strip()
        deadline = time.monotonic() + 15
        while True:
            try:
                with urlopen("http://" + address + "/readyz", timeout=1) as response:
                    return response.status == 200
            except OSError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(.2)
    finally:
        subprocess.run(["docker", "rm", "-f", name], check=True, capture_output=True)


def safe_trace(call):
    """Não usa mensagens, valores locais, prompts ou representação da exceção."""
    if call.excinfo is None:
        return {}
    frames = []
    for entry in call.excinfo.traceback:
        path = Path(str(entry.path))
        for base, label in ((ROOT, ""), (Path("/venv"), "venv/")):
            if path.is_relative_to(base):
                relative_path = path.relative_to(base).as_posix()
                if re.fullmatch(r"[a-zA-Z0-9_./-]+", relative_path):
                    frames.append(f"{label}{relative_path}:{entry.lineno + 1}")
                break
    return {"exception": call.excinfo.type.__name__, "frames": frames[-12:]}


def verify_origins(snapshot):
    for name, module in sorted(sys.modules.items()):
        if not name.startswith("training_"):
            continue
        path = Path(module.__file__).resolve()
        path = path.relative_to(ROOT).as_posix()
        if path not in snapshot:
            raise RuntimeError("Módulo fora da seleção")
        results["modules"][name] = path


def probe_ingestion():
    """Sonda de preparo sem invocar corpo de teste ou etapa de modelo."""
    from training_ingestion.core import DoclingParser
    from tempfile import TemporaryDirectory
    from uuid import uuid4

    phase = "parser"
    try:
        document = DoclingParser().parse(b"# Caderno\n\nO papel tem fibras.\n", "source.md", uuid4().hex)
        if not document.spans:
            return {"ready": False, "phase": phase, "exception": "MissingCanonicalSpans"}
        phase = "fixture_setup"
        sys.path.insert(0, str(TESTS))
        try:
            from test_chat_integration import qdrant_url, sandbox
            with TemporaryDirectory(prefix="sonda-ingestao-") as directory:
                with closing(qdrant_url.__wrapped__()) as urls:
                    with closing(sandbox.__wrapped__(next(urls), Path(directory))) as boxes:
                        box = next(boxes)
                        if not box.version:
                            return {"ready": False, "phase": phase, "exception": "MissingVersion"}
        finally:
            sys.path.remove(str(TESTS))
    except Exception as error:
        # A classe e a biblioteca ausente são suficientes. Nunca imprimir o bruto.
        chain = []
        seen = set()
        libraries = set()
        while error is not None and id(error) not in seen:
            seen.add(id(error))
            chain.append(type(error).__name__)
            if isinstance(error, (ImportError, OSError)) and "cannot open shared object file" in str(error):
                libraries.update(re.findall(r"\blib[a-zA-Z0-9_.+-]+\.so(?:\.[0-9]+)*", str(error)))
            error = error.__cause__ or error.__context__
        return {"ready": False, "phase": phase, "exception_chain": chain,
                "unavailable_shared_libraries": sorted(libraries)}
    return {"ready": True, "phase": phase}


def main(mode):
    request = json.load(sys.stdin)
    network = verify_isolation(request)
    if mode == "pytest" and network != request["preflight_context"]:
        raise RuntimeError("Executor diferente do preflight")
    snapshot = verify_snapshot()
    sys.path[:0] = sorted(str(path) for path in ROOT.glob("packages/*/src"))
    sys.path[:0] = [str(ROOT / "apps/api/src")]
    sys.path.append("/venv")
    sys.addaudithook(audit)

    os.environ.update(request["postgres"])
    from psycopg import pq

    libpq = pq.version()
    if libpq != 180007:
        raise RuntimeError("libpq diferente da versão diagnosticada")

    import pytest

    if mode == "preflight":
        # Importa dependências e produto sem coletar ou executar casos.
        import importlib
        from importlib.metadata import version
        from sqlalchemy import text
        from training_lineage import create_lineage_engine

        engine = create_lineage_engine()
        try:
            with engine.connect() as connection:
                probe = tuple(connection.execute(text(
                    "select current_database(), current_user, host(inet_server_addr())"
                )).one())
        finally:
            engine.dispose()
        for name in MODULES:
            importlib.import_module(name)
        verify_origins(snapshot)
        if not probe_qdrant():
            raise RuntimeError("Porta efêmera Qdrant indisponível")
        emit({
            "phase": "preflight", "network": network, "qdrant_readyz": 200,
            "ingestion": probe_ingestion(),
            "libpq": libpq, "psycopg_backend": pq.__impl__, "postgres_probe": probe,
            "ldconfig_readonly": results.get("ldconfig_readonly", 0),
            "subprocess_denied": results.get("subprocess_denied", 0),
            "nonloopback_denied": results.get("nonloopback_denied", 0),
            "dns_denied": results.get("dns_denied", 0),
            "python": sys.version.split()[0],
            "dependencies": {name: version(name) for name in (
                "pytest", "google-adk", "google-genai", "litellm", "psycopg",
                "qdrant-client", "sqlalchemy",
            )},
            "modules": results["modules"],
            "source_files": len(snapshot),
        })
        return 0

    cases = UNIT | INTEGRATION if request["selection"] == "integrada" else UNIT

    class Proof:
        def pytest_collection_finish(self, session):
            counts = dict.fromkeys(cases, 0)
            for item in session.items:
                if item.path.parent != TESTS or item.path.name not in counts:
                    raise pytest.UsageError("Seleção fora da focal R5")
                if item.path.name == "test_e10_isolation_t045_r6.py" and item.originalname != E10:
                    raise pytest.UsageError("Seleção E10 divergente")
                counts[item.path.name] += 1
            results["selection"] = counts
            if counts != cases:
                raise pytest.UsageError("Contagem da focal R5 divergente")

        def pytest_runtest_call(self, item):
            results["calls"] += 1

        @pytest.hookimpl(hookwrapper=True)
        def pytest_runtest_makereport(self, item, call):
            report = (yield).get_result()
            results["reports"].append({
                "node": item.nodeid, "phase": report.when, "outcome": report.outcome,
                **safe_trace(call),
            })

        def pytest_collectreport(self, report):
            if report.failed:
                results.setdefault("collection_errors", []).append(report.nodeid)

    exit_code = pytest.main([
        "-c", str(ROOT / "pyproject.toml"), "-p", "no:cacheprovider",
        "-p", "no:terminal", "--basetemp=/tmp/pytest",
        *(str(TESTS / name) + (f"::{E10}" if name.startswith("test_e10") else "")
          for name in cases),
    ], plugins=[Proof()])
    verify_origins(snapshot)
    verify_snapshot()
    results.update(phase="pytest", exit_code=int(exit_code), network=network, libpq=libpq)
    emit(results)
    return exit_code


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1]))
    except Exception as error:
        import traceback
        frames = traceback.extract_tb(error.__traceback__)
        emit({"phase": sys.argv[1], "exception": type(error).__name__,
              "frames": [f"{Path(frame.filename).name}:{frame.lineno}" for frame in frames[-12:]]})
        sys.exit(70)
