#!/usr/bin/env bash
set -euo pipefail
proof_dir=$(dirname -- "${BASH_SOURCE[0]}")
proof_name="t044-ordem-fencing-${proof_dir##*.}"
proof_image='postgres:17.11-alpine'
proof_python='/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python'
docker image inspect "$proof_image" --format 'Image={{.Id}} Digests={{json .RepoDigests}}'
proof_container=$(docker run --pull=never --rm -d --name "$proof_name" \
    --tmpfs /var/lib/postgresql/data:rw,nosuid,size=256m \
    -p 127.0.0.1::5432 -e POSTGRES_HOST_AUTH_METHOD=trust "$proof_image")
cleanup() {
    local proof_status=$? cleanup_status=0
    trap - EXIT
    docker rm -f "$proof_container" || cleanup_status=1
    if docker container inspect "$proof_container"; then
        cleanup_status=1
    fi
    printf 'proof_exit=%s\ncleanup_exit=%s\n' "$proof_status" "$cleanup_status" | tee "$proof_dir/exit-cleanup.txt"
    if (( cleanup_status != 0 && proof_status == 0 )); then
        proof_status=1
    fi
    exit "$proof_status"
}
trap cleanup EXIT
test "$(docker inspect "$proof_container" --format '{{json .Mounts}}')" = '[]'
docker inspect "$proof_container" --format 'Mounts={{json .Mounts}} Tmpfs={{json .HostConfig.Tmpfs}} Ports={{json .HostConfig.PortBindings}}'
bound=$(docker port "$proof_container" 5432/tcp)
[[ $bound =~ ^127\.0\.0\.1:[0-9]+$ ]]
for ((i = 0; i < 30; i++)); do
    if docker exec "$proof_container" pg_isready -h 127.0.0.1 -U postgres -d postgres; then
        break
    fi
    sleep 1
done
(( i < 30 ))
proof_pythonpath="$PWD/packages/contracts/src:$PWD/packages/lineage/src:$PWD/packages/llm/src"
env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$proof_pythonpath" \
    T044_ROOT="$PWD" T044_PORT="${bound##*:}" "$proof_python" -u "$proof_dir/proof.py"
