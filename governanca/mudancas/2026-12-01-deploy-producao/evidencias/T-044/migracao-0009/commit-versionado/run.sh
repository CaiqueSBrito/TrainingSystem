#!/usr/bin/env bash
set -euo pipefail

proof_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
proof_root=$(pwd -P)
proof_image=postgres:17.11-alpine
proof_name="t044-commit-versionado-${proof_dir##*.}"
proof_python='/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python'
proof_pythonpath="$proof_root/packages/contracts/src:$proof_root/packages/lineage/src:$proof_root/packages/llm/src"

sha256sum -c /tmp/t044-ordem-fencing.33gGhu/candidate.sha256
cd -- "$proof_dir"
if [[ ${1-} == --inspect ]]; then
    exec env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$proof_pythonpath" \
        T044_ROOT="$proof_root" "$proof_python" -u "$proof_dir/proof.py" --inspect
fi
[[ $# == 0 ]]

proof_container=''
proof_exit=not_run
cleanup() {
    local run_exit=$? cleanup_exit=0
    trap - EXIT
    if [[ -n $proof_container ]]; then
        docker rm -f "$proof_container" || cleanup_exit=1
        local removed
        if removed=$(docker container inspect "$proof_container" 2>&1); then
            cleanup_exit=1
        elif [[ $removed != *'No such container'* && $removed != *'No such object'* ]]; then
            cleanup_exit=1
        fi
        printf '%s\n' "$removed"
    fi
    printf 'proof_exit=%s\ncleanup_exit=%s\nrunner_exit_before_cleanup=%s\n' \
        "$proof_exit" "$cleanup_exit" "$run_exit" > "$proof_dir/exit-cleanup.txt"
    cat "$proof_dir/exit-cleanup.txt"
    if (( run_exit == 0 && cleanup_exit != 0 )); then
        exit "$cleanup_exit"
    fi
    exit "$run_exit"
}
trap cleanup EXIT

docker image inspect "$proof_image" --format 'Image={{.Id}} Digests={{json .RepoDigests}}'
proof_container=$(docker run --pull=never --rm -d --name "$proof_name" \
    --tmpfs /var/lib/postgresql/data:rw,nosuid,size=256m \
    -p 127.0.0.1::5432 -e POSTGRES_HOST_AUTH_METHOD=trust "$proof_image")
docker container inspect "$proof_container" \
    --format 'Mounts={{json .Mounts}} Tmpfs={{json .HostConfig.Tmpfs}} Ports={{json .HostConfig.PortBindings}}'
[[ $(docker container inspect "$proof_container" --format '{{json .Mounts}}') == '[]' ]]
bound=$(docker port "$proof_container" 5432/tcp)
[[ $bound =~ ^127\.0\.0\.1:[0-9]+$ ]]
for ((i = 0; i < 30; i++)); do
    if docker exec "$proof_container" pg_isready -h 127.0.0.1 -U postgres -d postgres; then
        break
    fi
    sleep 1
done
(( i < 30 ))

proof_exit=0
env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$proof_pythonpath" \
    T044_ROOT="$proof_root" T044_PORT="${bound##*:}" "$proof_python" -u "$proof_dir/proof.py" || proof_exit=$?
exit "$proof_exit"
