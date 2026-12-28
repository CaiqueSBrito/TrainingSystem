#!/usr/bin/env bash
set -euo pipefail

# Executar na raiz do worktree com a .venv existente do checkout principal.
raiz=$(pwd -P)
venv=${1:?Informe o caminho absoluto ate a .venv existente}
checkout_principal=$(dirname "$venv")
ns_host=$(readlink /proc/self/ns/net)
fontes=("$raiz"/packages/*/src "$raiz"/apps/*/src)
pythonpath=$(IFS=:; printf '%s' "${fontes[*]}")

bwrap --unshare-net --unshare-ipc --unshare-pid --die-with-parent \
    --ro-bind / / --proc /proc --dev /dev --tmpfs /tmp --tmpfs /run \
    --tmpfs "$checkout_principal" --ro-bind "$venv" "$venv" \
    --chdir /tmp --clearenv --setenv PATH /usr/bin:/bin --setenv HOME /tmp \
    --setenv LANG C.UTF-8 --setenv XDG_CACHE_HOME /tmp/cache \
    --setenv PYTHONPATH "$pythonpath" --setenv PYTEST_DISABLE_PLUGIN_AUTOLOAD 1 \
    --setenv LITELLM_LOCAL_MODEL_COST_MAP True \
    "$venv/bin/python" -B - "$raiz" "$ns_host" <<'PY'
import importlib.machinery
import os
from pathlib import Path
import sys

raiz = Path(sys.argv[1])
namespace = os.readlink("/proc/self/ns/net")
if namespace == sys.argv[2]:
    raise SystemExit("Namespace de rede do host ainda visível")
print(f"Rede isolada: {namespace} (host: {sys.argv[2]})", flush=True)

def bloquear_io_externo(evento, args):
    if evento in {"socket.bind", "socket.connect", "socket.getaddrinfo",
                  "socket.gethostbyname", "socket.gethostbyaddr", "socket.sendto",
                  "subprocess.Popen"}:
        raise RuntimeError(f"Operação fora do escopo da focal: {evento}")
    if evento == "open" and isinstance(args[0], (str, bytes)):
        nome = Path(os.fsdecode(args[0])).name
        if nome == ".env" or nome.startswith(".env."):
            raise RuntimeError("A focal não permite abrir arquivos .env")

sys.addaudithook(bloquear_io_externo)
pacotes = {
    caminho.name: caminho.resolve()
    for grupo in ("packages", "apps")
    for caminho in raiz.glob(f"{grupo}/*/src/training_*")
    if (caminho / "__init__.py").is_file()
}

def conferir_origem(nome, origem):
    pacote = nome.split(".", 1)[0]
    if pacote not in pacotes or origem is None or not Path(origem).resolve().is_relative_to(pacotes[pacote]):
        raise RuntimeError(f"Origem fora do worktree: {nome}: {origem}")
    return str(Path(origem).resolve().relative_to(raiz))

for nome in sorted(pacotes):
    spec = importlib.machinery.PathFinder.find_spec(nome)
    print(f"Fonte {nome}: {conferir_origem(nome, spec.origin if spec else None)}", flush=True)

import pytest

print(f"Python {sys.version.split()[0]} | pytest {pytest.__version__}", flush=True)
arquivo = raiz / "packages/generation/tests/test_output_limits_t045_r4.py"
casos = (
    "test_r4_default_configuration_starts_with_twenty_public_items",
    "test_r4_remote_ceiling_controls_each_call_instead_of_public_turn",
    "test_r4_e8_real_runner_transmits_bounded_total",
    "test_r4_canonical_types_history_and_generation_boundaries",
    "test_r4_deadline_and_retry_policy_remain_shared_across_batches",
)
print("Seleção explícita:", *casos, sep="\n", flush=True)
exit_code = pytest.main([
    "-c", str(raiz / "pyproject.toml"), "-p", "no:cacheprovider", "-v",
    *(f"{arquivo}::{nome}" for nome in casos),
])
modulos = sorted((nome, modulo) for nome, modulo in sys.modules.items() if nome.startswith("training_"))
for nome, modulo in modulos:
    conferir_origem(nome, getattr(modulo, "__file__", None))
for nome in ("training_generation.agents", "training_generation.settings",
             "training_generation.chat", "training_llm.retry", "training_contracts.geracao",
             "training_generation.fallback", "training_llm.routing"):
    if nome in sys.modules:
        print(f"Módulo carregado {nome}: {conferir_origem(nome, sys.modules[nome].__file__)}")
print(f"Origens confirmadas em {len(modulos)} módulos próprios")
print(f"EXIT_CODE_PYTEST={exit_code.value}", flush=True)
raise SystemExit(exit_code.value)
PY
