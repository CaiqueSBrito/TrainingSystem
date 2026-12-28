#!/usr/bin/env bash
set -euo pipefail
umask 077
test "$(realpath "$PWD")" = '/home/caique-brito/orca/workspaces/Training System/T-044-fila-erasure'
evidence='/tmp/t044-fila-erasure.qpiCysuw'
py='/home/caique-brito/Documentos/Caique/Training System/.venv/bin/python'
srcs=("$PWD"/packages/*/src "$PWD"/apps/worker/src "$PWD"/tools/governanca/src)
sources=$(IFS=:; echo "${srcs[*]}")
base=(env -i "PATH=$PATH" "HOME=$HOME" LANG=C.UTF-8 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1
      PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "PYTHONPATH=$sources" NO_PROXY=localhost,127.0.0.1)
lineage='packages/lineage/tests/test_erasure_t044.py'
worker='apps/worker/tests/test_worker_erasure_t044.py'
logs='apps/worker/tests/test_queue_logging_t044.py'
lineage_cases=(
  test_DEP_LGPD_001_BD03_BD04_commit_and_rollback_as_training_app
  test_DEP_LGPD_001_BD05_valid_pending_events_are_checked_before_cascade
  test_DEP_LGPD_001_FIL03_enqueue_failure_rolls_back_entire_operation
  test_DEP_LGPD_001_R2_01_reupload_uses_fresh_version_after_reservation_removed
  test_DEP_LGPD_001_FIL03_real_commit_failure_rolls_back_job_receipt_and_cascade
)
pytest_args=()
for name in "${lineage_cases[@]}"; do
    pytest_args+=("$lineage::$name")
done
pytest_args+=("$worker" "$logs")
manifest='governanca/mudancas/2026-12-01-deploy-producao/evidencias/T-044/backend-g3.sha256'
code=(
    packages/lineage/src/training_lineage/{erasure,fila,queue_logging}.py
    apps/worker/src/training_worker/{app,cli,erasure,reconciliation}.py
)
candidate=(
    packages/lineage/src/training_lineage/{repository,tables,migrations/versions/0009_erasure}.py
    packages/contracts/src/training_contracts/{__init__,erasure,geracao,rendering}.py
    packages/ingestion/src/training_ingestion/erasure.py
    infra/{migrate/migrar.py,postgres/grants.sql}
)
if [[ "$1" == 'preflight' ]]; then
    docker image inspect postgres:17.11-alpine qdrant/qdrant:v1.20.2 --format '{{.Id}} {{index .RepoTags 0}}'
    sha256sum --ignore-missing -c "$manifest"
    sha256sum "$manifest" "${code[@]}" "${candidate[@]}" "$lineage" "$worker" "$logs" \
        packages/lineage/tests/erasure_support_t044.py > "$evidence/snapshot.sha256"
    git diff --check
    "${base[@]}" "$py" - "${pytest_args[@]}" <<'PY'
import ast
import importlib
from importlib.metadata import version
from pathlib import Path
import sys

import alembic
import httpx
import procrastinate
import psycopg
import pytest
import qdrant_client
import sqlalchemy

print("Python:", sys.executable, sys.version.split()[0])
print("psycopg/libpq:", psycopg.__version__, psycopg.pq.__impl__, psycopg.pq.version())
for name in ("procrastinate", "qdrant-client", "pytest", "SQLAlchemy", "alembic", "httpx"):
    print(name, version(name))
root = Path.cwd()
for name in (
    "training_lineage.erasure", "training_lineage.fila", "training_lineage.queue_logging",
    "training_worker.app", "training_worker.cli", "training_worker.jobs",
    "training_worker.reconciliation", "training_worker.erasure", "training_ingestion.erasure",
    "training_lineage.repository", "training_contracts.erasure", "training_observability",
):
    module = importlib.import_module(name)
    print(name, Path(module.__file__).resolve().relative_to(root))
for selection in sys.argv[1:]:
    filename, _, name = selection.partition("::")
    candidates = [node for node in ast.parse(Path(filename).read_text()).body
                  if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")]
    tests = [node for node in candidates if not name or node.name == name]
    assert tests and (not name or len(tests) == 1), selection
    for test in tests:
        assert test.name.startswith("test_DEP_LGPD_001_")
        count = 1
        for decorator in test.decorator_list:
            if (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
                    and decorator.func.attr == "parametrize"):
                count *= len(decorator.args[1].elts)
        print(f"{filename}::{test.name} [{count}]")
PY
    "${base[@]}" "$py" -m training_worker.cli --help
    "${base[@]}" "$py" -m training_worker.cli requeue-failed-cleanup --help
    exit 0
fi

[[ "$1" == 'focal' ]]
# Uma só invocação; o marcador impede que o script seja usado para repeti-la.
(set -o noclobber; date -Is > "$evidence/focal.started")
name="t044-fila-pg-${evidence##*.}"
docker ps -a --filter 'name=test-t044-' --format '{{.Names}}' > "$evidence/qdrant.before"
cleanup() {
    initial=$?
    trap - EXIT
    set +e
    {
      echo "postgres=$name"
      docker rm -f "$name"
      echo "postgres_rm_exit=$?"
      docker inspect "$name" --format '{{.Id}}' 2>/dev/null
      echo "postgres_inspect_after_exit=$?"
      docker ps -a --filter 'name=test-t044-' --format '{{.Names}}' > "$evidence/qdrant.after"
      echo "qdrant_ps_exit=$?"
      diff -u "$evidence/qdrant.before" "$evidence/qdrant.after"
      echo "qdrant_inventory_diff_exit=$?"
    } > "$evidence/cleanup.log"
    printf '%s\n' "$initial" > "$evidence/focal.exit"
    exit "$initial"
}
trap cleanup EXIT
password=$(openssl rand -hex 24)
command=(docker run --pull=never --rm -d --name "$name" --tmpfs /var/lib/postgresql/data:rw,size=256m
         -p 127.0.0.1::5432 -e POSTGRES_PASSWORD postgres:17.11-alpine)
printf '%q ' "${command[@]}"
printf '\n'
POSTGRES_PASSWORD="$password" "${command[@]}"
for ((i=0; i<120; i++)); do
    if docker exec "$name" pg_isready -h 127.0.0.1 -U postgres -d postgres >/dev/null 2>&1; then
        break
    fi
    sleep .25
done
docker exec "$name" pg_isready -h 127.0.0.1 -U postgres -d postgres
docker inspect "$name" --format 'Mounts={{json .Mounts}} tmpfs={{json .HostConfig.Tmpfs}} image={{.Image}}'
docker exec "$name" postgres --version
binding=$(docker port "$name" 5432/tcp)
[[ "$binding" =~ ^127\.0\.0\.1:([0-9]+)$ ]]
pg_port=${BASH_REMATCH[1]}
printf 'PostgreSQL loopback %s\n' "$binding"
pytest_command=("$py" -m pytest -p no:cacheprovider -v --tb=short "${pytest_args[@]}")
printf '%q ' "${pytest_command[@]}"
printf '\n'
"${base[@]}" APP_POSTGRES_HOST=127.0.0.1 "APP_POSTGRES_PORT=$pg_port" APP_POSTGRES_DB=postgres \
    APP_POSTGRES_USER=postgres "APP_POSTGRES_PASSWORD=$password" "${pytest_command[@]}"
