#!/usr/bin/env bash
set -euo pipefail
principal=${1:-'/home/caique-brito/Documentos/Caique/Training System'}
python_bin=$(readlink -f "$principal/.venv/bin/python")
python_root=$(dirname "$(dirname "$python_bin")")
site="$principal/.venv/lib/python3.13/site-packages"
docker=(env -i PATH=/usr/bin:/bin HOME=/nonexistent /usr/bin/docker --host unix:///var/run/docker.sock)
for imagem in \
    sha256:2198e4c65076e9cb0b3d695219df667c0e3b0072da64ca3c2648aca17dcecaf5 \
    sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f
do
    "${docker[@]}" image inspect --format '{{.Id}} {{json .RepoTags}}' "$imagem"
    "${docker[@]}" run --rm --pull=never --network=none --read-only --cap-drop=ALL \
        --no-healthcheck --security-opt=no-new-privileges --user "$(id -u):$(id -g)" \
        --tmpfs /tmp:rw,mode=1777 --tmpfs /var/lib/postgresql/data \
        --mount "type=bind,src=$python_root,dst=/opt/python,readonly" \
        --mount "type=bind,src=$site,dst=/venv,readonly" \
        --entrypoint /usr/bin/env "$imagem" -i HOME=/tmp PATH=/usr/bin:/bin \
        /opt/python/bin/python3.13 -ISB -c '
import ctypes
import importlib.util
import socket
import sys

sys.path.append("/venv")
assert [name for _, name in socket.if_nameindex()] == ["lo"]
for name in ("psycopg_c", "psycopg_binary"):
    print(name, "presente" if importlib.util.find_spec(name) else "ausente")
try:
    ctypes.CDLL("libpq.so.5")
except OSError:
    print("libpq.so.5 indisponível")
else:
    print("libpq.so.5 carregada")
try:
    from psycopg import pq
except ImportError:
    print("psycopg.pq ImportError")
else:
    print("psycopg.pq", pq.__impl__, pq.version())
'
done
